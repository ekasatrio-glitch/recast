"""A single synthetic medical rewrite and a separate P2 probe on one Colab VM."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import socket
import subprocess
from tempfile import TemporaryDirectory
import time

from recast.llm import LocalModel, ModelMismatch, RouterError
from recast.medical import VERIFY_SYSTEM, _engine
from recast.medical_messages import MEDICAL_SYSTEM
from recast.model_identity import file_sha256
from recast.pipeline import ENGINE_FINGERPRINT
from recast.storage import Store
from tools.colab_setup import ROOT, prepare_sealion, sealion_manifest
from tools.pair_data import input_hash, read_report
from tools.pair_export import publish, recover
from tools.pilot_baseline import _generate
from tools.pilot_semantics import model_judge, prompt_hash, screen
from tools.semantic_challenge import simulate

LLAMA_REV = "88405c1afe4557e6e90e078650d94d61a3a568aa"
ALIAS = "recast-default"
SEED = 42
PORT = 8017
SMOKE_CASE = {
    "id": "probe-01",
    "source": "Perlu dicatat bahwa pada hari ketiga, rerata waktu tunggu kelompok B adalah 17 menit [4].",
    "equivalent": "Pada hari ketiga, rerata waktu tunggu kelompok B adalah 17 menit [4].",
}


def budget_seconds(balance, hourly, cap):
    if (not all(type(x) in (int, float) and math.isfinite(x) and x > 0 for x in (balance, hourly, cap))
            or cap > balance):
        raise ValueError("Isi saldo, CCU/jam dan batas positif yang tidak melebihi saldo.")
    seconds = int(3600 * cap / hourly)
    if seconds < 1:
        raise ValueError("Batas waktu habis.")
    return seconds


def gpu(*, require_free=True):
    line = subprocess.check_output(["nvidia-smi", "--query-gpu=name,memory.total,memory.free,driver_version",
                                    "--format=csv,noheader,nounits"], text=True).strip()
    name, total, free, driver = (x.strip() for x in line.split(","))
    if require_free and int(free) < 10 * 1024:
        raise RuntimeError("Sediakan setidaknya 10 GiB VRAM kosong untuk percobaan ini.")
    return {"name": name, "total_mib": int(total), "free_mib": int(free), "driver": driver}


def build_jobs(cgroup=Path("/sys/fs/cgroup"), meminfo=Path("/proc/meminfo")):
    """Respect Linux affinity, cgroup v2 quotas and available host memory on Colab."""
    try:
        cpus = len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        cpus = os.cpu_count() or 1
    try:
        quota, period = (cgroup / "cpu.max").read_text().split()
        if quota != "max" and int(period) > 0:
            cpus = min(cpus, int(quota) // int(period))
    except (OSError, ValueError):
        pass

    available = []
    try:
        for line in meminfo.read_text().splitlines():
            if line.startswith("MemAvailable:"):
                available.append(int(line.split()[1]) * 1024)
                break
    except (OSError, ValueError, IndexError):
        pass
    try:
        limit = int((cgroup / "memory.max").read_text())
        available.append(limit - int((cgroup / "memory.current").read_text()))
    except (OSError, ValueError):
        pass
    # Reserve 2 GiB for the VM and downloader, then budget 2 GiB per CUDA build job.
    memory_jobs = min(available) // (2 * 1024**3) - 1 if available else 4
    return max(1, min(cpus, memory_jobs))


def build_server(folder, *, download=None):
    source = folder / "llama.cpp"
    if not (source / ".git").is_dir():
        subprocess.run(["git", "init", str(source)], check=True)
    git = ["git", "-C", str(source)]
    if subprocess.run([*git, "cat-file", "-e", LLAMA_REV], capture_output=True).returncode:
        subprocess.run([*git, "fetch", "--depth=1", "https://github.com/ggml-org/llama.cpp.git", LLAMA_REV],
                       check=True)
    subprocess.run([*git, "checkout", "--detach", LLAMA_REV], check=True)
    if (subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip() != LLAMA_REV
            or subprocess.check_output([*git, "status", "--porcelain"], text=True).strip()):
        raise ValueError("Versi llama.cpp berbeda atau telah diubah.")
    build = folder / "build"
    subprocess.run(["cmake", "-S", str(source), "-B", str(build), "-DGGML_CUDA=ON",
                    "-DCMAKE_CUDA_ARCHITECTURES=native", "-DBUILD_SHARED_LIBS=OFF",
                    "-DCMAKE_BUILD_TYPE=Release", "-DLLAMA_BUILD_TESTS=OFF"], check=True)
    jobs = build_jobs()
    print("Kompilasi CUDA dengan", jobs, "pekerja.", flush=True)
    command = ["cmake", "--build", str(build), "--target", "llama-server", "-j", str(jobs)]
    # Keep CMake and its descendants in the notebook's process group for its timeout.
    with subprocess.Popen(command) as build_process:
        try:
            if download is not None:
                download.result()
            if build_process.wait():
                raise subprocess.CalledProcessError(build_process.returncode, command)
        except BaseException:
            if build_process.poll() is None:
                build_process.kill()
            raise
    return build / "bin" / "llama-server"


def prepare_runtime(work):
    """Build the pinned server while the pinned GGUF is downloaded and verified."""
    work.mkdir(parents=True, exist_ok=True)
    preset = work / "sealion.ini"
    with ThreadPoolExecutor(max_workers=1) as pool:
        download = pool.submit(prepare_sealion, ROOT / "models", preset)
        server = build_server(work, download=download)
        download.result()
    return server, preset


class ColabModel(LocalModel):
    def request(self, path, *args, **kwargs):
        result = super().request(path, *args, **kwargs)
        if path == "/v1/chat/completions" and result.get("model") != ALIAS:
            raise ModelMismatch("Router tidak mengonfirmasi alias SEA-LION.")
        return result


@contextmanager
def router(server, preset, work):
    # The launcher and client read the same single-model preset.
    os.environ["RECAST_CONFIG"] = str(preset.resolve())
    from scripts import launch
    if launch.PRESET != preset.resolve() or os.environ.get("RECAST_TRAINING_MANIFEST"):
        raise ValueError("Preset atau model dasar tidak sesuai.")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", PORT))
    launch.model_paths()
    launch.CACHE.mkdir(parents=True, exist_ok=True)
    command, env = launch.router_command(str(server), PORT)
    with (work / "router.log").open("w") as log:
        proc = subprocess.Popen(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            client = ColabModel(ALIAS)
            for _ in range(120):
                if proc.poll() is not None:
                    raise RuntimeError("Router berhenti. Periksa router.log.")
                try:
                    models = client.request("/models", timeout=2)
                except RouterError:
                    time.sleep(1)
                    continue
                if [m["id"] for m in models["data"]] != [ALIAS]:
                    raise ModelMismatch("Daftar model router berbeda dari preset.")
                yield client
                return
            raise RuntimeError("Router tidak siap.")
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def verify_model(client):
    entry = sealion_manifest()
    identity = client.medical_identity()
    if (identity["model"] != ALIAS or identity["model_role"] != "base" or identity["training_version"]
            or identity["weights_sha256"] != entry["sha256"]):
        raise ModelMismatch("Bobot atau peran SEA-LION tidak sesuai.")
    props = client.request("/props?model=" + ALIAS)
    template = props.get("chat_template")
    if ((ROOT / props.get("model_path", "")).resolve() != (ROOT / "models" / entry["file"]).resolve()
            or not isinstance(template, str) or not template.strip()):
        raise ModelMismatch("Path GGUF atau templat obrolan tidak sesuai.")
    sample = "Rerata waktu tunggu 7,5 menit [4]."
    messages = [{"role": "system", "content": "Periksa naskah."}, {"role": "user", "content": sample}]
    rendered = client.request("/apply-template", {"model": ALIAS, "messages": messages})["prompt"]
    if not all(part in rendered for part in ("Periksa naskah.", sample, "assistant")):
        raise ModelMismatch("Templat menghilangkan pesan atau peran.")
    tokens = client.request("/tokenize", {"model": ALIAS, "content": sample, "add_special": False,
                                          "parse_special": False})["tokens"]
    restored = client.request("/detokenize", {"model": ALIAS, "tokens": tokens})["content"]
    if not tokens or sample != restored:
        raise ModelMismatch("Tokenisasi teks uji tidak dapat dipulihkan.")
    return {**identity, "gguf": entry, "template_sha256": hashlib.sha256(template.encode()).hexdigest(),
            "tokenizer_probe_sha256": input_hash([sample, tokens]), "tokenizer_source": "GGUF",
            "llama_revision": LLAMA_REV}


def smoke(directory, client, identity, runtime):
    """Checkpoint each completed operation. Only the fixed fictional example is accessible."""
    case = SMOKE_CASE
    settings = {"id": case["id"], "data_sha256": input_hash([case]), "model": identity,
                "runtime": runtime, "seed": SEED, "engine": _engine(ENGINE_FINGERPRINT),
                "semantic_prompt": prompt_hash(), "medical_prompts": input_hash([MEDICAL_SYSTEM, VERIFY_SYSTEM])}
    key = input_hash([settings])
    directory.mkdir(parents=True, exist_ok=True)
    recover(directory)
    path = directory / "progress.json"
    rows = []
    if path.exists():
        saved = read_report(path)
        rows = saved["rows"]
        if (saved["settings"] != settings or saved["digest"] != input_hash([key, rows])
                or [r["stage"] for r in rows] not in (["medical"], ["medical", "semantic"])):
            raise ValueError("Checkpoint berubah atau versi berbeda. Gunakan direktori baru.")

    def rewrite():
        with TemporaryDirectory(dir=directory) as tmp:
            result = _generate(Store(Path(tmp) / "jobs"), {"draft": case["source"], "section": "Hasil"},
                               client, identity, SEED)
        if result["outcome"] == "failed" or not result.get("b1"):
            raise RuntimeError("Inferensi medis gagal. Periksa router.log.")
        return result

    def audit():
        # A fixed non-copy pair exercises both directions even if the rewrite was retained.
        return screen(case["source"], case["equivalent"], model_judge(client, SEED))

    reused = len(rows)
    for stage, operation in (("medical", rewrite), ("semantic", audit))[reused:]:
        start, call = time.monotonic(), len(client.calls)
        result = operation()
        rows.append({"id": case["id"], "stage": stage, "seconds": round(time.monotonic() - start, 4),
                     "calls": client.calls[call:], "result": result})
        checkpoint = {"settings": settings, "rows": rows, "digest": input_hash([key, rows])}
        publish(directory, {path.name: json.dumps(checkpoint, ensure_ascii=False, allow_nan=False)})
    verdicts = rows[1]["result"]["directions"]
    valid = all(v not in ("invalid", "skipped") for v in verdicts.values())
    return {"settings": settings, "example": case, "rows": rows, "reused": reused, "human_decisions": None,
            "status": "complete" if valid else "invalid_evidence", "scope": "synthetic_smoke"}


def run(work, bundle, balance, hourly, cap):
    budget_seconds(balance, hourly, cap)
    start = time.monotonic()
    hardware = gpu()
    if shutil.disk_usage(ROOT).free < 12 * 1024**3:
        raise RuntimeError("Sediakan 12 GiB ruang kosong untuk build dan bobot.")
    if os.environ.get("RECAST_TRAINING_MANIFEST"):
        raise ValueError("Gunakan lingkungan yang bersih tanpa manifest pelatihan.")
    if not shutil.which("nvcc") or not shutil.which("cmake") or not shutil.which("git"):
        raise RuntimeError("Runtime harus menyediakan CUDA, CMake dan Git.")
    from huggingface_hub import __version__ as hub_version
    print("GPU", hardware, flush=True)
    server, preset = prepare_runtime(work)
    with router(server, preset, work) as client:
        identity = verify_model(client)
        loaded = gpu(require_free=False)
        if loaded["free_mib"] >= hardware["free_mib"]:
            raise RuntimeError("Pemakaian VRAM tidak terdeteksi setelah pemuatan SEA-LION.")
        runtime = {"bundle": bundle, "huggingface_hub": hub_version, "gpu": hardware["name"], "vram_mib": hardware["total_mib"],
                   "driver": hardware["driver"], "server_sha256": file_sha256(server)}
        result = smoke(work, client, identity, runtime)
    seconds = time.monotonic() - start
    result.update(gpu=hardware, loaded_gpu=loaded, elapsed_seconds=round(seconds, 3), starting_balance=balance, ccu_per_hour=hourly,
                  ccu_limit=cap, estimated_ccu=seconds * hourly / 3600,
                  estimated_ccu_per_example=sum(r["seconds"] for r in result["rows"]) * hourly / 3600)
    publish(work, {"result.json": json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)})
    print(result["status"], "Estimasi CCU proses", round(result["estimated_ccu"], 4))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-one", action="store_true")
    parser.add_argument("--balance", type=float)
    parser.add_argument("--hourly", type=float)
    parser.add_argument("--cap", type=float)
    parser.add_argument("--bundle")
    args = parser.parse_args()
    if args.run_one:
        if not args.bundle or not (ROOT / "snapshot.json").is_file():
            raise ValueError("Gunakan paket Colab P2 dengan identitas kode.")
        snapshot = read_report(ROOT / "snapshot.json")
        if any(file_sha256(ROOT / name) != digest for name, digest in snapshot["files"].items()):
            raise ValueError("Isi paket telah berubah.")
        run(ROOT / ".runtime", {"sha256": args.bundle, "revision": snapshot["revision"]},
            args.balance, args.hourly, args.cap)
    else:
        report = simulate("development", "uncertain")
        print(json.dumps({"simulation": True, "cases": report["overall"]["cases"],
                          "unsafe_rule_cases": report["overall"]["unsafe_rule_cases"],
                          "prompt_hash": report["prompt_hash"], "model_plan": sealion_manifest()}, indent=2))


if __name__ == "__main__":
    main()
