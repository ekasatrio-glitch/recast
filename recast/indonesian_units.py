"""Compare permutations of independently anchored Indonesian observations."""

from collections.abc import Callable
import re

from .evaluation import CITATION, facts


# A boundary is useful only when both sides assert complete observations.
# In particular, "sementara" can introduce a time condition.
_BOUNDARY = re.compile(r"(?<!dkk)(?<!et al)\. |; |,? (?:sedangkan|dan) ", re.I)
_DEPENDENT = re.compile(
    r"\b(?:ini|itu|tersebut|ia|dia|mereka|kami|kita|lain|sama|berikut|pertama|kedua|terakhir|masing-masing|"
    r"juga|pula|kembali|masih|tetap|\w*nya|sebelum|sesudah|setelah|kemudian|lalu|sejak|saat|ketika|baru|"
    r"sementara|selama|hingga|sampai|karena|sehingga|akibat|maka|agar|jika|bila|apabila|kecuali|"
    r"walaupun|meskipun|tetapi|namun|atau|serta|tidak|tak|belum|bukan|tanpa|hanya|mungkin|diduga|"
    r"lebih|kurang|paling|daripada|dibanding\w*|berbeda|selisih|antara)\b|[<>≤≥!?…]", re.I,
)
_GROUP = r"(?:kelompok|grup|lengan|kohort) (?:[a-z]|\d+|kontrol|intervensi|plasebo|perlakuan)\b"
_MEASURE = (r"(?:rerata|rata-rata|median|proporsi|persentase|jumlah|prevalensi|insidensi|"
            r"skor|nilai|kadar|angka|frekuensi|sensitivitas|spesifisitas)")
_FRONT = re.compile(rf"^pada ({_GROUP}),? ({_MEASURE}\b[\w -]*?) (?=(?:(?:adalah|sebesar) )?\d)", re.I)
_REPORT = re.compile(r"\b(?:melaporkan|mencatat|menemukan|menunjukkan|mengalami|"
                     r"tercatat|dilaporkan|meningkat|menurun|mencapai)\b", re.I)


def _observation(part: str) -> tuple[str, str] | None:
    """Retain ordered content, including all named arguments and signs."""
    if _DEPENDENT.search(part) or len(CITATION.findall(part)) > 1:
        return None
    plain = CITATION.sub("", part).strip()
    if len(plain.split()) < 2 or re.search(r"[;:\[\]]|(?<!\d)\.(?!\d)(?! )", plain):
        return None
    # A bare count followed by a verb can inherit a population above it.
    if _REPORT.match(re.sub(r"^(?:sebanyak )?[\d.,]+%? ", "", plain, flags=re.I)):
        return None
    # Only move a named population immediately qualifying a numeric metric.
    # A second owner could instead introduce a comparison.
    if len(re.findall(_GROUP, part, re.I)) > 1:
        return None
    part = _FRONT.sub(r"\2 pada \1 ", part)
    if re.search(r",(?!\d)", CITATION.sub("", part)):
        return None
    if not (facts(part)["numbers"] or CITATION.search(part) or re.search(_GROUP, part, re.I)):
        return None
    if not (re.match(_MEASURE + r"\b", part, re.I) or _REPORT.search(part)):
        return None

    # The paragraph checker tolerates some word permutations inside a clause.
    # Require the same ordered content in addition to its per-claim checks.
    key = re.sub(r"\b(?:adalah|sebesar|sebanyak) (?=\d)", "", part, flags=re.I)
    key = re.sub(r"\brata-rata\b", "rerata", key, flags=re.I)
    key = re.sub(r"(?<=\d),(?=\d)", ".", key)
    key = re.sub(r"(?<=\d) +%", "%", key)
    key = re.sub(r"^[A-Z](?=[a-z])", lambda m: m[0].lower(), key)
    return key, part + "."


def _units(text: str) -> dict[str, str]:
    # A reporting predicate can govern both coordinated propositions.
    # Splitting off the second may turn a hypothesis into an assertion.
    if re.search(r"\b(?:bahwa|menduga|memperkirakan|menganggap|menyimpulkan)\b", text, re.I):
        return {}
    parts = _BOUNDARY.split(text.removesuffix("."))
    if len(parts) < 2:
        return {}
    # A single trailing citation on coordinated observations may cover both.
    if any(CITATION.search(p) for p in parts) and not all(CITATION.search(p) for p in parts):
        return {}
    result = {}
    owners = set()
    for part in parts:
        unit = _observation(part)
        if not unit:
            return {}
        key, observation = unit
        # Conflicting values for the same observation need an explicit
        # discriminator. Keep numbered groups and references in that test.
        owner = (re.sub(r"\d+(?:[.,]\d+)?", "#", key), tuple(re.findall(_GROUP, key, re.I)),
                 tuple(CITATION.findall(key)))
        if owner in owners:
            return {}
        owners.add(owner)
        result[key] = observation
    return result


def independent_units(first: str, second: str, check: Callable[[str, str], bool]) -> bool:
    """Prove a nontrivial bijection, then recheck each complete observation.

    Call with normalized original strings and a nonrecursive paragraph checker.
    Never infer a missing subject, measure, attribution or shared unit.
    """
    left, right = _units(first), _units(second)
    if left.keys() != right.keys() or list(left) == list(right):
        return False
    return all(check(value, right[key]) for key, value in left.items())
