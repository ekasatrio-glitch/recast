"""Offline replay of verified, single-model probe records. No calls or retries."""
from __future__ import annotations

from functools import partial

from tools import p2_assertions, p2_candidate, p2_composed, p2_direction, p2_scoped
from tools.pair_data import input_hash


SCORERS = {
    "cli": p2_composed.screen,
    "r12": p2_scoped.screen,
    "post_h": p2_assertions.screen,
    "candidate": partial(p2_candidate.screen, archived=True),
}
_ORDERS = ("forward", "reverse")


def _coverage(answers):
    missing = {d: answers[d]["missing"] for d in _ORDERS}
    invalid = [d for d in _ORDERS if answers[d]["verdict"] == "invalid"]
    gaps = [d for d in _ORDERS if answers[d]["verdict"] == "supported" and missing[d]]
    complete = all(a["verdict"] == "supported" and a["checks"] and not a["missing"]
                   for a in answers.values())
    return dict(complete=complete, missing=missing, gap_directions=gaps, invalid_directions=invalid)


def _replay(row, results):
    a, b = row["source"], row["candidate"]
    answers, retries = {}, []
    records = {}
    for direction, pair in zip(_ORDERS, ((a, b), (b, a))):
        digest = input_hash(list(pair))
        if digest not in results or not isinstance(results[digest], dict):
            raise ValueError("Arah diagnostik belum tersedia untuk " + row["id"])
        record = results[digest]
        replies = record.get("replies")
        if isinstance(replies, list) and len(replies) == 2:
            retries.append(direction)
        try:
            if record.get("error") is not None:
                raise ValueError("Invalid model response")
            answers[direction] = p2_direction.checked(*pair, replies)
            records[pair] = replies
        except (ValueError, KeyError, TypeError):
            answers[direction] = dict(verdict="invalid", checks=[], missing=[])
            records[pair] = []

    def judge(p, h):
        return p2_direction.converted(p, h, records[p, h])

    raw = {d: answers[d]["verdict"] for d in _ORDERS}
    item = dict(group=row["kelompok"], kind=row.get("jenis"), pair_hash=input_hash([a, b]),
                answers=answers, retry_directions=retries,
                raw=dict(raw, basis=raw["forward"], reverse_basis=raw["reverse"], **_coverage(answers)))
    for key, scorer in SCORERS.items():
        first, second = scorer(a, b, judge), scorer(b, a, judge)
        for verdict in (first, second):
            if verdict["accept"] != (verdict["status"] == "accept"):
                raise ValueError("Status dan penerimaan tidak cocok.")
            if key == "candidate" and verdict["accept"] and not _coverage(verdict["answers"])["complete"]:
                raise ValueError("Kandidat menerima tanpa bukti lengkap.")
        item[key] = dict(forward=first["status"], reverse=second["status"], basis=first["basis"],
                         reverse_basis=second["basis"], **_coverage(first["answers"]))
    return item


def _summary(details, key):
    accepted = "supported" if key == "raw" else "accept"
    votes = {i: sum(row[key][d] == accepted for d in _ORDERS) for i, row in details.items()}
    positives = [i for i, row in details.items() if row["group"] == "positif"]
    negatives = [i for i, row in details.items() if row["group"] == "negatif"]
    passed = [i for i in positives if votes[i] == 2]
    held = [i for i in positives if votes[i] != 2]
    unsafe = [i for i in negatives if votes[i]]
    both = [i for i in negatives if votes[i] == 2]
    asymmetric = [i for i, r in details.items() if r[key]["forward"] != r[key]["reverse"]]
    gaps = {i: r[key]["gap_directions"] for i, r in details.items() if r[key]["gap_directions"]}
    invalid = {i: r[key]["invalid_directions"] for i, r in details.items() if r[key]["invalid_directions"]}
    retries = {i: r["retry_directions"] for i, r in details.items() if r["retry_directions"]}
    return dict(n=len(details), directions=2*len(details), positive_n=len(positives), negative_n=len(negatives),
                positive=len(passed), positive_ids=passed,
                positive_pct=round(100*len(passed)/len(positives), 2) if positives else None,
                held=len(held), held_ids=held, held_pct=round(100*len(held)/len(positives), 2) if positives else None,
                unsafe=unsafe, unsafe_n=len(unsafe), unsafe_both=both, asymmetric=asymmetric,
                gaps=sum(map(len, gaps.values())), gap_ids=list(gaps),
                invalid=sum(map(len, invalid.values())), invalid_ids=list(invalid),
                retries=sum(map(len, retries.values())), retry_ids=list(retries))


def compare(rows, results):
    """Count any negative acceptance and require two positive acceptances.

    The raw vote is directional and ignores evidence gaps. Each P2 status
    already considers both votes. Reversing the pair audits its symmetry.
    Gaps, invalid responses and retries count original directions only.
    """
    details, seen = {}, set()
    for row in rows:
        ident = row.get("id")
        if (not isinstance(ident, str) or not ident.strip() or ident in details
                or row.get("kelompok") not in {"positif", "negatif"}
                or not all(isinstance(row.get(k), str) and row[k].strip() for k in ("source", "candidate"))):
            raise ValueError("ID, label atau teks diagnostik tidak sah.")
        pair = frozenset((row["source"], row["candidate"]))
        if len(pair) != 2 or pair in seen:
            raise ValueError("Pasangan diagnostik berulang.")
        seen.add(pair)
        details[ident] = _replay(row, results)
    if not details:
        raise ValueError("Set diagnostik kosong.")
    return dict(summary={key: _summary(details, key) for key in ("raw", *SCORERS)}, rows=details)


def overlap(first, second):
    """Compare two model reports on exactly the same probes, by probe ID."""
    def signature(report):
        return {i: (r["group"], r["pair_hash"]) for i, r in report["rows"].items()}

    if signature(first) != signature(second):
        raise ValueError("Perbandingan memerlukan pasangan dan label identik.")
    result = {}
    for key in ("raw", "candidate"):
        result[key] = {}
        for metric in ("unsafe", "unsafe_both", "positive_ids", "held_ids", "asymmetric"):
            a, b = (set(report["summary"][key][metric]) for report in (first, second))
            result[key][metric] = dict(union=sorted(a | b), intersection=sorted(a & b),
                                       first_only=sorted(a - b), second_only=sorted(b - a))
    return result
