"""Keep a report's source and finding together across changes of sentence structure."""

from __future__ import annotations

import re

from .evaluation import CITATION
from .indonesian_editorial import editorial_match

_BOUNDARY = re.compile(r"(?<!dkk)(?<!et al)\. |, (?:sedangkan|tetapi) ", re.I)
_REFERENCE = re.compile(
    r"\b(?:ini|itu|tersebut|mereka|ia|keduanya|lainnya|berikutnya|sebelumnya|kemudian|"
    r"lalu|akibatnya|sehingga|karena|jika|apabila|meskipun|setelah|sebelum|sejak|sementara)\b", re.I,
)
_SOURCE = r"(?:penulis )?(?:studi|penelitian|survei|telaah|tinjauan|audit)(?: [\w-]+){0,3}"
_CITE = r"\[\d+\]"
_TREND = {"penurunan": "turun", "peningkatan": "naik", "kenaikan": "naik", "menurun": "turun",
          "meningkat": "naik", "turun": "turun", "naik": "naik", "tidak berubah": "tetap", "tetap": "tetap"}


def _trends(text):
    """Recover a shared metric only when both cited studies state a direction."""
    first = re.fullmatch(
        rf"(?:satu |sebuah )?studi melaporkan (penurunan|peningkatan|kenaikan) ([\w -]+) ({_CITE})\. "
        rf"studi lain melaporkan (?:bahwa )?\2 (tidak berubah|menurun|meningkat) ({_CITE})", text,
    )
    passive = re.fullmatch(
        rf"([\w -]+) dilaporkan (tetap|menurun|meningkat) dalam studi ({_CITE}), "
        rf"(?:sedangkan|tetapi) (tetap|menurun|meningkat) dalam studi ({_CITE})", text,
    )
    if first:
        x, metric, a, y, b = first.groups()
    elif passive:
        metric, x, a, y, b = passive.groups()
    else:
        return None
    if a == b or re.search(r"\b(?:tidak|hanya|tanpa|belum|sebagian|diduga|mungkin|dan|atau)\b", metric):
        return None
    return metric, {a: _TREND[x], b: _TREND[y]}


def _associations(text):
    """Keep explicit attribution, factor and the thing being explained per reference."""
    by_citation = {}
    topic = None
    for clause in _BOUNDARY.split(text):
        direct = re.fullmatch(
            rf"({_SOURCE}) mengaitkan(?:nya| ([\w -]+)) dengan ([\w -]+) ({_CITE})", clause,
        )
        indirect = re.fullmatch(
            rf"menurut ({_SOURCE}), ([\w -]+) terkait dengan ([\w -]+) ({_CITE})", clause,
        )
        if not (direct or indirect):
            return None
        owner, obj, factor, cite = (direct or indirect).groups()
        if topic and obj == topic.split()[0] + " tersebut":
            obj = topic
        if not obj:
            obj = topic
        if (not obj or cite in by_citation or (topic and topic != obj)
                or re.search(r"\b(?:hanya|tidak|diduga|mungkin|dan|atau|karena)\b", clause)):
            return None
        by_citation[cite] = (owner, obj, factor)
        topic = obj
    return by_citation if len(by_citation) == 2 else None


def _independent(text):
    parts = _BOUNDARY.split(text.removesuffix("."))
    if (not 2 <= len(parts) <= 6 or _REFERENCE.search(text)
            or any(len(s.split()) < 3 for s in parts)):
        return []
    if any(CITATION.search(s) for s in parts) and not all(CITATION.search(s) for s in parts):
        return []
    return parts


def reports_match(first, second, check):
    if max(len(first), len(second)) > 1200:
        return False
    if len(CITATION.findall(first)) == len(CITATION.findall(second)) == 2:
        left, right = first.lower().removesuffix("."), second.lower().removesuffix(".")
        for parse in (_trends, _associations):
            findings = parse(left)
            if findings is not None and findings == parse(right):
                return True
    a, b = _independent(first), _independent(second)
    if not a or len(a) != len(b):
        return False
    # Never reorder unconstrained sentences. In particular, chronology can
    # matter even if the multiset of extracted claims is identical.
    return all((check(x, y) and check(y, x)) or editorial_match(x, y, check) for x, y in zip(a, b))


# Search for the full dependency, not just the presence of a connector.
_LINK = re.compile(r"\b(karena|sebab|sehingga|jika|bila|apabila|sebelum|setelah|sesudah|"
                   r"selama|saat|ketika|meski|meskipun|walaupun)\b", re.I)
_LINK_EQUIV = {"sebab": "karena", "bila": "jika", "apabila": "jika", "ketika": "saat",
               "sesudah": "setelah", "meski": "meskipun", "walaupun": "meskipun"}


def _dependency(text):
    text = text.removesuffix(".")
    links = list(_LINK.finditer(text))
    if len(links) != 1 or re.search(r"[;.!?]|\b(?:atau|dan|namun|tetapi|mereka|ia|sekaligus|agar)\b", text, re.I):
        return None
    m = links[0]
    rel = m[1].lower()
    if m.start() == 0:
        subordinate, sep, main = text[m.end():].strip().partition(", ")
        if not sep or rel == "sehingga":
            return None
    else:
        main = text[:m.start()].strip().removesuffix(",")
        subordinate = text[m.end():].strip()
        if rel == "sehingga":
            main, subordinate, rel = subordinate, main, "karena"
    if min(len(main.split()), len(subordinate.split())) < 2:
        return None
    return _LINK_EQUIV.get(rel, rel), main, subordinate


def _local_clause(text):
    text = re.sub(r"^[A-Z](?=[a-z])", lambda m: m[0].lower(), text)
    text = re.sub(r"\bhanya mencakup\b", "terbatas pada", text)
    text = re.sub(r"\bdata dari (?=(?:klinik|puskesmas|rumah sakit|registri)\b)", "data ", text)
    return text


def dependency_match(a, b, check):
    """Require an exact or ordered editorial match within each dependent clause."""
    if max(len(a), len(b)) > 800 or CITATION.search(a) or CITATION.search(b):
        return False
    first, second = _dependency(a), _dependency(b)
    if not first or not second or first[0] != second[0]:
        return False
    for x, y in zip(first[1:], second[1:]):
        x, y = _local_clause(x), _local_clause(y)
        if x != y and not editorial_match(x, y, check):
            return False
    return True
