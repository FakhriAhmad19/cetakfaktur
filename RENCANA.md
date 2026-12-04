# Rencana Aplikasi Cetak Faktur

## Tujuan
Alat sederhana untuk mengubah **data faktur dari Excel** menjadi **PDF per faktur yang siap cetak**, diproses sekaligus.

## Teknologi
| Kebutuhan | Pilihan |
|---|---|
| Bahasa | Python |
| Tampilan | Streamlit (halaman web lokal) |
| Baca Excel | openpyxl |
| Template faktur | Jinja2 (HTML/CSS) |
| PDF | WeasyPrint |
| Terbilang | num2words (bahasa Indonesia) |
| Penyimpanan pengaturan | `config.yaml` + folder `assets/` (logo, tanda tangan) |

Tanpa database dan tanpa login.

## Alur pemakaian
1. Buka aplikasi (`streamlit run app.py`).
2. Upload file Excel.
3. Sistem memvalidasi data; baris yang salah ditampilkan beserta nomor barisnya.
4. Tabel ringkasan faktur muncul; pilih semua atau centang sebagian.
5. Klik **Buat PDF**: setiap faktur menjadi satu file PDF (dengan progress bar).
6. Hasil:
   - tersimpan di `output/<tanggal>/INV-xxx_NamaPelanggan.pdf`
   - bisa diunduh sebagai ZIP atau satu per satu
   - tombol **Cetak Semua** mengirim semua PDF langsung ke printer

## Desain faktur
Contoh desain: [`templates/faktur.html`](templates/faktur.html). Kertas A4, font Times New Roman, warna biru tua dan abu-abu (tetap jelas di printer hitam-putih).

Urutan isi: Kop → Info faktur → Dikirim ke → Tabel barang → Terbilang + Total → Pembayaran → Tanda tangan → Catatan.

## Sumber data

### Dari halaman Pengaturan (berlaku untuk semua faktur, dengan preview langsung)
- **Kop**: logo, nama perusahaan, alamat, telepon, email, NPWP, judul dokumen, warna aksen.
- **Label**: No. Faktur, Tanggal, Jatuh Tempo, No. PO, "Dikirim ke".
- **Jatuh tempo bawaan**: tanggal faktur + N hari.
- **Pembayaran**: tampil/sembunyi, judul, daftar rekening (bank, nomor, atas nama), bisa lebih dari satu.
- **Tanda tangan**:
  - kolom kiri: label "Penerima," dan garis
  - kolom kanan: label, nama, jabatan, gambar tanda tangan/stempel (opsional)
  - kolom tengah "Pengirim," (opsional)
- **Catatan**: daftar poin yang bisa ditambah, diubah, atau dihapus.

### Dari Excel (satu baris = satu barang, digabung berdasarkan `no_faktur`)
| Kolom | Status |
|---|---|
| `no_faktur` | Wajib |
| `tanggal` | Wajib |
| `jatuh_tempo` | Opsional; jika kosong dihitung dari pengaturan |
| `no_po` | Opsional; jika kosong barisnya disembunyikan |
| `kirim_nama` | Wajib |
| `kirim_alamat` | Wajib |
| `kirim_up` | Opsional |
| `nama_barang` | Wajib |
| `keterangan` | Opsional |
| `qty` | Wajib |
| `satuan` | Wajib |
| `harga` | Wajib |
| `diskon` | Opsional |

Data pengiriman cukup diisi di baris pertama setiap faktur. Aplikasi menyediakan tombol **Download Template Excel**.

### Dihitung oleh sistem
Jumlah per barang, total harga, total diskon, TOTAL, dan terbilang.

## Struktur folder
```
cetakfaktur/
├── app.py                  # Streamlit: Upload & Cetak, Pengaturan
├── faktur/
│   ├── reader.py           # baca dan validasi Excel
│   ├── calc.py             # hitung total dan terbilang
│   └── render.py           # template → PDF, cetak ke printer
├── templates/faktur.html
├── assets/                 # logo, tanda tangan
├── config.yaml
├── contoh/template_faktur.xlsx
├── output/
└── requirements.txt
```

## Belum diputuskan
1. Nama di kolom **Penerima**: dikosongkan untuk diisi tangan, atau diambil dari Excel?
2. Lebar kotak **Dikirim ke**: setengah halaman atau selebar halaman?
3. **PPN**: perlu disiapkan sebagai opsi di pengaturan?
4. **Nomor faktur**: selalu diisi di Excel, atau dibuat otomatis jika kosong?
