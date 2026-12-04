"""Aplikasi Cetak Faktur — jalankan dengan: streamlit run app.py"""
from __future__ import annotations

import base64
import copy
import hashlib
import io
import json
from datetime import datetime
from pathlib import Path

import streamlit as st

from faktur import ROOT, config, reader, render
from faktur.calc import format_uang, hitung, tanggal_indo
from faktur.contoh import contoh_faktur, template_excel_bytes

st.set_page_config(page_title="Cetak Faktur", page_icon="🧾", layout="wide")

if "cfg" not in st.session_state:
    st.session_state.cfg = config.muat()


@st.cache_data(show_spinner=False)
def baca(data: bytes) -> reader.HasilBaca:
    return reader.baca_excel(io.BytesIO(data))


def preview(html: str, tinggi: int = 1180) -> None:
    # HTML dari template Jinja2 dengan autoescape, jadi isi Excel tidak bisa menyisipkan skrip.
    # Skala kertas A4 (≈794px) agar selalu muat di lebar kolom.
    pas_lebar = """<script>
      function pas(){const h=document.querySelector('.halaman');
        if(h){h.style.zoom=Math.min(1,(window.innerWidth-16)/800);}}
      window.addEventListener('resize',pas); pas();
    </script>"""
    st.iframe(html.replace("</body>", pas_lebar + "</body>"), height=tinggi)


# =====================================================================
#  HALAMAN CETAK
# =====================================================================
def halaman_cetak() -> None:
    cfg = st.session_state.cfg

    a, b = st.columns([3, 1])
    with a:
        berkas = st.file_uploader("Upload file Excel faktur (.xlsx)", type=["xlsx"])
    with b:
        st.write("")
        st.download_button(
            "Download Template Excel",
            template_excel_bytes(),
            "template_faktur.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )

    if not berkas:
        st.info("Upload file Excel untuk mulai. Belum punya formatnya? Klik **Download Template Excel**.")
        return

    data = berkas.getvalue()
    id_file = hashlib.sha1(data).hexdigest()[:12]
    hasil = baca(data)

    if hasil.galat:
        st.error(f"Ditemukan **{len(hasil.galat)} kesalahan**. Perbaiki file Excel lalu upload ulang. "
                 "Belum ada faktur yang dibuat.")
        st.dataframe(
            [{"Baris": g.baris or "-", "Kesalahan": g.pesan} for g in hasil.galat],
            hide_index=True, width="stretch",
        )
        return

    if not hasil.faktur:
        st.warning("Tidak ada data faktur di file ini.")
        return

    ppn = cfg["faktur"].get("ppn_persen", 0)
    ringkas = {f.no_faktur: hitung(f, ppn) for f in hasil.faktur}

    m1, m2, m3 = st.columns(3)
    m1.metric("Jumlah faktur", len(hasil.faktur))
    m2.metric("Jumlah baris barang", sum(len(f.items) for f in hasil.faktur))
    m3.metric("Total semua faktur", "Rp " + format_uang(sum(r.total for r in ringkas.values())))

    st.subheader("Daftar faktur")
    tabel = st.data_editor(
        [
            {
                "Pilih": True,
                "No. Faktur": f.no_faktur,
                "Tanggal": tanggal_indo(f.tanggal),
                "Dikirim ke": f.kirim_nama,
                "Item": len(f.items),
                "Total": "Rp " + format_uang(ringkas[f.no_faktur].total),
            }
            for f in hasil.faktur
        ],
        column_config={"Pilih": st.column_config.CheckboxColumn(width="small")},
        disabled=["No. Faktur", "Tanggal", "Dikirim ke", "Item", "Total"],
        hide_index=True,
        width="stretch",
        key=f"tabel_{id_file}",
    )
    baris_tabel = tabel.to_dict("records") if hasattr(tabel, "to_dict") else tabel
    terpilih_no = {r["No. Faktur"] for r in baris_tabel if r["Pilih"]}
    terpilih = [f for f in hasil.faktur if f.no_faktur in terpilih_no]

    with st.expander("Preview faktur", expanded=False):
        no = st.selectbox("Pilih faktur", [f.no_faktur for f in hasil.faktur])
        f = next(x for x in hasil.faktur if x.no_faktur == no)
        preview(render.render_html(f, cfg))

    # Hasil PDF hanya berlaku untuk kombinasi file + pilihan + pengaturan yang sama.
    tanda = hashlib.sha1(
        json.dumps([id_file, [f.no_faktur for f in terpilih], cfg], sort_keys=True, default=str).encode()
    ).hexdigest()

    st.divider()
    if st.button(f"Buat PDF ({len(terpilih)} faktur)", type="primary", disabled=not terpilih):
        folder = ROOT / "output" / datetime.now().strftime("%Y-%m-%d_%H%M%S")
        bar = st.progress(0.0, text="Membuat PDF...")

        def progres(i, n, f):
            bar.progress(i / n, text=f"{i} / {n} faktur — {f.no_faktur}")

        try:
            paths = render.buat_pdf_semua(terpilih, cfg, folder, progres)
        except Exception as e:
            st.error(f"Gagal membuat PDF: {e}")
            return
        st.session_state.hasil_pdf = {"id_file": id_file, "tanda": tanda, "folder": folder, "paths": paths}

    hasil_pdf = st.session_state.get("hasil_pdf")
    if hasil_pdf and hasil_pdf["id_file"] == id_file:
        if hasil_pdf["tanda"] == tanda:
            tampil_hasil(hasil_pdf["folder"], hasil_pdf["paths"])
        else:
            st.info("Pilihan faktur atau pengaturan berubah sejak PDF terakhir dibuat. "
                    "Klik **Buat PDF** lagi agar yang diunduh/dicetak sesuai pilihan sekarang.")


def tampil_hasil(folder: Path, paths: list[Path]) -> None:
    paths = [p for p in paths if p.exists()]
    if not paths:
        return
    st.success(f"**{len(paths)} PDF** tersimpan di `{folder.relative_to(ROOT)}`")

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("##### Download")
        st.download_button(
            f"Download semua (ZIP, {len(paths)} file)",
            render.zip_bytes(paths),
            f"faktur_{folder.name}.zip",
            "application/zip",
            width="stretch",
        )
        with st.expander("Download satu per satu"):
            for i, p in enumerate(paths):
                st.download_button(p.name, p.read_bytes(), p.name, "application/pdf", key=f"dl_{i}_{p.name}")

    with c2:
        st.markdown("##### Cetak langsung")
        printer, bawaan = render.daftar_printer()
        if not printer:
            st.warning("Tidak ada printer terdeteksi di komputer ini. "
                       "Tambahkan printer di System Settings → Printers & Scanners, "
                       "atau download PDF lalu cetak manual.")
            return
        idx = printer.index(bawaan) if bawaan in printer else 0
        pilih = st.selectbox("Printer", printer, index=idx)
        salinan = st.number_input("Jumlah salinan per faktur", 1, 10, 1)
        if st.button(f"Cetak Semua ({len(paths)} file)", width="stretch"):
            try:
                render.cetak(paths, pilih, salinan)
                st.success(f"{len(paths)} faktur dikirim ke printer **{pilih}**.")
            except Exception as e:
                st.error(f"Gagal mencetak: {e}")


# =====================================================================
#  HALAMAN PENGATURAN
# =====================================================================
def _data_uri(upload) -> str:
    return f"data:{upload.type};base64," + base64.b64encode(upload.getvalue()).decode()


def _baris(teks: str) -> list[str]:
    return [s.strip() for s in teks.splitlines() if s.strip()]


def form_pengaturan(lama: dict) -> tuple[dict, dict]:
    """Menampilkan formulir; mengembalikan (config baru, file upload yang perlu disimpan)."""
    c = copy.deepcopy(lama)
    upload = {}
    p, lb, fk = c["perusahaan"], c["label"], c["faktur"]
    by, tt, ct = c["pembayaran"], c["tanda_tangan"], c["catatan"]

    with st.expander("Kop faktur", expanded=True):
        p["nama"] = st.text_input("Nama perusahaan", p["nama"])
        p["alamat"] = _baris(st.text_area("Alamat (satu baris per baris)", "\n".join(p["alamat"]), height=80))
        x, y = st.columns(2)
        p["telepon"] = x.text_input("Telepon", p["telepon"])
        p["email"] = y.text_input("Email", p["email"])
        p["npwp"] = x.text_input("NPWP", p["npwp"])
        p["judul"] = y.text_input("Judul dokumen", p["judul"])
        p["warna"] = x.color_picker("Warna aksen", p["warna"])
        p["inisial"] = y.text_input("Inisial (tampil jika tidak ada logo)", p["inisial"], max_chars=4)
        logo = st.file_uploader("Logo (PNG/JPG)", type=["png", "jpg", "jpeg"], key="up_logo")
        if logo:
            p["logo"] = _data_uri(logo)
            upload["logo"] = logo
        elif p["logo"] and st.checkbox("Hapus logo saat ini"):
            p["logo"] = ""

    with st.expander("Info faktur & label"):
        x, y = st.columns(2)
        fk["jatuh_tempo_hari"] = x.number_input(
            "Jatuh tempo otomatis (hari setelah tanggal, 0 = tidak tampil)", 0, 365,
            int(fk["jatuh_tempo_hari"]))
        fk["ppn_persen"] = y.number_input("PPN (%) — 0 = tanpa PPN", 0.0, 100.0,
                                          float(fk["ppn_persen"]), step=1.0)
        for k, judul in [("no_faktur", "Label No. Faktur"), ("tanggal", "Label Tanggal"),
                         ("jatuh_tempo", "Label Jatuh Tempo"), ("no_po", "Label No. PO"),
                         ("dikirim_ke", "Judul kotak Dikirim ke")]:
            lb[k] = st.text_input(judul, lb[k], key=f"lb_{k}")

    with st.expander("Pembayaran"):
        by["tampil"] = st.toggle("Tampilkan bagian pembayaran", by["tampil"])
        by["judul"] = st.text_input("Judul", by["judul"], key="by_judul")
        rek = st.data_editor(
            by["rekening"] or [{"bank": "", "nomor": "", "atas_nama": ""}],
            num_rows="dynamic",
            column_config={
                "bank": st.column_config.TextColumn("Bank"),
                "nomor": st.column_config.TextColumn("No. Rekening"),
                "atas_nama": st.column_config.TextColumn("Atas Nama"),
            },
            width="stretch",
            key="rekening",
        )
        rek = rek.to_dict("records") if hasattr(rek, "to_dict") else rek
        by["rekening"] = [
            {k: str(r.get(k) or "").strip() for k in ("bank", "nomor", "atas_nama")}
            for r in rek if str(r.get("bank") or "").strip()
        ]

    with st.expander("Tanda tangan"):
        x, y, z = st.columns(3)
        with x:
            st.markdown("**Kiri**")
            tt["kiri"]["tampil"] = st.toggle("Tampilkan", tt["kiri"]["tampil"], key="tt_kiri")
            tt["kiri"]["label"] = st.text_input("Label", tt["kiri"]["label"], key="tt_kiri_label")
        with y:
            st.markdown("**Tengah**")
            tt["tengah"]["tampil"] = st.toggle("Tampilkan", tt["tengah"]["tampil"], key="tt_tengah")
            tt["tengah"]["label"] = st.text_input("Label", tt["tengah"]["label"], key="tt_tengah_label")
        with z:
            st.markdown("**Kanan**")
            k = tt["kanan"]
            k["tampil"] = st.toggle("Tampilkan", k["tampil"], key="tt_kanan")
            k["label"] = st.text_input("Label", k["label"], key="tt_kanan_label")
            k["nama"] = st.text_input("Nama", k["nama"], key="tt_kanan_nama")
            k["jabatan"] = st.text_input("Jabatan", k["jabatan"], key="tt_kanan_jabatan")
        ttd = st.file_uploader("Gambar tanda tangan / stempel kolom kanan (PNG transparan)",
                               type=["png", "jpg", "jpeg"], key="up_ttd")
        if ttd:
            tt["kanan"]["gambar"] = _data_uri(ttd)
            upload["ttd"] = ttd
        elif tt["kanan"]["gambar"] and st.checkbox("Hapus gambar tanda tangan saat ini"):
            tt["kanan"]["gambar"] = ""

    with st.expander("Catatan"):
        ct["judul"] = st.text_input("Judul", ct["judul"], key="ct_judul")
        ct["poin"] = _baris(st.text_area("Poin catatan (satu baris = satu poin, kosongkan untuk menyembunyikan)",
                                         "\n".join(ct["poin"]), height=120))
    return c, upload


def _simpan_gambar(upload, nama: str) -> str:
    folder = ROOT / "assets"
    folder.mkdir(exist_ok=True)
    for lama in folder.glob(f"{nama}.*"):
        lama.unlink()
    ext = Path(upload.name).suffix.lower() or ".png"
    path = folder / f"{nama}{ext}"
    path.write_bytes(upload.getvalue())
    return str(path.relative_to(ROOT))


def halaman_pengaturan() -> None:
    kiri, kanan = st.columns([1, 1.25], gap="large")
    with kiri:
        baru, upload = form_pengaturan(st.session_state.cfg)
        if st.button("Simpan pengaturan", type="primary", width="stretch"):
            if "logo" in upload:
                baru["perusahaan"]["logo"] = _simpan_gambar(upload["logo"], "logo")
            if "ttd" in upload:
                baru["tanda_tangan"]["kanan"]["gambar"] = _simpan_gambar(upload["ttd"], "tanda_tangan")
            config.simpan(baru)
            st.session_state.cfg = baru
            st.success("Pengaturan disimpan. Faktur berikutnya memakai pengaturan ini.")
    with kanan:
        st.caption("Preview (contoh data) — perubahan langsung terlihat, klik **Simpan** untuk memakainya.")
        preview(render.render_html(contoh_faktur(), baru), tinggi=1000)


# =====================================================================
st.title("Cetak Faktur")
tab_cetak, tab_atur = st.tabs(["Upload & Cetak", "Pengaturan"])
with tab_cetak:
    halaman_cetak()
with tab_atur:
    halaman_pengaturan()
