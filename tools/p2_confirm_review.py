"""Independent offline human review for fictional confirmation pairs only.

No decision from this module is a training approval. The sealed case roles,
model replies and scores never appear in the reviewer-facing HTML.
"""
from __future__ import annotations

import argparse
import base64
from collections import Counter
import hashlib
import hmac
import json
from pathlib import Path
import re
import secrets
import unicodedata

from tools.p2_confirmation import OUT, SOURCE, LOCK, EDGES, dataset, digest, canonical, checked_file
from tools.pair_data import read_report

REVIEW=OUT/"round9_review"
SEED=REVIEW/"private_shuffle.txt"
FORM=Path(__file__).with_name("p2_confirm_form.html")
LABELS=("same","different","unclear")
VERSION="recast-p2-confirm-review-v1"


def rows():
    if digest(SOURCE.read_bytes())!=read_report(LOCK)["source"]:
        raise ValueError("Data tidak sesuai dengan daftar terkunci.")
    return dataset()


def pack(data,seed,slot,only=None):
    """Distribute the three comparisons of a case across separate sections."""
    if slot not in ("1","2","3") or (slot=="3")!=(only is not None):
        raise ValueError("Nomor paket tidak sah.")
    def key(s):
        return hmac.new(seed,(slot+"|"+s).encode(),hashlib.sha256).hexdigest()

    blocks=[[] for _ in EDGES]
    for r in data:
        k=r["id"]
        for b,edge in enumerate(sorted(EDGES,key=lambda v:key("edge|"+k+v))):
            if only is not None and (k,edge) not in only:
                continue
            p,q=EDGES[edge]
            token=key("pair|"+k+edge)[:24]
            if int(key("orientation|"+token),16)%2:
                p,q=q,p
            item={"token":token,"left":r[p],"right":r[q]}
            blocks[b].append((item,(k,edge)))
    order=[]
    last={}
    for block in blocks:
        if not block:
            continue
        for attempt in range(1000):
            seq=sorted(block,key=lambda e:key(f'order|{attempt}|'+e[0]["token"]))
            if only is not None or all(len(order)+i-last.get(pair[0],-1000)>=20
                                       for i,(_,pair) in enumerate(seq)):
                break
        else:
            raise ValueError("Pengacakan tidak memenuhi jarak minimum.")
        for item,pair in seq:
            last[pair[0]]=len(order)
            order.append((item,pair))
    items=[v[0] for v in order]
    lookup={item["token"]:pair for item,pair in order}
    if not items or len(lookup)!=len(items) or (only is not None and set(lookup.values())!=set(only)):
        raise ValueError("Paket kosong atau tidak lengkap.")
    stamp=canonical([VERSION,slot,items])
    return {"packet":slot,"batch":stamp,"items":items},lookup


def render(packet):
    page=FORM.read_text()
    payload=json.dumps(packet,ensure_ascii=True,separators=(",",":"))
    payload=payload.replace("<",r"\u003c").replace(">",r"\u003e").replace("&",r"\u0026")
    js=page.split("<script>")[1].split("</script>")[0]
    pin=base64.b64encode(hashlib.sha256(js.encode()).digest()).decode()
    return page.replace("@digest@",pin).replace("@items@",payload)


def prepare():
    data=rows()
    REVIEW.mkdir(exist_ok=True)
    if not SEED.exists():
        checked_file(SEED,secrets.token_hex(32).encode())
    seed=bytes.fromhex(SEED.read_text())
    for slot in ("1","2"):
        packet,_=pack(data,seed,slot)
        checked_file(REVIEW/f"telaah-{slot}.html",render(packet).encode())
        print("Paket",slot,len(packet["items"]),"pasang teks")


def decode(record,packet,lookup):
    if (not isinstance(record,dict) or set(record)!={"packet","batch","reviewer","answers","final"}
            or record["final"] is not True or packet["packet"]!=record["packet"]
            or record["batch"]!=packet["batch"] or not isinstance(record["reviewer"],str)
            or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{1,31}",record["reviewer"])
            or not isinstance(record["answers"],list) or len(record["answers"])!=len(lookup)):
        raise ValueError("Berkas belum lengkap atau identitas paket tidak cocok.")
    name=unicodedata.normalize("NFKC",record["reviewer"]).casefold()
    result={}
    for line in record["answers"]:
        if (not isinstance(line,dict) or set(line)!={"token","choice","note"}
                or not isinstance(line["token"],str) or line["token"] not in lookup
                or line["choice"] not in LABELS or not isinstance(line["note"],str)
                or len(line["note"])>600 or (line["choice"]!="same" and not line["note"].strip())):
            raise ValueError("Putusan, alasan atau kode pasangan tidak sah.")
        key=lookup[line["token"]]
        if key in result:
            raise ValueError("Kode berulang.")
        result[key]=line["choice"]
    return name,result


def conflicts(answers):
    if len({name for name,_ in answers})!=len(answers):
        raise ValueError("Kode penelaah harus berbeda.")
    first,second=(v for _,v in answers[:2])
    if first.keys()!=second.keys():
        raise ValueError("Daftar perbandingan tidak cocok.")
    return {k for k,v in first.items() if v!=second[k] or v=="unclear"}


def consolidate(data,answers):
    contested=conflicts(answers)
    if len(answers) not in (2,3) or (len(answers)==3 and set(answers[2][1])!=contested):
        raise ValueError("Periksa paket penengah.")
    counts=Counter()
    records=[]
    undecided=[]
    differences=[]
    for e in data:
        votes={}
        for edge in EDGES:
            key=e["id"],edge
            label=answers[0][1][key]
            if key in contested:
                label=answers[2][1][key] if len(answers)==3 else "unclear"
            votes[edge]=label
            counts[label]+=1
            if label=="unclear":
                undecided.append(key)
            elif (label=="same")!=(edge=="equivalent"):
                differences.append(key)
        records.append({"id":e["id"],"decisions":votes})
    # Two equivalences imply the third. Keep inconsistent ratings open.
    inconsistent=[r["id"] for r in records if list(r["decisions"].values()).count("same")==2
                  and "different" in r["decisions"].values()]
    return dict(complete=not (undecided or inconsistent),reviewers=len(answers),disputed=len(contested),
                unresolved=undecided,inconsistent=inconsistent,counts=dict(counts),label_differences=differences,
                training_approval=None,records=records)


def combine(paths):
    data=rows()
    seed=bytes.fromhex(SEED.read_text())
    decoded=[]
    for i,p in enumerate(paths,1):
        packet,lookup=pack(data,seed,str(i),conflicts(decoded) if i==3 else None)
        decoded.append(decode(read_report(p),packet,lookup))
    disputed=conflicts(decoded)
    if disputed and len(paths)==2:
        third,_=pack(data,seed,"3",disputed)
        checked_file(REVIEW/"telaah-3.html",render(third).encode())
    result=consolidate(data,decoded)
    result["source"]=digest(SOURCE.read_bytes())
    result["responses"]=[digest(p.read_bytes()) for p in paths]
    out=REVIEW/("rekap-"+canonical(result["responses"])[:12]+".json")
    checked_file(out,(json.dumps(result,ensure_ascii=False,indent=2)+"\n").encode())
    print(out)
    print("Perselisihan atau keraguan",len(disputed),"Selesai",result["complete"])


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=("prepare","combine"))
    parser.add_argument("answers",nargs="*",type=Path)
    args=parser.parse_args()
    if args.mode=="prepare" and not args.answers:
        prepare()
    elif args.mode=="combine" and len(args.answers) in (2,3):
        combine(args.answers)
    else:
        parser.error("Gunakan prepare tanpa jawaban atau combine dengan dua atau tiga berkas jawaban.")
