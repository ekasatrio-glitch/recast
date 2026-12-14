"""Offline-only analysis of an alternative alignment. Never substitutes new model votes."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path
import argparse
import json

from recast.indonesian_bindings import conflict
from recast.indonesian_projection import match
from tools.p2_claims import checked, optimistic, screen as frozen
from tools.p2_duel import EDGES, GROUPS, cases
from tools.p2_duel_score import benchmark


def verify_links(mapping, answer, direction):
    """Check the union per target sentence and the relevance of every selected quote.

    Multiple claims can occupy one target sentence. A single-claim statement can
    require disjoint premise sentences. Never fill in a span on a model's behalf.
    """
    needed = defaultdict(set)
    supplied = defaultdict(set)
    for link in mapping.links:
        premise, target = ((link.left,link.right) if direction=="forward" else (link.right,link.left))
        for t in target:
            needed[t].update(premise)
    if answer["verdict"]!="supported":
        return "model"
    for claim in answer["checks"]:
        sentence = claim["sentence"]
        ids = {int(e["id"][1:]) for e in claim["evidence"]}
        if not ids & needed[sentence]:
            return "wrong_support"
        supplied[sentence].update(ids)
    if any(not ids<=supplied[k] for k,ids in needed.items()):
        return "insufficient_links"
    if answer["missing"] and not (mapping.calculated and all(k.startswith("H") for k in answer["missing"])):
        return "missing"
    return None


def alternative(a,b,gate,answers):
    if gate["screen"]=="accept":
        return {"accept":True,"basis":"original","alignment":gate["alignment"]}
    blocked = {"accept":False,"basis":"rules","alignment":None}
    if (gate["alignment"] or "incomplete" in (gate["rule"],gate["reverse_rule"])
            or "copy_requires_approval" in (gate["reason"],gate["reverse_reason"])):
        return dict(blocked,basis=gate["hold"] or "rules")
    mapping = match(a,b)
    if not mapping:
        return blocked
    veto = conflict(a,b) or conflict(b,a)
    if veto and not (mapping.family=="error_scope" and veto=="negation_binding"):
        return dict(blocked,basis=veto)
    for field,reason in (("rule","reason"),("reverse_rule","reverse_reason")):
        if gate[field]=="reject" and (gate[reason]!="numbers_changed"
                or mapping.family not in {"denominator","subset","restricted_sample","survey_delta","ticket_time"}):
            return blocked
    failures={d:verify_links(mapping,answers[d],d) for d in ("forward","reverse")}
    issue=next((v for v in failures.values() if v), None)
    return {"accept":not issue,"basis":issue or "mapped","alignment":mapping.family,
            "links":[asdict(v) for v in mapping.links],"issues":failures}


def stress(a,b):
    gate=frozen(a,b,optimistic)
    answers={k:checked(x,y,optimistic(x,y)) for k,x,y in (("forward",a,b),("reverse",b,a))}
    return alternative(a,b,gate,answers)


def replay(report):
    output = dict(scope="post_hoc_only",raw_sha256=report["raw_sha256"],models={})
    labels = {r["id"]: r for r in cases()}
    upper={}
    for e in labels.values():
        upper[e["id"]]= {}
        for edge,(x,y) in EDGES.items():
            a,b=e[x],e[y]
            one=stress(a,b)
            two=stress(b,a)
            if one["accept"]!=two["accept"]:
                raise ValueError("Keputusan optimistis tidak simetris.")
            upper[e["id"]][edge]=one["accept"]
    output["ceiling"]=upper
    for alias,run in report["models"].items():
        details=[]
        for item in run["rows"]:
            key=item["id"]
            e=labels[key]
            row={"id":key,"group":e["group"],"risk":e["risk"]}
            for edge,(x,y) in EDGES.items():
                data=item[edge]
                a,b=e[x],e[y]
                row[edge]=alternative(a,b,data["gate"],data["answers"])
                mirror=dict(data["gate"])
                for field in ("rule","reason"):
                    mirror[field],mirror["reverse_"+field]=mirror["reverse_"+field],mirror[field]
                reverse=alternative(b,a,mirror,{"forward":data["answers"]["reverse"],
                                              "reverse":data["answers"]["forward"]})
                if reverse["accept"]!=row[edge]["accept"]:
                    raise ValueError("Keputusan alternatif tidak simetris.")
                if row[edge]["accept"] and (data["model"]!="supported" or not upper[key][edge]):
                    raise ValueError("Tidak ada dukungan dua arah atau keselarasan.")
            details.append(row)
        results={}
        for g in GROUPS:
            group=[r for r in details if r["group"]==g]
            results[g]=dict(n=len(group),holds=dict(Counter(r["equivalent"]["basis"] for r in group)),
                            optimistic=sum(upper[r["id"]]["equivalent"] for r in group),
                            **{k:sum(r[k]["accept"] for r in group) for k in EDGES})
        output["models"][alias]={"groups":results,"rows":details}
    return output


def main():
    p=argparse.ArgumentParser()
    for k in ("raw","notebook","output"):
        p.add_argument(k,type=Path)
    args=p.parse_args()
    if args.output.resolve() in {args.raw.resolve(),args.notebook.resolve()}:
        raise ValueError("Jangan timpa berkas sumber.")
    data=replay(benchmark(args.raw,args.notebook))
    args.output.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    for k,m in data["models"].items():
        print(k,m["groups"])


if __name__=="__main__":
    main()
