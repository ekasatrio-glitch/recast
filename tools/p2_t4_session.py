"""Bounded, T4-only Colab session. Preflight never loads model weights."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import secrets
import tempfile
import time

from tools.p2_l4_plan import launcher as c


PREFLIGHT = """import json, shutil, subprocess
from pathlib import Path

gpu, total, free = subprocess.check_output(
    ["nvidia-smi", "--query-gpu=name,memory.total,memory.free",
     "--format=csv,noheader,nounits"], text=True).strip().split(",")
available = next(int(l.split()[1]) * 1024 for l in Path("/proc/meminfo").read_text().splitlines()
                 if l.startswith("MemAvailable:"))
# Controllers may be mounted at the namespace root or under the process path.
root = Path("/sys/fs/cgroup")
limits = []
for entry in Path("/proc/self/cgroup").read_text().splitlines():
    _, controllers, group = entry.split(":", 2)
    if not controllers:
        bases, maximum, used = (root,), "memory.max", "memory.current"
    elif "memory" in controllers.split(","):
        bases, maximum, used = (root/"memory", root), "memory.limit_in_bytes", "memory.usage_in_bytes"
    else:
        continue
    for base in bases:
        here = (base/group.lstrip("/")).resolve()
        if not here.is_relative_to(base):
            here = base
        while here.is_relative_to(base):
            if (here/maximum).is_file():
                value = (here/maximum).read_text().strip()
                if value != "max":
                    limits.append(int(value)-int((here/used).read_text()))
            here = here.parent

report = dict(gpu=gpu.strip(), total_mib=int(total), free_mib=int(free),
              disk_free_bytes=shutil.disk_usage("/content").free,
              ram_free_mib=min([available, *limits]) // (1024**2))
print("RECAST_T4", json.dumps(report), flush=True)
"""


def _preflight(name, record):
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / "preflight.py"
        script.write_text(PREFLIGHT, encoding="utf-8")
        text = c.command("exec", "-s", name, "--timeout", "90", "-f", script, timeout=120)
    lines = [line.removeprefix("RECAST_T4 ") for line in text.splitlines() if line.startswith("RECAST_T4 ")]
    if len(lines) != 1:
        raise ValueError("Keluaran pemeriksaan T4 tidak lengkap.")
    hardware = json.loads(lines[0])
    numbers = {"total_mib", "free_mib", "disk_free_bytes", "ram_free_mib"}
    if set(hardware) != numbers | {"gpu"} or any(type(hardware[k]) is not int for k in numbers):
        raise ValueError("Metadata T4 tidak sah.")
    record.update(hardware)
    print("Pemeriksaan VM", hardware, flush=True)
    if (hardware["gpu"] not in ("Tesla T4", "NVIDIA T4")
            or not 14000 <= hardware["free_mib"] <= hardware["total_mib"]
            or hardware["disk_free_bytes"] < 32 * 10**9 or hardware["ram_free_mib"] < 8192):
        raise RuntimeError("GPU, VRAM, RAM atau ruang disk tidak sesuai untuk tahap T4.")


def run_t4(work, record):
    """Invoke work(name, active) only after validation. Always attempt owned endpoint release."""
    cap = record["cap"]
    if type(cap) not in (int, float) or not 0 < cap <= 3:
        raise ValueError("Batas unit proses T4 tidak sah.")
    for attempt in range(2):
        status = c.command("status")
        before, state = c.sessions(), c.usage()
        record.update(before=state, attempts=attempt + 1)
        print("Sebelum permintaan T4", state, flush=True)
        if ("[colab] No active sessions." not in status.splitlines() or before or state["active"]
                or state["hourly"] or not state["balance"] >= cap):
            raise RuntimeError("Periksa saldo atau sesi aktif sebelum meminta T4.")
        name = "recast-t4-" + secrets.token_hex(12)
        endpoint = failure = None
        try:
            c.command("new", "-s", name, "--gpu", "T4", timeout=200)
        except c.Refused:
            raise
        except BaseException as error:
            try:
                c._release(before, name, None, record)
            except Exception as cleanup:
                record["cleanup_error"] = type(cleanup).__name__
                c._note(error, "Pelepasan belum terverifikasi. Periksa sesi Colab.")
                raise error from cleanup
            if not isinstance(error, c.Capacity):
                raise
            if attempt or "endpoint_sha256" in record:
                raise c.Capacity("HTTP 503 saat alokasi T4. Tidak ada alokasi tambahan.") from None
            record["first_503"] = {k: record.pop(k) for k in ("before", "after", "remaining_endpoints")}
            print("HTTP 503. Menunggu 180 detik sebelum percobaan T4 terakhir.", flush=True)
            time.sleep(180)
            continue

        try:
            current = c.sessions()
            endpoint = c._owner(before, current, name)
            if not endpoint or len(current) != 1 or current[endpoint] != (name, "T4"):
                raise RuntimeError("Identitas endpoint T4 tidak sesuai.")
            record["endpoint_sha256"] = hashlib.sha256(endpoint.encode()).hexdigest()
            _preflight(name, record)
            active = c.usage()
            if not active["active"] and not active["hourly"]:
                time.sleep(10)
                active = c.usage()
            record["active"] = active
            print("Pemakaian T4", active, flush=True)
            if not (active["balance"] >= cap and active["active"] == 1 and 0 <= active["hourly"] <= 6):
                raise RuntimeError("Saldo, tarif atau jumlah sesi T4 tidak sesuai.")
            if c.sessions() != current:
                raise RuntimeError("Sesi berubah sebelum pemuatan model.")
            return work(name, active)
        except BaseException as error:
            failure = error
            raise
        finally:
            try:
                c._release(before, name, endpoint, record)
                print("Setelah pelepasan T4", record["after"], flush=True)
            except Exception as cleanup:
                record["cleanup_error"] = type(cleanup).__name__
                if failure is None:
                    raise
                c._note(failure, "Pelepasan belum terverifikasi. Periksa sesi Colab.")
