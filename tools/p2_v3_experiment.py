"""Freeze, run, recover and replay the extraction v3 diagnostic on one L4."""
import argparse
from collections import Counter
from hashlib import sha256
import io
import math
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from tools import p2_extraction_v3 as ex, p2_v3_runtime as runtime, p2_v3_score as audit
from tools import p2_v2_experiment as base
from tools.p2_l4_plan import git, ROOT, HERE
from tools.p2_l4_verify import check_copies, check_receipt
from tools.p2_l4_report import save_or_check
from tools.pair_data import read_report, input_hash
from tools.p2_routed import DEFAULT, FREE
from tools.colab_routed import payload
from tools.colab_compare import SEED, MAX_OUTPUT, CONTEXT, LLAMA_REV, ALIASES
from recast.model_identity import file_sha256

FOLDER = HERE/"l4_links_v3"
TAG = "recast-p2-links-v3"
PINS = ("tools/p2_extraction_v3.py", "tools/p2_v3_runtime.py", "tools/p2_v3_score.py",
        "tools/p2_v3_experiment.py", "tests/fixtures/p2_cross36.jsonl", "tests/test_p2_cross36.py",
        "tests/test_p2_extraction_v3.py","tests/test_p2_v3_runtime.py","docs/P2_LINKS_V3.md")
require = audit.require


def plan():
    probes, _, prior = audit.groups()
    shared = [row["text"] for row in probes]
    batches = {}
    for alias, texts in ((DEFAULT,prior+shared),(FREE,shared)):
        batch = {audit.input_id(t):payload(alias,ex.PROMPT,*ex.contract(t)) for t in texts}
        require(len(batch)==runtime.COUNTS[alias],"Jumlah permintaan berbeda.")
        batches[alias] = dict(sorted(batch.items()))
    require(all(dict(batches[DEFAULT][k],model=FREE)==v for k,v in batches[FREE].items()),
            "Masukan kedua model tidak sama.")
    return dict(extraction=batches,prompt=ex.fingerprint())


def pack(requests, revision):
    # Replace the v2 data and inventory. No fixture, key, label or old reply is uploaded.
    with ZipFile(base.FOLDER/"blind.zip") as z:
        files = {k:z.read(k) for k in z.namelist() if k not in ("snapshot.json","requests.json")}
    files["requests.json"] = base.encode(requests)
    files["snapshot.json"] = base.encode(dict(revision=revision,files={k:sha256(b).hexdigest() for k,b in files.items()}))
    buf = io.BytesIO()
    with ZipFile(buf,"w") as z:
        for name,b in sorted(files.items()):
            z.writestr(ZipInfo(name),b,compress_type=ZIP_DEFLATED)
    with ZipFile(io.BytesIO(buf.getvalue())) as z, tempfile.TemporaryDirectory() as tmp:
        z.extractall(tmp)
        stub = SimpleNamespace(ROOT=Path(tmp), file_sha256=file_sha256, read_report=read_report,
                               ALIASES=ALIASES, SEED=SEED, MAX_OUTPUT=MAX_OUTPUT)
        require(runtime.read_inputs(stub)[1]==requests, "Pembacaan paket VM berbeda.")
    return buf.getvalue()


def build():
    base.check(base.FOLDER, base.build())
    rev=git("rev-parse","refs/tags/"+TAG+"^{commit}")
    for path in PINS:
        blob=subprocess.check_output(["git","show",rev+":"+path],cwd=ROOT)
        require(blob==(ROOT/path).read_bytes(), "Berkas berbeda "+path)
    local=audit.controls()
    requests=plan()
    blob=pack(requests,rev)
    manifest=dict(revision=rev,bundle=sha256(blob).hexdigest(),blind=input_hash([requests]),
                  worker=sha256(runtime.worker_bytes()).hexdigest(), text_counts=runtime.COUNTS,
                  platform="L4",layers=runtime.LAYERS,controls_sha256=input_hash([local]),
                  files={name:file_sha256(ROOT/name) for name in PINS},prompt=ex.fingerprint(),
                  prior_score=audit.OLD_SCORE,shared=36,repeated_8b=120,diagnostic_only=True,
                  automatic_release=False,training_approval=None)
    return manifest,requests,blob,local


def report(folder, built):
    requests=base.check(folder,built)
    ledger=read_report(folder/"session.json")
    expected,_=runtime.payload(folder)
    require(expected["worker"]==built[0]["worker"],"Pekerja tidak sama.")
    check_receipt(ledger,read_report(folder/"receipt.json"),expected,runtime.START)
    for path,k in (("run.log","run_log_sha256"),("raw.json","raw_sha256")):
        require(file_sha256(folder/path)==ledger[k],"Sidik hasil atau log berbeda.")
    lines=(folder/"run.log").read_text(errors="replace").splitlines()
    server=base.server
    require(f"SERVER {server.TAG} {server.COMMIT} L4" in lines and
            f"RELEASE {server.ARTIFACT} {server.HASH}" in lines and
            all(x==f"RELEASE cudart-{server.ARTIFACT} {server.CUDA_HASH}" for x in lines if x.startswith("RELEASE cudart-")),
            "Server salah.")
    raw=read_report(folder/"raw.json")
    check_copies(folder,raw)
    hw=raw["gpu"]
    require(hw["name"]==ledger["gpu"]=="NVIDIA L4" and hw["total_mib"]==ledger["total_mib"]
            and 18000<=hw["free_mib"]<=hw["total_mib"] and set(raw["models"])==set(ALIASES)
            and raw["diagnostic_only"] is True and raw["simulated"] is False and raw["human_decision"] is None
            and raw["balance"]==ledger["active"]["balance"] and raw["cap"]==ledger["cap"]
            and 0<raw["hourly"]==ledger["active"]["hourly"]<=6
            and 0<raw["preparation_seconds"]<=raw["elapsed_seconds"]<=ledger["wall_seconds"]
            and math.isclose(raw["estimated_ccu"],raw["elapsed_seconds"]*raw["hourly"]/3600),"Sesi tidak sah.")
    config=dict(bundle=ledger["bundle"],revision=ledger["revision"],llama_cpp=LLAMA_REV,
                server_sha256=base.fragments._SERVER,blind=input_hash([requests]),prompt=ex.fingerprint(),
                seed=SEED,temperature=0,context=CONTEXT,max_output=MAX_OUTPUT)
    require(raw["settings"]==config,"Konfigurasi berbeda.")
    answers={a:base.verify_panel(a,raw["models"][a],hw,requests["extraction"][a],lines) for a in ALIASES}
    result=audit.score(answers)
    result["runtime"]=dict(config, layers=runtime.LAYERS, gpu=hw["name"], raw_sha256=ledger["raw_sha256"],
                           log_sha256=ledger["run_log_sha256"],manifest_sha256=ledger["manifest_sha256"],
                           finishes={a:dict(Counter(v["finish"] for v in m["extractions"].values()))
                                     for a,m in raw["models"].items()})
    save_or_check(folder/"score.json",result)
    for alias,p in result["shared"].items():
        print(alias,{g:s["correct"] for g,s in p["groups"].items()},p["groups"]["cross"])
    print("8B",result["regression_8b"]["v3"]["repeats"])
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=("control","prepare","check","run-l4","resume","report"))
    parser.add_argument("--folder",type=Path,default=FOLDER)
    args=parser.parse_args()
    if args.mode=="control":
        print(audit.controls())
    else:
        package=build()
        if args.mode=="prepare":
            base.prepare(args.folder,package)
        else:
            base.check(args.folder,package)
            if args.mode=="run-l4":
                runtime.run(args.folder,package[0]["revision"])
            elif args.mode=="resume":
                runtime.resume(args.folder)
            if args.mode in ("run-l4","resume","report"):
                report(args.folder,package)
            else:
                print(package[0]["bundle"], package[0]["text_counts"])
