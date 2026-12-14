"""Two SEA-LION runs on the same blind diagnostic batch, only on a Colab L4."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import shutil
import sys
import time

from recast.model_identity import file_sha256
from tools.colab_compare import (ALIASES, CONTEXT, LLAMA_REV, MAX_OUTPUT, ROOT, SEED,
                                 budget_seconds, build_server, fetch, gpu, save)
from tools.colab_routed import run_model
from tools.p2_direction import fingerprint
from tools.pair_data import input_hash, read_report

BLIND = "07ada42a86782cee350449a448d3a8a34ea27552205b8d7d88973aa75ae7d71e"
PROMPT = "0f409bf14b88bfd1d1a24fc9e05d89917b4e5c4fffe281bbf3c856a3f5b8596d"
COUNT = 108


def read_inputs(root):
    snap = read_report(root / "snapshot.json")
    if (not re.fullmatch("[a-f0-9]{40}", snap["revision"])
            or any(not (root / k).resolve().is_relative_to(root) or file_sha256(root / k) != v
                   for k, v in snap["files"].items()) or fingerprint() != PROMPT):
        raise ValueError("Kode atau prompt diagnostik berubah.")
    data = read_report(root / "requests.json")
    pairs = data["pairs"]
    if (set(data) != {"pairs"} or input_hash(pairs) != BLIND or len(pairs) != COUNT
            or len(set(map(input_hash, pairs))) != COUNT or any([b,a] not in pairs for a,b in pairs)):
        raise ValueError("Perlu 54 pasangan buta dalam dua arah.")
    return snap, pairs


def settings(bundle, revision, server_sha256):
    return dict(diagnostic_only=True, bundle=bundle, revision=revision, llama_cpp=LLAMA_REV,
                server_sha256=server_sha256, blind=BLIND, prompt=PROMPT, temperature=0,
                seed=SEED, max_output=MAX_OUTPUT, context=CONTEXT, counts=dict.fromkeys(ALIASES, COUNT))


def run(bundle, balance, hourly, cap):
    if sys.platform != "linux" or not ROOT.is_relative_to(Path("/content")):
        raise RuntimeError("Khusus VM Colab.")
    raw = Path("/content/p2-blind.zip")
    if file_sha256(raw) != bundle or cap > 3 or hourly > 6:
        raise ValueError("Paket atau anggaran tidak cocok.")
    budget_seconds(balance, hourly, cap)
    snap, pairs = read_inputs(ROOT)
    hardware = gpu()
    if hardware["name"] != "NVIDIA L4" or hardware["free_mib"] < 18000 or shutil.disk_usage(ROOT).free < 32*10**9:
        raise RuntimeError("Periksa L4, VRAM dan ruang kosong sebelum mengunduh.")
    work = ROOT / ".runtime"
    work.mkdir()  # No checkpoint reuse within this one-shot diagnostic.
    start = time.monotonic()
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(fetch)
        server = build_server(work, download=future)
        future.result()
    config = settings(bundle, snap["revision"], file_sha256(server))
    preparation = time.monotonic() - start
    models = {alias: run_model(server, work, pairs, alias, config) for alias in ALIASES}
    elapsed = time.monotonic() - start
    save(work / "probe.json", dict(settings=config, models=models, simulated=False, human_decision=None,
                                   gpu=hardware, preparation_seconds=preparation, elapsed_seconds=elapsed,
                                   hourly=hourly, balance=balance, cap=cap, estimated_ccu=elapsed*hourly/3600))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle")
    for key in ("balance", "hourly", "cap"):
        parser.add_argument(key, type=float)
    run(**vars(parser.parse_args()))
