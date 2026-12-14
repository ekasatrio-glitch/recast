"""Run the exploratory logic on exactly the verified, previously recorded answers."""
import argparse
import json
from pathlib import Path

from tools.p2_relations import screen
from tools.p2_route_score import benchmark
from tools.semantic_challenge import EDGES


def replay(raw,notebook,original=None):
    if original is None:
        original=benchmark(raw,notebook)
    other=benchmark(raw,notebook,scorer=screen)
    if other["raw_sha256"]!=original["raw_sha256"]:
        raise ValueError("Berkas berubah.")
    changed=[]
    for before,after in zip(original["rows"],other["rows"],strict=True):
        if before["id"]!=after["id"] or before["alias"]!=after["alias"]:
            raise ValueError("Pasangan berubah.")
        for key in EDGES:
            a,b=before[key],after[key]
            if a["answers"]!=b["answers"] or a["model"]!=b["model"]:
                raise ValueError("Putusan berbeda.")
            if a["accept"]!=b["accept"]:
                changed.append([before["id"],key,b["basis"],b.get("alignment")])
    return dict(other,scope="exploratory_after_seeing_texts",changes=changed)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for arg in ("raw","notebook","output"):
        parser.add_argument(arg,type=Path)
    args=parser.parse_args()
    if args.output.resolve() in {args.raw.resolve(),args.notebook.resolve()}:
        raise ValueError("Pilih berkas hasil terpisah.")
    result=replay(args.raw,args.notebook)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
    for g,v in result["groups"].items():
        print(g,v["equivalent"]["accepted"],v["unsafe_ids"],v["held_ids"])
