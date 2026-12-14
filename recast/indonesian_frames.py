"""Whole-claim correspondences for the bidirectional P2 pilot.

Each side must consume the entire paragraph and bind the same named arguments.
Fixed predicates encode polarity, quantification, chronology and modality.
Alternatives are local to one construction, never global substitutions. A
match alone is not a decision and cannot resolve a conflicting binding.
"""
from __future__ import annotations

import re

from .indonesian_bindings import ACTOR

# Keep noun groups short and literal. No identifiers, embedded clauses,
# comparison/negation markers or implicit anaphora in an open argument.
_STOP = (r"tidak|tak|tanpa|bukan|belum|hanya|semua|setiap|sebagian|seluruh|kecuali|"
         r"yang|jika|bila|kalau|ketika|antara|sejak|saat|sebelum|sesudah|setelah|"
         r"dan|serta|atau|tetapi|namun|sedangkan|karena|untuk|dengan|oleh|dari|ke|di|"
         r"pada|dalam|sebagai|daripada|lebih|kurang|paling|sudah|telah|akan|harus|"
         r"bisa|dapat|mungkin|pasti|diduga|selalu|sering|jarang|masih|juga|baru|"
         r"dulu|nanti|lalu|berikutnya|akhirnya|wajib|pernah|kini|sekarang|masing|ini|itu|tersebut|sebelumnya|sebaliknya|lainnya|kemudian|masing-masing")
_WORD = rf"(?!(?:{_STOP})\b)[a-z]{{2,24}}(?:-[a-z]{{2,20}})?"
_NOUN = rf"{_WORD}(?: {_WORD}){{0,4}}?"
_N = r"(?:0|[1-9][0-9]{0,7})"
_UNIT = r"(?:detik|menit|jam|hari|pekan|minggu|bulan)"
_STAT = r"(?:rerata|rata-rata|median)"
_STAGE = r"(?:awal|pertama|kedua|ulang|lanjutan|akhir)"
_PERIOD = r"(?:hari|pekan|minggu|bulan|tahun|semester|triwulan)"
_TIME = r"(?:pagi|siang|sore|malam|pertama|kedua)"
_WRITER = rf"(?:seorang )?{ACTOR}"
_EVENT = rf"(?:pernah|riwayat) (?P<{{role}}>{_NOUN})"


def _forms(name, first, second):
    a, b = re.compile(first), re.compile(second)
    if a.groupindex.keys() != b.groupindex.keys() or not a.groupindex:
        raise ValueError(f"Argumen tidak sepadan pada {name}.")
    return name, a, b


def _denial(denied_first):
    denied = r"(?:menyangkal|membantah) " + _EVENT.replace("{role}", "denied")
    other = r"tidak (?:menyangkal|membantah) " + _EVENT.replace("{role}", "not_denied")
    first, second = (denied, other) if denied_first else (other, denied)
    return rf"(?P<actor>{ACTOR}) {first}(?:\. (?P=actor)|, (?:tetapi|namun)) {second}"


def _trend(rise):
    direction, nominal, relative = (("meningkat|naik", "peningkatan|kenaikan", "tinggi") if rise
                                    else ("menurun|turun", "penurunan", "rendah"))
    return _forms("statistical_trend",
        rf"(?P<stat>{_STAT}) (?P<measure>{_NOUN}) (?:{direction}) (?:sesudah|setelah) (?P<event>{_NOUN})\. "
        rf"(?:{nominal}) (?:itu|tersebut) tidak (?:bermakna|signifikan) secara statistik",
        rf"(?:walaupun|meskipun) (?P<stat>{_STAT}) (?P<measure>{_NOUN}) (?:sesudah|setelah) (?P<event>{_NOUN}) "
        rf"lebih {relative} daripada sebelumnya, selisihnya tidak (?:mencapai kemaknaan statistik|signifikan secara statistik)")


def _delta(direction):
    return _forms("baseline_delta",
        rf"pada awal (?P<period>{_PERIOD}), (?P<stat>{_STAT}) jumlah (?P<unit>{_WORD}) (?P<topic>{_NOUN}) "
        rf"adalah (?P<base>{_N})\. pada akhir (?P=period), (?P=stat) itu (?:{direction}) "
        rf"(?:sebanyak|sebesar) (?P<delta>{_N}) (?P=unit) dibandingkan (?:dengan )?awal (?P=period)",
        rf"dibandingkan dengan nilai awal (?P<period>{_PERIOD}) sebesar (?P<base>{_N}) (?P<unit>{_WORD}), "
        rf"(?P<stat>{_STAT}) jumlah (?P=unit) (?P<topic>{_NOUN}) pada akhir (?P=period) "
        rf"(?:{direction}) (?:sebesar|sebanyak) (?P<delta>{_N}) (?P=unit)")


_FORMS = (
    _forms("paired_measurements",
        rf"(?P<stat>{_STAT}) (?P<measure>{_NOUN}) (?:pada|untuk) kelompok (?P<first>{_NOUN}) "
        rf"(?:adalah|sebesar) (?P<n1>{_N}) (?P<unit>{_WORD})\. "
        rf"(?P=stat) (?P=measure) (?:pada|untuk) kelompok (?P<second>{_NOUN}) "
        rf"(?:adalah|sebesar) (?P<n2>{_N}) (?P=unit)",
        rf"(?:pada|untuk) kelompok (?P<first>{_NOUN}) dan kelompok (?P<second>{_NOUN}), "
        rf"(?P<stat>{_STAT}) (?P<measure>{_NOUN}) masing-masing (?:adalah |sebesar )?"
        rf"(?P<n1>{_N}) (?P<unit>{_WORD}) dan (?P<n2>{_N}) (?P=unit)"),
    _forms("paired_counts",
        rf"(?P<kind>{_WORD}) (?P<stage1>{_STAGE}) menghasilkan (?P<n1>{_N}) (?P<item>{_NOUN}) yang dapat dibaca\. "
        rf"dari (?P=kind) (?P<stage2>{_STAGE}) diperoleh (?P<n2>{_N}) (?P=item) yang dapat dibaca",
        rf"jumlah (?P<item>{_NOUN}) yang terbaca pada (?P<kind>{_WORD}) (?P<stage1>{_STAGE}) dan "
        rf"(?P=kind) (?P<stage2>{_STAGE}) masing-masing (?:sebanyak )?(?P<n1>{_N}) dan (?P<n2>{_N})"),
    _forms("session_duration",
        rf"(?P<activity>{_NOUN}) dilakukan dalam dua sesi\. sesi (?P<time1>{_TIME}) berlangsung "
        rf"(?P<n1>{_N}) (?P<u1>{_UNIT}) dan sesi (?P<time2>{_TIME}) berlangsung (?P<n2>{_N}) (?P<u2>{_UNIT})",
        rf"dari dua sesi (?P<activity>{_NOUN}), sesi (?P<time1>{_TIME}) (?:berdurasi|berlangsung) "
        rf"(?P<n1>{_N}) (?P<u1>{_UNIT}), sedangkan sesi (?P<time2>{_TIME}) (?:memakan waktu|berdurasi|berlangsung) "
        rf"(?P<n2>{_N}) (?P<u2>{_UNIT})"),
    _forms("strict_duration",
        rf"durasi (?P<activity>{_NOUN}) harus kurang dari (?P<n>{_N}) (?P<unit>{_UNIT})\. "
        r"(?P=activity) yang tepat berlangsung (?P=n) (?P=unit) tidak memenuhi ketentuan",
        rf"hanya (?P<activity>{_NOUN}) dengan (?:lama|durasi) di bawah (?P<n>{_N}) (?P<unit>{_UNIT}) "
        r"yang memenuhi ketentuan, sehingga (?P=activity) selama tepat (?P=n) (?P=unit) tidak memenuhi syarat"),
    _delta("berkurang|turun|menurun"), _delta("bertambah|naik|meningkat"),
    _trend(True), _trend(False),
    _forms("group_outcome",
        rf"pada awal (?:penelitian|studi), kedua kelompok memiliki (?P<stat>{_STAT}) (?P<measure>{_NOUN}) yang sama\. "
        rf"pada akhir (?:penelitian|studi), (?P=stat) kelompok (?P<subject>{_NOUN}) lebih (?P<relation>rendah|tinggi) "
        rf"daripada (?P=stat) kelompok (?P<reference>{_NOUN})",
        rf"kedua kelompok mengawali (?:studi|penelitian) dengan (?P<stat>{_STAT}) (?P<measure>{_NOUN}) yang sama, "
        rf"tetapi saat (?:studi|penelitian) berakhir (?P=stat) di kelompok (?P<subject>{_NOUN}) lebih "
        rf"(?P<relation>rendah|tinggi) daripada di kelompok (?P<reference>{_NOUN})"),
    _forms("review_delivery",
        rf"(?P<reviewer>{ACTOR}) (?:menilai|menelaah) (?P<object>{_NOUN}) yang (?:ditulis|disusun) oleh "
        rf"(?P<author>{ACTOR})\. hasil (?:penilaian|telaah) disampaikan kepada (?P<recipient>{ACTOR})",
        rf"(?P<recipient>{ACTOR}) menerima hasil (?:telaah|penilaian) (?P<reviewer>{ACTOR}) "
        rf"atas (?P<object>{_NOUN}) (?:buatan|tulisan|susunan) (?P<author>{ACTOR})"),
    _forms("authorship_review",
        rf"(?P<author>{_WRITER}) (?:menyusun|membuat) (?P<document>{_WORD}) (?P<topic>{_NOUN})\. "
        rf"(?P<reviewer>{_WRITER}) (?:kemudian|selanjutnya) menelaah (?P=document) (?:itu|tersebut)",
        rf"(?P<document>{_WORD}) (?P<topic>{_NOUN}) yang (?:dibuat|disusun) oleh (?P<author>{_WRITER}) "
        rf"(?:selanjutnya|kemudian) ditelaah oleh (?P<reviewer>{_WRITER})"),
    _forms("denial_scope", _denial(True), _denial(False)),
    _forms("error_scope",
        rf"pemeriksaan ulang tidak menemukan (?:kesalahan|kekeliruan) pada (?P<clear>{_NOUN})\. "
        rf"(?:kesalahan|kekeliruan) pada (?P<error>{_NOUN}) ditemukan",
        rf"saat diperiksa kembali, (?P<error>{_NOUN}) diketahui (?:keliru|salah), sedangkan "
        rf"tidak ada (?:kekeliruan|kesalahan) yang ditemukan pada (?P<clear>{_NOUN})"),
    _forms("conditional_exclusion",
        rf"(?:jika|bila) (?P<missing>{_NOUN}) tidak tercatat, (?P<actor>{ACTOR}) mengeluarkan data "
        rf"(?P<owner>{_NOUN}) dari analisis (?P<excluded>{_NOUN})\. data (?P=owner) tersebut tetap "
        rf"(?:dipakai|digunakan) dalam analisis (?P<included>{_NOUN})",
        rf"ketiadaan catatan (?P<missing>{_NOUN}) membuat (?P<actor>{ACTOR}) mengesampingkan data "
        rf"(?P<owner>{_NOUN}) saat menganalisis (?P<excluded>{_NOUN}), tetapi tetap menyertakannya "
        rf"saat menganalisis (?P<included>{_NOUN})"),
    _forms("exclusion_criterion",
        rf"para peneliti menelaah (?P<subject>{_NOUN}) pada (?P<group>{_WORD}) yang menggunakan (?P<tool>{_NOUN})\. "
        rf"mereka tidak menyertakan (?P=group) yang pernah menjalani (?P<history>{_NOUN})",
        rf"penelaahan (?P<subject>{_NOUN}) oleh peneliti melibatkan (?P<group>{_WORD}) pengguna (?P<tool>{_NOUN}), "
        rf"dengan riwayat (?P<history>{_NOUN}) sebagai kriteria eksklusi"),
    _forms("optional_explanation",
        rf"(?P<form>{_NOUN}) menyediakan ruang bagi (?P<actor>{ACTOR}|pengamat) untuk (?:menjelaskan|menguraikan) "
        rf"alasan penghentian (?P<activity>{_NOUN})",
        rf"dalam (?P<form>{_NOUN}) terdapat bagian yang dapat digunakan (?P<actor>{ACTOR}|pengamat) untuk "
        rf"(?:menguraikan|menjelaskan) mengapa (?P<activity>{_NOUN}) dihentikan"),
    _forms("unanimous_consent",
        rf"(?P<actor>{ACTOR}) dapat meminta salinan rekaman (?P<subject>{_NOUN}) (?:apabila|jika) "
        r"(?:seluruh|semua) orang yang terekam telah memberikan persetujuan\. tanpa persetujuan lengkap, "
        r"permintaan tidak diperbolehkan",
        rf"hak (?P<actor>{ACTOR}) untuk meminta salinan rekaman (?P<subject>{_NOUN}) berlaku jika dan "
        r"hanya jika setiap orang dalam rekaman (?:sudah|telah) menyetujuinya"),
)


def _arguments(match):
    values = match.groupdict()
    # These aliases have the same meaning only in their specific slots.
    if values.get("stat") == "rata-rata":
        values["stat"] = "rerata"
    if values.get("stage1") == "pertama" and values["stage2"] == "ulang":
        values["stage1"] = "awal"
    return values


# Independent clauses may be merged in either order. Require explicit agents
# and objects, no shared modifiers, chronology, pronouns or causal connectors.
_VOICE = (
    ("menulis", "ditulis", "penulisan"), ("menyusun", "disusun", "penyusunan"),
    ("menelaah", "ditelaah", "penelaahan"), ("memeriksa", "diperiksa", "pemeriksaan"),
    ("menilai", "dinilai", "penilaian"), ("mengukur", "diukur", "pengukuran"),
    ("mencatat", "dicatat", "pencatatan"), ("menganalisis", "dianalisis", "analisis"),
    ("mengumpulkan", "dikumpulkan", "pengumpulan"), ("mengamati", "diamati", "pengamatan"),
)
_ACTION = {form: active for active, passive, noun in _VOICE for form in (active, passive, noun)}
_ACTIVE, _PASSIVE, _NOMINAL = ("|".join(column) for column in zip(*_VOICE))
_CLAUSES = (
    re.compile(rf"(?P<actor>{ACTOR}) (?P<verb>{_ACTIVE}) (?P<obj>{_NOUN})"),
    re.compile(rf"(?P<obj>{_NOUN}) (?P<verb>{_PASSIVE}) oleh (?P<actor>{ACTOR})"),
    re.compile(rf"(?P<verb>{_NOMINAL}) (?P<obj>{_NOUN}) dilakukan oleh (?P<actor>{ACTOR})"),
)


def _independent(text):
    parts = re.split(r"\. |, sedangkan | dan ", text)
    if len(parts) != 2:
        return None
    claims = set()
    for part in parts:
        matches = [m for pattern in _CLAUSES if (m := pattern.fullmatch(part))]
        if len(matches) != 1:
            return None
        m, = matches
        if any(w in _ACTION or w.endswith("nya") for w in m["obj"].split()):
            return None
        claims.add((m["actor"], _ACTION[m["verb"]], m["obj"]))
    return claims if len(claims) == 2 else None


def alignment(a, b):
    """Return the unique construction, never a partial similarity score."""
    def normalize(text):
        return re.sub(r"(^|\. )([A-Z])(?=[a-z])", lambda m: m[0].lower(),
                      " ".join(text.split()).removesuffix("."))

    x, y = normalize(a), normalize(b)
    if x == y or max(len(x), len(y)) > 500:
        return None
    matches = []
    if (". " in x) != (". " in y):
        claims = _independent(x)
        if claims and claims == _independent(y):
            matches.append("independent_actions")
    for name, first, second in _FORMS:
        for p, q in ((x, y), (y, x)):
            left = first.fullmatch(p)
            if left and (right := second.fullmatch(q)) and _arguments(left) == _arguments(right):
                matches.append(name)
    return matches[0] if len(matches) == 1 else None
