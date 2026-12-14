"""Final 27B panel on L4. Launch once, recover transport independently, never merge T4 27B votes."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import time

from recast.model_identity import file_sha256
from tools import p2_l4_delivery as delivery, p2_l4_verify as proof
from tools.p2_t4_series import LARGE, SMALL, tolerate_dns
from tools.p2_t4_subset import runner
from tools.pair_data import input_hash, read_report

FOLDER = proof.OUT.parent / "l4_27_final"
START = delivery.START


def payload():
    manifest, req = proof.checked_plan()
    spec = dict(texts=list(req["extraction"][LARGE]),pairs=list(map(input_hash,req["pairs"])))
    worker = runner(spec).decode()
    old = "        rc = proc.wait(timeout=max(0, end - time.monotonic()))"
    if worker.count(old) != 1:
        raise ValueError("Versi pengawas berbeda.")
    worker = worker.replace("    end = time.monotonic() + int(3600*cap/max(1.0,hourly))\n","")
    worker = worker.replace(old,'''        # No time limit while output is advancing. Guard against a stalled process.
        last, changed = None, time.monotonic()
        while True:
            try:
                rc = proc.wait(timeout=20)
                break
            except subprocess.TimeoutExpired:
                stamp = tuple(p.stat().st_mtime_ns if p.exists() else 0 for p in
                              (log, BASE/"directions-recast-sealion27.json", BASE/"recast-sealion27.json"))
                if stamp != last:
                    last, changed = stamp, time.monotonic()
                if time.monotonic() - changed > 1200:
                    raise TimeoutError("Tidak ada keluaran selama 20 menit.")''')
    worker = worker.replace("stop.wait(30)", "stop.wait(3)").replace("saved+6", "saved+1")
    worker = worker.replace("if len(state[\"extractions\"]) % 20 == 0:\n                snapshot()", "snapshot()")
    installer = delivery.INSTALLER.read_text().replace("T4","L4")
    compile(installer,"p2_t4_server.py","exec")
    compile(worker,"p2_l4_capture.py","exec")
    files = {"p2_l4_capture.py":worker.encode(), "p2_t4_server.py":installer.encode()}
    record = dict(bundle=manifest["bundle"], worker=hashlib.sha256(files["p2_l4_capture.py"]).hexdigest(),
                  server_installer=hashlib.sha256(files["p2_t4_server.py"]).hexdigest(), manifest_sha256=proof.LOCK,
                  selection=input_hash([spec]), prior_responses_used=False, platform="L4", cap=3.0,
                  cost_policy="preflight_reserve_only", no_progress_seconds=1200, directions=208,texts=60)
    return record,files


def validate_copy(row, alias):
    n = row["count"]
    if (alias!=LARGE or type(n) is not int or not 0 <= n <= 60 or row["file"]!=f"copy-{alias}-{n}.json"
            or not re.fullmatch("[0-9a-f]{64}",row["sha"])):
        raise ValueError("Salinan tidak sah.")
    return row["file"]


def monitor(c,name,folder,record):
    previous=delivery.validate_copy
    delivery.validate_copy=validate_copy
    try:
        while True:
            try:
                delivery.receive(c,name,folder,record,float("inf"))
                return
            except c.Refused:
                raise
            except (OSError, RuntimeError,subprocess.TimeoutExpired):
                if not any(hashlib.sha256(ep.encode()).hexdigest()==record["endpoint_sha256"] for ep in c.sessions()):
                    raise
                time.sleep(20)
    finally:
        delivery.validate_copy=previous


def run():
    from tools.p2_l4_plan import launcher as c, git
    if git("status","--porcelain"):
        raise ValueError("Bekukan kode lebih dahulu.")
    record, files = payload()
    record.update(revision=git("rev-parse","HEAD"),success=False)
    FOLDER.mkdir(mode=0o700)
    delivery.store(FOLDER/"manifest.json",json.dumps(record,indent=2).encode())
    original = c.command
    guarded = tolerate_dns(original,c.Refused)

    def cli(op,*args,**kwargs):
        if op=="exec" and kwargs.get("stdin"):
            with tempfile.TemporaryDirectory() as tmp:
                path=Path(tmp)/"preflight.py"
                path.write_text(kwargs.pop("stdin"))
                return guarded(op,*args,"-f",path,**kwargs)
        return guarded(op,*args,**kwargs)

    def work(name,active):
        (ep,)=c.sessions()
        record["endpoint_sha256"]=hashlib.sha256(ep.encode()).hexdigest()
        print("L4",record["gpu"],record["free_mib"],active,flush=True)
        with tempfile.TemporaryDirectory() as tmp:
            c.command("upload","-s",name,proof.OUT/"blind.zip","/content/p2-blind.zip",timeout=120)
            for filename,content in files.items():
                path=Path(tmp)/filename
                path.write_bytes(content)
                c.command("upload","-s",name,path,"/content/"+filename,timeout=120)
            args=[record["bundle"],str(active["balance"]),str(active["hourly"]),str(record["cap"])]
            path=Path(tmp)/"start.py"
            path.write_text(f"installer={record['server_installer']!r}\nworker={record['worker']!r}\nargs={args!r}\n"+START)
            record["launch_sha256"]=file_sha256(path)
            delivery.store(FOLDER/"active.json",json.dumps(record,indent=2).encode())
            try:
                reply=c.command("exec","-s",name,"--timeout","60","-f",path,timeout=90)
                if not re.search(r"(?m)^RECAST_STARTED [0-9]+$",reply):
                    raise RuntimeError("Respons peluncuran tidak lengkap.")
            except c.Refused:
                raise
            except (RuntimeError,subprocess.TimeoutExpired):
                if "worker.log" not in c.command("ls","-s",name,"/content").splitlines():
                    raise
        print("27B L4 208 arah + 60 teks, simpan setiap hasil.",flush=True)
        monitor(c,name,FOLDER,record)

    start=time.monotonic()
    with (FOLDER/"session.json").open("x") as file:
        c.command=cli
        try:
            c._run_l4(work,record)
            record["success"]=True
        except BaseException as exc:
            record["error"]=type(exc).__name__
            raise
        finally:
            c.command=original
            record["wall_seconds"]=round(time.monotonic()-start,2)
            json.dump(record,file,indent=2)
            print("Selesai", record["success"],record.get("after"),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=("check","run-l4"),default="check",nargs="?")
    if parser.parse_args().mode=="run-l4":
        run()
    else:
        print(payload()[0])
