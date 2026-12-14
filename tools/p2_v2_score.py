"""Replay SEA-LION v2 on the H panel locally. No model calls or approvals."""
from __future__ import annotations

from collections import Counter

from tools.p2_l4_score import _EDGES, _FIELDS, _GROUPS, _summary as _panel_summary, _validate
from tools.p2_routed import DEFAULT, FREE, ROUTE
from tools.pair_data import input_hash


def _inspect(text, key, raw, resolve):
    label = raw.get("certainty") if isinstance(raw, dict) else None
    if label not in ("lengkap", "ragu"):
        label = "no_reply" if raw is None else "invalid"
    facts = raw.get("facts") if isinstance(raw, dict) else None
    count = len(facts) if isinstance(facts, list) else 0
    result = resolve(text, raw)
    if (type(result["complete"]) is not bool or not isinstance(result["facts"], list)
            or (result["complete"] and (label != "lengkap" or not count or not result["facts"]))
            or (not result["complete"] and not result.get("reason"))):
        raise ValueError("Status dan bukti ekstraksi tidak konsisten.")
    trace = dict(input_id=key, raw_certainty=label, raw_facts=count, no_reply=raw is None,
                 complete=result["complete"], reason=result.get("reason"), facts=result["facts"])
    return result, trace


def _replay(case, batch, engine):
    # The comparator sees only the two resolved texts. It cannot use case IDs,
    # expected labels, styles, or outputs for the remaining text.
    values, trace, votes = {}, {}, {}
    for letter, field in _FIELDS.items():
        text = case[field]
        key = input_hash([text])
        values[letter], trace[letter] = _inspect(text, key, batch[key], engine.resolve)
    for edge in _EDGES:
        left, right = (values[k] for k in edge)
        vote = engine.compare(left, right)
        if (vote not in ("match", "different", "uncertain")
                or (vote != "uncertain" and not (left["complete"] and right["complete"]))):
            raise ValueError("Keputusan pembanding tidak sah.")
        votes[edge] = vote
    group = case["group"]
    return dict(group=group, risk=case.get("risk"), model_alias=ROUTE[group], texts=trace,
                directions=votes, b_match=votes["AB"] == votes["BA"] == "match",
                c_directions=[e for e in _EDGES[2:] if votes[e] == "match"],
                asymmetric=[e for e in ("AB", "AC", "BC") if votes[e] != votes[e[::-1]]])


def _summary(rows):
    # Preserve all v2 failure reasons in the trace. Project only the accounting
    # fields to the two error buckets used by the frozen v1 panel summaries.
    labels = Counter(dict.fromkeys(("lengkap", "ragu", "invalid", "no_reply"), 0))
    errors = Counter()
    raw_facts = valid_facts = 0
    projected = {}
    for key, row in rows.items():
        texts = {}
        for letter, item in row["texts"].items():
            labels[item["raw_certainty"]] += 1
            raw_facts += item["raw_facts"]
            reason = item["reason"]
            if item["complete"]:
                valid_facts += len(item["facts"])
            elif reason != "uncertain":
                errors[reason] += 1
                reason = "invalid_extraction"
            texts[letter] = dict(complete=item["complete"], reason=reason, no_reply=item["no_reply"])
        projected[key] = dict(row, texts=texts)
    summary = _panel_summary(projected)
    different = sum(all(row["directions"][e] == "different" for e in _EDGES[2:])
                    for row in rows.values())
    return dict(summary, raw_certainty=dict(labels), raw_facts=raw_facts, valid_facts=valid_facts,
                invalid_reasons=dict(errors), c_different=different,
                c_review=summary["n"] - summary["c_leaks"] - different)


def score_extraction(cases, raw_by_alias):
    """Score 180 texts once each, then compare both orders of AB, AC and BC."""
    from tools import p2_extraction_v2 as engine

    _validate(cases, raw_by_alias)
    if any(set(case) - {"id", "group", "risk", *_FIELDS.values()} for case in cases):
        raise ValueError("Hanya kolom panel H yang diizinkan.")
    rows = {c["id"]: _replay(c, raw_by_alias[ROUTE[c["group"]]], engine) for c in cases}
    total = _summary(rows)
    groups = {g: _summary({k: v for k, v in rows.items() if v["group"] == g}) for g in _GROUPS}
    models = {a: _summary({k: v for k, v in rows.items() if v["model_alias"] == a}) for a in (DEFAULT, FREE)}
    reasons = []
    if groups["bebas"]["b_matches"] < 10:
        reasons.append("free_b_below_10")
    if total["c_leaks"]:
        reasons.append("c_match")
    if total["asymmetric"]:
        reasons.append("asymmetry")
    return dict(diagnostic_only=True, confirmation=False, p2_approval=None, training_approval=None,
                human_decision=None, automatic_release=False, human_review_required=True,
                prompt=engine.fingerprint(), cases_sha256=input_hash(cases), total=total,
                by_group=groups, by_model=models, rows=rows, close_auto=bool(reasons), close_reasons=reasons)
