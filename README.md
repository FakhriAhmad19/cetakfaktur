# Cetak Faktur

Mengubah data faktur dari **Excel** menjadi **PDF per faktur** yang siap cetak, sekaligus banyak.

## Instalasi (sekali saja, macOS)

```bash
brew install pango
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Menjalankan

Klik dua kali `jalankan.command`, atau:

```bash
.venv/bin/streamlit run app.py
```

Browser terbuka di http://localhost:8501.

## Cara pakai

1. **Pengaturan**: isi kop perusahaan, logo, rekening, tanda tangan, catatan, lalu klik **Simpan**.
2. **Upload & Cetak**:
   - Klik **Download Template Excel**, isi datanya (satu baris = satu barang).
   - Upload file Excel. Kesalahan data ditampilkan per baris.
   - Centang faktur yang ingin dibuat, klik **Buat PDF**.
   - PDF tersimpan di `output/<tanggal_jam>/`, bisa diunduh sebagai ZIP, atau langsung **Cetak Semua** ke printer.

## Format Excel

Lihat sheet **Petunjuk** di `contoh/template_faktur.xlsx`.

| Kolom | Status |
|---|---|
| `no_faktur`, `tanggal`, `kirim_nama`, `kirim_alamat`, `nama_barang`, `qty`, `satuan`, `harga` | Wajib |
| `jatuh_tempo`, `no_po`, `kirim_up`, `keterangan`, `diskon` | Opsional |

## Struktur

```
app.py                  tampilan Streamlit
faktur/reader.py        baca & validasi Excel
faktur/calc.py          model, total, terbilang, format angka/tanggal
faktur/render.py        HTML → PDF, ZIP, cetak ke printer (CUPS/lp)
faktur/config.py        muat/simpan config.yaml
faktur/contoh.py        faktur contoh & pembuat template Excel
templates/faktur.html   desain faktur (Jinja2 + CSS, A4)
config.yaml             pengaturan
assets/                 logo & tanda tangan yang diupload
```
