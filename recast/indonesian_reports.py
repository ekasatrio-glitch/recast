"""Keep a report's source and finding together across changes of sentence structure."""

from __future__ import annotations

import re

from .evaluation import CITATION
from .indonesian_editorial import editorial_match
from .indonesian_observations import observations_match

_BOUNDARY = re.compile(r"(?<!dkk)(?<!et al)\. |, (?:sedangkan|tetapi) ", re.I)
_REFERENCE = re.compile(
    r"\b(?:ini|itu|tersebut|mereka|ia|keduanya|lainnya|berikutnya|sebelumnya|kemudian|"
    r"lalu|akibatnya|sehingga|karena|jika|apabila|meskipun|setelah|sebelum|sejak|sementara)\b", re.I,
)
_SOURCE = r"(?:penulis )?(?:studi|penelitian|survei|telaah|tinjauan|audit)(?: [\w-]+){0,3}"
_CITE = r"\[\d+\]"
_TREND = {"penurunan": "turun", "peningkatan": "naik", "kenaikan": "naik", "menurun": "turun",
          "meningkat": "naik", "turun": "turun", "naik": "naik", "tidak berubah": "tetap", "tetap": "tetap"}


_DOCUMENT = (r"(?:laporan|artikel|studi|penelitian|kajian|telaah|tinjauan|survei|audit)"
             r"(?: (?:ini|awal|akhir|terdahulu|lanjutan|pertama|kedua|ketiga|kohort|potong lintang))?")
_VOICE = {"membahas": "dibahas", "mengulas": "diulas", "menguraikan": "diuraikan",
          "menilai": "dinilai", "melaporkan": "dilaporkan", "mencatat": "dicatat"}
_LINKED = re.compile(
    r"\b(?:mereka|ia|dia|itu|tersebut|keduanya|lain|lainnya|\w+nya|lalu|kemudian|berikutnya|"
    r"juga|pula|kembali|sebaliknya|karena|akibatnya|sehingga|sementara|namun|meskipun|tetapi|"
    r"setelah|sebelum|sejak|jika|kecuali|hanya|atau|serta|seperti)\b", re.I,
)


def _initial(text):
    return re.sub(r"^[A-Z](?=[a-z])", lambda m: m[0].lower(), text)


def _numbered(text):
    """Map unique numbered markers to (source, relation, whole claim)."""
    text = _initial(text.removesuffix("."))
    topics = rf"([\w -]+ {_CITE} dan [\w -]+ {_CITE})"
    active = re.fullmatch(rf"({_DOCUMENT}) (membahas|mengulas|menguraikan) {topics}", text)
    passive = re.fullmatch(rf"{topics} (dibahas|diulas|diuraikan) dalam ({_DOCUMENT})", text)
    if active or passive:
        source, action, items = active.groups() if active else passive.group(3, 2, 1)
        # Expand only a pair of objects with one shared predicate, never
        # a temporal clause or a negation that might cover one item only.
        if items.count(" dan ") != 1 or re.search(
                r"\b(?:tanpa|tidak|belum|mungkin|yang|pada|selama|di|dalam|me[a-z]+kan)\b", items):
            return {}
        text = " dan ".join(f"{_initial(item)} {_VOICE.get(action, action)} dalam {source} {cite}"
                            for item, cite in (s.rsplit(" ", 1) for s in items.split(" dan ")))
    # A coordinated second object can omit "dinilai" only if both
    # studies have their own explicit locative and citation.
    parallel = re.fullmatch(
        rf"([\w -]+ dinilai pada {_DOCUMENT} {_CITE}) dan ([\w -]+) (pada {_DOCUMENT} {_CITE})", text,
    )
    if parallel and not re.search(r"\b(?:tidak|belum|tanpa|mungkin|diduga|yang)\b", text):
        text = f"{parallel[1]} dan {parallel[2]} dinilai {parallel[3]}"

    coordinated = " dan " in text
    result = {}
    for part in re.split(r"\. |; |,? (?:sedangkan|dan) ", text):
        markers = re.findall(_CITE, part)
        if len(markers) != 1 or markers[0] in result or _LINKED.search(part):
            return {}
        marker, part = markers[0], _initial(part)
        # "Menurut studi [n], X" and "Studi [n] melaporkan bahwa X"
        # both name the source. A bare "[n]" does not name a study.
        authority = rf"({_DOCUMENT}) {re.escape(marker)}"
        according = re.fullmatch(rf"menurut {authority}, (.+)", part)
        reporting = re.fullmatch(rf"{authority} melaporkan (?:bahwa )?(.+)", part)
        trailing = re.fullmatch(rf"(.+) menurut {authority}", part)
        if according or reporting or trailing:
            owner, body = trailing.group(2, 1) if trailing else (according or reporting).groups()
            relation = "dilaporkan"
        elif part.endswith(" " + marker):
            body = part[:-(len(marker) + 1)]
            owner = relation = ""
            direct = re.fullmatch(rf"({_DOCUMENT}) ({'|'.join(_VOICE)}) (.+)", body)
            reverse = re.fullmatch(rf"(.+) ({'|'.join(_VOICE.values())}) (?:dalam|pada) ({_DOCUMENT})", body)
            nominal = re.fullmatch(rf"(.+) (?:menjadi|merupakan) pokok (ulasan|pembahasan) ({_DOCUMENT})", body)
            if direct:
                owner, action, body = direct.groups()
                relation = _VOICE[action]
                if action == "melaporkan":
                    body = body.removeprefix("bahwa ")
            elif reverse:
                body, relation, owner = reverse.groups()
            elif nominal:
                body, noun, owner = nominal.groups()
                relation = "diulas" if noun == "ulasan" else "dibahas"
        else:
            return {}
        if not body.strip() or re.search(r"\bini\b|[\[\]!?;]|(?<!\d)\.|\.(?!\d)", body, re.I):
            return {}
        # A second coordinated phrase can inherit a negation, hypothesis
        # or source. Require an explicit document on both sides of "dan".
        # For ordinary sentences, match only complete reporting clauses.
        if not owner and (coordinated or len(body.split()) < 3 or not re.search(
                r"\b(?:melaporkan|dilaporkan|mencatat|dicatat|mengukur|diukur|menilai|dinilai|"
                r"meningkat|menurun|mengalami|ditemukan|menemukan)\b", body, re.I)):
            return {}
        result[marker] = owner, relation, _initial(body)
    return result


def _numbered_match(first, second, check):
    a, b = _numbered(first), _numbered(second)
    if not a or a.keys() != b.keys():
        return False
    for marker, (owner, relation, x) in a.items():
        reporter, action, y = b[marker]
        if (owner, relation) != (reporter, action):
            return False
        # Retain ordered content, even when two reports use identical
        # outcome words. Only a complete independent parse can vary.
        if x != y and not observations_match(x, y) and not editorial_match(x, y, check):
            return False
    return True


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
    if "[" in first and "[" in second and _numbered_match(first, second, check):
        return True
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
