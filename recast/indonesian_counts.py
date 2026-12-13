"""Normalize exact count notation in bounded Indonesian counting contexts."""

from __future__ import annotations

import re


_DIGITS = "nol satu dua tiga empat lima enam tujuh delapan sembilan".split()
_NUMBERS = {word: str(n) for n, word in enumerate(_DIGITS)}
_NUMBERS.update(sepuluh="10", sebelas="11")
for i in range(2, 10):
    _NUMBERS[f"{_DIGITS[i]} belas"] = str(10 + i)
    _NUMBERS[f"{_DIGITS[i]} puluh"] = str(10 * i)
    for j in range(1, 10):
        _NUMBERS[f"{_DIGITS[i]} puluh {_DIGITS[j]}"] = str(10 * i + j)
_POOLS = (r"(?:subjek|pasien|peserta|responden|bayi|anak|balita|pria|wanita|perempuan|laki-laki|"
          r"dokter|perawat|bidan|peneliti|penilai|pemeriksa|petugas|penelaah|relawan|ibu|keluarga|"
          r"berkas|rekam medis|sampel|spesimen|kasus|kejadian|kunjungan|studi|laporan|artikel|klinik|"
          r"sekolah|rumah sakit|puskesmas|pusat|kelompok|pasangan|pengamatan|pemeriksaan|pengukuran)")
_CARDINAL = re.compile(
    r"(?<![\w-])(" + "|".join(sorted(_NUMBERS, key=len, reverse=True)) + r")"
    rf"(?= (?:{_POOLS}|orang|dari \d+|di antaranya|kali|detik|menit|jam|hari|minggu|bulan|tahun|poin)\b)", re.I,
)
_CLASSIFIER = re.compile(
    r"\b(\d+) orang (?=(?:dokter|perawat|peneliti|petugas|bidan|responden|pasien|peserta|"
    r"penilai|pemeriksa|penelaah|subjek|relawan|pria|wanita|laki-laki|perempuan|anak|bayi)\b)", re.I,
)
_ORDINAL = re.compile(
    r"\b(hari|minggu|bulan|tahun|kunjungan|tahap|fase|sesi|pekan) (pertama|ke(?:dua|tiga|empat|lima|"
    r"enam|tujuh|delapan|sembilan|sepuluh|sebelas))\b", re.I,
)


def _number(m):
    # Never consume the tail of a larger or fractional expression.
    if re.search(r"\b(?:ratus|ribu|juta|koma|per|setengah|minus|negatif|positif|puluh) $",
                 m.string[:m.start()], re.I):
        return m[0]
    return _NUMBERS[m[0].lower()]


def _notation(text):
    text = _CARDINAL.sub(_number, text)
    # The denominator may itself have been spelled out ("dua dari lima").
    if " dari " in text:
        text = _CARDINAL.sub(_number, text)
    text = _CLASSIFIER.sub(r"\1 ", text)
    text = _ORDINAL.sub(
        lambda m: m[1] + " ke-" + ("1" if m[2].lower() == "pertama" else _NUMBERS[m[2][2:].lower()]), text,
    )
    return text


def _counted(text):
    """Recover numerator, full denominator and outcome without interchanging them."""
    m = re.fullmatch(
        rf"(?:dari|di antara) (\d+) ({_POOLS})( yang [\w -]+)?, (?:terdapat |sebanyak |ada )?"
        rf"(\d+)(?: \2)? (?:yang )?((?:tidak |masih |belum )?(?:me|di|ber)[a-z]+(?: [\w -]+)?)\.?",
        text, re.I,
    )
    if not m or len(m[1]) > 9 or len(m[4]) > 9 or int(m[4]) > int(m[1]):
        return text
    return f"{m[4]} dari {m[1]} {m[2]}{m[3] or ''} {m[5]}."


def count_forms(first, second):
    """Return an alternate reading, never an acceptance verdict."""
    if max(len(first), len(second)) > 1250 or any(
        re.search(r'["“”«»`{}\\]|\b(?:kode|nomor|identitas|label)\b', s, re.I) for s in (first, second)
    ):
        return first, second
    return _counted(_notation(first)), _counted(_notation(second))
