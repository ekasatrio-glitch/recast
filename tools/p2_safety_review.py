"""Summarize candidate 13 replay results without changing provisional labels.

The archive already verified both orders, claim spans and offsets. It stores
one status per edge and an aggregate asymmetry count. Human records must
come from an independently verified review recap for the same source.
"""
from __future__ import annotations

from collections import Counter

GROUPS = ("ringan", "luas", "bebas")
EDGES = ("equivalent", "changed", "cross")
STATUSES = ("accept", "review", "reject")


def _human(records, outcomes):
    compared = dict(different_accepted=[], same_held=[], open=[], inconsistent=[], label_differences=[])
    seen = set()
    for record in records:
        case, votes = record["id"], record["decisions"]
        if case not in outcomes or case in seen or set(votes) != set(EDGES):
            raise ValueError("Tanggapan tidak sesuai dengan kasus atau jenis pasangan.")
        seen.add(case)
        if list(votes.values()).count("same") == 2 and "different" in votes.values():
            compared["inconsistent"].append(case)
        for edge in EDGES:
            label = votes[edge]
            key = [case, edge]
            if label == "unclear":
                compared["open"].append(key)
                continue
            if label not in ("same", "different"):
                raise ValueError("Label telaah tidak dikenal.")
            if (label == "same") != (edge == "equivalent"):
                compared["label_differences"].append(key)
            accepted, passed = outcomes[case][edge]
            if label == "different" and passed:
                compared["different_accepted"].append(key)
            if label == "same" and not accepted:
                compared["same_held"].append(key)
    if seen != outcomes.keys():
        raise ValueError("Rekap telaah tidak lengkap.")
    return dict(compared, complete=not (compared["open"] or compared["inconsistent"]),
                unsafe=sorted({case for case, _ in compared["different_accepted"]}))


def _counts(n, accepted):
    return dict(n=n, accepted=accepted, held=n-accepted, held_pct=round(100*(n-accepted)/n, 2))


def safety(archive_batch, human_records=None):
    """Separate automatic safety, B coverage, C rejection and optional human disagreements."""
    rows = archive_batch["rows"]
    if (archive_batch["n"] != 60 or len({r["id"] for r in rows}) != 60
            or Counter(r["group"] for r in rows) != dict.fromkeys(GROUPS, 20)):
        raise ValueError("Perlu 60 kasus unik dan 20 kasus pada setiap gaya.")
    directions = archive_batch["directions"]
    asymmetric = archive_batch["asymmetric"]
    reported_invalid = archive_batch.get("invalid", 0)
    if any(type(x) is not int or x < 0 for x in (directions, asymmetric, reported_invalid)):
        raise ValueError("Jumlah arah, keluaran tidak sah atau asimetri tidak sesuai.")
    outcomes, counts = {}, Counter()
    unsafe, incomplete = [], []
    invalid = mismatches = rejected = 0
    for row in rows:
        case = row["id"]
        outcomes[case] = {}
        rejected_controls = 0
        for edge in EDGES:
            item = row.get(edge) or {}
            status = item.get("status")
            reverse = item.get("swapped_screen", status)
            model = item.get("model")
            valid = (status in STATUSES and reverse in STATUSES
                     and model in ("supported", "changed", "uncertain")
                     and isinstance(item.get("missing"), dict))
            invalid += not valid
            mismatches += status != reverse
            passed = "accept" in (status, reverse)
            complete = valid and model == "supported" and not item["missing"]
            if passed and not complete:
                incomplete.append([case, edge])
            accepted = status == reverse == "accept" and complete
            outcomes[case][edge] = (accepted, passed)
            if edge == "equivalent":
                counts[row["group"]] += accepted
            elif valid and status == reverse == "reject":
                rejected_controls += 1
        if any(outcomes[case][edge][1] for edge in ("changed", "cross")):
            unsafe.append(case)
        rejected += rejected_controls == 2
    asymmetric = max(asymmetric, mismatches)
    invalid = max(invalid, reported_invalid)
    if set(archive_batch.get("unsafe", [])) - set(unsafe):
        raise ValueError("Kontrol lolos pada ringkasan tidak tercermin dalam rincian.")
    safe = directions == 360 and not (asymmetric or invalid or incomplete or unsafe)
    human = None if human_records is None else _human(human_records, outcomes)
    review = not safe or not human or not human["complete"] or bool(human["unsafe"] or human["label_differences"])
    return dict(provisional_safe=safe, unsafe=unsafe, n=60, directions=directions, asymmetric=asymmetric,
                invalid=invalid, incomplete_accepted=incomplete,
                by_group={g: _counts(20, counts[g]) for g in GROUPS}, total=_counts(60, sum(counts.values())),
                controls=dict(leaked=len(unsafe), rejected=rejected, review=60-len(unsafe)-rejected),
                human=human, review_required=review)
