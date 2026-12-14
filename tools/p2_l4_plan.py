"""Local coordinator. One L4, two fixed models, two probes sets and independent H extractions."""
from __future__ import annotations

import argparse
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT.parent / "filter_auto"
sys.path.insert(0, str(HERE))
import round13_colab as launcher
import round13_probe as probe
from recast.model_identity import file_sha256
from tools import p2_direction, p2_extraction, p2_l4_vm
from tools.colab_compare import ALIASES
from tools.colab_routed import payload
from tools.p2_routed import ROUTE
from tools.pair_data import input_hash, load, read_report

OUT = HERE / "l4_fact13"
FIX = ROOT/"tests/fixtures"
H = FIX/"p2_scoped60.jsonl"
EXT = FIX/"p2_probe_extension.jsonl"
WORKER = ROOT/"tools/p2_l4_worker.py"
BASE = HERE/"round13_development.json"
TAG = "recast-p2-safety-13"
CAP = 3.0


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode().strip()


def frozen():
    manifest = read_report(BASE)
    if input_hash([manifest["files"]]) != manifest["content_sha256"] or len(manifest["files"]) != 103:
        raise ValueError("Paket pengembangan berbeda.")
    commit = git("rev-parse", "--verify", f"refs/tags/{TAG}^{{commit}}")
    for name, expected in manifest["files"].items():
        path = ROOT.parent/name
        if not path.resolve().is_relative_to(ROOT.parent) or file_sha256(path) != expected:
            raise ValueError("Sidik berubah: " + name)
        if name.startswith("repo/"):
            blob = subprocess.check_output(["git","show",commit+":"+name[5:]],cwd=ROOT)
            if probe.digest(blob) != expected:
                raise ValueError("Tag berbeda: " + name)
    return commit


def request_plan(extension=True):
    pairs = probe.directions()
    if extension:
        if file_sha256(EXT) != "d8e2700c5a08df1ef13fb3119932378b965daf092ca1ab36ef86b9a3ef3ec555":
            raise ValueError("Probe tambahan berubah.")
        for r in load(EXT):
            a,b = r["source"], r["candidate"]
            pairs.extend(([a,b],[b,a]))
    batches = {alias:{} for alias in ALIASES}
    for row in load(H):
        alias = ROUTE[row["group"]]
        for k in ("source","equivalent","changed"):
            text = row[k]
            data,schema = p2_extraction.contract(text)
            batches[alias][input_hash([text])] = payload(alias,p2_extraction.PROMPT,data,schema)
    return dict(pairs=sorted(pairs,key=input_hash),
                extraction={k:dict(sorted(v.items())) for k,v in batches.items()},
                prompt=p2_direction.fingerprint(), extraction_prompt=p2_extraction.fingerprint())


def build(extension=True):
    tag = frozen()
    original, base = probe.build()
    plan = request_plan(extension)
    with zipfile.ZipFile(io.BytesIO(original)) as z:
        files = {k:z.read(k) for k in z.namelist() if k not in ("snapshot.json","requests.json","tools/colab_probe.py")}
    files["tools/p2_l4_vm.py"] = (ROOT/"tools/p2_l4_vm.py").read_bytes()
    files["requests.json"] = json.dumps(plan,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()
    snapshot = dict(revision=base["revision"], files={k:probe.digest(v) for k,v in files.items()})
    files["snapshot.json"] = probe.encode(snapshot)
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as z:
        for key, val in sorted(files.items()):
            z.writestr(zipfile.ZipInfo(key), val, compress_type=zipfile.ZIP_DEFLATED)
    blob = archive.getvalue()
    local = [BASE, HERE/"round13_colab.py", HERE/"round13_probe.py", WORKER, Path(__file__),
             ROOT/"tools/p2_l4_score.py",ROOT/"tools/p2_l4_vm.py",ROOT/"docs/P2_SAFETY_13.md", H, probe.FIXTURE]
    if extension:
        local.append(EXT)
    manifest = dict(safety_commit=tag, revision=base["revision"], bundle=probe.digest(blob),
                    files={str(k.relative_to(ROOT.parent)):file_sha256(k) for k in local},
                    prompt=plan["prompt"], extraction_prompt=plan["extraction_prompt"], blind=input_hash([plan]),
                    probe_pairs=len(plan["pairs"])//2, directions_per_model=len(plan["pairs"]),
                    text_counts={k:len(v) for k,v in plan["extraction"].items()}, extension=extension,
                    diagnostic_only=True, automatic_training=False, max_process_ccu=CAP, resumed_allowed=False,
                    close_if=dict(minimum_free_matches=10, free_denominator=20, max_c_matches=0,max_asymmetric=0))
    return blob, manifest


def _stream(name, code, seconds):
    # Stream only progress markers. Never forward raw CLI output or credentials.
    env = {**os.environ, "COLAB_CLI_ASSIGN_RETRIES":"0"}
    with tempfile.TemporaryFile() as sink:
        with subprocess.Popen([*launcher.CLI,"exec","-s",name,"--timeout","200"],stdin=subprocess.PIPE,
                              stdout=sink,stderr=subprocess.STDOUT,env=env) as proc:
            proc.stdin.write(code.encode())
            proc.stdin.close()
            stop = time.monotonic()+seconds+240
            pos = 0
            try:
                while proc.poll() is None:
                    if time.monotonic() >= stop:
                        raise TimeoutError("Proses Colab melewati batas dinding.")
                    chunk = os.pread(sink.fileno(), 65536, pos)
                    for line in chunk.splitlines(keepends=True):
                        if not line.endswith(b"\n"):
                            break
                        if line.startswith(b"RECAST_STEP "):
                            print(line.decode(errors="replace").strip()[:140],flush=True)
                        pos += len(line)
                    time.sleep(3)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
            sink.seek(0)
            output = sink.read().decode(errors="replace")
            if proc.returncode:
                raise launcher.WorkerFailure(output)
            return output


def run(folder=OUT):
    manifest = read_report(folder/"manifest.json")
    blob, expected = build(manifest["extension"])
    if manifest != expected or (folder/"blind.zip").read_bytes() != blob:
        raise ValueError("Kode, rencana atau paket tidak cocok.")
    worker = launcher._checked(WORKER,manifest["files"]["repo/tools/p2_l4_worker.py"]).decode()
    record = dict(success=False, bundle=manifest["bundle"], worker=file_sha256(WORKER), cap=CAP)
    log,raw = folder/"run.log",folder/"raw.json"
    if any(p.exists() or p.is_symlink() for p in (log,raw,folder/"session.json")):
        raise FileExistsError("Sesi eksperimen sudah tercatat.")

    def work(name,active):
        print("L4",record["gpu"],record["free_mib"],active,flush=True)
        with tempfile.TemporaryDirectory() as temp:
            src = Path(temp)/"p2-blind.zip"
            src.write_bytes(blob)
            launcher.command("upload","-s",name,src,"/content/p2-blind.zip",timeout=180)
        args = (manifest["bundle"],active["balance"],active["hourly"],CAP)
        try:
            output = _stream(name,worker+f"\nrun{args!r}\n",int(3600*CAP/active["hourly"]))
        except launcher.WorkerFailure as err:
            try:
                record["run_log_sha256"] = launcher._retrieve(name,"p2-run.log",log,err.output)
            except Exception:
                print("Log VM gagal diverifikasi.",flush=True)
            raise
        record["run_log_sha256"] = launcher._retrieve(name,"p2-run.log",log,output)
        record["raw_sha256"] = launcher._retrieve(name,"p2-results.json",raw,output)
        print("Log dan hasil sesuai SHA-256 VM.",flush=True)

    start = time.monotonic()
    with (folder/"session.json").open("x") as dest:
        try:
            launcher._run_l4(work,record)
            record["success"] = True
        except BaseException as exc:
            record["error"] = type(exc).__name__
            raise
        finally:
            record["wall_seconds"] = round(time.monotonic()-start,2)
            json.dump(record,dest,indent=2)
            print(record,flush=True)


def prepare(extension=True,folder=OUT):
    if git("status","--porcelain"):
        raise ValueError("Bekukan kode eksperimen di Git dahulu.")
    blob, manifest = build(extension)
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            z.extractall(tmp)
        subprocess.run([sys.executable,"-I","-B","-c",
                        "import os,sys;sys.path.insert(0,os.getcwd());from tools.p2_l4_vm import ROOT,read_inputs;read_inputs(ROOT)"],
                       cwd=tmp,check=True)
    folder.mkdir(mode=0o700)
    probe.write(folder/"blind.zip",blob)
    probe.write(folder/"manifest.json",probe.encode(manifest))
    print("Dikunci", manifest["revision"], manifest["bundle"], manifest["probe_pairs"],manifest["text_counts"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode",choices=("check","prepare","run-l4"),default="check",nargs="?")
    parser.add_argument("--claude-only",action="store_true")
    args = parser.parse_args()
    if args.mode == "run-l4":
        run()
    elif args.mode == "prepare":
        prepare(not args.claude_only)
    else:
        blob, lock = build(not args.claude_only)
        print(len(blob),lock["probe_pairs"],lock["text_counts"],lock["extraction_prompt"])
