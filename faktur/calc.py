"""Model data faktur, perhitungan total, dan format angka/tanggal."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from num2words import num2words

BULAN = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]


@dataclass
class Item:
    nama_barang: str
    qty: Decimal
    satuan: str
    harga: Decimal
    diskon: Decimal = Decimal(0)
    keterangan: str = ""
    baris: int = 0  # nomor baris di Excel, untuk pesan kesalahan

    @property
    def bruto(self) -> Decimal:
        return self.qty * self.harga

    @property
    def jumlah(self) -> Decimal:
        return self.bruto - self.diskon


@dataclass
class Faktur:
    no_faktur: str
    tanggal: date
    kirim_nama: str
    kirim_alamat: str
    kirim_up: str = ""
    no_po: str = ""
    jatuh_tempo: date | None = None
    items: list[Item] = field(default_factory=list)


@dataclass
class Ringkasan:
    total_harga: Decimal
    total_diskon: Decimal
    dpp: Decimal
    ppn_persen: Decimal
    ppn: Decimal
    total: Decimal
    terbilang: str
    ada_diskon: bool


def _bulat(n: Decimal) -> Decimal:
    return n.quantize(Decimal(1), rounding=ROUND_HALF_UP)


def hitung(faktur: Faktur, ppn_persen: float | Decimal = 0) -> Ringkasan:
    ppn_persen = Decimal(str(ppn_persen or 0))
    total_harga = sum((i.bruto for i in faktur.items), Decimal(0))
    total_diskon = sum((i.diskon for i in faktur.items), Decimal(0))
    dpp = total_harga - total_diskon
    ppn = _bulat(dpp * ppn_persen / 100) if ppn_persen else Decimal(0)
    total = _bulat(dpp + ppn)
    return Ringkasan(
        total_harga=total_harga,
        total_diskon=total_diskon,
        dpp=dpp,
        ppn_persen=ppn_persen,
        ppn=ppn,
        total=total,
        terbilang=terbilang(total),
        ada_diskon=total_diskon > 0,
    )


def format_angka(n: Decimal | int | float) -> str:
    """Untuk jumlah/qty: 1169500 -> '1.169.500', 2.5 -> '2,5', 0.75 -> '0,75'."""
    d = Decimal(str(n))
    if d == d.to_integral_value():
        return f"{int(d):,}".replace(",", ".")
    s = f"{d:,.2f}".rstrip("0").rstrip(".")
    return s.replace(",", "#").replace(".", ",").replace("#", ".")


def format_uang(n: Decimal | int | float) -> str:
    """Untuk rupiah: bulat tanpa desimal, selain itu selalu 2 desimal.
    1169500 -> '1.169.500', 1250.5 -> '1.250,50'."""
    d = Decimal(str(n))
    if d == d.to_integral_value():
        return f"{int(d):,}".replace(",", ".")
    s = f"{d.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):,.2f}"
    return s.replace(",", "#").replace(".", ",").replace("#", ".")


def tanggal_indo(d: date | None) -> str:
    if not d:
        return ""
    return f"{d.day} {BULAN[d.month - 1]} {d.year}"


def terbilang(n: Decimal | int) -> str:
    kata = num2words(int(n), lang="id")
    return kata[:1].upper() + kata[1:] + " rupiah"
