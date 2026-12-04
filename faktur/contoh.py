"""Faktur contoh (untuk preview pengaturan) dan pembuat Template Excel.

Jalankan `python -m faktur.contoh` untuk menulis ulang contoh/template_faktur.xlsx.
"""
from __future__ import annotations

import io
from datetime import date
from decimal import Decimal

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from . import ROOT
from .calc import Faktur, Item
from .reader import KOLOM, KOLOM_WAJIB


def contoh_faktur() -> Faktur:
    D = Decimal
    return Faktur(
        no_faktur="INV-2026-0001",
        tanggal=date(2026, 12, 4),
        no_po="PO/MJ/1204",
        kirim_nama="Gudang PT Maju Bersama",
        kirim_alamat="Jl. Soekarno-Hatta No. 210\nBandung, Jawa Barat 40286",
        kirim_up="Up. Bpk. Andi (Bag. Gudang)",
        items=[
            Item("Kertas HVS A4 80gsm", D(10), "Rim", D(52000), keterangan="Isi 500 lembar"),
            Item("Tinta Printer Hitam 70ml", D(4), "Botol", D(85000), D(20000)),
            Item("Map Plastik Kancing Folio", D(50), "Pcs", D(3500)),
            Item("Pulpen Gel 0.5mm Hitam", D(2), "Lusin", D(36000)),
            Item("Stapler No. 10", D(3), "Pcs", D(27500)),
        ],
    )


_CONTOH_BARIS = [
    ["INV-2026-0001", date(2026, 12, 4), None, "PO/MJ/1204", "Gudang PT Maju Bersama",
     "Jl. Soekarno-Hatta No. 210, Bandung", "Up. Bpk. Andi", "Kertas HVS A4 80gsm", "Isi 500 lembar", 10, "Rim", 52000, None],
    ["INV-2026-0001", None, None, None, None, None, None,
     "Tinta Printer Hitam 70ml", None, 4, "Botol", 85000, 20000],
    ["INV-2026-0002", date(2026, 12, 5), date(2026, 12, 19), None, "CV Jaya Abadi",
     "Jl. Braga No. 8, Bandung", None, "Map Plastik Kancing Folio", None, 50, "Pcs", 3500, None],
]

_PETUNJUK = [
    ("Cara mengisi", ""),
    ("1", "Satu baris = satu barang. Baris dengan no_faktur yang sama digabung menjadi satu faktur."),
    ("2", "Data faktur (tanggal, jatuh_tempo, no_po, kirim_*) cukup diisi di salah satu baris faktur tersebut."),
    ("3", "Kolom berwarna biru wajib diisi. Kolom abu-abu opsional."),
    ("4", "tanggal & jatuh_tempo: format tanggal Excel atau 31/12/2026."),
    ("5", "jatuh_tempo kosong = dihitung otomatis dari Pengaturan (tanggal + N hari)."),
    ("6", "qty, harga, diskon: angka saja tanpa 'Rp'. diskon = potongan rupiah untuk baris itu."),
    ("7", "Hapus baris contoh sebelum dipakai. Jangan ubah nama kolom di baris 1."),
]


def template_excel_bytes(dengan_contoh: bool = True) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Data"
    ws.append(KOLOM)
    wajib = PatternFill("solid", fgColor="1F3A5F")
    opsional = PatternFill("solid", fgColor="8A94A3")
    for i, k in enumerate(KOLOM, start=1):
        c = ws.cell(row=1, column=i)
        c.fill = wajib if k in KOLOM_WAJIB else opsional
        c.font = Font(bold=True, color="FFFFFF")
        c.alignment = Alignment(horizontal="center")
        ws.column_dimensions[get_column_letter(i)].width = max(14, len(k) + 4)
    ws.column_dimensions["E"].width = 28
    ws.column_dimensions["F"].width = 36
    ws.column_dimensions["H"].width = 30
    if dengan_contoh:
        for baris in _CONTOH_BARIS:
            ws.append(baris)
    for kol in ("B", "C"):
        for c in ws[kol][1:]:
            c.number_format = "DD/MM/YYYY"
    for kol in ("L", "M"):
        for c in ws[kol][1:]:
            c.number_format = "#,##0"
    ws.freeze_panes = "A2"

    p = wb.create_sheet("Petunjuk")
    for a, b in _PETUNJUK:
        p.append([a, b])
    p["A1"].font = Font(bold=True, size=13)
    p.column_dimensions["A"].width = 14
    p.column_dimensions["B"].width = 100

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


if __name__ == "__main__":
    out = ROOT / "contoh" / "template_faktur.xlsx"
    out.parent.mkdir(exist_ok=True)
    out.write_bytes(template_excel_bytes())
    print("Ditulis:", out)
