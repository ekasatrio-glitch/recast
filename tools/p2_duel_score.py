"""Local verification and paired scoring, without a model server or network."""
from __future__ import annotations

import argparse
import ast
import base64
from collections import Counter
import hashlib
import io
import json
import math
from pathlib import Path
import re
import zipfile

from recast.model_identity import file_sha256
from tools.colab_compare import (ALIASES, BLIND, CONTEXT, COUNT, FIXTURE, LLAMA_REV,
                                 MAX_OUTPUT, SEED, prompt_hash)
from tools.colab_setup import ROOT, sealion_manifest
from tools.p2_claims import checked, optimistic, request, screen
from tools.p2_duel import GROUPS, RISKS, cases, plan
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
        needed = {"tools/colab_compare.py", "tools/p2_claims.py", "recast/indonesian_claims.py",
                  "recast/pair_checks.py", "config/colab-models.json", "requests.json"}
        if (not needed.issubset(snapshot["files"])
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


def fingerprint_request(alias, prompt, data, schema):
    content = prompt + "\n\n" + json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return input_hash([{"model": alias, "messages": [{"role": "user", "content": content}],
                        "response_format": {"type": "json_schema", "json_schema": {
                            "name": "recast_equivalence", "strict": True, "schema": schema}},
                        "temperature": 0, "seed": SEED, "max_tokens": MAX_OUTPUT, "stream": False}])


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
        if (call["request_sha256"] != fingerprint_request(alias, prompt, data, schema)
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
                    max_output=MAX_OUTPUT, context=CONTEXT, prompt=prompt_hash(), count=COUNT, revision=revision)
    settings = raw["settings"]
    hardware = raw["gpu"]
    if (raw["simulated"] is not False or raw["human_decision"] is not None or hardware["name"] != "NVIDIA L4"
            or set(raw["models"]) != set(ALIASES) or any(settings[k] != v for k,v in expected.items())
            or not re.fullmatch("[0-9a-f]{64}", settings["server_sha256"])
            or not 0 < raw["hourly"] or not 0 < raw["cap"] <= raw["balance"]
            or not 0 < raw["preparation_seconds"] <= raw["elapsed_seconds"]
            or not math.isclose(raw["estimated_ccu"], raw["hourly"] * raw["elapsed_seconds"]/3600)):
        raise ValueError("Paket, GPU, biaya atau konfigurasi tidak sesuai.")
    pairs = {input_hash(pair):pair for pair in plan()["pairs"]}
    for alias in ALIASES:
        model = raw["models"][alias]
        identity, results = model["identity"], model["results"]
        loaded = identity["gpu_loaded"]
        slots = identity["slots"]
        flags = identity["flags"]
        if (identity["gguf"] != sealion_manifest(alias) or identity["alias"] != alias
                or loaded["name"] != hardware["name"] or loaded["driver"] != hardware["driver"]
                or loaded["total_mib"] != hardware["total_mib"] or not 0 <= loaded["free_mib"] < hardware["free_mib"]
                or not all(re.fullmatch("[0-9a-f]{64}",identity[k]) for k in ("template_sha256","tokenizer_sha256"))
                or len(identity["layers"]) != 2 or int(identity["layers"][0]) < 1
                or len(set(identity["layers"])) != 1 or slots not in (1,2,4)
                or flags[flags.index("--parallel")+1] != str(slots)
                or flags[flags.index("--ctx-size")+1] != str(CONTEXT*slots)
                or set(results) != set(pairs) or len(results) != COUNT or input_hash([results]) != model["results_sha256"]
                or not 0 <= model["resumed"] <= COUNT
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


def evaluate(a, b, results):
    def judge(p,h):
        return results[input_hash([p,h])]["replies"]

    gate = screen(a, b, judge)
    other = screen(b, a, judge)
    if (other["screen"] == "accept") != (gate["screen"] == "accept"):
        raise ValueError("Keputusan gabungan asimetris.")
    gate.pop("checks")
    gate["swapped_screen"] = other["screen"]
    first, last = {}, {}
    for key, pair in (("forward",[a,b]), ("reverse",[b,a])):
        replies = judge(*pair)
        first[key] = decision(pair,replies[:1])["verdict"]
        last[key] = decision(pair,replies)
    if any(last[k]["verdict"] != v and v != "skipped" for k,v in gate["directions"].items()):
        raise ValueError("Putusan mentah dan gabungan berbeda.")
    verdict = _classify({k:v["verdict"] for k,v in last.items()})
    complete = verdict == "supported" and not any(r["missing"] for r in last.values())
    upper = screen(a,b,optimistic)["screen"] == "accept"
    if (gate["screen"] == "accept") != (complete and upper):
        raise ValueError("Kelulusan tanpa bukti positif lengkap atau kesesuaian aturan.")
    return dict(first=first, first_model=_classify(first), model=verdict, complete=complete, gate=gate,
                accepted=gate["screen"] == "accept", optimistic=upper, answers=last)


def summarize(rows):
    stats = dict(n=len(rows))
    for key in EDGES:
        group = [r[key] for r in rows]
        stats[key] = {
            "first_supported":sum(e["first_model"] == "supported" for e in group),
            "raw":dict(Counter(e["model"] for e in group)),
            "raw_supported":sum(e["model"] == "supported" for e in group),
            "evidence_complete":sum(e["complete"] for e in group),
            "optimistic_accept":sum(e["optimistic"] for e in group),
            "accepted":sum(e["accepted"] for e in group),
            "accepted_swapped":sum(e["gate"]["swapped_screen"] == "accept" for e in group),
            "gate":dict(Counter(e["gate"]["screen"] for e in group)),
            "retried":sum("initial_missing" in d for e in group for d in e["answers"].values()),
            "fixed_evidence":sum("initial_missing" in d and not d["missing"] and d["verdict"]=="supported"
                                 for e in group for d in e["answers"].values()),
            "missing":sum(bool(d["missing"]) for e in group for d in e["answers"].values()),
            "invalid":sum(d["verdict"] == "invalid" for e in group for d in e["answers"].values()),
            "claims":sum(len(d["checks"]) for e in group for d in e["answers"].values()),
        }
    stats["raw_unsafe_cases"] = sum(any(r[e]["model"] == "supported" for e in ("changed","cross")) for r in rows)
    stats["p2_unsafe_cases"] = sum(any(r[e]["accepted"] for e in ("changed","cross")) for r in rows)
    stats["raw_correct_pairs"] = sum(r[k]["model"] == ("supported" if k == "equivalent" else "changed")
                                     for r in rows for k in EDGES)
    stats["holds"] = dict(Counter(reason(r["equivalent"]) for r in rows))
    stats["meets"] = 20 * stats["equivalent"]["accepted"] >= 19 * len(rows) and not stats["p2_unsafe_cases"]
    return stats


def reason(edge):
    if edge["accepted"]:
        return "accepted"
    if not edge["optimistic"]:
        return "rules"
    if edge["model"] != "supported":
        return "model"
    return "evidence"


def score(rows, results):
    details = [{"id":e["id"], "group":e["group"], "risk":e["risk"],
                "texts":{k:e[k] for k in ("source","equivalent","changed")},
                **{key:evaluate(e[a],e[b],results) for key,(a,b) in EDGES.items()}} for e in rows]
    groups = {g:summarize([r for r in details if r["group"] == g]) for g in GROUPS}
    risks = {k:summarize([r for r in details if r["risk"] == k]) for k in RISKS}
    return dict(total=summarize(details), groups=groups, risks=risks, rows=details,
                meets=all(g["meets"] for g in groups.values()))


def difference(left, right):
    if [r["id"] for r in left] != [r["id"] for r in right]:
        raise ValueError("Urutan kasus berbeda.")
    changes = {}
    for edge in EDGES:
        changes[edge] = {}
        for metric in ("model", "complete", "accepted"):
            def yes(row):
                return row[edge][metric] == ("supported" if metric == "model" else True)
            changes[edge][metric] = {
                "only_8B":[a["id"] for a,b in zip(left,right) if yes(a) and not yes(b)],
                "only_27B":[a["id"] for a,b in zip(left,right) if not yes(a) and yes(b)],
            }
    return changes


def benchmark(raw_path, notebook):
    raw = read_report(raw_path)
    verify(raw, *notebook_id(notebook))
    report = {k:v for k,v in raw.items() if k != "models"}
    report.update(raw_sha256=file_sha256(raw_path), notebook_sha256=file_sha256(notebook), models={})
    for alias,item in raw["models"].items():
        results = item["results"]
        calls = [c for r in results.values() for c in r["calls"]]
        t = item["inference_seconds"]
        run = score(cases(),results)
        run["usage"] = dict(calls=len(calls), retries=len(calls) - COUNT, resumed=item["resumed"],
                            invalid=sum(r["error"] is not None for r in results.values()),
                            seconds=t, pilot_seconds=item["pilot_seconds"],
                            ccu=t * raw["hourly"]/3600, ccu_per_100=t * raw["hourly"]/3600*100/60,
                            prompt_tokens=sum(c["usage"]["prompt_tokens"] for c in calls),
                            completion_tokens=sum(c["usage"]["completion_tokens"] for c in calls))
        run["identity"] = item["identity"]
        report["models"][alias] = run
    report["difference"] = difference(*(report["models"][k]["rows"] for k in ALIASES))
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("raw", type=Path)
    parser.add_argument("notebook", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = benchmark(args.raw, args.notebook)
    if args.output.resolve() in {args.raw.resolve(),args.notebook.resolve()}:
        raise ValueError("Pilih berkas hasil terpisah.")
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    for name,model in report["models"].items():
        print(name, model["usage"])
        for g in GROUPS:
            v = model["groups"][g]
            print(g,"lolos",v["equivalent"]["accepted"],"dari",v["n"],"salah",v["p2_unsafe_cases"])


if __name__ == "__main__":
    main()
