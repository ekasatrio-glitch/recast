"""Opt-in P2 candidate. Same router, model contract and evidence checks as p2_composed."""
from __future__ import annotations

from recast.indonesian_bindings import conflict
from recast.indonesian_predicates import align
from tools import p2_direction
from tools.p2_composed import _verify, screen as composed
from tools.p2_routed import ROUTE


def screen(a, b, judge):
    row = composed(a, b, judge)
    if row["accept"] or row["model"] != "supported" or row["basis"] == "incomplete_or_copy":
        return row
    gate = row["gate"]
    if conflict(a, b) or conflict(b, a):
        return row
    if row["basis"] not in ("rules", "citation_inventory", "numbers_changed", "quantity_changed"):
        return row
    proof = align(a, b)
    if not proof:
        return row
    allowed = {"calculated": {"numbers_changed", "quantity_changed"},
               "shared_reference": {"citations_changed"}}.get(proof.family, set())
    for rule, reason in (("rule", "reason"), ("reverse_rule", "reverse_reason")):
        if (gate[rule] == "incomplete" or gate[reason] == "copy_requires_approval"
                or (gate[rule] == "reject" and gate[reason] not in allowed)):
            return row
    if row["basis"] == "citation_inventory" and proof.family != "shared_reference":
        return row
    extra = []
    for direction, p, h in (("forward", a, b), ("reverse", b, a)):
        answer = row["answers"][direction]
        trace = _verify(proof, direction, p, h, answer)
        if trace is None:
            return dict(row, attempt=proof.family)
        extra.extend(trace)
    return dict(row, accept=True, status="accept", basis="scoped", alignment=proof.family,
                relations=proof.trace(), extra=extra, previous_basis=row["basis"])


def infer(a, b, complete_for, *, style="ringan"):
    if style not in ROUTE:
        raise ValueError("Pilih ringan, luas atau bebas.")
    alias = ROUTE[style]
    complete = complete_for(alias)

    def judge(p, h):
        return p2_direction.converted(p, h, p2_direction.request(p, h, complete))

    return dict(screen(a, b, judge), model_alias=alias, style=style)
