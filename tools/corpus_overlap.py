"""Cross-split leakage screening for original paragraphs and generated drafts.

Compare both sides of each pair against both sides in higher-priority splits.
Return one record per conflicting ID pair, keeping the strongest reason (exact,
span12, near). Multiple higher-priority IDs can match one lower-priority ID.
No text, match location, hash or filename leaves the checker.
"""

from __future__ import annotations

from collections import defaultdict
import hashlib
import re
import unicodedata


_TOKEN = re.compile(r"\d+(?:[.,]\d+)+|[^\W_]+")


def _texts(rows, drafts):
    for row in rows:
        key = row["id"]
        seen = set()
        for text in (row["original"], drafts.get(key, {}).get("ai")):
            if not isinstance(text, str) or not text.strip():
                continue
            normalized = " ".join(unicodedata.normalize("NFKC", text).casefold().split())
            digest = hashlib.sha256(normalized.encode()).digest()
            if digest not in seen:
                seen.add(digest)
                yield key, digest, tuple(_TOKEN.findall(normalized))


def _spans(tokens):
    for i in range(len(tokens) - 11):
        yield hashlib.sha256(" ".join(tokens[i:i + 12]).encode()).digest()


def _trigrams(tokens):
    return set(zip(tokens, tokens[1:], tokens[2:]))


def _near(a, b):
    """At most 10% token edits relative to the longer text, using banded Levenshtein."""
    n, m = len(a), len(b)
    limit = max(n, m) // 10
    if abs(n - m) > limit:
        return False
    outside = limit + 1
    previous = {i: i for i in range(limit + 1)}
    for i, token in enumerate(a, 1):
        current = {0: i} if i <= limit else {}
        for j in range(max(1, i - limit), min(m, i + limit) + 1):
            current[j] = min(
                previous.get(j - 1, outside) + (token != b[j - 1]),
                previous.get(j, outside) + 1,
                current.get(j - 1, outside) + 1,
            )
        if min(current.values()) > limit:
            return False
        previous = current
    return previous[m] <= limit


def _compare(rows, drafts, protected, other_drafts):
    if not rows or not protected:
        return []
    exact, spans, trigrams = defaultdict(set), defaultdict(set), defaultdict(list)
    indexed = []
    for key, digest, tokens in _texts(protected, other_drafts):
        exact[digest].add(key)
        for span in _spans(tokens):
            spans[span].add(key)
        if len(tokens) >= 10:
            for gram in _trigrams(tokens):
                trigrams[gram].append(len(indexed))
            indexed.append((key, tokens))

    protected_ids = {row["id"] for row in protected}
    matches = {(r["id"], r["id"]): "exact" for r in rows if r["id"] in protected_ids}
    for key, digest, tokens in _texts(rows, drafts):
        for other in exact.get(digest, ()):
            matches[key, other] = "exact"
        for span in _spans(tokens):
            for other in spans.get(span, ()):
                if matches.get((key, other)) != "exact":
                    matches[key, other] = "span12"
        if len(tokens) < 10:
            continue

        # With n query tokens the longer sequence has at most n/0.9 tokens.
        # Hence at most floor(n/9) edits, each destroying at most three query
        # trigrams. Probing that many plus one, rarest first, retains all hits.
        posts = [trigrams.get(gram, ()) for gram in _trigrams(tokens)]
        posts.sort(key=len)
        candidates = set()
        for posting in posts[:3 * (len(tokens) // 9) + 1]:
            candidates.update(posting)
        for index in candidates:
            other, target = indexed[index]
            if (key, other) not in matches and _near(tokens, target):
                matches[key, other] = "near"
    return [{"id": key, "other_id": other, "reason": matches[key, other]}
            for key, other in sorted(matches)]


def _validate(rows, allowed):
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("ID paragraf ganda.")
    if any(r["split"] not in allowed for r in rows):
        raise ValueError("Bagian data tidak sesuai untuk pemeriksaan.")


def find_conflicts(rows: list[dict], drafts: dict[str, dict]) -> list[dict]:
    """Prefer test, then dev, then train. Never compare rows in the same split."""
    _validate(rows, {"train", "dev", "test"})
    train = [r for r in rows if r["split"] == "train"]
    dev = [r for r in rows if r["split"] == "dev"]
    test = [r for r in rows if r["split"] == "test"]
    return _compare(train + dev, drafts, test, drafts) + _compare(train, drafts, dev, drafts)


def compare_heldout(rows: list[dict], drafts: dict[str, dict],
                    test_rows: list[dict], test_drafts: dict[str, dict]) -> list[dict]:
    """Only compare train/dev against test. A reused ID across files is itself an exact conflict."""
    _validate(rows, {"train", "dev"})
    _validate(test_rows, {"test"})
    return _compare(rows, drafts, test_rows, test_drafts)
