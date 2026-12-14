"""Exploratory replay of the extra Indonesian readers. No requests or label access."""
from __future__ import annotations

from collections import defaultdict

from recast.indonesian_bindings import conflict
from recast.indonesian_claims import units
from recast.indonesian_relations import align, NUMERIC
from tools.p2_routed import screen as primary


def _spans(mapping,d,p,h,answer):
    """Check the predicate first. Add only entailed context, with exact offsets."""
    src,tgt = ((mapping.left,mapping.right) if d=="forward" else (mapping.right,mapping.left))
    source={v.key:v for v in src}
    anchors=defaultdict(set)
    needed=defaultdict(set)
    order=defaultdict(list)
    for fact in tgt:
        link=source[fact.key]
        for i in fact.anchors:
            anchors[i].update(link.anchors)
            needed[i].update(link.sentences)
            order[i].append(set(link.anchors))
    selected=defaultdict(list)
    for check in answer["checks"]:
        n=check["sentence"]
        ids={int(e["id"][1:]) for e in check["evidence"]}
        if (not ids & anchors[n] or check["verdict"]!="supported"
                or h[check["start"]:check["end"]]!=check["claim"]
                or any(p[e["start"]:e["end"]]!=e["text"] for e in check["evidence"])):
            return
        selected[n].append(ids)
    if set(selected)!=set(anchors):
        return
    trace=[]
    pieces=units(p,split=False)
    for n,claims in selected.items():
        ids=set.union(*claims)
        if mapping.family=="events" and len(claims)==len(order[n]):
            if any(not (got & want) for got,want in zip(claims,order[n])):
                return
        # For a merged sentence each independent predicate needs direct
        # evidence. A single multi-sentence fact can add its other half.
        if any(not ids & group for group in order[n]):
            return
        if len(order[n])==1 and not ids <= needed[n]:
            # Extra references are allowed only as context of that same
            # statement, never as the only evidence for another event.
            if not ids.intersection(anchors[n]) or len(pieces)!=len(ids):
                return
        for idx in sorted(needed[n]-ids):
            piece=pieces[idx-1]
            trace.append(dict(direction=d,target_sentence=n,source_id=f"P{idx}",start=piece.start,
                              end=piece.end,text=piece.text,provenance="local_relation",relation=mapping.family))
    return trace


def screen(a,b,judge):
    row=primary(a,b,judge)
    gate=row["gate"]
    if (row["accept"] or row["model"]!="supported" or row["proof"] or
            row["basis"]=="incomplete_or_copy" or conflict(a,b) or conflict(b,a)):
        return row
    mapping=align(a,b)
    if not mapping:
        return row
    for status,cause in (("rule","reason"),("reverse_rule","reverse_reason")):
        if gate[status]=="reject" and (gate[cause]!="numbers_changed" or mapping.family not in NUMERIC):
            return row
    trace=[]
    for d,p,h in (("forward",a,b),("reverse",b,a)):
        selected=_spans(mapping,d,p,h,row["answers"][d])
        if selected is None:
            return dict(row,attempt=mapping.family)
        trace.extend(selected)
    return dict(row,accept=True,status="accept",basis="relations",alignment=mapping.family,
                extra=trace,relations=mapping.trace())
