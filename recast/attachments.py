"""Flag reattachment hidden by a bag of Indonesian words.

This guard can only request review. Matching signatures do not establish
equivalence, chronology, or citation ownership. Those need separate proofs.
"""
from __future__ import annotations

from collections import Counter
from itertools import chain
import re

from .evaluation import CITATION, sentences
from .indonesian_claims import relations
from .indonesian_voice import _FORMS


_BOUNDARY = re.compile(r";|\b(?:dan|serta|sedangkan|tetapi|sementara)\b")
_TOKEN = re.compile(r"\d+(?:[.,]\d+)*|\w+(?:-\w+)*|%|,")
_ALIAS = {"%": "persen", "seluruh": "semua", "tiap": "setiap"}
_ADJUNCT = set("pada di dalam sebelum setelah sesudah saat ketika selama sejak melalui atas menurut untuk".split())
_TIME = set("detik menit jam hari pekan minggu bulan tahun".split())
_MODAL = set("tidak belum sudah telah wajib akan harus dapat pernah mungkin hanya diduga".split())
_PASSIVE = {passive: active for active, passive, _ in _FORMS if " " not in passive + active}


def _sequences(text: str) -> list[list[str]]:
    # Keep numerals, which word-only tokenization loses. An optional quantity
    # introducer is often dropped when the number is no longer sentence-initial.
    plain = CITATION.sub(" ", text)
    return [[_ALIAS.get(t, t) for t in _TOKEN.findall(part) if t not in {"sebanyak", "sejumlah"}]
            for sentence in sentences(plain) for part in _BOUNDARY.split(sentence.casefold())]


def _contexts(clauses):
    """An initial adjunct can modify the whole coordination, not only its first verb."""
    for seq in clauses:
        if "," not in seq:
            continue
        head = seq[:seq.index(",")]
        if len(head) > 1 and (head[0] in _ADJUNCT or head[:2] == ["hanya", "jika"]
                              or head[0] == "setiap" and head[1] in _TIME
                              or {"sebelum", "setelah", "sesudah"}.intersection(head[:3])):
            yield tuple(head)


def _isolate_context(left, right):
    # Only set aside a contiguous phrase appearing exactly once in each text
    # and explicitly fronted in at least one. Do not slide a postnominal
    # location or a relative clause from one noun to another.
    contexts = set(_contexts(left)) | set(_contexts(right))
    for ctx in sorted(contexts, key=lambda t: (-len(t), t)):
        def matches(clauses):
            return [(seq, i) for seq in clauses for i, token in enumerate(seq)
                    if token == ctx[0] and tuple(seq[i:i+len(ctx)]) == ctx]
        a, b = matches(left), matches(right)
        if len(a) == len(b) == 1:
            for seq, i in a + b:
                del seq[i:i+len(ctx)]


def _sequence(items):
    if "," in items:
        cut = items.index(",")
        head, body = items[:cut], items[cut + 1:]
        if (len(head) > 1 and body and head[0] == "dari"
                and head[1].isdigit() and body[0].isdigit()):
            # "Dari N peserta, M ..." and "M dari N peserta ...".
            items = body[:1] + head + body[1:]
    items = [t for t in items if t != ","]
    # A time adjunct may move within a clause; a quantified participant cannot.
    if items.count("setiap") == 1:
        i = items.index("setiap")
        if i + 1 < len(items) and items[i+1] in _TIME:
            end = i + 4 if i + 3 < len(items) and items[i+2] == "pukul" else i + 2
            items = items[:i] + items[end:] + items[i:end]
    if "dengan" in items:
        links = relations(" ".join(items))
        if len(links) == 1 and links[0][0] == "association":
            # An association is symmetric. Preserve the whole noun phrases.
            _, _, predicate, (x, y) = links[0]
            return tuple(x.split() + [predicate, "dengan"] + y.split())

    # Only reverse a known explicit passive with a single "oleh" and no
    # trailing complement that could be mistaken for part of the agent.
    if items.count("oleh") == 1:
        i = items.index("oleh")
        if (1 < i < len(items) - 1 and items[i-1] in _PASSIVE
                and not set(items) & (_ADJUNCT | {"kepada", "dari", "dengan"})):
            start = i - 1
            while start > 0 and items[start-1] in _MODAL:
                start -= 1
            items = items[i+1:] + items[start:i-1] + [_PASSIVE[items[i-1]]] + items[:start]
    return tuple(items)


def conflict(a: str, b: str) -> str | None:
    """Detect unexplained permutations, including one-way modifier moves."""
    x, y = _sequences(a), _sequences(b)
    _isolate_context(x, y)
    # Each clause keeps its internal order, even when the entire clause moves.
    left, right = (Counter(seq for part in z if (seq := _sequence(part))) for z in (x, y))
    if left == right:
        return None
    first, second = left - right, right - left
    # Retain multiplicities. Moving a modifier from one clause to another
    # preserves the overall vocabulary but changes both local inventories.
    if Counter(chain.from_iterable(first.elements())) == Counter(chain.from_iterable(second.elements())):
        return "attachment_changed"
    # A rewrite in an unrelated clause must not mask a local permutation.
    inventories = {tuple(sorted(seq)) for seq in first}
    if any(tuple(sorted(seq)) in inventories for seq in second):
        return "attachment_changed"
    return None
