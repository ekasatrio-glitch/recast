"""P2 candidate only. Compare notations without rewriting any quoted evidence."""
from __future__ import annotations

import re

from .evaluation import facts
from .indonesian_claims import units
from .indonesian_composition import Fact, Proof
from .indonesian_counts import _NUMBERS, _number, _notation

_PROTECTED = re.compile(r'["“”«»`{}\\]|\b(?:kode|nomor|identitas|label|simbol)\b', re.I)
_PERCENT = re.compile(r"(?<![\w.,])(\d+(?:[.,]\d+)?)\s*(?:persen\b|%)", re.I)
_WEEK = re.compile(r"(?<![\w.,/–-])([1-9]\d{0,4}) minggu\b(?! (?:kerja|ke\b|pertama|kedua|sekali))")
_SINGLE = re.compile(r"\b(sehari|seminggu|setahun)\b", re.I)


def notation(text):
    """Local spelling of a count or duration, never a calendar or frequency conversion."""
    if len(text) > 1250 or _PROTECTED.search(text):
        return text
    text = _PERCENT.sub(r"\1%", text)
    text = re.sub(r"\bkali se(hari|minggu|tahun)\b", r"kali per \1", text, flags=re.I)
    text = _SINGLE.sub(lambda m: "satu " + m[1][2:].lower(), text)
    text = _notation(text)
    def duration(m):
        before = m.string[:m.start()]
        if re.search(r"\b(?:setiap|tiap|per|kali|minggu|sampai|hingga|ke|ratus|ribu|koma|atau|dan) $", before, re.I):
            return m[0]
        return f"{int(m[1]) * 7} hari"
    return _WEEK.sub(duration, text)


def forms(a, b):
    if any(len(s) > 1250 or _PROTECTED.search(s) for s in (a, b)):
        return a, b
    return notation(a), notation(b)


# In a quotation even an elliptic count ("tiga lainnya") is an anchor.
# These bare forms never establish that the owner of a number is unchanged.
_CARDINAL = re.compile(r"(?<![\w-])(" + "|".join(sorted(_NUMBERS, key=len, reverse=True))
                       + r")(?![\w-]| (?:ratus|ribu|juta|koma|perempat|pertiga)\b)", re.I)


def covered(quoted, target):
    """Both sides go through the same normalization. Keep repeated anchors."""
    def anchors(part):
        # "Tidak satu pun" negates the existence of an instance. It does not
        # provide a count of one, even as a possible anchor for another claim.
        part = re.sub(r"\b(?:tidak|tak) satu pun\b", "tidak seorang pun", part, flags=re.I)
        return facts(_CARDINAL.sub(_number, part))
    source, claim = map(anchors, forms(quoted, target))
    return all(not (values - source[kind]) for kind, values in claim.items())


def _cohort(text):
    # Compare a restricted cohort to a split statement with an explicit backward
    # reference. Retain every word of its restriction and the subsequent outcome.
    sentences = units(text, split=False)
    if not 1 <= len(sentences) <= 2 or len(text) > 600 or _PROTECTED.search(text):
        return
    lines = [u.text.removesuffix(".").lower() for u in sentences]
    if any(not re.fullmatch(r"[a-z0-9 ,-]+", s) for s in lines):
        return
    if len(lines) == 2:
        intro = lines[0].removeprefix("sebanyak ")
        scope, sep, result = lines[1].partition(", ")
        if not sep or not scope.startswith(("dari ", "di antara ")):
            return
        scope = scope.removeprefix("dari ").removeprefix("di antara ")
        if not scope.endswith((" itu", " tersebut")):
            return
        counted = scope.rsplit(" ", 1)[0]
        if not intro.startswith(counted + " "):
            return
        restriction = intro[len(counted)+1:]
    else:
        scope, sep, result = lines[0].partition(", ")
        if not sep or not scope.startswith(("dari ", "di antara ")):
            return
        counted, _, restriction = scope.removeprefix("dari ").removeprefix("di antara ").partition(" yang ")
    total, _, population = counted.partition(" ")
    part, _, outcome = result.removeprefix("sebanyak ").partition(" ")
    if not (re.fullmatch(r"[1-9]\d{0,8}", total) and re.fullmatch(r"\d{1,9}", part)
            and int(part) <= int(total) and re.fullmatch(r"[a-z-]+(?: [a-z-]+){0,4}", population)
            and re.match(r"(?:di|me|ber|ter)[a-z]+\b", restriction) and outcome
            and not re.search(r"\b(?:dan|atau|yang|bukan|kecuali|jika|tetapi)\b|,", population+" "+restriction)):
        return
    base = ("cohort", total, population, restriction)
    first, last = sentences[0], sentences[-1]
    return (Fact(base, (1,), first.start, first.end),
            Fact(("subset", base, part, outcome), (last.sentence,), last.start, last.end,
                 context=(1,) if first != last else ()))


def cohort(a, b):
    left, right = _cohort(a), _cohort(b)
    if left and right and [f.identity for f in left] == [f.identity for f in right]:
        return Proof("explicit_cohort", left, right)


def inventory(text):
    """Diagnostic only. Repetition may be anaphoric, never grounds for acceptance."""
    counts = facts(notation(text))["numbers"]
    sentences = units(text, split=False)
    for prior, current in zip(sentences, sentences[1:]):
        at = re.match(r"(?:dari|di antara) ([1-9]\d{0,8}) ([a-z-]+) (?:itu|tersebut), ", current.text, re.I)
        if at and counts[at[1]] >= 2:
            antecedent = prior.text.lower().removeprefix("sebanyak ")
            if antecedent.startswith(f"{at[1]} {at[2].lower()} ") and len(facts(prior.text)["numbers"]) == 1:
                counts[at[1]] -= 1
    return counts
