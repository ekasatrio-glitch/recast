"""Colab CLI entry point. A fresh VM runs the diagnostic once with an enforced process cap."""
import hashlib
from pathlib import Path
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
import zipfile


def run(digest, balance, hourly, cap):
    root = Path("/content")
    if sys.platform != "linux" or not root.is_dir():
        raise RuntimeError("Khusus VM Colab.")
    if not 0 < cap <= min(3, balance) or not 0 < hourly <= 6:
        raise ValueError("Batas unit tidak sesuai.")
    raw, log, output = (root / name for name in ("p2-blind.zip", "p2-run.log", "p2-results.json"))
    if log.exists() or output.exists() or hashlib.sha256(raw.read_bytes()).hexdigest() != digest:
        raise ValueError("Perlu VM baru dan paket buta terverifikasi.")
    work = Path(tempfile.mkdtemp(prefix="probe-", dir=root))
    with zipfile.ZipFile(raw) as archive:
        files = archive.namelist()
        if (len(files) != len(set(files)) or archive.testzip() or
                any(not (work / name).resolve().is_relative_to(work) for name in files)):
            raise ValueError("Arsip tidak sah.")
        archive.extractall(work)
    command = [sys.executable, "-u", "-B", "-m", "tools.p2_l4_vm", digest, str(balance), str(hourly), str(cap)]
    deadline = time.monotonic() + int(3600 * cap / hourly)
    with log.open("xb") as stream:
        proc = subprocess.Popen(command, cwd=work, start_new_session=True, stdout=stream, stderr=subprocess.STDOUT)
    try:
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError("Batas inferensi tercapai.")
            try:
                result = proc.wait(timeout=min(20, left))
                break
            except subprocess.TimeoutExpired:
                lines = log.read_text(errors="replace").splitlines()
                events = [s for s in lines if re.match(r"^(?:READY|PAIRS|TEXTS|PREPARE|recast-)",s)]
                print("RECAST_STEP", int(left), events[-1][:105] if events else "PREPARE", flush=True)
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
        print("RECAST_LOG", hashlib.sha256(log.read_bytes()).hexdigest(), flush=True)
    if result:
        raise RuntimeError("Proses diagnostik gagal.")
    (work / ".runtime" / "experiment.json").rename(output)
    print("RECAST_RAW", hashlib.sha256(output.read_bytes()).hexdigest(), flush=True)
