"""Memuat dan menyimpan pengaturan (config.yaml)."""
from __future__ import annotations

import copy

import yaml

from . import ROOT

CONFIG_PATH = ROOT / "config.yaml"

BAWAAN: dict = {
    "perusahaan": {
        "nama": "Nama Perusahaan",
        "alamat": ["Alamat baris 1", "Kota, Provinsi Kode Pos"],
        "telepon": "",
        "email": "",
        "npwp": "",
        "logo": "",          # path relatif ke folder proyek, mis. assets/logo.png
        "inisial": "",       # tampil di kotak jika logo kosong
        "judul": "FAKTUR",
        "warna": "#1f3a5f",
    },
    "label": {
        "no_faktur": "No. Faktur",
        "tanggal": "Tanggal",
        "jatuh_tempo": "Jatuh Tempo",
        "no_po": "No. PO",
        "dikirim_ke": "Dikirim ke",
    },
    "faktur": {
        "jatuh_tempo_hari": 30,   # 0 = sembunyikan jika kolom Excel kosong
        "ppn_persen": 0,          # 0 = tanpa PPN
    },
    "pembayaran": {
        "tampil": True,
        "judul": "Pembayaran ditransfer ke",
        "rekening": [],           # [{bank, nomor, atas_nama}]
    },
    "tanda_tangan": {
        "kiri": {"tampil": True, "label": "Penerima,"},
        "tengah": {"tampil": False, "label": "Pengirim,"},
        "kanan": {"tampil": True, "label": "Hormat kami,", "nama": "", "jabatan": "", "gambar": ""},
    },
    "catatan": {
        "judul": "Catatan:",
        "poin": [],
    },
}


def _gabung(dasar: dict, tambahan: dict) -> dict:
    hasil = copy.deepcopy(dasar)
    for k, v in (tambahan or {}).items():
        if isinstance(v, dict) and isinstance(hasil.get(k), dict):
            hasil[k] = _gabung(hasil[k], v)
        else:
            hasil[k] = v
    return hasil


def muat(path=CONFIG_PATH) -> dict:
    if not path.exists():
        return copy.deepcopy(BAWAAN)
    with open(path, encoding="utf-8") as f:
        return _gabung(BAWAAN, yaml.safe_load(f) or {})


def simpan(cfg: dict, path=CONFIG_PATH) -> None:
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f, allow_unicode=True, sort_keys=False)
