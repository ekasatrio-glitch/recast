"""Local verification and routed scoring, without a model server or network."""
from __future__ import annotations

import argparse
import ast
import base64
from collections import Counter
from statistics import median
import hashlib
import io
import json
import math
from pathlib import Path
import re
import zipfile

from recast.model_identity import file_sha256
from tools.colab_routed import (ALIASES, BLIND, CONTEXT, COUNTS, FIXTURE, LLAMA_REV,
                                MAX_OUTPUT, SEED, payload)
from tools.colab_setup import ROOT, sealion_manifest
from tools.p2_claims import optimistic
from tools.p2_direction import checked, converted, request, fingerprint
from tools.p2_duel_score import summarize as paired_summary
from tools.p2_routed import screen, ROUTE
from tools.p2_route_bundle import GROUPS, RISKS, TEXTS, cases, plan
from tools.pair_data import input_hash, read_report
from tools.semantic_challenge import EDGES
from tools.semantic_metrics import _classify


def notebook_id(path):
    book = read_report(path)
    cell, = [c for c in book["cells"] if c.get("id") == "snapshot"]
    digest, blob = [ast.literal_eval(line.split("=", 1)[1].strip()) for line in cell["source"][1:]]
    raw = base64.b64decode(blob, validate=True)
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("SHA-256 notebook tidak cocok.")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        snapshot = json.loads(archive.read("snapshot.json"))
        needed = {"tools/p2_direction.py","tools/colab_routed.py","tools/colab_compare.py", "tools/p2_claims.py", "recast/indonesian_claims.py",
                  "recast/pair_checks.py", "config/colab-models.json", "requests.json"}
        if (not needed.issubset(snapshot["files"])
                or any(archive.read(k) for k in ("tools/__init__.py","scripts/__init__.py"))
                or len(archive.namelist()) != len(set(archive.namelist()))
                or set(archive.namelist()) != set(snapshot["files"]) | {
                    "tools/__init__.py", "scripts/__init__.py", "snapshot.json"}):
            raise ValueError("Isi paket tidak lengkap atau ganda.")
        for name, expected in snapshot["files"].items():
            path = (ROOT / name).resolve()
            if (not path.is_relative_to(ROOT) or hashlib.sha256(archive.read(name)).hexdigest() != expected
                    or name.startswith("tests/") or (name != "requests.json" and file_sha256(path) != expected)):
                raise ValueError(f"Versi berkas berbeda. Gunakan arsip saat pengujian untuk {name}.")
        if json.loads(archive.read("requests.json")) != plan():
            raise ValueError("Teks pengujian berbeda.")
    return digest, snapshot["revision"]


def validate_record(alias, pair, record):
    replies, calls = record["replies"], record["calls"]
    if not isinstance(replies, list) or len(replies) not in (1,2) or len(replies) != len(calls):
        raise ValueError("Jumlah penilaian berbeda.")
    index = 0

    def replay(prompt, data, schema):
        nonlocal index
        if index >= len(calls):
            raise ValueError("Pengulangan terlewat.")
        call = calls[index]
        usage = call["usage"]
        if (call["request_sha256"] != input_hash([payload(alias, prompt, data, schema)])
                or call["model"] != alias or call["finish"] != "stop"
                or not 0 < call["seconds"] < 605 or not 0 < usage["completion_tokens"] <= MAX_OUTPUT
                or not 0 < usage["prompt_tokens"] <= CONTEXT
                or usage["prompt_tokens"] + usage["completion_tokens"] > CONTEXT):
            raise ValueError(f"Permintaan tidak sesuai dengan pasangan {input_hash(pair)}.")
        index += 1
        return replies[index-1]

    repeated = request(*pair, replay)
    if repeated != replies or index != len(calls):
        raise ValueError("Pengulangan tidak sah.")
    try:
        checked(*pair, replies)
        error = None
    except (TypeError, ValueError, KeyError) as exc:
        error = str(exc)
    if error != record["error"]:
        raise ValueError("Status validasi jawaban berbeda.")


def verify(raw, bundle, revision):
    expected = dict(bundle=bundle, blind=BLIND, source=FIXTURE, llama_cpp=LLAMA_REV, seed=SEED, temperature=0,
                    max_output=MAX_OUTPUT, context=CONTEXT, prompt=fingerprint(), counts=COUNTS, revision=revision)
    settings = raw["settings"]
    hardware = raw["gpu"]
    if (raw["simulated"] is not False or raw["human_decision"] is not None or hardware["name"] != "NVIDIA L4"
            or set(raw["models"]) != set(ALIASES) or any(settings[k] != v for k,v in expected.items())
            or not re.fullmatch("[0-9a-f]{64}", settings["server_sha256"])
            or not 0 < raw["hourly"] or not 0 < raw["cap"] <= raw["balance"]
            or not 0 < raw["preparation_seconds"] <= raw["elapsed_seconds"]
            or not math.isclose(raw["estimated_ccu"], raw["hourly"] * raw["elapsed_seconds"]/3600)):
        raise ValueError("Paket, GPU, biaya atau konfigurasi tidak sesuai.")
    batches = plan()["batches"]
    for alias in ALIASES:
        pairs = {input_hash(pair):pair for pair in batches[alias]}
        model = raw["models"][alias]
        identity, results = model["identity"], model["results"]
        loaded = identity["gpu_loaded"]
        slots = identity["slots"]
        flags = identity["flags"]
        if (identity["gguf"] != sealion_manifest(alias) or identity["alias"] != alias
                or loaded["name"] != hardware["name"] or loaded["driver"] != hardware["driver"]
                or loaded["total_mib"] != hardware["total_mib"] or not 0 <= loaded["free_mib"] < hardware["free_mib"]
                or not all(re.fullmatch("[0-9a-f]{64}",identity[k]) for k in ("template_sha256","tokenizer_sha256"))
                or len(identity["layers"]) != 2 or int(identity["layers"][0]) != dict(zip(ALIASES,(33,63)))[alias]
                or len(set(identity["layers"])) != 1 or slots not in (1,2,4)
                or flags[flags.index("--parallel")+1] != str(slots)
                or flags[flags.index("--ctx-size")+1] != str(CONTEXT*slots)
                or set(results) != set(pairs) or len(results) != COUNTS[alias] or input_hash([results]) != model["results_sha256"]
                or not 0 <= model["resumed"] <= COUNTS[alias]
                or not 0 <= model["pilot_seconds"] <= model["inference_seconds"]):
            raise ValueError(f"Konfigurasi atau jumlah hasil salah untuk {alias}.")
        for key,pair in pairs.items():
            validate_record(alias, pair, results[key])


def decision(pair, replies):
    try:
        answer = checked(*pair, replies)
    except (TypeError, ValueError, KeyError) as exc:
        return {"verdict": "invalid", "error": str(exc), "missing": [], "checks": []}
    return answer


def evaluate(a, b, results, *, scorer=screen):
    def judge(p,h):
        return converted(p,h,results[input_hash([p,h])]["replies"])

    pair = scorer(a,b,judge)
    reverse = scorer(b,a,judge)
    # Keep safety differences visible even if an acceptance proves asymmetric.
    pair["swapped_screen"] = reverse["status"]
    pair["swapped_basis"] = reverse["basis"]
    pair["asymmetric"] = pair["accept"] != reverse["accept"]
    first = {}
    for d,x,y in (("forward",a,b),("reverse",b,a)):
        replies = results[input_hash([x,y])]["replies"]
        first[d] = decision([x,y],replies[:1])["verdict"]
    votes = {d:r["verdict"] for d,r in pair["answers"].items()}
    if pair["model"] != _classify(votes) or (pair["accept"] and pair["model"] != "supported"):
        raise ValueError("Putusan model tidak cocok.")
    # Do not re-label a locally recovered missing span as model evidence.
    complete = pair["model"] == "supported" and not any(r["missing"] for r in pair["answers"].values())
    baseline = pair["gate"].copy()
    upper = scorer(a,b,optimistic)
    return dict(pair, baseline=baseline, first=first, first_model=_classify(first), complete=complete,
                gate=dict(baseline,screen=pair["status"],swapped_screen=reverse["status"]),
                accepted=pair["accept"], optimistic=upper["accept"], optimistic_basis=upper["basis"])


def summarize(rows):
    result = paired_summary(rows)
    for edge in EDGES:
        stats = result[edge]
        stats["causes"] = dict(Counter(r[edge]["basis"] for r in rows if not r[edge]["accept"]))
        stats["proofs"] = dict(Counter(r[edge]["basis"] for r in rows if r[edge]["accept"]))
        stats["additional"] = sum(len(r[edge]["extra"]) for r in rows)
        stats["old_gate"] = sum(r[edge]["baseline"]["screen"]=="accept" for r in rows)
    result["asymmetric"] = sum(r[k]["asymmetric"] for k in EDGES for r in rows)
    result["unsafe_ids"] = [r["id"] for r in rows if any(
        r[k]["accept"] or r[k]["swapped_screen"] == "accept" for k in ("changed","cross"))]
    result["held_ids"] = [r["id"] for r in rows if not r["equivalent"]["accept"]]
    result["meets"] = bool(rows and result["meets"] and not result["asymmetric"] and not result["unsafe_ids"])
    return result


def score(rows, models, *, scorer=screen):
    details = []
    for item in rows:
        alias = ROUTE[item["group"]]
        row = {k:item[k] for k in ("id","group","risk")}
        row.update(texts={k:item[k] for k in TEXTS}, alias=alias)
        for edge,(x,y) in EDGES.items():
            row[edge] = evaluate(item[x],item[y],models[alias]["results"],scorer=scorer)
        details.append(row)
    groups = {g:summarize([r for r in details if r["group"] == g]) for g in GROUPS}
    risks = {k:summarize([r for r in details if r["risk"] == k]) for k in RISKS}
    return dict(total=summarize(details), groups=groups, risks=risks, rows=details,
                meets=all(g["meets"] for g in groups.values()))


def benchmark(raw_path, notebook, *, scorer=screen):
    raw = read_report(raw_path)
    verify(raw, *notebook_id(notebook))
    report = {k:v for k,v in raw.items() if k != "models"}
    report.update(raw_sha256=file_sha256(raw_path), notebook_sha256=file_sha256(notebook),
                  routing=ROUTE, models={}, **score(cases(),raw["models"],scorer=scorer))
    for alias,item in raw["models"].items():
        results = item["results"]
        calls = [c for r in results.values() for c in r["calls"]]
        latencies = sorted(c["seconds"] for c in calls)
        t = item["inference_seconds"]
        usage = dict(directions=COUNTS[alias], calls=len(calls), retries=len(calls)-COUNTS[alias],
                     resumed=item["resumed"], invalid=sum(r["error"] is not None for r in results.values()),
                     seconds=t, pilot_seconds=item["pilot_seconds"], median=median(latencies),
                     p95=latencies[math.ceil(.95*len(calls))-1], ccu=t*raw["hourly"]/3600,
                     prompt_tokens=sum(c["usage"]["prompt_tokens"] for c in calls),
                     completion_tokens=sum(c["usage"]["completion_tokens"] for c in calls))
        report["models"][alias] = dict(identity=item["identity"],usage=usage)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("raw", type=Path)
    parser.add_argument("notebook", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.resolve() in {args.raw.resolve(),args.notebook.resolve()}:
        raise ValueError("Pilih berkas hasil terpisah.")
    report = benchmark(args.raw, args.notebook)
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    for name,model in report["models"].items():
        print(name, model["usage"])
    for group,v in report["groups"].items():
        print(group,"lolos",v["equivalent"]["accepted"],"dari",v["n"],"salah",v["unsafe_ids"],
              "tertahan",v["held_ids"],"alasan",v["equivalent"]["causes"])
    print("Lulus semua target",report["meets"])


if __name__ == "__main__":
    main()
