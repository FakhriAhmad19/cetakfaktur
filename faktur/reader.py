"""Membaca dan memvalidasi file Excel faktur.

Format: sheet pertama, baris 1 = judul kolom, satu baris per barang.
Baris dengan no_faktur yang sama digabung menjadi satu faktur.
Data faktur (tanggal, kirim_*, dst.) cukup diisi di salah satu barisnya.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import BinaryIO

from openpyxl import load_workbook

from .calc import Faktur, Item

KOLOM = [
    "no_faktur", "tanggal", "jatuh_tempo", "no_po",
    "kirim_nama", "kirim_alamat", "kirim_up",
    "nama_barang", "keterangan", "qty", "satuan", "harga", "diskon",
]
KOLOM_WAJIB = ["no_faktur", "tanggal", "kirim_nama", "kirim_alamat", "nama_barang", "qty", "satuan", "harga"]
KOLOM_FAKTUR = ["tanggal", "jatuh_tempo", "no_po", "kirim_nama", "kirim_alamat", "kirim_up"]


@dataclass
class Galat:
    baris: int | None
    pesan: str


@dataclass
class HasilBaca:
    faktur: list[Faktur] = field(default_factory=list)
    galat: list[Galat] = field(default_factory=list)


def _norm_kolom(v) -> str:
    return re.sub(r"[\s.]+", "_", str(v or "").strip().lower())


def _kosong(v) -> bool:
    return v is None or (isinstance(v, str) and not v.strip())


def _teks(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    if isinstance(v, (datetime, date)):
        return v.strftime("%d/%m/%Y")
    return str(v).strip()


def _tanggal(v) -> date:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    if isinstance(v, (int, float)):  # nomor seri tanggal Excel
        return date(1899, 12, 30) + timedelta(days=int(v))
    s = str(v).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"'{s}' bukan tanggal yang valid (gunakan format 31/12/2026)")


def _angka(v) -> Decimal:
    if isinstance(v, bool):
        raise ValueError(f"'{v}' bukan angka")
    if isinstance(v, (int, float)):
        return Decimal(str(v))
    s = str(v).strip().replace("Rp", "").replace("rp", "").replace(" ", "")
    if re.fullmatch(r"-?\d{1,3}(,\d{3})+", s):     # 1,250 / 1,250,000 (format Inggris)
        raise ValueError(f"'{v}' ambigu: koma dipakai sebagai pemisah ribuan. "
                         f"Tulis tanpa pemisah (mis. {s.replace(',', '')}) atau pakai format angka Excel")
    if "," in s and "." in s:                      # 1.250.000,50
        s = s.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"-?\d{1,3}(\.\d{3})+", s):   # 1.250.000
        s = s.replace(".", "")
    elif "," in s:                                  # 2,5
        s = s.replace(",", ".")
    try:
        return Decimal(s)
    except InvalidOperation:
        raise ValueError(f"'{v}' bukan angka") from None


def baca_excel(sumber: str | BinaryIO) -> HasilBaca:
    hasil = HasilBaca()
    try:
        wb = load_workbook(sumber, data_only=True, read_only=True)
    except Exception as e:  # file rusak / bukan xlsx
        hasil.galat.append(Galat(None, f"File tidak bisa dibuka sebagai Excel (.xlsx): {e}"))
        return hasil

    ws = wb.worksheets[0]
    baris_iter = ws.iter_rows(values_only=True)
    judul = next(baris_iter, None)
    if not judul:
        hasil.galat.append(Galat(None, "Sheet pertama kosong."))
        return hasil

    posisi = {}
    for i, j in enumerate(judul):
        nama = _norm_kolom(j)
        if nama in KOLOM and nama not in posisi:
            posisi[nama] = i
    hilang = [k for k in KOLOM_WAJIB if k not in posisi]
    if hilang:
        hasil.galat.append(Galat(1, "Kolom wajib tidak ditemukan: " + ", ".join(hilang)
                                 + ". Gunakan Template Excel."))
        return hasil

    kelompok: dict[str, dict] = {}  # no_faktur -> {baris, data, items}

    for no_baris, row in enumerate(baris_iter, start=2):
        nilai = {k: (row[i] if i < len(row) else None) for k, i in posisi.items()}
        if all(_kosong(v) for v in nilai.values()):
            continue

        def galat(pesan):
            hasil.galat.append(Galat(no_baris, pesan))

        no = _teks(nilai.get("no_faktur"))
        if not no:
            galat("no_faktur kosong.")
            continue

        g = kelompok.setdefault(no, {"baris": no_baris, "data": {}, "items": []})

        # --- data faktur: boleh hanya di satu baris, tapi tidak boleh berbeda ---
        for k in KOLOM_FAKTUR:
            v = nilai.get(k)
            if _kosong(v):
                continue
            try:
                v = _tanggal(v) if k in ("tanggal", "jatuh_tempo") else _teks(v)
            except ValueError as e:
                galat(f"{k}: {e}")
                continue
            lama = g["data"].get(k)
            if lama is None:
                g["data"][k] = v
            elif lama != v:
                galat(f"{k} berbeda dengan baris sebelumnya untuk faktur {no} "
                      f"('{_teks(v)}' vs '{_teks(lama)}').")

        # --- item barang ---
        ok = True
        for k in ("nama_barang", "qty", "satuan", "harga"):
            if _kosong(nilai.get(k)):
                galat(f"{k} kosong.")
                ok = False
        if not ok:
            continue
        angka = {}
        for k in ("qty", "harga", "diskon"):
            try:
                angka[k] = Decimal(0) if _kosong(nilai.get(k)) else _angka(nilai[k])
            except ValueError as e:
                galat(f"{k}: {e}")
        if len(angka) < 3:
            continue
        qty, harga, diskon = angka["qty"], angka["harga"], angka["diskon"]
        if qty <= 0:
            galat("qty harus lebih dari 0.")
            continue
        if harga < 0 or diskon < 0:
            galat("harga dan diskon tidak boleh negatif.")
            continue
        if diskon > qty * harga:
            galat("diskon lebih besar dari qty × harga.")
            continue
        g["items"].append(Item(
            nama_barang=_teks(nilai["nama_barang"]),
            keterangan=_teks(nilai.get("keterangan")),
            qty=qty, satuan=_teks(nilai["satuan"]), harga=harga, diskon=diskon,
            baris=no_baris,
        ))

    for no, g in kelompok.items():
        d = g["data"]
        kurang = [k for k in ("tanggal", "kirim_nama", "kirim_alamat") if not d.get(k)]
        if kurang:
            hasil.galat.append(Galat(g["baris"], f"Faktur {no}: {', '.join(kurang)} belum diisi."))
            continue
        if d.get("jatuh_tempo") and d["jatuh_tempo"] < d["tanggal"]:
            hasil.galat.append(Galat(g["baris"], f"Faktur {no}: jatuh_tempo sebelum tanggal faktur."))
            continue
        if not g["items"]:
            continue  # galat item sudah dicatat
        hasil.faktur.append(Faktur(
            no_faktur=no,
            tanggal=d["tanggal"],
            jatuh_tempo=d.get("jatuh_tempo"),
            no_po=d.get("no_po", ""),
            kirim_nama=d["kirim_nama"],
            kirim_alamat=d["kirim_alamat"],
            kirim_up=d.get("kirim_up", ""),
            items=g["items"],
        ))

    hasil.galat.sort(key=lambda x: x.baris or 0)
    return hasil
