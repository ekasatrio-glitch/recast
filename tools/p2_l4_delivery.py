"""Recover the same sealed diagnostic after loss of a CLI connection. No cross-session inputs."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import time

from recast.model_identity import file_sha256
from tools.p2_l4_verify import ALIASES, LOCK, OUT, checked_plan
from tools.pair_data import read_report
from tools.p2_t4_package import package

FOLDER = OUT.parent / "t4_fact13_104b"
INSTALLER = Path(__file__).with_name("p2_t4_server.py")
WORKER = Path(__file__).with_name("p2_l4_capture.py")
START = """from pathlib import Path
import hashlib, subprocess, sys
p=Path('/content/p2_l4_capture.py')
if hashlib.sha256(p.read_bytes()).hexdigest()!=worker or hashlib.sha256(Path('/content/p2-blind.zip').read_bytes()).hexdigest()!=args[0]:
    raise ValueError('Sidik VM berbeda.')
if hashlib.sha256(Path('/content/p2_t4_server.py').read_bytes()).hexdigest()!=installer:
    raise ValueError('Sidik pemasang berbeda.')
with open('/content/worker.log','xb') as sink:
    proc=subprocess.Popen([sys.executable,'-u','-B',str(p),'supervise',*args],stdin=subprocess.DEVNULL,stdout=sink,stderr=subprocess.STDOUT,start_new_session=True)
print('RECAST_STARTED',proc.pid,flush=True)
"""


def bundle():
    manifest, _ = checked_plan()
    return dict(bundle=hashlib.sha256(package(OUT/"blind.zip")).hexdigest(), original_bundle=manifest["bundle"],
                platform="T4", server_installer=file_sha256(INSTALLER), packaging_sha256=file_sha256(Path(__file__).with_name("p2_t4_package.py")),
                launcher_sha256=file_sha256(Path(__file__).with_name("p2_t4_session.py")), worker=file_sha256(WORKER), cap=manifest["max_process_ccu"],
                manifest_sha256=LOCK, delivery_sha256=file_sha256(Path(__file__)), prior_responses_used=False)


def store(path, blob):
    tmp = path.with_suffix(".part")
    tmp.write_bytes(blob)
    tmp.replace(path)


def validate_copy(row, alias):
    n = row["count"]
    if (type(n) is not int or n not in range(0, (120 if alias == ALIASES[0] else 60)+1, 20)
            or row["file"] != f"copy-{alias}-{n}.json" or not re.fullmatch("[0-9a-f]{64}", row["sha"])):
        raise ValueError("Salinan tidak sesuai rute.")
    return row["file"]


def telemetry(c, name, folder, seconds):
    # Track VRAM and VM memory while compiling/loading and during CPU offload.
    code = """from pathlib import Path
import subprocess
m = next(line for line in Path('/proc/meminfo').read_text().splitlines() if line.startswith('MemAvailable:'))
v = subprocess.check_output(['nvidia-smi','--query-gpu=memory.free,utilization.gpu','--format=csv,noheader,nounits'],text=True).strip()
print('T4_SAMPLE', int(m.split()[1])//1024, *v.replace(',', ' ').split())
"""
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp)/"memory.py"
        file.write_text(code)
        output = c.command("exec","-s",name,"--timeout","30","-f",file,timeout=50)
    sample = re.search(r"(?m)^T4_SAMPLE (\d+) (\d+) (\d+)$",output)
    if sample:
        ram, free, util = map(int, sample.groups())
        with (folder/"memory.jsonl").open("a") as tr:
            tr.write(json.dumps(dict(seconds=seconds, ram_mib=ram, free_mib=free, gpu_pct=util))+"\n")


def receive(c, name, folder, record, duration):
    started = time.monotonic()
    end = started+duration+125
    copies, last = {}, None
    attempts, names = 0, set()
    sample_at = started+85
    with tempfile.TemporaryDirectory() as temporary:
        def get(filename, sha=None):
            path = Path(temporary)/filename
            path.unlink(missing_ok=True)
            c.command("download","-s",name,"/content/"+filename,path,timeout=60)
            if sha is None:
                return path
            return c._checked(path, sha)

        while time.monotonic() < end:
            try:
                names = set(c.command("ls","-s",name,"/content",timeout=45).splitlines())
                if not {"p2-run.log", "done.json"} & names and time.monotonic()-started > 90:
                    if "worker.log" in names:
                        store(folder/"worker.log", get("worker.log").read_bytes())
                    raise ValueError("VM tidak memulai pekerja.")
                if "p2-run.log" in names and "done.json" not in names:
                    log = get("p2-run.log").read_bytes()
                    store(folder/"progress.log", log)
                    events = [line for line in log.decode(errors="replace").splitlines()
                              if re.match(r"^(SERVER|RELEASE|READY|PAIRS|TEXTS|PREPARE|recast-|\[ *\d+%\])", line)]
                    if events and events[-1] != last:
                        last = events[-1]
                        print(last[:112],flush=True)
                if "done.json" in names:
                    done = read_report(get("done.json"))
                    if any(done[k] != record[k] for k in ("worker","bundle","server_installer")):
                        raise ValueError("Pekerja atau paket berbeda.")
                    for key, remote, local in (("raw_sha256","p2-results.json","raw.json"),
                                               ("run_log_sha256","p2-run.log","run.log")):
                        if key in done and key not in record:
                            try:
                                data = gzip.decompress(get(remote+".gz").read_bytes())
                                if hashlib.sha256(data).hexdigest() != done[key]:
                                    raise ValueError("Sidik berkas terkompresi berbeda.")
                            except c.Refused:
                                raise
                            except (RuntimeError, ValueError, OSError, EOFError):
                                data = get(remote, done[key])
                            store(folder/local, data)
                            record[key] = done[key]
                    store(folder/"receipt.json",json.dumps(done,indent=2).encode())
                    if done.get("success") is True and "raw_sha256" in record and "run_log_sha256" in record:
                        print("Sidik hasil dan log cocok.",flush=True)
                        return
                for alias in ALIASES:
                    stem = "directions-"+alias
                    if stem+".json" in names and alias not in copies:
                        item = read_report(get(stem+".json"))
                        n = item["count"]
                        if (type(n) is not int or not 0 < n <= 208 or item["file"] != f"{stem}-{n}.json"
                                or not re.fullmatch("[0-9a-f]{64}", item["sha"])):
                            raise ValueError("Sidik salinan arah salah.")
                        if item != copies.get(stem):
                            store(folder/(stem+".partial"), get(item["file"],item["sha"]))
                            copies[stem] = item
                            store(folder/"copies.json",json.dumps(copies,indent=2).encode())
                    if alias+".json" in names:
                        item = read_report(get(alias+".json"))
                        filename = validate_copy(item,alias)
                        if item != copies.get(alias):
                            store(folder/(alias+".partial"),get(filename,item["sha"]))
                            copies[alias] = item
                            store(folder/"copies.json",json.dumps(copies,indent=2).encode())
                            print("Salinan terverifikasi",alias,208,item["count"],flush=True)
                if "done.json" in names:
                    if "worker.log" in names:
                        store(folder/"worker.log", get("worker.log").read_bytes())
                    raise ValueError("Pekerja selesai tanpa hasil lengkap.")
                if time.monotonic() >= sample_at:
                    sample_at = time.monotonic()+145
                    try:
                        telemetry(c,name,folder,round(time.monotonic()-started))
                    except c.Refused:
                        raise
                    except (RuntimeError, subprocess.TimeoutExpired):
                        print("Sampel memori tidak tersedia.", flush=True)
                attempts = 0
                time.sleep(25)
            except c.Refused:
                raise
            except (RuntimeError, OSError, subprocess.TimeoutExpired) as err:
                attempts += 1
                print("Pengambilan tertunda",type(err).__name__,attempts,flush=True)
                if attempts >= 5 and (not c.sessions() or "done.json" in names):
                    raise
                time.sleep(15)
    raise TimeoutError("Jendela pengambilan habis.")


def run():
    from tools import p2_l4_plan as p
    from tools.p2_t4_session import run_t4
    c = p.launcher
    record = dict(bundle(), success=False)
    if p.git("status","--porcelain"):
        raise ValueError("Bekukan alat pengambilan terlebih dahulu.")
    record["revision"] = p.git("rev-parse","HEAD")
    FOLDER.mkdir(mode=0o700)
    store(FOLDER/"blind.zip", package(OUT/"blind.zip"))
    store(FOLDER/"manifest.json",json.dumps(record,indent=2).encode())
    start = time.monotonic()

    def work(name, active):
        print("T4",record["gpu"],record["free_mib"],active,flush=True)
        for src, remote in ((FOLDER/"blind.zip","p2-blind.zip"),(WORKER,WORKER.name),(INSTALLER,INSTALLER.name)):
            c.command("upload","-s",name,src,"/content/"+remote,timeout=120)
        args = [record["bundle"], str(active["balance"]),str(active["hourly"]),str(record["cap"])]
        code = f"installer={record['server_installer']!r}\nworker={record['worker']!r}\nargs={args!r}\n"+START
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp)/"launch.py"
            script.write_text(code)
            record["launch_sha256"] = file_sha256(script)
            try:
                reply = c.command("exec","-s",name,"--timeout","60","-f",script,timeout=90)
                if not re.search(r"(?m)^RECAST_STARTED [0-9]+$",reply):
                    raise ValueError("Tidak ada konfirmasi peluncuran.")
            except c.Refused:
                raise
            except (RuntimeError, subprocess.TimeoutExpired, ValueError):
                if "worker.log" not in c.command("ls","-s",name,"/content").splitlines():
                    raise
        print("Pekerja berjalan mandiri di VM.",flush=True)
        receive(c,name,FOLDER,record,int(3600*record["cap"]/max(1.0,active["hourly"])))

    with (FOLDER/"session.json").open("x") as file:
        try:
            run_t4(work,record)
            record["success"] = True
        except BaseException as err:
            record["error"] = type(err).__name__
            raise
        finally:
            record["wall_seconds"] = round(time.monotonic()-start,2)
            json.dump(record,file,indent=2)
            print(record,flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["check","run-t4"], default="check", nargs="?")
    if parser.parse_args().mode=="check":
        print(bundle())
    else:
        run()
