"""One detached L4 extraction job with resumable, SHA-checked transfers."""
from __future__ import annotations

from contextlib import contextmanager
import fcntl
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import tempfile
import time

from recast.model_identity import file_sha256
from tools.p2_l4_delivery import ALIASES, INSTALLER, START, store
from tools.p2_l4_plan import git, launcher as cli
from tools.p2_t4_series import tolerate_dns
from tools.pair_data import read_report

WORKER = Path(__file__).with_name("p2_v2_worker.py")
COUNTS = dict(zip(ALIASES, (120, 60), strict=True))
IO_ERRORS = (RuntimeError, OSError, subprocess.TimeoutExpired)


def _sha(data):
    return sha256(data).hexdigest()


def _save(path, obj):
    store(path, json.dumps(obj, indent=2, allow_nan=False).encode())


def payload(folder: Path):
    manifest = read_report(folder / "manifest.json")
    digest = file_sha256(folder / "blind.zip")
    if manifest["bundle"] != digest:
        raise ValueError("Sidik paket ekstraksi berbeda.")
    worker = WORKER.read_bytes()
    installer = INSTALLER.read_bytes().replace(b"T4", b"L4")
    files = {"p2_l4_capture.py": worker, "p2_t4_server.py": installer}
    for filename, content in files.items():
        compile(content, filename, "exec")
    return dict(bundle=digest, worker=_sha(worker), server_installer=_sha(installer),
                manifest_sha256=file_sha256(folder / "manifest.json"), revision=manifest["revision"],
                platform="L4", cap=3.0, cost_policy="preflight_reserve_only",
                prior_responses_used=False, no_progress_seconds=1200, text_counts=COUNTS), files


def _launch_code(record):
    active = record["active"]
    args = [record["bundle"], str(active["balance"]), str(active["hourly"]), str(record["cap"])]
    return (f"installer={record['server_installer']!r}\nworker={record['worker']!r}\n"
            f"args={args!r}\n" + START).encode()


@contextmanager
def _transport(folder):
    # Reuse the project's allocation, refusal, 503 and endpoint-specific cleanup
    # policies. A second local process must never release the current monitor's VM.
    with (folder / "manifest.json").open("rb") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        original = cli.command
        guarded = tolerate_dns(original, cli.Refused)

        def command(op, *args, **kwargs):
            if op == "exec" and kwargs.get("stdin"):
                with tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / "preflight.py"
                    path.write_text(kwargs.pop("stdin"))
                    return guarded(op, *args, "-f", path, **kwargs)
            return guarded(op, *args, **kwargs)

        cli.command = command
        try:
            yield
        finally:
            cli.command = original


def _owner(sessions, record):
    matches = [(ep, name) for ep, (name, device) in sessions.items()
               if _sha(ep.encode()) == record["endpoint_sha256"] and device == "L4"
               and re.fullmatch(r"recast-p2-[a-f0-9]{24}", name)
               and _sha(name.encode()) == record["alias_sha256"]]
    if len(matches) != 1:
        raise ValueError("Sesi asal tidak teridentifikasi. Tidak menyambung ke sesi lain.")
    return matches[0]


def _copy(get, alias, copies, folder):
    mark = read_report(get(alias + ".json"))
    count = mark["count"]
    if (type(count) is not int or not 1 <= count <= COUNTS[alias]
            or mark["file"] != f"copy-{alias}-{count}.json"
            or not re.fullmatch("[a-f0-9]{64}", mark["sha"])):
        raise ValueError("Penanda salinan ekstraksi tidak cocok.")
    if alias in copies:
        old = copies[alias]
        if count < old["count"] or (count == old["count"] and mark != old):
            raise ValueError("Salinan mundur atau berubah.")
        if mark == old and file_sha256(folder / (alias + ".partial")) == mark["sha"]:
            return
    data = cli._checked(get(mark["file"]), mark["sha"])
    store(folder / (alias + ".partial"), data)
    copies[alias] = mark
    _save(folder / "copies.json", copies)
    print("Salinan terverifikasi", alias, count, "/", COUNTS[alias], "teks", flush=True)


def _finish(get, names, folder, record, copies):
    done = read_report(get("done.json"))
    if any(done.get(k) != record[k] for k in ("worker", "bundle", "server_installer")):
        raise ValueError("Identitas pekerja tidak cocok.")
    for key, remote, local in (("run_log_sha256", "p2-run.log", "run.log"),
                               ("raw_sha256", "p2-results.json", "raw.json")):
        if key not in done:
            continue
        try:
            data = gzip.decompress(get(remote + ".gz").read_bytes()) if remote + ".gz" in names else None
        except (gzip.BadGzipFile, EOFError):
            data = None
        if data is None or _sha(data) != done[key]:
            data = cli._checked(get(remote), done[key])
        store(folder / local, data)
        record[key] = done[key]
    if done.get("success") is not True:
        if "worker.log" in names:
            store(folder / "worker.log", get("worker.log").read_bytes())
        _save(folder / "receipt.json", done)
        for alias in ALIASES:
            if alias + ".json" in names:
                _copy(get, alias, copies, folder)
        raise ValueError("Pekerja berhenti tanpa hasil lengkap. Periksa log.")
    if not all(k in done for k in ("run_log_sha256", "raw_sha256")):
        raise ValueError("Tanda terima tidak lengkap.")
    _save(folder / "receipt.json", done)
    print("Sidik hasil dan log cocok.", flush=True)


def _monitor(folder, record):
    """Retry transport only. No inference, job creation or total deadline here."""
    copies = read_report(folder / "copies.json") if (folder / "copies.json").exists() else {}
    last = None
    with tempfile.TemporaryDirectory() as tmp:
        def get(filename):
            path = Path(tmp) / filename
            path.unlink(missing_ok=True)
            cli.command("download", "-s", name, "/content/" + filename, path, timeout=90)
            return path

        while True:
            try:
                _, name = _owner(cli.sessions(), record)
                names = set(cli.command("ls", "-s", name, "/content", timeout=60).splitlines())
                if "done.json" in names:
                    _finish(get, names, folder, record, copies)
                    return
                if "p2-run.log" in names:
                    log = get("p2-run.log").read_bytes()
                    store(folder / "progress.log", log)
                    marks = [s for s in log.decode(errors="replace").splitlines()
                             if re.match(r"^(SERVER|READY|TEXTS|PREPARE|recast-)", s)]
                    if marks and marks[-1] != last:
                        last = marks[-1]
                        print(last[:120], flush=True)
                elif time.time() - record["launch_time"] > 180:
                    if "worker.log" in names:
                        store(folder / "worker.log", get("worker.log").read_bytes())
                    raise ValueError("Peluncuran tidak menghasilkan log pekerja.")
                for alias in ALIASES:
                    if alias + ".json" in names:
                        _copy(get, alias, copies, folder)
            except cli.Refused:
                raise
            except IO_ERRORS as exc:
                print("Transfer tertunda", type(exc).__name__, flush=True)
            time.sleep(18)


def _launch(name, active, folder, record, files):
    current = cli.sessions()
    ep = cli._owner({}, current, name)
    if not ep or current[ep][1] != "L4":
        raise ValueError("Sesi L4 asal tidak ditemukan.")
    record.update(endpoint_sha256=_sha(ep.encode()), alias_sha256=_sha(name.encode()))
    _owner(current, record)
    print(record["gpu"], record["free_mib"], "MiB bebas", active, flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        files = {**files, "p2-blind.zip": cli._checked(folder / "blind.zip", record["bundle"])}
        for filename, data in files.items():
            path = Path(tmp) / filename
            path.write_bytes(data)
            cli.command("upload", "-s", name, path, "/content/" + filename, timeout=180)
        script = Path(tmp) / "start.py"
        script.write_bytes(_launch_code(record))
        record.update(launch_sha256=file_sha256(script), launch_time=time.time())
        _save(folder / "active.json", record)
        try:
            response = cli.command("exec", "-s", name, "--timeout", "60", "-f", script, timeout=90)
            if not re.search(r"(?m)^RECAST_STARTED [0-9]+$", response):
                print("Menunggu bukti peluncuran di VM.", flush=True)
        except cli.Refused:
            raise
        except IO_ERRORS:
            # A lost CLI response is not evidence that the detached process failed.
            print("Memeriksa VM asal tanpa meluncurkan ulang.", flush=True)
    _monitor(folder, record)


def _record(folder, record, work):
    try:
        work()
        record["success"] = True
        return record
    except BaseException as exc:
        record["error"] = type(exc).__name__
        raise
    finally:
        record["wall_seconds"] = round(time.time() - record["start_time"], 2)
        _save(folder / "session.json", record)
        print("Selesai", record["success"], record.get("after"), flush=True)


def run(folder: Path, revision: str):
    with _transport(folder):
        if any((folder / p).exists() for p in ("session.json", "active.json", "receipt.json", "raw.json")):
            raise FileExistsError("Folder sudah pernah digunakan. Gunakan resume untuk sesi yang masih aktif.")
        expected, files = payload(folder)
        if revision != expected["revision"] or git("rev-parse", "HEAD") != revision or git("status", "--porcelain"):
            raise ValueError("Bekukan revisi dan paket sebelum peluncuran.")
        record = dict(expected, success=False, start_time=time.time())

        def work(name, active):
            _launch(name, active, folder, record, files)

        return _record(folder, record, lambda: cli._run_l4(work, record))


def resume(folder: Path):
    """Reattach after local interruption, never request a new VM or restart a worker."""
    with _transport(folder):
        record = read_report(folder / "active.json")
        expected, _ = payload(folder)
        if (record.get("success") is not False or any(record.get(k) != v for k, v in expected.items())
                or record["launch_sha256"] != _sha(_launch_code(record))):
            raise ValueError("Sesi atau paket asal berbeda.")
        ledger = folder / "session.json"
        if ledger.exists():
            previous = read_report(ledger)
            if (previous.get("success") is not False or previous.get("endpoint_sha256") != record["endpoint_sha256"]
                    or previous.get("after", {}).get("active") == 0 or previous.get("error") == "Refused"):
                raise ValueError("Sesi sudah berakhir atau akses ditolak.")
            _save(folder / ("interrupted-" + file_sha256(ledger)[:16] + ".json"), previous)
        ep, name = _owner(cli.sessions(), record)
        record["transfer_recovered"] = True

        def work():
            try:
                _monitor(folder, record)
            finally:
                cli._release({}, name, ep, record)

        return _record(folder, record, work)
