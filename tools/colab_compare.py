"""Paired SEA-LION benchmark. Only unlabeled, locked, fictional pairs on one L4."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
from pathlib import Path
import argparse
import hashlib
import http.client
import json
import os
import re
import shutil
import subprocess
import time

from recast.model_identity import file_sha256
from tools.colab_setup import ROOT, download, sealion_manifest
from tools.colab_smoke import LLAMA_REV, PORT, SEED, budget_seconds, build_server, gpu
from tools.p2_claims import checked, fingerprint as prompt_hash, request
from tools.pair_data import input_hash, read_report

ALIASES = ("recast-default", "recast-sealion27")
COUNT, SLOTS, CONTEXT, MAX_OUTPUT = 360, 4, 4096, 1536
FIXTURE = "8853eda7ee762610c0c9390b1247d6a3ba7cccad06c1600d25f9d2ef72629d55"
BLIND = "37c6bac3ffb7915d24add25401d55de3f2be6176897b6f3c91ae215a8377d943"


def read_inputs(root):
    snapshot = read_report(root / "snapshot.json")
    if any(file_sha256(root / p) != h for p, h in snapshot["files"].items()):
        raise ValueError("Isi paket telah berubah.")
    plan = read_report(root / "requests.json")
    pairs = plan["pairs"]
    if (set(plan) != {"source_sha256", "pairs"} or plan["source_sha256"] != FIXTURE
            or len(pairs) != COUNT or input_hash(pairs) != BLIND or len(set(map(input_hash, pairs))) != COUNT
            or any(not isinstance(pair, list) or len(pair) != 2 or pair[0] == pair[1]
                   or not all(isinstance(t, str) and t.strip() for t in pair) for pair in pairs)):
        raise ValueError("Daftar permintaan tidak sesuai.")
    return snapshot, pairs


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(path)


def fetch():
    folder = ROOT / "models"
    folder.mkdir(exist_ok=True)
    for alias in ALIASES:
        pin = sealion_manifest(alias)
        for attempt in range(3):
            try:
                path = download(pin, folder)
                print(alias, "SHA-256 cocok", pin["sha256"], path.stat().st_size, flush=True)
                break
            except ValueError:
                raise
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(10 * (attempt + 1))


def api(path, data=None, timeout=300):
    client = http.client.HTTPConnection("127.0.0.1", PORT, timeout=timeout)
    try:
        body = None if data is None else json.dumps(data, ensure_ascii=False).encode()
        client.request("GET" if body is None else "POST", path, body, {"Content-Type": "application/json"})
        resp = client.getresponse()
        payload = resp.read()
        if resp.status != 200:
            raise RuntimeError(f"{path}: HTTP {resp.status} {payload[:350]!r}")
        return json.loads(payload)
    finally:
        client.close()


def verify(alias, path, log):
    props = api("/props")
    template = props.get("chat_template")
    if not template or Path(props.get("model_path", "")).resolve() != path:
        raise RuntimeError("Path atau templat GGUF berbeda.")
    sample = "Rerata lama antre 7,5 menit [4]."
    messages = [{"role": "user", "content": sample}]
    rendered = api("/apply-template", {"messages": messages})["prompt"]
    tokens = api("/tokenize", {"content": sample, "add_special": False, "parse_special": False})["tokens"]
    restored = api("/detokenize", {"tokens": tokens})["content"]
    if sample not in rendered or not rendered.split(sample)[-1].strip() or not tokens or restored != sample:
        raise RuntimeError("Templat obrolan atau tokenisasi tidak sesuai.")
    info = gpu(require_free=False)
    layers = re.findall(r"offloaded (\d+)/(\d+) layers to GPU", log.read_text(errors="replace"))
    if not layers or int(layers[-1][0]) < 1 or layers[-1][0] != layers[-1][1]:
        raise RuntimeError("Semua lapisan harus berada di GPU.")
    return {"alias": alias, "gguf": sealion_manifest(alias), "gpu_loaded": info, "layers": list(layers[-1]),
            "template_sha256": hashlib.sha256(template.encode()).hexdigest(),
            "tokenizer_sha256": input_hash([sample, tokens, rendered])}


@contextmanager
def serve(server, work, alias, slots):
    path = (ROOT / "models" / sealion_manifest(alias)["file"]).resolve()
    flags = ["--host", "127.0.0.1", "--port", str(PORT), "--offline", "--no-webui", "--no-ui-mcp-proxy",
             "--verbosity", "4", "--jinja", "--reasoning", "off", "--n-gpu-layers", "99", "--flash-attn", "on",
             "--ctx-size", str(CONTEXT * slots), "--parallel", str(slots), "--batch-size", "512",
             "--ubatch-size", "128", "--timeout", "600"]
    env = {k: v for k, v in os.environ.items() if not k.startswith("LLAMA_ARG_") and k != "LLAMA_API_KEY"}
    log = work / "router.log"
    with log.open("w") as stream:
        proc = subprocess.Popen([server, "--model", str(path), "--alias", alias, *flags], cwd=ROOT,
                                env=env, stdout=stream, stderr=subprocess.STDOUT)
        try:
            for _ in range(210):
                if proc.poll() is not None:
                    raise RuntimeError(f"Server {alias} berhenti.")
                try:
                    if api("/health", timeout=3).get("status") == "ok":
                        break
                except (OSError, RuntimeError, http.client.HTTPException):
                    pass
                time.sleep(1)
            else:
                raise RuntimeError("Server belum siap.")
            yield dict(verify(alias, path, log), slots=slots, flags=flags)
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def predict(alias, pair):
    calls = []

    def complete(prompt, data, schema):
        payload = prompt + "\n\n" + json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        body = {"model": alias, "messages": [{"role": "user", "content": payload}],
                "response_format": {"type": "json_schema", "json_schema": {
                    "name": "recast_equivalence", "strict": True, "schema": schema}},
                "temperature": 0, "seed": SEED, "max_tokens": MAX_OUTPUT, "stream": False}
        started = time.monotonic()
        response = api("/v1/chat/completions", body)
        choice, = response["choices"]
        if response.get("model") != alias or choice["finish_reason"] != "stop":
            raise RuntimeError(f"Model atau jawaban terpotong: {response.get('model')}, {choice['finish_reason']}")
        calls.append({"seconds": round(time.monotonic()-started, 4), "model": alias, "usage": response["usage"],
                      "request_sha256": input_hash([body]), "finish": choice["finish_reason"]})
        return json.loads(choice["message"]["content"])

    replies = request(*pair, complete)
    try:
        checked(*pair, replies)
        error = None
    except (ValueError, KeyError, TypeError) as exc:
        error = str(exc)
    return {"replies": replies, "calls": calls, "error": error}


def collect(folder, pairs, alias, lock, slots):
    # The first four triplets cover 24 directions and use one active request at a time.
    folder.mkdir(exist_ok=True)
    results, pending = {}, []
    for i, pair in enumerate(pairs):
        key = input_hash(pair)
        path = folder / (key + ".json")
        if not path.exists():
            pending.append((i, key, pair))
            continue
        row = read_report(path)
        if row["lock"] != lock or row["key"] != key or row["digest"] != input_hash([row["record"]]):
            raise ValueError("Checkpoint berbeda.")
        results[key] = row["record"]
    resumed = len(results)
    start = time.monotonic()
    for pilot, n in ((True, 1), (False, slots)):
        batch = [(k, p) for i, k, p in pending if (i < 24) == pilot]
        with ThreadPoolExecutor(max_workers=n) as pool:
            jobs = {pool.submit(predict, alias, p): k for k, p in batch}
            for job in as_completed(jobs):
                k = jobs[job]
                results[k] = record = job.result()
                save(folder / (k + ".json"), dict(lock=lock, key=k, record=record, digest=input_hash([record])))
                done = len(results)
                if done % 8 == 0 or done == COUNT or done == 1:
                    seconds = time.monotonic() - start
                    print(alias, done, "/", COUNT, "arah", round(seconds, 1), "detik",
                          "panggilan", sum(len(d["calls"]) for d in results.values()),
                          "tidak valid", sum(bool(d["error"]) for d in results.values()), flush=True)
        if pilot:
            calibration = time.monotonic() - start
            if sum(bool(d["error"]) for d in results.values()) >= 3 and not resumed:
                raise ValueError("Beberapa jawaban awal tidak valid. Periksa skema.")
            print("Uji 24 arah", alias, round(calibration, 2), "detik. Slot aktif berikutnya", slots, flush=True)
    return dict(results=results, results_sha256=input_hash([results]), resumed=resumed,
                pilot_seconds=calibration, inference_seconds=time.monotonic() - start)


def run_model(server, work, pairs, alias, settings):
    for slots in (SLOTS, 2, 1):
        print("Memuat", alias, "dengan", slots, "slot", flush=True)
        loaded = False
        try:
            with serve(server, work, alias, slots) as identity:
                loaded = True
                print("L4", identity["layers"], "sisa MiB", identity["gpu_loaded"]["free_mib"], flush=True)
                stable = {k: v for k, v in identity.items() if k != "gpu_loaded"}
                lock = input_hash([settings, stable])
                result = collect(work / alias, pairs, alias, lock, slots)
                return dict(identity=identity, **result)
        except RuntimeError:
            log = (work / "router.log").read_text(errors="replace")
            if loaded or slots == 1 or not re.search(r"out of memory|failed to allocate|alloc failed", log, re.I):
                raise
            print("VRAM tidak cukup. Kurangi slot.", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", required=True)
    for k in ("balance", "hourly", "cap"):
        parser.add_argument("--" + k, required=True, type=float)
    args = parser.parse_args()
    start = time.monotonic()
    budget_seconds(args.balance, args.hourly, args.cap)
    if not re.fullmatch("[0-9a-f]{64}", args.bundle):
        raise ValueError("Identitas notebook tidak sesuai.")
    snapshot, pairs = read_inputs(ROOT)
    hardware = gpu()
    if hardware["name"] != "NVIDIA L4":
        raise RuntimeError("Pilih NVIDIA L4. Belum ada unduhan.")
    work = ROOT / ".runtime"
    work.mkdir(exist_ok=True)
    need = sum(sealion_manifest(a)["size_gb"] for a in ALIASES
               if not (ROOT / "models" / sealion_manifest(a)["file"]).is_file())
    if shutil.disk_usage(ROOT).free < (need + 9)*10**9:
        raise RuntimeError("Ruang disk tidak cukup.")
    print("GPU", hardware, "kompilasi dan unduhan dua GGUF", flush=True)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(fetch)
        server = build_server(work, download=future)
        future.result()
    settings = dict(bundle=args.bundle, blind=BLIND, source=FIXTURE, llama_cpp=LLAMA_REV, temperature=0,
                    seed=SEED, max_output=MAX_OUTPUT, context=CONTEXT, prompt=prompt_hash(), count=COUNT,
                    server_sha256=file_sha256(server), revision=snapshot["revision"])
    models = {}
    readiness = time.monotonic() - start
    for alias in ALIASES:
        path = work / (alias + ".json")
        if path.exists():
            cached = read_report(path)
            if cached["settings"] != settings or cached["model"]["identity"]["alias"] != alias:
                raise ValueError("Hasil model tersimpan tidak sesuai.")
            models[alias] = cached["model"]
        else:
            models[alias] = run_model(server, work, pairs, alias, settings)
            save(path, {"settings": settings, "model": models[alias]})
    elapsed = time.monotonic() - start
    result = dict(settings=settings, simulated=False, human_decision=None, gpu=hardware, preparation_seconds=readiness,
                  models=models, elapsed_seconds=elapsed, hourly=args.hourly, cap=args.cap, balance=args.balance,
                  estimated_ccu=elapsed * args.hourly / 3600)
    save(work / "Recast-P2-duel.json", result)
    print("Selesai", COUNT*len(models), "arah.", round(elapsed, 2), "detik.",
          "Estimasi CCU proses", round(result["estimated_ccu"], 4), flush=True)


if __name__ == "__main__":
    main()
