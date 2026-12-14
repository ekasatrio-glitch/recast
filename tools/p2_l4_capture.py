"""Short Colab invocation, detached watchdog and read-only copies of model outputs."""
from __future__ import annotations

import gzip
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
from threading import Lock, Event, Thread
import time
import zipfile

BASE = Path("/content")


def atomic(path, obj):
    blob = json.dumps(obj, allow_nan=False, ensure_ascii=False, separators=(",", ":")).encode()
    tmp = path.with_suffix(".part")
    tmp.write_bytes(blob)
    tmp.replace(path)
    return hashlib.sha256(blob).hexdigest()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def capture(vm, root):
    """Observe original return values without reissuing or editing a model request."""
    lock = Lock()
    original_collect, original_extract = vm.collect, vm.extract
    state = {}

    def snapshot():
        alias = state["alias"]
        count = len(state["extractions"])
        file = root / f"copy-{alias}-{count}.json"
        sha = atomic(file, state)
        atomic(root / f"{alias}.json", {"file": file.name, "sha": sha, "count": count})

    def collect(folder, pairs, alias, settings, identity):
        stop = Event()

        def preserve_directions():
            saved = 0
            while not stop.wait(30):
                paths = sorted(folder.glob("*.json"))
                if len(paths) < saved+6:
                    continue
                rows = {p.stem:json.loads(p.read_bytes()) for p in paths}
                saved = len(rows)
                file = root / f"directions-{alias}-{saved}.json"
                sha = atomic(file, dict(partial=True, alias=alias, identity=identity, settings=settings, rows=rows))
                atomic(root/f"directions-{alias}.json",dict(file=file.name, sha=sha, count=saved))

        observer = Thread(target=preserve_directions)
        observer.start()
        try:
            result = original_collect(folder, pairs, alias, settings, identity)
        finally:
            stop.set()
            observer.join()
        state.clear()
        state.update(alias=alias, settings=settings, model=result, extractions={}, partial=True)
        snapshot()
        return result

    def extract(body):
        result = original_extract(body)
        with lock:
            key = result["request_sha256"]
            if result["model"] != state["alias"] or key in state["extractions"]:
                raise ValueError("Respons berulang atau berbeda rute.")
            state["extractions"][key] = result
            if len(state["extractions"]) % 20 == 0:
                snapshot()
        return result

    vm.collect, vm.extract = collect, extract


def supervise(bundle, balance, hourly, cap):
    archive, log, output = (BASE / name for name in ("p2-blind.zip", "p2-run.log", "p2-results.json"))
    end = time.monotonic() + int(3600*cap/max(1.0,hourly))
    if not 0 < cap <= min(3, balance) or not 0 <= hourly <= 6 or digest(archive) != bundle:
        raise ValueError("Paket atau batas berbeda.")
    if any(x.exists() for x in (log, output, BASE/"done.json")):
        raise FileExistsError("VM sudah pernah digunakan.")
    work = Path(tempfile.mkdtemp(prefix="probe-", dir=BASE))
    with zipfile.ZipFile(archive) as z:
        if (len(z.namelist()) != len(set(z.namelist())) or z.testzip()
                or any(not (work/k).resolve().is_relative_to(work) for k in z.namelist())):
            raise ValueError("Paket tidak sah.")
        z.extractall(work)
    cmd = [sys.executable, "-u", "-B", str(Path(__file__).resolve()), "model", bundle,
           str(balance), str(hourly), str(cap)]
    with log.open("xb") as sink:
        proc = subprocess.Popen(cmd, cwd=work, start_new_session=True, stdin=subprocess.DEVNULL,
                                stdout=sink, stderr=subprocess.STDOUT)
    try:
        rc = proc.wait(timeout=max(0, end - time.monotonic()))
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
    if rc:
        raise RuntimeError(f"Worker exit {rc}")
    (work/".runtime"/"experiment.json").rename(output)
    return digest(output)


if __name__ == "__main__":
    if sys.platform != "linux" or not Path(__file__).resolve().is_relative_to(BASE):
        raise RuntimeError("Khusus VM Colab.")
    phase, bundle, *args = sys.argv[1:]
    if phase == "model":
        sys.path.insert(0, str(Path.cwd()))
        from tools import p2_l4_vm as vm
        from p2_t4_server import COMMIT, install
        if COMMIT != vm.LLAMA_REV:
            raise ValueError("Revisi server tidak sesuai.")
        vm.build_server = install
        capture(vm, BASE)
        vm.run(bundle, *map(float, args))
    elif phase == "supervise":
        receipt = dict(bundle=bundle, worker=digest(Path(__file__)), server_installer=digest(BASE/"p2_t4_server.py"), success=False)
        try:
            receipt["raw_sha256"] = supervise(bundle, *map(float, args))
            receipt["success"] = True
        except BaseException as error:
            receipt["error"] = type(error).__name__
            raise
        finally:
            if (BASE/"p2-run.log").exists():
                receipt["run_log_sha256"] = digest(BASE/"p2-run.log")
            for name in ("p2-results.json", "p2-run.log"):
                if (BASE/name).is_file():
                    (BASE/(name+".gz")).write_bytes(gzip.compress((BASE/name).read_bytes(), mtime=0))
            atomic(BASE/"done.json", receipt)
    else:
        raise ValueError("Fase tidak sah.")
