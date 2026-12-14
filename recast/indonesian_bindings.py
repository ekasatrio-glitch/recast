"""Conservative vetoes for explicit Indonesian argument and quantity conflicts.

These checks can flag a pair for review but cannot approve one, including when
two incomplete parses happen to agree. They never rewrite the input.
"""

from collections import Counter, defaultdict
import re

from .evaluation import CITATION

ACTOR = (r"(?:dokter|bidan|perawat|apoteker|pasien|pengasuh|petugas|peneliti|penilai|"
          r"pewawancara|responden|peserta|pemeriksa|asisten|relawan|koordinator|supervisor|"
          r"mahasiswa|siswa|guru|kader|operator|analis|konselor|dosen|editor|penulis|"
          r"tenaga kesehatan|kepala puskesmas|tim peneliti|tim)"
          r"(?: (?:kedokteran|keperawatan|kesehatan|penelitian|utama|pertama|kedua|[a-z]|\d+))?")
_ACTIONS = {
    "assess": ("menilai|menelaah|mengkaji|meninjau", "dinilai|ditelaah|dikaji|ditinjau"),
    "write": ("menulis|menyusun|membuat", "ditulis|disusun|dibuat"),
    "check": ("memeriksa|mengevaluasi", "diperiksa|dievaluasi"),
    "interview": ("mewawancarai", "diwawancarai"),
    "refer": ("merujuk", "dirujuk"),
    "train": ("melatih|membimbing", "dilatih|dibimbing"),
    "record": ("mencatat|merekam", "dicatat|direkam"),
    "send": ("mengirim|menyerahkan|menyampaikan", "dikirim|diserahkan|disampaikan"),
    "receive": ("menerima", "diterima"),
}
_AGENT_PATTERNS = []
for action, (active, passive) in _ACTIONS.items():
    _AGENT_PATTERNS.append((action, re.compile(
        rf"\b({ACTOR}) (?:yang )?(?:(?:telah|akan|tidak|belum|hanya|juga) )?(?:{active})\b")))
    _AGENT_PATTERNS.append((action, re.compile(rf"\b(?:{passive}) (?:oleh )?({ACTOR})\b")))
_AGENT_PATTERNS.extend([
    ("write", re.compile(rf"\b(?:buatan|tulisan|susunan|karya|karangan) (?:oleh )?({ACTOR})\b")),
    ("assess", re.compile(rf"\b(?:telaah|penilaian|kajian|tinjauan) (?:oleh )?({ACTOR})"
                          r" (?=atas|terhadap|tentang|mengenai)\b")),
])
_ACTORS = re.compile(rf"\b{ACTOR}\b")


def _agents(text):
    result = defaultdict(set)
    for action, pattern in _AGENT_PATTERNS:
        result[action].update(pattern.findall(text))
    return result


def _agent_switch(x, y):
    # A name must be independently present in both versions. A missing
    # agent, or a passive without one, is not itself evidence of a swap.
    shared = set(_ACTORS.findall(x)) & set(_ACTORS.findall(y))
    if len(shared) < 2:
        return False
    a, b = _agents(x), _agents(y)
    return any(len(a[k]) == len(b[k]) == 1 and a[k] != b[k]
               and (a[k] | b[k]) <= shared for k in a.keys() & b.keys())


# Compare the scope of local operators, even when their total counts agree.
_NEG = r"(?:tidak|tak|belum|bukan|tanpa)"
_VERBS = {
    "deny": ("menyangkal|membantah", "disangkal|dibantah|sangkal|bantah"),
    "report": ("melaporkan|menyebutkan|menyebut|mengeluhkan", "dilaporkan|disebutkan|disebut|dikeluhkan"),
    "experience": ("mengalami|merasakan", "dialami|dirasakan"),
    "find": ("menemukan|mendeteksi", "ditemukan|terdeteksi|dideteksi"),
    "record": ("mencatat|mendokumentasikan", "dicatat|didokumentasikan"),
}
_TOPIC = r"((?:nyeri|sakit|sesak|tekanan|kadar|kram) [\w-]+|[\w-]+)"
_OBJECT = rf"(?:(?:pernah|ada|adanya|mengalami|keluhan|gejala|rasa|riwayat) )*{_TOPIC}"
_ACTIVE = [(key, re.compile(rf"\b({_NEG} )?(?:pernah )?(?:{verb}) {_OBJECT}\b"))
           for key, (verb, _) in _VERBS.items()]
_PASSIVE = [(key, re.compile(rf"\b{_TOPIC} (?:merupakan satu-satunya hal yang |yang )?"
                             rf"({_NEG} )?(?:ia |dia |pasien )?(?:{verb})\b"))
            for key, (_, verb) in _VERBS.items()]
_IGNORE = set("yang dan atau tetapi ia dia oleh tidak belum tanpa dari saat ada hanya pasien".split())


def _polarities(text):
    out = defaultdict(set)
    for key, expr in _ACTIVE:
        for marker, topic in expr.findall(text):
            if topic not in _IGNORE:
                out[key, topic].add(bool(marker))
    for key, expr in _PASSIVE:
        for topic, marker in expr.findall(text):
            if topic not in _IGNORE:
                out[key, topic].add(bool(marker))
    return out


_NUMBER = r"([+−-]?\d+(?:[.,]\d+)*)"
_THRESHOLDS = {
    "lt": "kurang dari|di bawah|lebih kecil dari",
    "le": "kurang dari atau sama dengan|tidak lebih dari|paling banyak|maksimal|setinggi-tingginya",
    "gt": "lebih dari|di atas|lebih besar dari",
    "ge": "lebih dari atau sama dengan|tidak kurang dari|sekurang-kurangnya|minimal|sedikitnya|setidaknya",
    "start": "semula|awalnya|dari semula",
    "end": "menjadi|hingga mencapai|berakhir pada",
    "delta": "(?:naik|turun|meningkat|menurun|bertambah|berkurang|berubah|kenaikan|penurunan|"
             "peningkatan|perubahan|selisih)(?: sebesar| sebanyak| senilai| sebanyak total| adalah)?",
}
_MODES = {op: name for name, options in _THRESHOLDS.items() if name != "delta" for op in options.split("|")}
_LIMIT = re.compile(r"\b(" + "|".join(_THRESHOLDS.values()) + r") " + _NUMBER + r"(?![\d.,]\d)")
_NOMINAL_DELTA = re.compile(
    r"\b(?:penurunan|kenaikan|peningkatan|pengurangan|perubahan|selisih)"
    r"(?: (?!menjadi\b|dari\b|ke\b|dan\b|atau\b)[^\W\d_]+){1,7} (?:sebesar|sebanyak|adalah) " + _NUMBER)
_OWNER = re.compile(r"\b(?:kelompok|grup|lengan|kohort) ([\w-]+)"
                    r"(?: (?:sebesar|adalah|mencapai|sebanyak|tercatat|berjumlah|memiliki|yaitu|yakni|"
                    r"menjadi|naik|turun|meningkat|menurun|rerata|median|skor|nilai)){0,5} " + _NUMBER)
_POINT = re.compile(r"\b" + _NUMBER + r" (?:poin persentase|poin persen|persen poin)\b")
_PERCENT = re.compile(r"\b" + _NUMBER + r"\s*(?:%|persen\b)")


def _numeric_links(text):
    out = defaultdict(Counter)
    text = CITATION.sub(" ", text)
    for tag, number in _LIMIT.findall(text):
        out["meaning", number.replace(",", ".")][_MODES.get(tag, "delta")] += 1
    for number in _NOMINAL_DELTA.findall(text):
        out["meaning", number.replace(",", ".")]["delta"] += 1
    # A single population can be stated once before two different time
    # points. Its first number need not remain first in a valid reordering.
    owners = _OWNER.findall(text)
    if len({g for g, _ in owners}) > 1:
        for group, number in owners:
            out["owner", group][number.replace(",", ".")] += 1
    for kind, expr in (("point", _POINT), ("percent", _PERCENT)):
        for number in expr.findall(text):
            out["scale", number.replace(",", ".")][kind] += 1
    return out


def conflict(a, b):
    x, y = a.casefold(), b.casefold()
    if _agent_switch(x, y):
        return "role_binding"
    if (re.search(rf"\b{_NEG}\b", x + " " + y)
            and not re.search(r"\b(?:tidak (?:semua|seluruh)|ada yang tidak)\b", x + " " + y)):
        # "Tidak semua ... melaporkan" can mean "ada yang tidak melaporkan".
        first, second = _polarities(x), _polarities(y)
        if any(first[k].isdisjoint(second[k]) for k in first.keys() & second.keys()):
            return "negation_binding"
    if re.search(r"\d", x + y):
        first, second = _numeric_links(x), _numeric_links(y)
        if any(first[k] != second[k] for k in first.keys() & second.keys()):
            return "measurement_binding"
    return None
