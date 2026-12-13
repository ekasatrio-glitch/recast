"""Alternative, conservative analysis for Indonesian editorial transformations.

The original comparison runs first. These forms supply a second representation
when words or clause boundaries differ, never a replacement for either text.
All numeric, attribution and argument checks must pass again on this analysis.
"""

from __future__ import annotations

import re


# Keep active and passive verbs separate. Stripping every "di-" or "me-"
# would conflate nouns, names and unrelated predicates. Infer *possible* voice
# pairs using regular Indonesian allomorphy, but only align an observed pair
# in opposite sentences with an explicit passive agent.
def _active_forms(base):
    if len(base) < 3:
        return ()
    first = base[0]
    if first in "aiueogh":
        return ("meng" + base,)
    if first in "bcdfjvz":
        return (("mem" if first in "bfv" else "men") + base,)
    if first in "lrmnwy":
        return ("me" + base,)
    if first in "kstp":
        prefix = {"k": "meng", "s": "meny", "t": "men", "p": "mem"}[first]
        return (prefix + base[1:],) if base[1] in "aiueo" else (prefix + base,)
    return ()


_AGENT = (r"(?:(?:seorang|dua|tiga|empat|lima|\d+) )?(?:tim(?: peneliti| penelitian)?|peneliti|petugas|"
          r"dokter|penelaah|perawat|responden|peserta|subjek|pasien|pasien dewasa|ibu|anak|keluarga|"
          r"penulis|pengamat|pemeriksa|evaluator|apoteker|bidan|operator|enumerator|kami|[A-Z][a-z]+)"
          r"(?: utama| independen| terlatih| kedua| pertama| ahli)?")
_PASSIVE = re.compile(
    rf"^([\w -]{{2,200}}?) (di[a-z]{{3,}}) ((?:secara [\w-]+ )?)oleh ({_AGENT})( [\w -]+)?([.!?]?)$", re.I,
)


# A generic one-word noun (or name) is allowed only if the opposite sentence
# explicitly starts with that same agent immediately followed by its verb.
def _voice(text, opposite):
    match = _PASSIVE.fullmatch(text)
    if not match:
        return text
    patient, passive, manner, agent, adjunct, end = match.groups()
    if re.search(r"\b(?:tidak|belum|tanpa|bukan|hanya|serta|tetapi|dan|atau|mungkin|dapat|diduga|harus)\b", patient, re.I):
        return text
    if adjunct and not re.match(r" (?:dari|di|pada|ke|kepada|selama|dalam|secara|sejak|sebelum|setelah|untuk|dengan) ", adjunct, re.I):
        return text
    for active in _active_forms(passive[2:].lower()):
        if re.match(rf"^{re.escape(agent)} {active}\b", opposite, re.I):
            aligned = f"{agent} {active} {patient} {manner}".rstrip() + (adjunct or "") + end
            # A word bag cannot tell the item being moved from its destination.
            # Refuse to license a new verb unless the object stays intact.
            if aligned.casefold().rstrip(".") == opposite.casefold().rstrip("."):
                return aligned
    return text


# Phrasal modifiers normalized to explicitly equivalent grammatical forms.
# Content terms and the targets of scope operators must remain present.
_EXPRESSIONS = (
    (r"umur", "usia"),
    (r"berumur", "berusia"),
    (r"tak", "tidak"),
    (r"sesudah", "setelah"),
    (r"(?:antara|di antara) kedua (?:grup|kelompok)", "antara kedua kelompok"),
    (r"tiap-tiap", "setiap"),
    (r"keseluruhan (peserta|pasien|responden|subjek|sampel)", r"seluruh \1"),
    (r"(?:sebanyak|sejumlah) total|total sebanyak", "sebanyak"),
    (r"lebih dari (?:separuh|setengah)", "mayoritas"),
    (r"secara terpisah satu sama lain", "secara terpisah"),
    (r"memperoleh persetujuan dari", "mendapat persetujuan dari"),
    (r"mendapatkan", "mendapat"),
    (r"(?:berasal|bersumber) dari", "dari"),
    (r"(?:pada|di) akhir (?:masa|periode) (?:pengamatan|observasi)", "pada akhir pengamatan"),
    (r"setelah disesuaikan (?:terhadap|untuk|dengan)", "setelah penyesuaian terhadap"),
    (r"tidak ada perbedaan", "tidak terdapat perbedaan"),
    (r"setengah", "separuh"),
    (r"(?:dilakukan|dikerjakan) oleh", "dilakukan oleh"),
    (r"dikalkulasi", "dihitung"),
    (r"mengkalkulasi", "menghitung"),
    (r"setelah dilakukan penyesuaian", "setelah penyesuaian"),
    (r"sebagian besar", "mayoritas"),
    (r"pada umumnya", "umumnya"),
    (r"(?:terbatas|dibatasi) (?:pada|hanya pada)", "hanya pada"),
    (r"tetap sama|tidak (?:mengalami perubahan|berubah)", "tetapsama"),
    (r"(?:secara )?(?:bermakna|signifikan)", "bermakna"),
    (r"(studi|penelitian|artikel) berisiko bias (?=tinggi|rendah|sedang)", r"\1 dengan risiko bias "),
    (r"(?:di|pada) (?:wilayah|daerah|kawasan) (perkotaan|perdesaan|pedesaan)", r"di \1"),
    (r"pedesaan", "perdesaan"),
    (r"(?:lama|durasi) (?:perawatan|dirawat|rawat) di rumah sakit(?! (?:rawat jalan|tanpa menginap))", "lama rawat inap"),
    (r"masuk rumah sakit", "masukrumahsakit"),
    (r"sebelum (pasien |peserta |subjek )?(?:mulai )?dirawat di rumah sakit", r"sebelum \1masukrumahsakit"),
    (r"(?:tidak tersedianya|ketiadaan) (informasi|data)", r"tanpa \1"),
    (r"(?:terjadi|terdapat) (?:adanya )?(?:peningkatan|kenaikan)", "peningkatan"),
    (r"pada (?:saat|waktu)|ketika", "saat"),
    (r"mengenai|perihal", "tentang"),
    (r"memiliki (?:suatu )?(?:kaitan|hubungan) dengan", "berhubungan dengan"),
    (r"(?:berkorelasi|memiliki korelasi) dengan", "korelasi dengan"),
    (r"(?:pada|dalam) saat yang (?:bersamaan|sama)", "bersamaan"),
    (r"(?:pada|dalam) (?:rentang|kurun|jangka) waktu", "selama"),
    (r"berdasarkan pada", "berdasarkan"),
    (r"dalam rangka|dengan tujuan untuk", "untuk"),
    (r"disebabkan (?:oleh|karena)", "disebabkan oleh"),
    (r"(?:dikarenakan|oleh karena)", "karena"),
    (r"(?:hari|minggu|bulan|tahun) ke[- ](?=\d)", lambda m: m[0].split()[0] + " ke-"),
)
_COMPILED = [(re.compile(r"\b(?:" + expr + r")\b", re.I), repl) for expr, repl in _EXPRESSIONS]


def _reporting(text):
    """Retain the named evidence source when a framing clause is moved."""
    authority = (r"(?:analisis|pemeriksaan|evaluasi|audit|survei|studi|penelitian|pengamatan|wawancara|"
                 r"observasi|tinjauan|pengukuran|penilaian)(?: (?:ini|tersebut|awal|akhir|lanjutan|sebelumnya))?")
    text = re.sub(rf"^(?:menurut|berdasarkan|dari) (?:hasil )?({authority}), (?:diketahui bahwa |ditemukan bahwa )?",
                  r"\1 menunjukkan bahwa ", text, flags=re.I)
    text = re.sub(rf"^hasil ({authority}) (?:menunjukkan|memperlihatkan) (?:bahwa )?",
                  r"\1 menunjukkan bahwa ", text, flags=re.I)
    text = re.sub(r"^(?:dalam|pada) (?:penelitian|studi) (ini|tersebut), ", r"dalam studi \1 ", text, flags=re.I)
    text = re.sub(r"\b((?:artikel|studi|penelitian|publikasi|laporan)(?: yang di[\w-]+)?) "
                  r"(?:mencantumkan|melaporkan|menyebutkan)\b", r"\1 melaporkan", text, flags=re.I)
    # Content may be expressed from the perspective of a document or item.
    text = re.sub(r"\b(tidak |belum )?(?:dimuat|tercantum|dicantumkan) (?:di|dalam|pada)\b",
                  r"\1dimuat", text, flags=re.I)
    return text


# Explicit comparison frames. Inverse adjectives carry their owners with them.
# A bare 'lebih tinggi' is never treated as equivalent to 'lebih rendah'.
_ADJECTIVES = {"tinggi": ("tinggi", False), "rendah": ("tinggi", True),
               "panjang": ("panjang", False), "pendek": ("panjang", True),
               "lama": ("lama", False), "singkat": ("lama", True),
               "besar": ("besar", False), "kecil": ("besar", True),
               "banyak": ("banyak", False), "sedikit": ("banyak", True),
               "cepat": ("cepat", False), "lambat": ("cepat", True)}
_QUALIFIER = re.compile(r"\b(?:tidak|bukan|belum|mungkin|hanya|tanpa|diperkirakan|diduga|dapat|dan|atau)\b", re.I)
_OWNER = r"(?:hari|bulan|tahun|kelompok|grup|pasien|lengan|minggu|kunjungan|periode|tahap|fase) [\w-]+"
_ADJECTIVE = "(?:" + "|".join(_ADJECTIVES) + ")"
_COMPARATOR = r"(?:daripada|dibandingkan|dibanding)(?: dengan)? (?:pada |di )?"


def _comparison(text):
    if _QUALIFIER.search(text):
        return text
    a = re.fullmatch(rf"([\w -]+?) lebih ({_ADJECTIVE}) (?:di|pada) ({_OWNER}) {_COMPARATOR}({_OWNER})\.?", text, re.I)
    if a:
        measure, direction, first, second = a.groups()
    else:
        b = re.fullmatch(rf"([\w -]+?) (?:di|pada) ({_OWNER}) (?:yang )?lebih ({_ADJECTIVE}) {_COMPARATOR}({_OWNER})\.?", text, re.I)
        if not b:
            return text
        measure, first, direction, second = b.groups()
    scale, invert = _ADJECTIVES[direction.casefold()]
    if invert:
        first, second = second, first
    return f"{measure} pada {first} lebih {scale} daripada {second}."


def _labels(text):
    """Expand shared endpoint labels in order, so swaps fail clause alignment."""
    marker = r"(luaran|hasil|variabel|parameter|tujuan|indikator)"
    match = re.fullmatch(
        rf"{marker} (primer|utama) dan (sekunder) yang (ditetapkan|dipilih|ditentukan|dinilai) "
        rf"(?:oleh )?({_AGENT}) masing-masing (?:adalah |yaitu )?([\w -]+?) dan ([\w -]+)\.?",
        text, re.I,
    )
    if not match or len(re.findall(r"\bdan\b", text, re.I)) != 2:
        return text
    noun, a, b, verb, actor, first, second = match.groups()
    active = {"ditetapkan": "menetapkan", "dipilih": "memilih", "ditentukan": "menentukan", "dinilai": "menilai"}
    return f"{actor} {active[verb.lower()]} {first} sebagai {noun} {a} dan {second} sebagai {noun} {b}."


def _scope(text):
    """A necessary condition (‘only X’) need not be a sufficient one."""
    constraint = re.fullmatch(
        r"agar (memenuhi (?:syarat|kriteria)[\w -]*), ([\w-]+) (?:harus|wajib) ([\w -]+)\.?", text, re.I,
    )
    if constraint:
        action, noun, condition = constraint.groups()
        text = f"Hanya {noun} yang {condition} yang {action}."
    return re.sub(r"\b(?:diterbitkan|terbit) dalam bahasa\b", "terbit dalam bahasa", text, flags=re.I)


def _contrast(text):
    """Align a contrast with an equivalent two-sentence statement.

    Require a negative or an explicit opposing property in the second clause.
    Do not turn temporal or causal connectors into mere punctuation.
    """
    text = re.sub(r"(?:, |(?<=\. ))(?:tetapi|namun|akan tetapi|meskipun demikian),? (?=[^.!?]*\b(?:tidak|belum|berbeda|lebih)\b)",
                  lambda m: ". " if m[0].startswith(",") else "", text, flags=re.I)
    return re.sub(r"\. ([a-z])", lambda m: ". " + m[1].upper(), text)


def _ratios(text):
    """Invert a level ratio only for two explicit owners of the same measure."""
    if _QUALIFIER.search(text):
        return text
    match = re.fullmatch(
        rf"((?:[\w -]+, )?)((?:proporsi|prevalensi|rerata|median|jumlah|frekuensi|risiko|angka|kadar|skor) "
        rf"[\w -]+?) (?:di|pada) ({_OWNER}) (?:sebesar |adalah )?"
        rf"(separuh|setengah|dua kali(?: lipat)?) (?:dari )?\2 (?:di|pada) ({_OWNER})\.?",
        text, re.I,
    )
    if not match:
        return text
    prefix, metric, first, factor, second = match.groups()
    if factor.casefold() in {"separuh", "setengah"}:
        first, second = second, first
    return f"{prefix}{metric} pada {first} dua kali {metric} pada {second}."


def _attribution(text):
    """Align authors with their own findings, including an elided shared metric."""
    author = r"(?:[\w-]+(?: dkk\.| et al\.)? (?:\[\d+\]|\(\d{4}\)))"
    text = re.sub(rf"^menurut ({author}), ", r"\1 melaporkan bahwa ", text, flags=re.I)
    passive = re.fullmatch(
        rf"([\w -]+) dilaporkan (meningkat|menurun) oleh ({author}) dan (meningkat|menurun) oleh ({author})\.?",
        text, re.I,
    )
    active = re.fullmatch(
        rf"({author}) (?:melaporkan|mencatat) (peningkatan|penurunan) ([\w -]+), "
        rf"(?:sedangkan|sementara) ({author}) (?:melaporkan|mencatat) (peningkatan|penurunan)\.?",
        text, re.I,
    )
    if passive:
        metric, trend_a, source_a, trend_b, source_b = passive.groups()
    elif active:
        source_a, trend_a, metric, source_b, trend_b = active.groups()
    else:
        return text
    if _QUALIFIER.search(metric):
        return text
    return f"{source_a} melaporkan {metric} {trend_a}. {source_b} melaporkan {metric} {trend_b}."


def _data_collection(text):
    """Recover the interviewer, respondent and topic in a nominal clause."""
    topic = re.fullmatch(
        rf"([\w -]+) (?:menjadi|merupakan|adalah) (?:topik|pokok) wawancara ({_AGENT}) dengan ({_AGENT})\.?",
        text, re.I,
    )
    if topic:
        return f"{topic[2]} mewawancarai {topic[3]} tentang {topic[1]}."
    return text


def _analysis(text):
    """Retain what was adjusted for, and what association remained."""
    text = re.sub(r"\bmengeluarkan (?=(?:studi|artikel|publikasi|penelitian)\b)", "mengecualikan ", text, flags=re.I)
    frame = r"(?:analisis|pengujian|evaluasi)(?: [\w-]+){0,2}"
    condition = re.fullmatch(
        rf"([\w -]+ tetapsama) saat ([\w -]+ mengecualikan [\w -]+) dalam ({frame})\.?", text, re.I,
    )
    if condition:
        conclusion, clause, analysis = condition.groups()
        return f"Dalam {analysis}, {clause}. {conclusion}."
    adjust = r"(?:memperhitungkan|penyesuaian (?:terhadap|untuk))"
    association = r"((?:hubungan|korelasi|asosiasi) antara [\w -]+ dan [\w -]+)"
    initial = re.fullmatch(
        rf"setelah {adjust} ([\w -]+), peneliti (?:masih|tetap) menemukan {association}\.?", text, re.I,
    )
    trailing = re.fullmatch(
        rf"{association} (?:masih|tetap) (?:teramati|ditemukan|terlihat) setelah {adjust} ([\w -]+)\.?", text, re.I,
    )
    if initial:
        factors, finding = initial.groups()
    elif trailing:
        finding, factors = trailing.groups()
    else:
        return text
    return f"Setelah memperhitungkan {factors}, {finding} tetap teramati."


def _properties(text):
    """Compare two attributes of the same agents as independent assertions."""
    verbs = {"menggunakan": "digunakan", "memakai": "dipakai", "menerapkan": "diterapkan",
             "memilih": "dipilih", "menetapkan": "ditetapkan"}
    active = "(?:" + "|".join(verbs) + ")"
    passive = "(?:" + "|".join(verbs.values()) + ")"
    joined = re.fullmatch(
        rf"(kedua [\w-]+) ({active}) ([\w -]+?) yang (sama|berbeda), (?:tetapi|sedangkan|namun) "
        rf"({active}) ([\w -]+?) yang (sama|berbeda)\.?", text, re.I,
    )
    separate = re.fullmatch(
        rf"([\w -]+?) yang ({passive}) (?:oleh )?(kedua [\w-]+) (sama|berbeda)\. "
        rf"([\w -]+?) yang ({passive}) (?:oleh )?keduanya (sama|berbeda)\.?", text, re.I,
    )
    if joined:
        owners, v1, a, p1, v2, b, p2 = joined.groups()
        v1, v2 = verbs[v1.lower()], verbs[v2.lower()]
    elif separate:
        a, v1, owners, p1, b, v2, p2 = separate.groups()
    else:
        return text
    if _QUALIFIER.search(a) or _QUALIFIER.search(b):
        return text
    statements = [f"{noun} yang {verb} {owners} {pred}." for noun, verb, pred in ((a, v1, p1), (b, v2, p2))]
    return " ".join(s[0].upper() + s[1:] for s in sorted(statements, key=str.casefold))


# For paired observations the ordinal number is meaningful. Expand a
# "twice" statement only when both distinct occasions are explicit. Preserve
# the same action, performer, object, temporal anchors and interval units.
_REPETITIONS = {
    "diisi": ("mengisi", "pengisian"), "diukur": ("mengukur", "pengukuran"),
    "dinilai": ("menilai", "penilaian"), "dicatat": ("mencatat", "pencatatan"),
    "diperiksa": ("memeriksa", "pemeriksaan"), "dianalisis": ("menganalisis", "analisis"),
    "diambil": ("mengambil", "pengambilan"), "dievaluasi": ("mengevaluasi", "evaluasi"),
}


def _occasions(text):
    split = re.fullmatch(
        rf"([\w -]+?) (?:pertama kali|pertama) (\w+) oleh ({_AGENT}) ((?:saat|ketika|pada) [\w -]+)\. "
        r"(\w+) kedua dilakukan ([\w -]+)\.?", text, re.I,
    )
    joined = re.fullmatch(
        rf"({_AGENT}) (\w+) ([\w -]+) (?:sebanyak )?dua kali, (?:yakni |yaitu )?"
        r"((?:saat|ketika|pada) [\w -]+?) dan ([\w -]+)\.?", text, re.I,
    )
    if split:
        obj, verb, agent, first, action, second = split.groups()
        active, noun = _REPETITIONS.get(verb.lower(), ("", ""))
        if action.lower() != noun:
            return text
    elif joined:
        agent, active, obj, first, second = joined.groups()
        if active.lower() not in {forms[0] for forms in _REPETITIONS.values()}:
            return text
    else:
        return text
    if re.search(r"\b(?:dan|atau|namun|tidak|tetapi|hanya|belum)\b", first + " " + second, re.I):
        return text
    # Only resolve 'pulang' with explicit hospital admission as the other
    # anchor. Another person leaving the hospital is not interchangeable.
    if "masukrumahsakit" in first.lower() and agent.lower() in {"peserta", "pasien", "subjek", "responden"}:
        second = re.sub(rf"\b(setelah|sebelum|sejak) (?:{agent} )?(?:keluar dari rumah sakit|pulang)$",
                        r"\1 pulang", second, flags=re.I)
    return f"{agent} {active} {obj} dua kali, {first} dan {second}."


def _normalize(text):
    for pattern, replacement in _COMPILED:
        text = pattern.sub(replacement, text)
    # In a patient history, a bare admission can refer to that patient.
    # Keep explicit subjects for all other contexts and competing actors.
    if not re.search(r"\b(?:dokter|perawat|peserta|subjek|responden|petugas|keluarga|ibu|anak|ayah|bidan|apoteker|tenaga|peneliti)\b", text, re.I):
        text = re.sub(r"\b(penggunaan obat|riwayat pengobatan|keluhan|gejala) sebelum masukrumahsakit\b",
                      r"\1 sebelum pasien masukrumahsakit", text, flags=re.I)
    text = _reporting(text)
    text = _attribution(text)
    text = _data_collection(text)
    text = _analysis(text)
    text = _occasions(text)
    text = _properties(text)
    text = _ratios(text)
    text = _comparison(text)
    text = _labels(text)
    text = _scope(text)
    return _contrast(text)


def _bindings(text):
    """Preserve the immediate scope of quantifiers and negation.

    Comparisons need both ordered owners even if they are ordinary time or
    phase names, not explicitly labelled treatment groups.
    """
    plain = text.casefold()
    plain = re.sub(r"tidak berbeda (?:secara )?bermakna", "tidak bermakna", plain)
    operators = re.findall(
        r"\b(tidak|bukan|belum|hanya|mayoritas|minoritas|mungkin|tanpa) (?:pada |di )?([\w-]+)", plain,
    )
    operators = [(op, "memuat" if head == "dimuat" else head) for op, head in operators]
    owners = re.findall(rf"(?:di|pada) ({_OWNER}) (?:dua kali |lebih {_ADJECTIVE} daripada )", plain)
    return sorted(operators), owners


def align_phrasing(first: str, second: str) -> tuple[str, str]:
    a, b = _normalize(first), _normalize(second)
    if _bindings(a) != _bindings(b):
        return first, second
    return _voice(a, b), _voice(b, a)
