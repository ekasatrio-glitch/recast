"""Exploratory, local retrieval of entailed antecedents, never a replacement model vote.

Consumes the same frozen records. Adds separate, attributable source offsets to
a relation proof. Never edits a verdict, the model's evidence IDs or its text.
"""
from __future__ import annotations

from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path
import json

from recast.indonesian_claims import units
from recast.indonesian_projection import match
from tools.p2_duel import EDGES, GROUPS
from tools.p2_duel_score import benchmark
from tools.p2_projection import replay


def _requirements(mapping, direction):
    """Return target -> (complete support, predicate support) relations.

    A clause with an anaphoric subject still needs the explicitly named
    predicate. A model pointing only to the antecedent cannot pass.
    """
    needs = defaultdict(set)
    anchors = defaultdict(set)
    for link in mapping.links:
        src,tgt = (link.left,link.right) if direction=="forward" else (link.right,link.left)
        role = link.relation[0]
        if role=="restricted":
            # Sampling window / size / outcome, and a separate exclusion statement.
            if (len(src),len(tgt))==(3,2):
                return {1:{3},2:{1,2}}, {1:{3},2:{1,2}}
            if (len(src),len(tgt))==(2,3):
                return {1:{1,2},2:{1,2},3:{1}}, {1:{1,2},2:{2},3:{1}}
            return None
        if role in {"child","only_records","records","outcome"}:
            # Earlier indices in this relation define the referent. The clause
            # stating the dependent predicate is the last one in this construction.
            targets = (tgt[-1],)
            evidence = {src[-1]}
        elif role in {"action","scope","status","transfer","delegate","parent","mode","cohort",
                      "subset","event","trend","finding","reported","observation"}:
            targets = tgt
            evidence = set(src)
        else:
            return None
        for n in targets:
            needs[n].update(src)
            anchors[n].update(evidence)
    return dict(needs),dict(anchors)


def retrieve(mapping,direction,p,h,answer):
    if answer["verdict"]!="supported" or not answer["checks"]:
        return None
    rules=_requirements(mapping,direction)
    if not rules:
        return None
    needed,anchors=rules
    source,target=units(p,split=False),units(h,split=False)
    if (set(needed)!=set(range(1,len(target)+1)) or
            set().union(*needed.values())!=set(range(1,len(source)+1))):
        return None
    selected=defaultdict(set)
    for check in answer["checks"]:
        n=check["sentence"]
        ids={int(item["id"][1:]) for item in check["evidence"]}
        if (check["verdict"]!="supported" or not ids or not ids<=needed[n] or not ids&anchors[n]
                or h[check["start"]:check["end"]]!=check["claim"]):
            return None
        for item in check["evidence"]:
            part=source[int(item["id"][1:])-1]
            if (part.start,part.end,part.text)!=(item["start"],item["end"],item["text"]):
                return None
        selected[n].update(ids)
    if set(selected)!=set(needed):
        return None
    extra=[]
    for n,required in needed.items():
        for idx in sorted(required-selected[n]):
            piece=source[idx-1]
            extra.append({"direction":direction,"target_sentence":n,"source_id":f"P{idx}",
                          "start":piece.start,"end":piece.end,"text":piece.text,
                          "provenance":"local_relation","relation":mapping.family})
    return extra


def complete(a,b,edge,projected):
    if projected["accept"]:
        return dict(accept=True,reason=projected["basis"],additional=[])
    held=dict(accept=False,reason=projected["basis"],additional=[])
    if edge["model"]!="supported" or edge["gate"]["screen"] in ("incomplete","accept"):
        return held
    # The first analysis has already checked the hard vetoes. One existing
    # route (a proven count chain) may itself need the earlier denominator.
    partial=projected["basis"]=="insufficient_links"
    count=(projected["basis"]=="incomplete_claim_evidence" and edge["gate"]["alignment"]=="linked_denominator")
    if not (partial or count):
        return held
    mapping=match(a,b)
    if (not mapping or (partial and mapping.family!=projected["alignment"]) or
            (count and mapping.family!="denominator")):
        return held
    trace=[]
    for d,p,h in (("forward",a,b),("reverse",b,a)):
        extra=retrieve(mapping,d,p,h,edge["answers"][d])
        if extra is None:
            return held
        trace.extend(extra)
    if not trace:
        return held
    return dict(accept=True,reason="linked_context",additional=trace)


def analyze(base,projection):
    if base["raw_sha256"]!=projection["raw_sha256"]:
        raise ValueError("Sumber pengukuran berbeda.")
    report={"scope":"post_hoc_retrieval","raw_sha256":base["raw_sha256"],"models":{}}
    for alias,run in base["models"].items():
        rows=[]
        before=projection["models"][alias]["rows"]
        for row,prior in zip(run["rows"],before,strict=True):
            if row["id"]!=prior["id"]:
                raise ValueError("Urutan laporan tidak sesuai.")
            item={k:row[k] for k in ("id","group","risk")}
            for k,(x,y) in EDGES.items():
                a,b=row["texts"][x],row["texts"][y]
                result=complete(a,b,row[k],prior[k])
                answers=row[k]["answers"]
                mirror=dict(row[k], answers={"forward":answers["reverse"],"reverse":answers["forward"]})
                if result["accept"]!=complete(b,a,mirror,prior[k])["accept"]:
                    raise ValueError("Pengambilan bukti tidak simetris.")
                if result["accept"] and (row[k]["model"]!="supported" or not projection["ceiling"][row["id"]][k]):
                    raise ValueError("Tidak ada bukti struktur atau dukungan independen.")
                item[k]=result
            rows.append(item)
        groups={}
        for g in GROUPS:
            subset=[r for r in rows if r["group"]==g]
            groups[g]=dict(n=len(subset),**{k:sum(r[k]["accept"] for r in subset) for k in EDGES},
                           recovered=[r["id"] for r in subset if r["equivalent"]["additional"]],
                           held=[r["id"] for r in subset if not r["equivalent"]["accept"]])
        report["models"][alias]={"rows":rows,"groups":groups}
    return report


def main():
    p=ArgumentParser()
    for k in ("raw","notebook","output"):
        p.add_argument(k,type=Path)
    args=p.parse_args()
    if args.output.resolve() in {args.raw.resolve(),args.notebook.resolve()}:
        raise ValueError("Jangan timpa berkas sumber.")
    score=benchmark(args.raw,args.notebook)
    out=analyze(score,replay(score))
    args.output.write_text(json.dumps(out,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    for alias,data in out["models"].items():
        print(alias,data["groups"])


if __name__=="__main__":
    main()
