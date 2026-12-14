"""Standalone Colab L4 worker for 180 independent fact extractions, with a stall guard."""
from __future__ import annotations

from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from functools import partial
import gzip
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import zipfile

BASE = Path("/content")
COUNTS = {"recast-default": 120, "recast-sealion27": 60}
LAYERS = {"recast-default": ["33", "33"], "recast-sealion27": ["63", "63"]}
STALL_SECONDS = 1200


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def atomic(path, data):
    blob = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
    tmp = path.with_suffix(".part")
    tmp.write_bytes(blob)
    tmp.replace(path)
    return hashlib.sha256(blob).hexdigest()


def read_inputs(vm):
    root = vm.ROOT.resolve()
    snap = vm.read_report(root / "snapshot.json")
    if not re.fullmatch("[a-f0-9]{40}", snap["revision"]) or "requests.json" not in snap["files"]:
        raise ValueError("Identitas paket tidak sah.")
    for name, sha in snap["files"].items():
        path = (root / name).resolve()
        if not path.is_relative_to(root) or vm.file_sha256(path) != sha:
            raise ValueError("Sidik paket berbeda.")
    plan = vm.read_report(root / "requests.json")
    batches = plan["extraction"]
    if (set(plan) != {"extraction", "prompt"} or not re.fullmatch("[a-f0-9]{64}", plan["prompt"])
            or {k: len(v) for k, v in batches.items()} != COUNTS or tuple(COUNTS) != vm.ALIASES):
        raise ValueError("Jumlah teks atau model berbeda.")
    seen = set()
    for alias, requests in batches.items():
        for key, body in requests.items():
            if (key in seen or not re.fullmatch("[a-f0-9]{64}", key) or body["model"] != alias
                    or body["seed"] != vm.SEED or body["temperature"] != 0 or body["stream"] is not False
                    or len(body["messages"]) != 1 or body["messages"][0]["role"] != "user"
                    or body["max_tokens"] != vm.MAX_OUTPUT or body["response_format"]["type"] != "json_schema"
                    or body["response_format"]["json_schema"]["strict"] is not True):
                raise ValueError("Permintaan tidak sesuai.")
            seen.add(key)
    return snap, plan


def cold_start(api):
    """Allow the larger GGUF additional time to load. Only repeat health probes."""
    def call(endpoint, *args, **kwargs):
        if endpoint == "/health":
            for _ in range(3):
                try:
                    status = api(endpoint, *args, **kwargs)
                    if status.get("status") == "ok":
                        return status
                except (OSError, RuntimeError, http.client.HTTPException):
                    pass
                time.sleep(1)
        return api(endpoint, *args, **kwargs)
    return call


def batch(vm, server, work, alias, requests, settings):
    outputs, copies = {}, {}
    todo = iter(requests)
    with vm.serve(server, work, alias, 4) as identity:
        if (identity["alias"] != alias or identity["slots"] != 4 or identity["layers"] != LAYERS[alias]
                or identity["gpu_loaded"]["name"] != "NVIDIA L4"):
            raise RuntimeError("Model belum sepenuhnya berada di L4.")
        print("READY", alias, identity["layers"], 4, flush=True)
        # Bounded work in flight. On failure, preserve successful peers without
        # resubmitting any request or sending the remainder of the batch.
        with ThreadPoolExecutor(max_workers=4) as pool:
            jobs = {}
            error = None
            while True:
                while error is None and len(jobs) < 4:
                    key = next(todo, None)
                    if key is None:
                        break
                    jobs[pool.submit(vm.extract, requests[key])] = key
                if not jobs:
                    break
                for future in wait(jobs, return_when=FIRST_COMPLETED).done:
                    key = jobs.pop(future)
                    if future.exception() is not None:
                        error = future.exception()
                        continue
                    reply = future.result()
                    sha = reply["request_sha256"]
                    if sha != vm.input_hash([requests[key]]) or reply["model"] != alias or sha in copies:
                        raise ValueError("Sidik respons tidak sesuai.")
                    outputs[key] = copies[sha] = reply
                    n = len(outputs)
                    path = BASE / f"copy-{alias}-{n}.json"
                    stamp = atomic(path, dict(partial=True, alias=alias, settings=settings,
                                              model=dict(identity=identity), extractions=copies))
                    atomic(BASE / f"{alias}.json", dict(count=n, file=path.name, sha=stamp))
                    if n == 1 or n % 5 == 0 or n == len(requests):
                        print("TEXTS", alias, n, "/", len(requests), flush=True)
            if error is not None:
                raise error
    return dict(identity=identity, extractions=outputs, extractions_sha256=vm.input_hash([outputs]))


def run(bundle, balance, hourly, cap):
    if sys.platform != "linux" or not Path.cwd().resolve().is_relative_to(BASE):
        raise RuntimeError("Khusus VM Colab.")
    sys.path.insert(0, str(Path.cwd()))
    from tools import colab_compare, p2_l4_vm as vm
    from p2_t4_server import COMMIT, install
    if vm.ROOT != Path.cwd() or vm.LLAMA_REV != COMMIT or digest(BASE / "p2-blind.zip") != bundle:
        raise ValueError("Paket atau revisi server berbeda.")
    vm.budget_seconds(balance, hourly, cap)  # Check the reserve, no elapsed-time cutoff.
    snap, plan = read_inputs(vm)
    hardware = vm.gpu()
    if hardware["name"] != "NVIDIA L4" or hardware["free_mib"] < 18000 or shutil.disk_usage(vm.ROOT).free < 32*10**9:
        raise RuntimeError("L4, VRAM atau ruang disk tidak memenuhi syarat.")
    work = vm.ROOT / ".runtime"
    work.mkdir()
    start = time.monotonic()
    print("PREPARE", hardware, flush=True)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(vm.fetch)
        server = install(work)
        future.result()
    settings = dict(bundle=bundle, revision=snap["revision"], llama_cpp=vm.LLAMA_REV,
                    server_sha256=vm.file_sha256(server), blind=vm.input_hash([plan]), prompt=plan["prompt"],
                    seed=vm.SEED, temperature=0, context=vm.CONTEXT, max_output=vm.MAX_OUTPUT)
    # Process-local wrappers. Neither changes inference bodies or retries generation.
    vm.api = partial(vm.api, timeout=600)
    colab_compare.api = cold_start(colab_compare.api)
    prep = time.monotonic() - start
    models = {a: batch(vm, server, work, a, plan["extraction"][a], settings) for a in vm.ALIASES}
    elapsed = time.monotonic() - start
    vm.save(work / "experiment.json", dict(diagnostic_only=True, simulated=False, human_decision=None,
            gpu=hardware, settings=settings, models=models, balance=balance, hourly=hourly, cap=cap,
            preparation_seconds=prep, elapsed_seconds=elapsed, estimated_ccu=elapsed * hourly / 3600))


def watch(proc, markers):
    last = None
    changed = time.monotonic()
    while True:
        try:
            return proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            stamp = tuple(p.stat().st_mtime_ns if p.exists() else 0 for p in markers)
            now = time.monotonic()
            if stamp != last:
                last, changed = stamp, now
            elif now - changed >= STALL_SECONDS:
                raise TimeoutError("Tidak ada kemajuan selama 20 menit.")


def supervise(bundle, balance, hourly, cap):
    if sys.platform != "linux" or not Path(__file__).resolve().is_relative_to(BASE):
        raise RuntimeError("Khusus VM Colab.")
    archive, log, output = (BASE / name for name in ("p2-blind.zip", "p2-run.log", "p2-results.json"))
    if not 0 < cap <= min(3, balance) or not 0 < hourly <= 6 or digest(archive) != bundle:
        raise ValueError("Paket, biaya atau saldo berbeda.")
    markers = [log, *(BASE / f"{a}.json" for a in COUNTS)]
    if any(p.exists() for p in [*markers, output, BASE / "done.json"]):
        raise FileExistsError("VM sudah digunakan.")
    work = Path(tempfile.mkdtemp(prefix="facts-", dir=BASE))
    with zipfile.ZipFile(archive) as z:
        if (len(z.namelist()) != len(set(z.namelist())) or z.testzip()
                or any(not (work / k).resolve().is_relative_to(work) for k in z.namelist())):
            raise ValueError("Paket tidak sah.")
        z.extractall(work)
    cmd = [sys.executable, "-u", "-B", str(Path(__file__).resolve()), "model", bundle,
           str(balance), str(hourly), str(cap)]
    with log.open("xb") as sink:
        proc = subprocess.Popen(cmd, cwd=work, start_new_session=True, stdin=subprocess.DEVNULL,
                                stdout=sink, stderr=subprocess.STDOUT)
    try:
        rc = watch(proc, markers)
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
    (work / ".runtime" / "experiment.json").rename(output)
    return digest(output)


if __name__ == "__main__":
    if sys.platform != "linux" or not Path(__file__).resolve().is_relative_to(BASE):
        raise RuntimeError("Khusus VM Colab.")
    phase, bundle, *args = sys.argv[1:]
    if phase == "model":
        run(bundle, *map(float, args))
    elif phase == "supervise":
        receipt = dict(bundle=bundle, worker=digest(Path(__file__)),
                       server_installer=digest(BASE / "p2_t4_server.py"), success=False)
        try:
            receipt["raw_sha256"] = supervise(bundle, *map(float, args))
            receipt["success"] = True
        except BaseException as exc:
            receipt["error"] = type(exc).__name__
            raise
        finally:
            for name in ("p2-results.json", "p2-run.log"):
                path = BASE / name
                if path.is_file():
                    if name == "p2-run.log":
                        receipt["run_log_sha256"] = digest(path)
                    (BASE / (name + ".gz")).write_bytes(gzip.compress(path.read_bytes(), mtime=0))
            atomic(BASE / "done.json", receipt)
    else:
        raise ValueError("Fase tidak sah.")
