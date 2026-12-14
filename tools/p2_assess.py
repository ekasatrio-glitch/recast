"""Evaluate a single pair on the local SEA-LION router. No publishing or training."""
import argparse
import json
import sys

from recast.llm import LocalModel, ModelError, ModelMismatch
from tools.colab_routed import payload
from tools.colab_setup import sealion_manifest
from tools.p2_direction import fingerprint
from tools.p2_routed import ROUTE
from tools.p2_composed import infer
from tools.pair_data import parse_jsonl


def assess(source,candidate,*,style="ringan"):
    if not all(isinstance(t,str) and t.strip() and len(t)<=1200 for t in (source,candidate)):
        raise ValueError("Isi dua teks, masing-masing paling banyak 1.200 karakter.")
    identity={}
    def factory(alias):
        pin=sealion_manifest(alias)
        model=LocalModel(alias)
        ident=model.medical_identity()
        if ident.get("model")!=alias or ident.get("weights_sha256")!=pin["sha256"]:
            raise ModelMismatch("Bobot SEA-LION tidak cocok. Periksa preset models-colab.ini dan berkas lokal.")
        identity.update(ident)
        def complete(prompt,data,schema):
            response=model.request("/v1/chat/completions",payload(alias,prompt,data,schema))
            if response.get("model")!=alias:
                raise ModelMismatch("Server tidak mengonfirmasi model yang dipilih.")
            choices=response.get("choices",[])
            if len(choices)!=1 or choices[0].get("finish_reason")!="stop":
                raise ModelError("Jawaban kosong atau terpotong.")
            return json.loads(choices[0]["message"]["content"])
        return complete
    result=infer(source,candidate,factory,style=style)
    return dict(result,identity=identity,prompt=fingerprint(),human_decision=None)


def main():
    parser=argparse.ArgumentParser(description="Uji P2 lokal untuk satu objek JSON berisi source dan candidate di stdin.")
    parser.add_argument("--style",choices=tuple(ROUTE),default="ringan")
    args=parser.parse_args()
    try:
        line=sys.stdin.buffer.read(16385)
        if len(line)>16384:
            raise ValueError("Masukan melebihi 16 KiB.")
        values=parse_jsonl(line)
        if len(values)!=1 or set(values[0])!={"source","candidate"}:
            raise ValueError("Gunakan satu baris JSON dengan source dan candidate.")
        result=assess(**values[0],style=args.style)
    except (ValueError,TypeError,KeyError,ModelError,OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2))


if __name__=="__main__":
    main()
