"""Development only. Add an explicit typed assertion proof, with unchanged L4 evidence."""
from recast.indonesian_assertions import align_assertions
from recast.indonesian_bindings import conflict
from tools.p2_composed import _verify
from tools.p2_scoped import screen as locked


def screen(a,b,judge):
    result=locked(a,b,judge)
    if result["accept"] or result["model"]!="supported" or result["basis"] not in ("rules","event_changed","citation_owner"):
        return result
    gate=result["gate"]
    if any(gate[k] not in ("review","accept") for k in ("rule","reverse_rule")):
        return result
    if "copy_requires_approval" in (gate["reason"],gate["reverse_reason"]) or conflict(a,b) or conflict(b,a):
        return result
    proof=align_assertions(a,b)
    if not proof:
        return result
    if result["basis"]=="event_changed" and not all(f.key[0][0]=="transfer" for f in proof.left):
        return result
    if result["basis"]=="citation_owner" and not all(f.citation for f in proof.left):
        return result
    for direction,p,h in (("forward",a,b),("reverse",b,a)):
        if _verify(proof,direction,p,h,result["answers"][direction])!=[]:
            return result
    return dict(result,accept=True,status="accept",basis="assertions",alignment=proof.family,
                previous_basis=result["basis"],relations=proof.trace(),extra=[])
