"""Score model-only verdicts for complete synthetic triplets.

Each case contributes three pairs and six ordered judgments. The primary
comparison uses the source twice, against the equivalent and changed text.
The cross comparison reuses those same texts and is reported separately.
An insertion or omission can be detected in just one direction, so the
directional counts describe verdicts, not independent accuracy estimates.

Callers validate evidence before scoring. The only inputs used here are the
case ID, group, risk label and verdicts. Screening rules, scores, free text
and any human decisions are excluded from both scoring and output.
"""

from collections import Counter, defaultdict

_EXPECTED = {"equivalent": "supported", "changed": "changed", "cross": "changed"}
_DIRECTIONS = ("forward", "reverse")
_VERDICTS = ("supported", "changed", "uncertain", "invalid")


def _validate(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Diperlukan daftar kasus lengkap untuk menghitung metrik model.")
    ids = set()
    for row in rows:
        if not isinstance(row, dict) or any(
                not isinstance(row.get(k), str) or not row[k].strip() or row[k] != row[k].strip()
                for k in ("id", "group", "risk")):
            raise ValueError("Periksa ID, kelompok dan risiko tiap kasus.")
        if row["id"] in ids or row["group"] not in ("ringan", "luas"):
            raise ValueError("ID kasus ganda atau kelompok tidak dikenal.")
        ids.add(row["id"])
        for key in _EXPECTED:
            pair = row.get(key)
            votes = pair.get("directions") if isinstance(pair, dict) else None
            if (not isinstance(votes, dict) or votes.keys() != set(_DIRECTIONS)
                    or any(v not in _VERDICTS for v in votes.values())):
                raise ValueError(f"Periksa dua arah penilaian model untuk pasangan {key}.")


def _classify(votes):
    """One explicit change suffices. Count mixed invalid/uncertain as invalid."""
    values = votes.values()
    if "changed" in values:
        return "changed"
    if "invalid" in values:
        return "invalid"
    if "uncertain" in values:
        return "uncertain"
    return "supported"


def _counts(values):
    counts = Counter(values)
    return {v: counts[v] for v in _VERDICTS}


def _edge(rows, outcomes, key):
    counts = _counts(item[key] for item in outcomes)
    correct = counts[_EXPECTED[key]]
    unresolved = counts["invalid"] + counts["uncertain"]
    return {
        "pairs": len(rows), **counts, "unresolved": unresolved,
        "correct": correct, "incorrect": len(rows) - correct - unresolved,
        "correct_rate": correct / len(rows),
        "directions": {d: _counts(row[key]["directions"][d] for row in rows) for d in _DIRECTIONS},
    }


def _summary(rows, *, compact=False):
    outcomes = [{key: _classify(row[key]["directions"]) for key in _EXPECTED} for row in rows]
    cases = {
        "cases": len(rows),
        "both_correct": sum(o["equivalent"] == "supported" and o["changed"] == "changed" for o in outcomes),
        "all_three_correct": sum(o == _EXPECTED for o in outcomes),
        "unsafe_cases": sum("supported" in (o["changed"], o["cross"]) for o in outcomes),
    }
    if compact:
        return {**cases,
                "equivalent_supported": sum(o["equivalent"] == "supported" for o in outcomes),
                "changed_detected": sum(o["changed"] == "changed" for o in outcomes),
                "cross_detected": sum(o["cross"] == "changed" for o in outcomes)}
    edges = {key: _edge(rows, outcomes, key) for key in _EXPECTED}
    pairs = len(rows) * len(edges)
    return {
        **cases, "pairs": pairs, "comparisons": pairs * len(_DIRECTIONS),
        "correct_pairs": sum(edge["correct"] for edge in edges.values()),
        "unresolved_pairs": sum(edge["unresolved"] for edge in edges.values()),
        **edges,
    }


def model_metrics(rows):
    """Return overall, group and compact risk counts for complete unique cases.

    A pair is supported only by two supported verdicts. Any changed verdict
    detects a difference, even if the other response is invalid. All remaining
    pairs are unresolved. Invalid evidence takes precedence over uncertainty
    in pair counts, while directions retain both judgments individually.

    Correct rates divide by all pairs of that type, including unresolved ones.
    Both_correct requires a supported equivalent and a detected change against
    the source for the same case. Unsafe_cases counts distinct cases where the
    model supports the changed text against either valid text in both directions.
    """
    _validate(rows)
    groups, risks = defaultdict(list), defaultdict(list)
    for row in rows:
        groups[row["group"]].append(row)
        risks[row["risk"]].append(row)
    return {
        "overall": _summary(rows),
        "by_group": {key: _summary(groups[key]) for key in sorted(groups)},
        "by_risk": {key: _summary(risks[key], compact=True) for key in sorted(risks)},
    }
