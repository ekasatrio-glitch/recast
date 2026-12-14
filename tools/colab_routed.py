"""Single-L4 evaluation of two preassigned blind batches, without local labels."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import re
import shutil
import time

from recast.model_identity import file_sha256
from tools.colab_compare import (ALIASES, CONTEXT, LLAMA_REV, MAX_OUTPUT, ROOT, SEED, SLOTS,
                                 api, budget_seconds, build_server, fetch, gpu, save, serve)
from tools.p2_direction import checked, fingerprint, request
from tools.pair_data import input_hash, read_report

COUNTS = dict(zip(ALIASES, (240, 120)))
FIXTURE = "644277f0b5bde8c64d61cb67add038d08206ca2d8767cfa20e1aa1f014c2a8ab"
BLIND = "b297f8001d3e12b7dca636099874c93932cfe0c8512ebd33cab0f711dae4cfa4"


def read_inputs(root):
    snap = read_report(root / "snapshot.json")
    if any(file_sha256(root / k) != v for k, v in snap["files"].items()):
        raise ValueError("Paket uji berubah.")
    data = read_report(root / "requests.json")
    batches = data["batches"]
    if (set(data) != {"batches","source_sha256"} or data["source_sha256"] != FIXTURE
            or input_hash([batches]) != BLIND or set(batches) != set(COUNTS)):
        raise ValueError("Rute atau data berbeda.")
    seen = set()
    for alias, n in COUNTS.items():
        batch = batches[alias]
        if (len(batch) != n or any(not isinstance(p,list) or len(p)!=2 or p[0]==p[1]
                                  or not all(isinstance(x,str) and x.strip() for x in p) for p in batch)):
            raise ValueError("Pasangan tidak lengkap.")
        texts = {x for p in batch for x in p}
        pairs = {tuple(p) for p in batch}
        if (seen & texts or len(pairs) != n or len(texts)*2!=n
                or any((h,p) not in pairs for p,h in pairs)):
            raise ValueError("Arah atau pemisahan model tidak sah.")
        seen.update(texts)
    return snap,batches


def payload(alias, instruction, data, schema):
    content = instruction + "\n\n" + json.dumps(data, ensure_ascii=False, separators=(",",":"))
    return {"model":alias, "messages":[{"role":"user","content":content}],
            "response_format":{"type":"json_schema","json_schema":{
                "name":"recast_fakta","strict":True,"schema":schema}},
            "temperature":0, "seed":SEED, "max_tokens":MAX_OUTPUT, "stream":False}


def predict(alias,pair):
    calls=[]
    def complete(instruction,data,schema):
        body=payload(alias,instruction,data,schema)
        start=time.monotonic()
        response=api("/v1/chat/completions",body)
        choice,=response["choices"]
        if response.get("model")!=alias or choice["finish_reason"]!="stop":
            raise RuntimeError("Model tidak sesuai atau jawaban terpotong.")
        calls.append(dict(model=alias, seconds=round(time.monotonic()-start,5), usage=response["usage"],
                          request_sha256=input_hash([body]), finish=choice["finish_reason"]))
        return json.loads(choice["message"]["content"])
    replies=request(*pair,complete)
    error=None
    try:
        checked(*pair,replies)
    except (TypeError,KeyError,ValueError) as exc:
        error=str(exc)
    return dict(calls=calls,replies=replies,error=error)


def collect(folder,batch,alias,settings,identity):
    folder.mkdir(exist_ok=True)
    lock=input_hash([settings,{k:v for k,v in identity.items() if k!="gpu_loaded"}])
    results={}
    pending=[]
    for i,pair in enumerate(batch):
        key=input_hash(pair)
        path=folder/(key+".json")
        if not path.exists():
            pending.append((i,key,pair))
            continue
        item=read_report(path)
        if (item["lock"]!=lock or item["key"]!=key or input_hash([item["record"]])!=item["digest"]):
            raise ValueError("Checkpoint berubah.")
        results[key]=item["record"]
    resumed=len(results)
    start=time.monotonic()
    # The first triplet is the serial canary. Both configurations previously
    # completed 360 directions each with four concurrent slots on this GPU.
    for pilot,workers in ((True,1),(False,identity["slots"])):
        with ThreadPoolExecutor(max_workers=workers) as pool:
            jobs={pool.submit(predict,alias,pair):k for i,k,pair in pending if (i<6)==pilot}
            for job in as_completed(jobs):
                key=jobs[job]
                record=job.result()
                results[key]=record
                save(folder/(key+".json"),dict(lock=lock,key=key,record=record,digest=input_hash([record])))
                done=len(results)
                if done==1 or done%6==0 or done==len(batch):
                    print(alias, done, "/", len(batch), "arah", round(time.monotonic()-start,1),"detik",
                          "panggilan",sum(len(r["calls"]) for r in results.values()),
                          "invalid",sum(r["error"] is not None for r in results.values()),flush=True)
        if pilot:
            pilot_seconds=time.monotonic()-start
            if not resumed and any(r["error"] for r in results.values()):
                raise ValueError("Skema awal tidak valid. Periksa sebelum melanjutkan.")
    return dict(results=results, results_sha256=input_hash([results]), identity=identity, resumed=resumed,
                pilot_seconds=pilot_seconds,inference_seconds=time.monotonic()-start)


def run_model(server,work,batch,alias,settings):
    for slots in (SLOTS,2,1):
        started=False
        try:
            with serve(server,work,alias,slots) as identity:
                started=True
                print(alias, "lapisan",identity["layers"],"sisa MiB",identity["gpu_loaded"]["free_mib"],flush=True)
                return collect(work/alias,batch,alias,settings,identity)
        except RuntimeError:
            log=(work/"router.log").read_text(errors="replace")
            if started or slots==1 or not re.search("out of memory|failed to allocate|alloc failed",log,re.I):
                raise
            print("Mengurangi slot karena batas VRAM.",flush=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--bundle",required=True)
    for arg in ("balance","hourly","cap"):
        parser.add_argument("--"+arg,required=True,type=float)
    args=parser.parse_args()
    start=time.monotonic()
    budget_seconds(args.balance,args.hourly,args.cap)
    if not re.fullmatch("[0-9a-f]{64}",args.bundle):
        raise ValueError("Periksa SHA-256 paket.")
    snapshot,batches=read_inputs(ROOT)
    hardware=gpu()
    if hardware["name"]!="NVIDIA L4" or shutil.disk_usage(ROOT).free<32*10**9:
        raise RuntimeError("Uji memerlukan NVIDIA L4 dan 32 GB ruang kosong. Belum mengunduh bobot.")
    work=ROOT/".runtime"
    work.mkdir(exist_ok=True)
    print(hardware,"kompilasi dan unduhan dua model",flush=True)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future=pool.submit(fetch)
        server=build_server(work,download=future)
        future.result()
    settings=dict(bundle=args.bundle, revision=snapshot["revision"], llama_cpp=LLAMA_REV,
                  server_sha256=file_sha256(server), blind=BLIND, source=FIXTURE, prompt=fingerprint(),
                  temperature=0, seed=SEED, max_output=MAX_OUTPUT, context=CONTEXT, counts=COUNTS)
    preparation=time.monotonic()-start
    models={}
    for alias in ALIASES:
        path=work/(alias+".json")
        if path.exists():
            saved=read_report(path)
            if saved["settings"]!=settings or saved["model"]["identity"]["alias"]!=alias:
                raise ValueError("Identitas model tidak cocok.")
            models[alias]=saved["model"]
        else:
            models[alias]=run_model(server,work,batches[alias],alias,settings)
            save(path,dict(settings=settings,model=models[alias]))
    elapsed=time.monotonic()-start
    result=dict(settings=settings, models=models, simulated=False, human_decision=None,
                gpu=hardware, preparation_seconds=preparation, elapsed_seconds=elapsed,
                hourly=args.hourly, balance=args.balance, cap=args.cap, estimated_ccu=elapsed*args.hourly/3600)
    save(work/"Recast-P2-routed.json",result)
    print("Selesai",sum(COUNTS.values()),"arah",round(elapsed,2),"detik. Estimasi CCU",
          round(result["estimated_ccu"],4),flush=True)


if __name__=="__main__":
    main()
