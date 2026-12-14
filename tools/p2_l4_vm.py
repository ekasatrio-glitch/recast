"""One diagnostic session. Only explicit, anonymous requests are read on the L4."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import re
import shutil
import sys
import time

from recast.model_identity import file_sha256
from tools.colab_compare import (ALIASES, CONTEXT, LLAMA_REV, MAX_OUTPUT, ROOT, SEED, SLOTS,
                                 api, budget_seconds, build_server, fetch, gpu, save, serve)
from tools.colab_routed import collect
from tools.p2_direction import fingerprint
from tools.pair_data import input_hash, read_report


def read_inputs(root):
    snapshot = read_report(root / "snapshot.json")
    if not re.fullmatch(r"[a-f0-9]{40}", snapshot["revision"]):
        raise ValueError("Revisi tidak sah.")
    for name, sha in snapshot["files"].items():
        if not (root/name).resolve().is_relative_to(root) or file_sha256(root/name) != sha:
            raise ValueError("Sidik paket berubah.")
    plan = read_report(root/"requests.json")
    pairs, requests = plan["pairs"], plan["extraction"]
    if (set(plan) != {"pairs","extraction","prompt","extraction_prompt"}
            or plan["prompt"] != fingerprint() or len(pairs) not in (108,128)
            or len(set(map(input_hash,pairs))) != len(pairs) or any([b,a] not in pairs for a,b in pairs)
            or set(requests) != set(ALIASES) or [len(requests[k]) for k in ALIASES] != [120,60]):
        raise ValueError("Rencana tidak cocok.")
    keys = set()
    for alias, batch in requests.items():
        for key, body in batch.items():
            if (key in keys or body["model"] != alias or body["seed"] != SEED or body["temperature"] != 0
                    or len(body["messages"]) != 1 or body["max_tokens"] != MAX_OUTPUT):
                raise ValueError("Rute atau kunci tidak cocok.")
            keys.add(key)
    return snapshot, plan


def extract(body):
    start = time.monotonic()
    response = api("/v1/chat/completions", body)
    choice, = response["choices"]
    if response["model"] != body["model"]:
        raise ValueError("Identitas model tidak cocok.")
    # Preserve truncations and malformed answers in the denominator. No retry.
    return dict(request_sha256=input_hash([body]), seconds=round(time.monotonic()-start,5),
                model=response["model"], usage=response["usage"], finish=choice["finish_reason"],
                content=choice["message"].get("content"))


def run_batch(server, work, alias, plan, settings):
    for slots in (SLOTS, 2, 1):
        started = False
        try:
            with serve(server, work, alias, slots) as identity:
                started = True
                print("READY", alias, identity["layers"], slots, flush=True)
                model = collect(work/alias, plan["pairs"], alias, settings, identity)
                print("PAIRS", alias, len(model["results"]), flush=True)
                outputs = {}
                with ThreadPoolExecutor(max_workers=slots) as pool:
                    jobs = {pool.submit(extract, body):key for key, body in plan["extraction"][alias].items()}
                    for future in as_completed(jobs):
                        outputs[jobs[future]] = future.result()
                        if len(outputs) % 10 == 0:
                            print("TEXTS", alias, len(outputs), "/", len(jobs), flush=True)
                return dict(model, extractions=outputs, extractions_sha256=input_hash([outputs]))
        except RuntimeError:
            if (started or slots == 1 or not re.search("out of memory|failed to allocate|alloc failed",
                    (work/"router.log").read_text(errors="replace"), re.I)):
                raise


def run(bundle, balance, hourly, cap):
    if sys.platform != "linux" or not ROOT.is_relative_to(Path("/content")):
        raise RuntimeError("Khusus VM Colab.")
    if file_sha256(Path("/content/p2-blind.zip")) != bundle or cap > 3 or hourly > 6:
        raise ValueError("Sidik atau batas biaya tidak sah.")
    budget_seconds(balance, hourly, cap)
    snapshot, plan = read_inputs(ROOT)
    hardware = gpu()
    if hardware["name"] != "NVIDIA L4" or hardware["free_mib"] < 18000 or shutil.disk_usage(ROOT).free < 32*10**9:
        raise RuntimeError("GPU, VRAM atau ruang disk tidak memenuhi syarat.")
    work = ROOT/".runtime"
    work.mkdir()
    start = time.monotonic()
    print("PREPARE", hardware, flush=True)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(fetch)
        server = build_server(work, download=future)
        future.result()
    settings = dict(bundle=bundle, revision=snapshot["revision"], llama_cpp=LLAMA_REV,
                    server_sha256=file_sha256(server), blind=input_hash([plan]), prompt=plan["prompt"],
                    extraction_prompt=plan["extraction_prompt"], seed=SEED, temperature=0,
                    context=CONTEXT, max_output=MAX_OUTPUT)
    prep = time.monotonic()-start
    models = {alias:run_batch(server, work, alias, plan, settings) for alias in ALIASES}
    elapsed = time.monotonic()-start
    save(work/"experiment.json", dict(diagnostic_only=True, simulated=False, human_decision=None,
         gpu=hardware, settings=settings, models=models, balance=balance, hourly=hourly, cap=cap,
         preparation_seconds=prep, elapsed_seconds=elapsed, estimated_ccu=elapsed*hourly/3600))


if __name__ == "__main__":
    run(sys.argv[1], *map(float, sys.argv[2:]))
