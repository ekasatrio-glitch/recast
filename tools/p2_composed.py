"""P2 candidate. A complete local proof supplements a two-way model verdict."""
from __future__ import annotations

import re

from recast.indonesian_bindings import conflict
from recast.indonesian_claims import units
from recast.indonesian_composition import align
from tools.p2_relations import screen as previous


def _verify(proof, direction, premise, hypothesis, answer):
    source,target=(proof.left,proof.right) if direction=="forward" else (proof.right,proof.left)
    index={f.identity:f for f in source}
    model_units=units(hypothesis)
    spans=units(premise,split=False)
    if answer["verdict"]!="supported" or len(answer["checks"])!=len(model_units):
        return
    cited=set()
    expected=set()
    trace=[]
    for claim,check in zip(model_units,answer["checks"]):
        if ((check["start"],check["end"],check["claim"])!=(claim.start,claim.end,claim.text)
                or check["verdict"]!="supported"):
            return
        selected=set()
        for e in check["evidence"]:
            n=int(e["id"][1:])
            if n<1 or n>len(spans):
                return
            u=spans[n-1]
            if (u.start,u.end,u.text)!=(e["start"],e["end"],e["text"]):
                return
            selected.add(n)
        active=[f for f in target if f.start<claim.end and claim.start<f.end]
        if not active:
            return
        required=set()
        for f in active:
            support=index[f.identity]
            if not selected.intersection(support.anchors):
                return
            required.update(support.anchors)
            required.update(support.context)
            expected.add(f.identity)
        cited.update(selected)
        for i in sorted(required-selected):
            # Recover an explicit linked context only after the main evidence
            # was selected. Do not synthesize or edit the model's own answer.
            span=spans[i-1]
            trace.append(dict(direction=direction,target_sentence=claim.sentence,source_id=f"P{i}",
                              start=span.start,end=span.end,text=span.text,
                              provenance="local_relation",relation=proof.family))
    if expected!=set(index) or cited!=set(range(1,len(spans)+1)):
        return
    if answer["missing"] and proof.family!="calculated":
        return
    return trace


def _assignment_to_action(x,y):
    # A statement of a mandate alone does not entail completed work.
    return (re.search(r"\bmenugaskan\b.+\buntuk\b",x,re.I)
            and re.search(r"\batas (?:tugas dari|penugasan)\b",y,re.I))


def screen(a,b,judge):
    row=previous(a,b,judge)
    if row["model"]!="supported" or row["basis"]=="incomplete_or_copy":
        return row
    if _assignment_to_action(a,b) or _assignment_to_action(b,a):
        return dict(row,accept=False,status="review",basis="execution_unconfirmed")
    if row["accept"]:
        return row
    gate=row["gate"]
    if conflict(a,b) or conflict(b,a):
        return row
    for side,why in (("rule","reason"),("reverse_rule","reverse_reason")):
        if gate[side]=="incomplete" or gate[why]=="copy_requires_approval":
            return row
        if gate[side]=="reject" and gate[why] not in {"numbers_changed","quantity_changed"}:
            return row
    proof=align(a,b)
    if not proof:
        return row
    if "numbers_changed" in (gate["reason"],gate["reverse_reason"]) and proof.family!="calculated":
        return row
    extra=[]
    for d,p,h in (("forward",a,b),("reverse",b,a)):
        trace=_verify(proof,d,p,h,row["answers"][d])
        if trace is None:
            return dict(row,attempt=proof.family)
        extra.extend(trace)
    return dict(row,status="accept",accept=True,basis="composition",alignment=proof.family,
                relations=proof.trace(),extra=extra,previous_basis=row["basis"])


def infer(a,b,complete_for,*,style="ringan"):
    from tools.p2_routed import ROUTE
    from tools import p2_direction
    if style not in ROUTE:
        raise ValueError("Pilih ringan, luas atau bebas.")
    alias=ROUTE[style]
    complete=complete_for(alias)
    def judge(p,h):
        return p2_direction.converted(p,h,p2_direction.request(p,h,complete))
    return dict(screen(a,b,judge),model_alias=alias,style=style)
