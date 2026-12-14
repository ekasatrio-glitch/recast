"""Verify a downloaded synthetic Colab run, then score locally without a model."""
from __future__ import annotations

import argparse
import ast
from collections import Counter
import base64
import configparser
import hashlib
import io
import json
import math
from pathlib import Path
import re
import zipfile

from recast.model_identity import file_sha256
from tools.colab_benchmark import SLOTS, concurrent_preset, digest, specification
from tools.colab_setup import PRESET, ROOT, trim_preset, sealion_manifest
from tools.colab_smoke import ALIAS, LLAMA_REV, PORT, SEED
from tools.p2_blind import broad_cases, cases, plan, transfer_cases
from tools.pair_data import input_hash, read_report
from tools.pilot_semantics import DIRECTIONS, _check, prompt_hash, screen
from tools.semantic_challenge import EDGES, report
from tools.semantic_metrics import model_metrics


def check_notebook(path, *, transfer=False, broad=False):
    book = read_report(path)
    cell, = [c for c in book["cells"] if c.get("id") == "snapshot"]
    # Treat a notebook as data. Do not run its cells when scoring.
    sha, encoded = [ast.literal_eval(line.split("=", 1)[1].strip()) for line in cell["source"][1:]]
    raw = base64.b64decode(encoded, validate=True)
    if hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError("Arsip notebook berubah.")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        snapshot = json.loads(z.read("snapshot.json"))
        for name, expected in snapshot["files"].items():
            file = (ROOT / name).resolve()
            if (not file.is_relative_to(ROOT) or hashlib.sha256(z.read(name)).hexdigest() != expected
                    or (name != "requests.json" and file_sha256(file) != expected)):
                raise ValueError(f"Periksa berkas pembanding {name}.")
        if json.loads(z.read("requests.json")) != plan(transfer=transfer, broad=broad):
            raise ValueError("Data permintaan tidak cocok.")
    return sha, snapshot["revision"]


def config_hash():
    parser = configparser.ConfigParser(interpolation=None)
    parser.read_string("[DEFAULT]\n" + concurrent_preset(trim_preset(PRESET.read_text(), {ALIAS})))
    config = {"settings": {**parser["*"], **parser[ALIAS]}, "host": "127.0.0.1", "port": PORT}
    return hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()


def verify(data, bundle_sha, revision, *, transfer=False, broad=False):
    corpus, blind, count, scope = specification(transfer, broad=broad)
    s, results = data["settings"], data["results"]
    m, gguf = s["model"], sealion_manifest()
    hardware, loaded = data["gpu"], data["loaded_gpu"]
    expected = {"bundle": bundle_sha, "revision": revision, "seed": SEED, "slots": SLOTS,
                "input_hash": blind, "source_sha256": corpus, "prompt_hash": prompt_hash(),
                "gpu": hardware["name"], "driver": hardware["driver"]}
    if (data["scope"] != scope or ((transfer or broad) and hardware["name"] != "NVIDIA L4")
            or data["simulation"] is not False or data["human_decisions"] is not None
            or data["digest"] != digest(s, results) or any(s[k] != v for k, v in expected.items())):
        raise ValueError("Identitas pengujian atau hasil tidak cocok.")
    if (m["model"] != ALIAS or m["model_role"] != "base" or m["training_version"] is not None
            or m["gguf"] != gguf or m["weights_sha256"] != gguf["sha256"] or m["llama_revision"] != LLAMA_REV
            or m["config_sha256"] != config_hash() or m["tokenizer_source"] != "GGUF"
            or not all(re.fullmatch("[a-f0-9]{64}", d) for d in
                       (m["template_sha256"], m["tokenizer_probe_sha256"], s["server_sha256"]))
            or hardware["name"] != loaded["name"] or loaded["free_mib"] >= hardware["free_mib"]):
        raise ValueError("Identitas model atau penggunaan GPU tidak sesuai.")
    expected_pairs = plan(transfer=transfer, broad=broad)["pairs"]
    if (len(results) != count or set(results) != {input_hash(pair) for pair in expected_pairs}
            or not all(r["call"]["stage"] == "equivalence"
                       and ((r["error"] is None and isinstance(r["answer"], dict) and "H1" in r["answer"])
                            or (r["error"] and r["answer"] is None)) for r in results.values())
            or not 0 <= data["reused"] <= count or not 0 <= data["inference_seconds"] <= data["elapsed_seconds"]
            or not math.isclose(data["estimated_ccu"], data["elapsed_seconds"] * data["ccu_per_hour"] / 3600)):
        raise ValueError("Jumlah arah, waktu, atau penggunaan tidak valid.")


def validate_vote(premise, hypothesis, answer):
    # Independent validation also covers synthetic negatives the rule gate rejects outright.
    try:
        return _check(premise, hypothesis, answer)["verdict"], None
    except (KeyError, ValueError, TypeError) as exc:
        return "invalid", str(exc)


def score(examples, results):
    model, combined, invalid = [], [], []
    for item in examples:
        meta = {key: item[key] for key in ("id", "group", "risk")}
        votes, gated = dict(meta), dict(meta)
        for edge, (a, b) in EDGES.items():
            first, second = item[a], item[b]
            def replay(premise, hypothesis):
                return results[input_hash([premise, hypothesis])]["answer"]
            votes[edge] = {"directions": {}}
            for direction, (p, h) in zip(DIRECTIONS, [(first, second), (second, first)]):
                verdict, error = validate_vote(p, h, replay(p, h))
                votes[edge]["directions"][direction] = verdict
                if error:
                    invalid.append({"id": item["id"], "edge": edge, "direction": direction, "error": error})
            gated[edge] = screen(first, second, replay)
        model.append(votes)
        combined.append(gated)
    return {"model": model_metrics(model), "filter": report(combined), "invalid": invalid,
            "model_rows": model, "filter_rows": combined, "human_decisions": None}


def benchmark(raw_path, notebook):
    raw = read_report(raw_path)
    broad = raw["scope"] == specification(True, broad=True)[3]
    transfer = broad or raw["scope"] == specification(True)[3]
    flags = dict(transfer=transfer, broad=broad)
    verify(raw, *check_notebook(notebook, **flags), **flags)
    metrics = score(cases(), raw["results"])
    if transfer:
        metrics["transfer"] = score(transfer_cases(), raw["results"])
    if broad:
        metrics["broad"] = score(broad_cases(), raw["results"])
    usage = Counter()
    for r in raw["results"].values():
        usage.update({k: r["call"]["usage"].get(k, 0) for k in ("prompt_tokens", "completion_tokens", "total_tokens")})
    return {"raw_sha256": file_sha256(raw_path), "notebook_sha256": file_sha256(notebook),
            "settings": raw["settings"], "usage": dict(usage), **metrics}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("notebook", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = benchmark(args.raw, args.notebook)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")
    print(json.dumps(result["model"]["overall"], indent=2))
