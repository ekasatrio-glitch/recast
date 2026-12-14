"""Blind, deterministic checks of both orientations. No answer key on the VM."""
from __future__ import annotations

from tools.p2_claims import optimistic
from tools.p2_composed import screen
from tools.p2_direction import converted
from tools.pair_data import input_hash


def evaluate(batch, replies=None):
    def judge(a,b):
        return converted(a,b,replies[input_hash([a,b])])
    answer=judge if replies is not None else optimistic
    decisions={}
    for a,b in batch:
        key=input_hash([a,b])
        if key in decisions or a==b:
            raise ValueError("Duplikasi pasangan.")
        row=screen(a,b,answer)
        decisions[key]=[row["status"],row["basis"],row["model"]]
    return decisions


def run(data):
    out={}
    for name,test in data.items():
        decisions=evaluate(test["pairs"],test.get("replies"))
        out[name]=dict(n=len(decisions),digest=input_hash([decisions]))
        print("Regresi",name,len(decisions),"arah",out[name]["digest"],flush=True)
    return out


def fresh(batches,models):
    out={}
    for alias,batch in batches.items():
        raw=models[alias]["results"]
        replies={k:r["replies"] for k,r in raw.items()}
        results=evaluate(batch,replies)
        out[alias]=dict(n=len(results),digest=input_hash([results]))
    return out
