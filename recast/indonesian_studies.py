"""Clause-level observations in academic prose. Preserve units, roles and study qualifiers."""
from __future__ import annotations

import re

from .evaluation import CITATION
from .indonesian_claims import units
from .indonesian_composition import Fact, _measurement, _time
from .indonesian_counts import _notation, _POOLS
from .indonesian_predicates import ACT, NOM, PAS, _NOMINAL, _PASSIVE, action, plain
from .indonesian_quantities import NUM, NP, N, TIME, quantity
from .indonesian_voice import _lower

_SCOPE = r"(?:pada|di|selama|sebelum|setelah|sejak|hingga|setiap|dalam|pukul)"
_VALUE = r"[A-Za-z0-9-]+(?: [A-Za-z0-9-]+){0,6}?"
_DECIMAL = rf"(?:{NUM}%?|{TIME})"
_UNIT = r"(?:[a-zA-Zµ]+(?:/[a-zA-Z]+)?|poin persentase)"
_LINK = re.compile(r"\b(?:jika|kecuali|ia|dia|mereka|ini terjadi|akibatnya|sebelumnya|kemudian|lalu|"
                   r"sehingga|karena|meskipun|tetap|selanjutnya|tersebut|ini juga|itu|hanya|tanpa|"
                   r"meski|bahkan|terutama|yang lain|lainnya|masing-masing|\w+nya)\b")
_GROUP = rf"(?:kelompok|grup|lengan) {_VALUE}"
_QUALIFIER = rf"(?:(?:pada|di) {_GROUP}|(?:{_SCOPE}) {_VALUE}|pukul {TIME})"
_COUNT = rf"(?:sebanyak )?({N})"
_PART = re.compile(rf"(?:dari|di antara) (?:total )?({N}) ({_POOLS})( yang [\w -]+)?, "
                   rf"(?:terdapat |ada )?{_COUNT}(?: \2)? (?:yang )?(.+)")
_FRACTION = re.compile(rf"{_COUNT} dari (?:total )?({N}) ({_POOLS}) (.+)")
_MODE = r"(?:(tidak pernah|belum pernah|tidak dapat|belum dapat|tidak|belum|telah|akan|sedang|masih|mungkin) )?"


def _normalize(s):
    s = _lower(_notation(s))
    # Narrow lexical variants. In particular, 'tidak ditemukan' and 'tidak ada'
    # are distinct, as are a mean, a median and a point estimate.
    for pattern, replacement in [
        (r"\bpenelitian ini\b", "studi ini"), (r"\brata-rata\b", "rerata"),
        (r"\b(?:periode|jangka waktu) pengamatan\b", "masa pengamatan"),
        (r"\b(?:tiap|setiap) (hari|minggu|bulan|jam|tahun)\b", r"setiap \1"),
        (r"\b(?:sesudah|seusai) ", "setelah "), (r"\b(?:hingga|sampai) ", "hingga "),
        (r"\b(?:sudah|telah) ", "telah "), (r"\btak ", "tidak "),
        (r"\b(?:signifikan secara statistik|bermakna secara statistik)\b", "bermakna secara statistik"),
        (r"\b(?:tindak lanjut|follow-up)\b", "tindak lanjut"),
        (r"\b(?:berkorelasi|memiliki korelasi) dengan\b", "berkorelasi dengan"),
        (r"\b(?:memiliki hubungan|berhubungan) dengan\b", "berhubungan dengan"),
        (r"\b(?:dilaksanakan|dilakukan) (?=(?:di|pada|selama|setelah|sebelum|setiap) )", "dilakukan "),
        (r"\b(?:paling lambat|selambat-lambatnya)(?: pada)? ", "paling lambat "),
        (r"^sebanyak (?=\d+ )", ""), (r"\bsejumlah (?=\d+ )", ""),
        (r"\b(?:meningkat|naik) (?=sebesar |menjadi |dari )", "meningkat "),
        (r"\b(?:menurun|turun) (?=sebesar |menjadi |dari )", "menurun "),
        (r"\b(?:bertambah|meningkat) sebesar ", "meningkat sebesar "),
        (r"\b(?:berkurang|menurun) sebesar ", "menurun sebesar "),
    ]:
        s = re.sub(pattern, replacement, s)
    return s


def _ratio(s):
    a, b = _PART.fullmatch(s), _FRACTION.fullmatch(s)
    if not (a or b):
        return
    if a:
        total, unit, qualification, n, effect = a.groups()
    else:
        n, total, unit, effect = b.groups()
        qualification = ""
    if (int(n) <= int(total) and re.fullmatch(rf"{_MODE}(?:me|ber|di|ter)[a-z]+(?: [\w-]+){{0,9}}", effect)
            and not re.search(r"\b(?:dan|atau|dari|yang|di antara)\b", effect)):
        return ("subset", unit, qualification or "", int(total), int(n), effect)


def _association(s):
    a = re.fullmatch(rf"({NP}) {_MODE}(berkorelasi|berhubungan|berkaitan) dengan ({NP})", s)
    b = re.fullmatch(rf"(tidak )?(?:ada|terdapat) (korelasi|hubungan|kaitan) antara ({NP}) dan ({NP})", s)
    if not (a or b):
        return
    if a:
        x, mode, rel, y = a.groups()
        kind = {"berkorelasi":"korelasi", "berhubungan":"hubungan", "berkaitan":"kaitan"}[rel]
    else:
        mode, kind, x, y = b.groups()
        mode = mode.strip() if mode else None
    if plain(x) and plain(y) and x != y:
        return (kind, mode, tuple(sorted((_lower(x), _lower(y)))))


def _event(s):
    m = re.fullmatch(rf"({_VALUE}) {_MODE}(dilakukan|dilaksanakan) oleh ({NP})", s)
    if m:
        nested = action(s)
        if nested:
            return nested
    # Explicit action nouns with their agent still present.
    m = re.fullmatch(rf"({_VALUE}) {_MODE}(?:melakukan|melaksanakan) ({NOM}) (?:terhadap )?({_VALUE})", s)
    if m and plain(m[1]) and plain(m[4]):
        return action(f"{m[1]} {m[2]+' ' if m[2] else ''}{_NOMINAL[m[3]]} {m[4]}")
    a = re.fullmatch(rf"({_VALUE}) {_MODE}({PAS})", s)
    b = re.fullmatch(rf"({NOM}) (?:terhadap )?({_VALUE}) {_MODE}(?:dilakukan|dilaksanakan)", s)
    if a or b:
        obj, status, op = (a[1], a[2], _PASSIVE[a[3]]) if a else (b[2], b[3], _NOMINAL[b[1]])
        if plain(obj):
            return ("agent_unspecified", status, op, _lower(obj))
    return action(s)


def _value(s):
    m = re.fullmatch(rf"(rerata|median|persentase|proporsi|jumlah|prevalensi|insidensi|rentang) "
                     rf"({_VALUE}) (?:adalah |ialah |sebesar |tercatat sebesar |mencapai )?({_DECIMAL})(?: ({_UNIT}))?", s)
    if m and plain(m[2]):
        return ("stat", *m.groups())
    m = re.fullmatch(rf"({_VALUE}) (?:mengalami )?(peningkatan|penurunan|meningkat|menurun) "
                     rf"(sebesar|menjadi|dari) ({NUM}%?)(?: ({_UNIT}))?", s)
    if m and plain(m[1]):
        return ("change", m[1], m[2] in ("peningkatan","meningkat"), *m.group(3,4,5))
    return _measurement(s) or quantity(s) or _time(s)


def _read(s):
    return _ratio(s) or _association(s) or _value(s) or _event(s)


def _scoped(s):
    key = _read(s)
    if key:
        return (key, "")
    first = re.fullmatch(rf"({_QUALIFIER}), (.+)", s)
    last = re.fullmatch(rf"(.+?) ({_QUALIFIER})", s)
    if bool(first) == bool(last):
        return
    scope, core = first.groups() if first else last.group(2,1)
    if (len(re.findall(rf"\b{_SCOPE}\b", scope)) != 1 or
            re.search(rf"\b(?:{ACT}|{PAS}|dan|atau|dengan|kepada|oleh|dari|tidak|belum)\b", scope)):
        return
    key = _read(_normalize(core))
    if key:
        return (key, scope)


def studies(sents, lines):
    """Match independent, fully parsed statements. No reference inheritance."""
    result = []
    for u in sents:
        cited = []
        chunks = units(u.text)
        for chunk in chunks:
            s = chunk.text.removesuffix(".")
            refs = list(CITATION.finditer(s))
            if refs and (len(refs) != 1 or refs[0].end() != len(s)):
                return ()
            ref = (refs[0].group(),) if refs else ()
            if ref:
                s = s[:refs[0].start()].rstrip()
            if _LINK.search(s) or re.search(r"\b(?:nomor|kode|identitas|label)\b",s,re.I):
                return ()
            norm = _normalize(s)
            key = _scoped(norm)
            if not key:
                return ()
            result.append(Fact(("study", *key), (u.sentence,), u.start + chunk.start, u.start + chunk.end, ref))
            cited.append(bool(ref))
        if not chunks or len(set(cited))>1:
            return ()
    return tuple(result)
