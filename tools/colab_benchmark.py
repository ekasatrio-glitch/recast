"""Colab worker for the fixed P2 benchmark. Input contains no class labels."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import shutil
import time

from recast.llm import Cancelled, ModelError, ModelMismatch, RouterError
from recast.model_identity import file_sha256
from tools.colab_setup import ROOT
from tools.colab_smoke import ALIAS, SEED, ColabModel, budget_seconds, gpu, router, verify_model
from tools.pair_data import input_hash, read_report
from tools.pair_export import publish, recover
from tools.pilot_semantics import model_judge, prompt_hash

SLOTS = 4
COUNT = 240
# SHA-256 of the synthetic triplets, before stripping the local answer key.
CORPUS = "714d24aac27a7ec7a48651a4b371d0eddfdf8ed76b5f592070058923024c0c5f"
BLIND_HASH = "f0f23bafb7423f1b7e39e645d5c11829c0f969a1ad403f52917c8e72c1fda9bd"


TRANSFER = "5097be6f54f895f676247db253fef3ed6efad09ccc5ce36c44d4afb11e207561"
TRANSFER_HASH = "2b88dbc94a711c71799c77485bdd066955942ca9f402a306c2da2cec2600452b"
COMBINED = input_hash([CORPUS, TRANSFER])
BROAD = "9ab40585b94ddc7283037338baf38d0c4250036da9051fd06b407f8d72c06c06"
BROAD_HASH = "4cffaec13bf47fbc6ab9c012bd1408b66ec5555c09fbacd3c6e377f73af30fa6"
EXTENDED = input_hash([CORPUS, TRANSFER, BROAD])


def specification(transfer, *, broad=False):
    if broad:
        return EXTENDED, BROAD_HASH, COUNT + 72 + 96, "synthetic_p2_52_plus_16"
    if transfer:
        return COMBINED, TRANSFER_HASH, COUNT + 72, "synthetic_p2_40_plus_12"
    return CORPUS, BLIND_HASH, COUNT, "synthetic_p2_40"


def read_inputs(root):
    snapshot = read_report(root / "snapshot.json")
    if any(file_sha256(root / name) != digest for name, digest in snapshot["files"].items()):
        raise ValueError("Isi paket telah berubah.")
    plan = read_report(root / "requests.json")
    pairs = plan["pairs"]
    source, target, size, _ = specification(plan["source_sha256"] == COMBINED,
                                             broad=plan["source_sha256"] == EXTENDED)
    if (set(plan) != {"source_sha256", "pairs"} or plan["source_sha256"] != source
            or len(pairs) != size or input_hash(pairs) != target
            or any(not isinstance(p, list) or len(p) != 2 or p[0] == p[1]
                   or not all(isinstance(x, str) and x.strip() for x in p) for p in pairs)
            or len({input_hash(p) for p in pairs}) != size or pairs != sorted(pairs, key=input_hash)):
        raise ValueError("Paket permintaan P2 tidak sah.")
    return snapshot, pairs


def concurrent_preset(original):
    # Four slots share the exact 16K KV cache used for the single-paragraph probe.
    if original.count("parallel = 1\n") != 1 or "ctx-size = 16384\n" not in original:
        raise ValueError("Periksa jumlah slot dan kapasitas konteks.")
    return original.replace("parallel = 1\n", f"parallel = {SLOTS}\n")


def predict(pair):
    # Each worker gets its own HTTP client, logs and fresh single-direction chat.
    client = ColabModel(ALIAS)
    client.prompt_budget = 16384 // SLOTS - 2048
    try:
        answer = model_judge(client, SEED)(*pair)
    except (RouterError, ModelMismatch, Cancelled):
        raise
    except ModelError as exc:
        if not client.calls:
            raise
        return {"answer": None, "error": str(exc), "call": client.calls[0]}
    call, = client.calls
    return {"answer": answer, "error": None, "call": call}


def digest(settings, results):
    return input_hash([settings, results])


def collect(directory, pairs, settings, *, worker=predict):
    """Persist each completed direction separately. Never duplicate a recorded call."""
    directory.mkdir(parents=True, exist_ok=True)
    recover(directory)
    path = directory / "predictions.json"
    results = {}
    keys = {input_hash(p): p for p in pairs}
    if len(keys) != len(pairs):
        raise ValueError("Pasangan berulang.")
    if path.is_file():
        old = read_report(path)
        results = old["results"]
        if (old["settings"] != settings or old["digest"] != digest(settings, results)
                or not set(results).issubset(keys)):
            raise ValueError("Checkpoint berbeda dari konfigurasi atau berubah.")
    reused = len(results)
    with ThreadPoolExecutor(max_workers=SLOTS) as pool:
        pending = {pool.submit(worker, p): k for k, p in keys.items() if k not in results}
        try:
            for task in as_completed(pending):
                results[pending[task]] = task.result()
                record = {"settings": settings, "results": results, "digest": digest(settings, results)}
                publish(directory, {path.name: json.dumps(record, ensure_ascii=False, allow_nan=False)})
                if len(results) == 1 or len(results) % 8 == 0:
                    print(f"Tersimpan {len(results)}/{len(pairs)} arah", flush=True)
        finally:
            for task in pending:
                task.cancel()
    return results, reused


def run(work, bundle, balance, hourly, cap):
    from huggingface_hub import __version__ as hub
    from tools.colab_smoke import prepare_runtime
    budget_seconds(balance, hourly, cap)
    snapshot, pairs = read_inputs(ROOT)
    if (shutil.disk_usage(ROOT).free < 12 * 1024**3 or os.environ.get("RECAST_TRAINING_MANIFEST")
            or not all(shutil.which(name) for name in ("nvcc", "cmake", "git"))):
        raise RuntimeError("VM memerlukan CUDA, CMake, Git, ruang 12 GiB dan model dasar.")
    start = time.monotonic()
    hardware = gpu()
    transfer = len(pairs) != COUNT
    broad = len(pairs) == specification(True, broad=True)[2]
    source, _, _, scope = specification(transfer, broad=broad)
    if transfer and hardware["name"] != "NVIDIA L4":
        raise RuntimeError("Uji tambahan memerlukan NVIDIA L4. Periksa GPU sebelum mengunduh model.")
    print("GPU", hardware, flush=True)
    work.mkdir(exist_ok=True)
    server, preset = prepare_runtime(work)
    preset.write_text(concurrent_preset(preset.read_text(encoding="utf-8")), encoding="utf-8")
    with router(server, preset, work) as client:
        identity = verify_model(client)
        loaded = gpu(require_free=False)
        if loaded["free_mib"] >= hardware["free_mib"]:
            raise RuntimeError("VRAM tidak terpakai setelah model dimuat.")
        settings = {"bundle": bundle, "revision": snapshot["revision"], "model": identity,
                    "server_sha256": file_sha256(server), "huggingface_hub": hub,
                    "gpu": hardware["name"], "driver": hardware["driver"], "seed": SEED, "slots": SLOTS,
                    "source_sha256": source, "input_hash": input_hash(pairs), "prompt_hash": prompt_hash()}
        ready = time.monotonic()
        print("Model terverifikasi. Mulai penilaian.", flush=True)
        results, reused = collect(work, pairs, settings)
        done = time.monotonic()
    elapsed = time.monotonic() - start
    report = {"scope": scope, "settings": settings, "results": results,
              "digest": digest(settings, results), "simulation": False, "human_decisions": None,
              "reused": reused, "gpu": hardware, "loaded_gpu": loaded, "elapsed_seconds": elapsed,
              "inference_seconds": done - ready, "starting_balance": balance, "ccu_per_hour": hourly,
              "ccu_limit": cap, "estimated_ccu": elapsed * hourly / 3600}
    name = "Recast-P2-broad.json" if broad else "Recast-P2-indexed.json"
    publish(work, {name: json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)})
    print("Selesai", len(results), "estimasi CCU", round(report["estimated_ccu"], 4), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--balance", required=True, type=float)
    parser.add_argument("--hourly", required=True, type=float)
    parser.add_argument("--cap", required=True, type=float)
    args = parser.parse_args()
    run(ROOT / ".runtime", args.bundle, args.balance, args.hourly, args.cap)
