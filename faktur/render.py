"""Mengubah faktur menjadi HTML/PDF, membuat ZIP, dan mengirim ke printer."""
from __future__ import annotations

import base64
import io
import mimetypes
import os
import re
import subprocess
import zipfile
from datetime import timedelta
from pathlib import Path
from typing import Callable, Iterable

from jinja2 import Environment, FileSystemLoader, select_autoescape

from . import ROOT
from .calc import Faktur, format_angka, format_uang, hitung, tanggal_indo

_env = Environment(
    loader=FileSystemLoader(ROOT / "templates"),
    autoescape=select_autoescape(["html"]),
    trim_blocks=True,
    lstrip_blocks=True,
)
_env.filters["angka"] = format_angka
_env.filters["uang"] = format_uang
_env.filters["tgl"] = tanggal_indo


def gambar_data_uri(ref: str | None) -> str | None:
    """Path gambar (relatif ke proyek) atau data URI -> data URI siap dipakai di HTML."""
    if not ref:
        return None
    if ref.startswith("data:"):
        return ref
    path = ROOT / ref
    if not path.is_file():
        return None
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


def _warna(v: str) -> str:
    return v if re.fullmatch(r"#[0-9a-fA-F]{6}", v or "") else "#1f3a5f"


def render_html(f: Faktur, cfg: dict) -> str:
    hari = int(cfg["faktur"].get("jatuh_tempo_hari") or 0)
    jatuh_tempo = f.jatuh_tempo or (f.tanggal + timedelta(days=hari) if hari > 0 else None)
    return _env.get_template("faktur.html").render(
        f=f,
        r=hitung(f, cfg["faktur"].get("ppn_persen", 0)),
        cfg=cfg,
        warna=_warna(cfg["perusahaan"].get("warna")),
        logo=gambar_data_uri(cfg["perusahaan"].get("logo")),
        ttd_gambar=gambar_data_uri(cfg["tanda_tangan"]["kanan"].get("gambar")),
        jatuh_tempo=jatuh_tempo,
    )


def html_ke_pdf(html: str) -> bytes:
    from weasyprint import HTML  # impor lambat: butuh pango terpasang
    return HTML(string=html, base_url=str(ROOT)).write_pdf()


def nama_file(f: Faktur, terpakai: set[str] | None = None) -> str:
    """Nama file aman. Jika `terpakai` diberikan, nama dijamin unik (tanpa membedakan
    huruf besar/kecil, karena sistem file macOS/Windows juga tidak membedakannya)."""
    dasar = re.sub(r"[^\w\-]+", "-", f"{f.no_faktur}_{f.kirim_nama}").strip("-")[:120] or "faktur"
    nama, n = dasar, 1
    while terpakai is not None and nama.lower() in terpakai:
        n += 1
        nama = f"{dasar}_{n}"
    if terpakai is not None:
        terpakai.add(nama.lower())
    return nama + ".pdf"


def buat_pdf_semua(
    daftar: list[Faktur],
    cfg: dict,
    folder: Path,
    progres: Callable[[int, int, Faktur], None] | None = None,
) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    terpakai = {p.stem.lower() for p in folder.glob("*.pdf")}
    hasil = []
    for i, f in enumerate(daftar, start=1):
        path = folder / nama_file(f, terpakai)
        path.write_bytes(html_ke_pdf(render_html(f, cfg)))
        hasil.append(path)
        if progres:
            progres(i, len(daftar), f)
    return hasil


def zip_bytes(paths: Iterable[Path]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in paths:
            z.write(p, p.name)
    return buf.getvalue()


# ---------- Printer (macOS / Linux via CUPS) ----------

def _cups(*args: str) -> str:
    env = {**os.environ, "LANG": "C", "LC_ALL": "C"}
    r = subprocess.run(args, capture_output=True, text=True, env=env, timeout=30)
    return r.stdout if r.returncode == 0 else ""


def daftar_printer() -> tuple[list[str], str | None]:
    """(daftar nama printer, printer default)"""
    try:
        nama = [s.strip() for s in _cups("lpstat", "-e").splitlines() if s.strip()]
        m = re.search(r"destination:\s*(\S+)", _cups("lpstat", "-d"))
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return [], None
    return nama, (m.group(1) if m else None)


def cetak(paths: list[Path], printer: str, salinan: int = 1) -> str:
    """Kirim semua file ke printer dalam satu perintah lp. Mengembalikan pesan dari lp."""
    cmd = ["lp", "-d", printer, "-n", str(max(1, int(salinan))), "-o", "media=A4", *map(str, paths)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or "Gagal mengirim ke printer.")
    return r.stdout.strip()
