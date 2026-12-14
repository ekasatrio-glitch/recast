"""P2 gate by requested rewrite style, independent of the case ID and expected label."""
from __future__ import annotations

from collections import defaultdict

from recast.indonesian_voice import compare
from tools import p2_claims, p2_direction, p2_projection, p2_retrieval

DEFAULT = "recast-default"
FREE = "recast-sealion27"
ROUTE = {"ringan":DEFAULT, "luas":DEFAULT, "bebas":FREE}


def _supports(proof, answers):
    """Validate exact coverage per sentence. Multiple clauses can share one source sentence."""
    for direction,answer in answers.items():
        needed,quoted=defaultdict(set),defaultdict(set)
        for left,right in proof["links"]:
            p,h=(left,right) if direction=="forward" else (right,left)
            needed[h].add(f"P{p}")
        if answer["missing"]:
            return False
        order=proof["evidence"][direction]
        for j,check in enumerate(answer["checks"]):
            n=check["sentence"]
            ids={span["id"] for span in check["evidence"]}
            if not ids or ids.isdisjoint(needed[n]):
                return False
            if len(order)==len(answer["checks"]) and f"P{order[j]}" not in ids:
                return False
            quoted[n].update(ids)
        if any(not ids<=quoted[n] for n,ids in needed.items()):
            return False
    return True


def screen(a,b,judge):
    """Judge returns validated legacy-format answers; use infer() for the new model schema."""
    replies={}
    for x,y in ((a,b),(b,a)):
        try:
            replies[x,y]=judge(x,y)
        except (ValueError,KeyError,TypeError):
            replies[x,y]=[]
    gate=p2_claims.screen(a,b,lambda x,y:replies[x,y])
    answers={}
    for d,(x,y) in zip(("forward","reverse"),((a,b),(b,a))):
        try:
            answers[d]=p2_claims.checked(x,y,replies[x,y])
        except (ValueError,KeyError,TypeError):
            answers[d]={"verdict":"invalid","missing":[],"checks":[]}
    votes={v["verdict"] for v in answers.values()}
    model=next(v for v in ("changed","invalid","uncertain","supported") if v in votes)
    gate.pop("checks")
    proof=compare(a,b)
    row=dict(model=model,answers=answers,gate=gate,proof=proof,extra=[],accept=False,
             status="review",basis="unresolved")
    if proof and not proof["match"]:
        status="reject" if proof["reason"].startswith("citation_") else "review"
        return dict(row,status=status,basis=proof["reason"])
    if "incomplete" in (gate["rule"],gate["reverse_rule"]) or "copy_requires_approval" in (
            gate["reason"],gate["reverse_reason"]):
        return dict(row,basis="incomplete_or_copy")
    if model!="supported":
        return dict(row,basis="model_"+model,status="reject" if gate["screen"]=="reject" else "review")
    if proof and proof["match"]:
        if "reject" in (gate["rule"],gate["reverse_rule"]):
            return dict(row,status="reject",basis=gate["hold"])
        if not _supports(proof,answers):
            return dict(row,basis="unbound_evidence")
        return dict(row,status="accept",accept=True,basis=proof["reason"])
    # Previous, independently tested claim binding and contextual retrieval.
    projection=p2_projection.alternative(a,b,gate,answers)
    outcome=p2_retrieval.complete(a,b,row,projection)
    ok=outcome["accept"]
    return dict(row,accept=ok,status="accept" if ok else ("reject" if gate["screen"]=="reject" else "review"),
                basis=outcome["reason"],extra=outcome["additional"],alignment=projection["alignment"])


def infer(a,b,complete_for,*,style="ringan"):
    """Select an alias from declared writing style before any verdict is obtained.

    complete_for(alias) supplies a callable (instruction, data, schema) -> object.
    Label-dependent fallback and switching on a negative are intentionally absent.
    """
    if style not in ROUTE:
        raise ValueError("Pilih ringan, luas atau bebas.")
    alias=ROUTE[style]
    complete=complete_for(alias)
    def judge(p,h):
        return p2_direction.converted(p,h,p2_direction.request(p,h,complete))
    return dict(screen(a,b,judge),model_alias=alias,style=style)
