"""Verify the fixed 104-probe run without a VM or any model download."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import math
import re
import zipfile

from recast.model_identity import file_sha256
from tools.colab_compare import ALIASES, CONTEXT, LLAMA_REV, MAX_OUTPUT, SEED, budget_seconds
from tools.colab_setup import sealion_manifest
from tools.p2_route_score import validate_record
from tools.pair_data import input_hash, read_report

LOCK = "456ba059d7bfe1d41eab50105c7ca2253e18b10b8c89143d5f3efcbd82a448bf"
TAG = "recast-p2-l4-facts-104"


OUT = Path(__file__).resolve().parents[2] / "filter_auto/l4_fact13_104"


def checked_plan(folder=OUT):
    """The launch commit is immutable even if later reporting code is committed."""
    from tools import p2_l4_plan as plan
    if file_sha256(folder / "manifest.json") != LOCK:
        raise ValueError("Manifes eksperimen berubah.")
    manifest = read_report(folder / "manifest.json")
    if (manifest["revision"] != plan.git("rev-parse", "refs/tags/" + TAG + "^{commit}")
            or manifest["safety_commit"] != plan.frozen()
            or file_sha256(folder / "blind.zip") != manifest["bundle"]):
        raise ValueError("Tag atau paket berbeda.")
    for name, expected in manifest["files"].items():
        if file_sha256(plan.ROOT.parent / name) != expected:
            raise ValueError("Berkas rencana berubah " + name)
    requests = plan.request_plan()
    with zipfile.ZipFile(folder / "blind.zip") as z:
        snap = json.loads(z.read("snapshot.json"))
        if (snap["revision"] != manifest["revision"] or input_hash([requests]) != manifest["blind"]
                or json.loads(z.read("requests.json")) != requests
                or any(plan.probe.digest(z.read(n)) != sha for n, sha in snap["files"].items())):
            raise ValueError("Revisi, isi atau permintaan tidak sama.")
    return manifest, requests


def _strict_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Kunci JSON duplikat.")
    return result


def _invalid(value):
    raise ValueError("Nilai JSON tidak sah.")


def extraction(alias, body, response):
    tokens = response["usage"]
    n, m = tokens["prompt_tokens"], tokens["completion_tokens"]
    if (response["model"] != alias or response["request_sha256"] != input_hash([body])
            or not 0 < response["seconds"] < 605 or type(n) is not int or type(m) is not int
            or not 0 < n <= CONTEXT or not 0 <= m <= MAX_OUTPUT or n+m > CONTEXT):
        raise ValueError("Permintaan ekstraksi atau metadata respons tidak cocok.")
    if response["finish"] != "stop" or not m:
        return None
    try:
        data = json.loads(response["content"], object_pairs_hook=_strict_object, parse_constant=_invalid)
    except (TypeError, ValueError, RecursionError):
        return None
    return data if isinstance(data, dict) else None


def _model(alias, model, hw, pairs, batch):
    identity, results, outputs = model["identity"], model["results"], model["extractions"]
    loaded, flags = identity["gpu_loaded"], identity["flags"]
    slots = identity["slots"]
    layers = ["33","33"] if alias == ALIASES[0] else ["48" if slots == 2 else "44","63"]
    full = hw["name"] == "NVIDIA L4" or alias == ALIASES[0]
    if full and alias == ALIASES[1]:
        layers = ["63","63"]
    requested = "99" if full else layers[0]
    if (identity["alias"] != alias or identity["gguf"] != sealion_manifest(alias)
            or any(loaded[k] != hw[k] for k in ("name", "driver", "total_mib"))
            or not 0 <= loaded["free_mib"] < hw["free_mib"] or identity["layers"] != layers
            or slots not in ((1, 2, 4) if full else (1, 2))
            or flags[flags.index("--n-gpu-layers")+1] != requested
            or flags[flags.index("--parallel")+1] != str(identity["slots"])
            or flags[flags.index("--ctx-size")+1] != str(CONTEXT * identity["slots"])
            or not all(re.fullmatch("[a-f0-9]{64}", identity[k]) for k in ("template_sha256", "tokenizer_sha256"))
            or model["resumed"] != 0 or results.keys() != pairs.keys() or outputs.keys() != batch.keys()
            or model["results_sha256"] != input_hash([results])
            or model["extractions_sha256"] != input_hash([outputs])):
        raise ValueError("Identitas model, arah atau sidik keluaran berbeda.")
    for key, pair in pairs.items():
        validate_record(alias, pair, results[key])
    return {k: extraction(alias, body, outputs[k]) for k, body in batch.items()}


def check_runtime(raw, manifest, ledger):
    config, hw = raw["settings"], raw["gpu"]
    server = config["server_sha256"]
    expected = dict(bundle=manifest["bundle"], revision=manifest["revision"], llama_cpp=LLAMA_REV,
                    server_sha256=server, blind=manifest["blind"], prompt=manifest["prompt"],
                    extraction_prompt=manifest["extraction_prompt"], seed=SEED, temperature=0,
                    context=CONTEXT, max_output=MAX_OUTPUT)
    limit = budget_seconds(raw["balance"], max(1.0,raw["hourly"]), raw["cap"])
    device_ok = hw["name"] in ("Tesla T4", "NVIDIA T4") and hw["free_mib"] >= 14000
    if ledger.get("platform") == "L4" and ledger.get("cost_policy") == "preflight_reserve_only":
        device_ok = hw["name"] == "NVIDIA L4" and hw["free_mib"] >= 18000
        limit = ledger["wall_seconds"]
    if (config != expected or not re.fullmatch("[a-f0-9]{64}", server)
            or raw["diagnostic_only"] is not True or raw["simulated"] is not False
            or raw["human_decision"] is not None or set(raw["models"]) != set(ALIASES)
            or raw["cap"] != manifest["max_process_ccu"] or not 0 <= raw["hourly"] <= 6
            or raw["hourly"] != ledger["active"]["hourly"] or raw["balance"] != ledger["active"]["balance"]
            or not device_ok or ledger["gpu"] != hw["name"]
            or hw["total_mib"] != ledger["total_mib"] or not 14000 <= hw["free_mib"] <= hw["total_mib"]
            or not 0 < raw["preparation_seconds"] <= raw["elapsed_seconds"] <= limit
            or not math.isclose(raw["estimated_ccu"], raw["elapsed_seconds"] * raw["hourly"] / 3600)):
        raise ValueError("Identitas, biaya atau konfigurasi VM tidak sesuai.")
    return hw


def verify(raw, manifest, requests, ledger):
    hw = check_runtime(raw, manifest, ledger)
    pairs = {input_hash(p): p for p in requests["pairs"]}
    return {a: _model(a, raw["models"][a], hw, pairs, requests["extraction"][a]) for a in ALIASES}


def check_receipt(ledger, receipt, expected, starter):
    if (ledger.get("success") is not True or receipt.get("success") is not True
            or ledger["raw_sha256"] != receipt["raw_sha256"]):
        raise ValueError("Tanda terima hasil belum lengkap.")
    check_launch(ledger, receipt, expected, starter)


def check_launch(ledger, receipt, expected, starter):
    if (not re.fullmatch("[a-f0-9]{64}", ledger["endpoint_sha256"])
            or any(ledger[k] != v for k, v in expected.items())
            or any(ledger[k] != receipt[k] for k in ("bundle","worker","server_installer","run_log_sha256"))
            or ledger["after"]["active"] or ledger["after"]["hourly"] or ledger["remaining_endpoints"]
            or ledger["before"]["active"] or ledger["before"]["hourly"] or ledger["active"]["active"] != 1
            or ledger["attempts"] not in (1, 2) or ledger["prior_responses_used"] is not False):
        raise ValueError("Sesi, pekerja, pelepasan atau tanda terima berbeda.")
    args = [ledger["bundle"], str(ledger["active"]["balance"]), str(ledger["active"]["hourly"]), str(ledger["cap"])]
    invocation = f"installer={ledger['server_installer']!r}\nworker={ledger['worker']!r}\nargs={args!r}\n"+starter
    if hashlib.sha256(invocation.encode()).hexdigest() != ledger["launch_sha256"]:
        raise ValueError("Perintah awal berbeda.")


def recovered_ledger(folder):
    path = folder / "session.json"
    original = read_report(path)
    if not (folder / "recovery.json").exists():
        return original
    ledger = read_report(folder / "recovery.json")
    if (original.get("success") is not False or ledger.get("transfer_recovered") is not True
            or file_sha256(path) != ledger["initial_session_sha256"]
            or any(ledger.get(k) != v for k,v in original.items() if k not in ("success","cleanup_error"))
            or "cleanup_error" in ledger):
        raise ValueError("Catatan pemulihan dan sesi awal tidak cocok.")
    return ledger


def check_copies(folder, raw):
    """Optional transfers are evidence of progress only. They must agree with the final output."""
    if not (folder/"copies.json").exists():
        return
    for stem, mark in read_report(folder/"copies.json").items():
        alias = stem.removeprefix("directions-")
        if alias not in ALIASES:
            raise ValueError("Nama salinan model tidak dikenal.")
        path = folder / (stem+".partial")
        part = read_report(path)
        if (file_sha256(path) != mark["sha"] or part["partial"] is not True
                or part["alias"] != alias or part["settings"] != raw["settings"]):
            raise ValueError("Salinan parsial berbeda.")
        model = raw["models"][alias]
        if stem == alias:
            lookup = {v["request_sha256"]:v for v in model["extractions"].values()}
            stored = {k:v for k,v in model.items() if k not in ("extractions", "extractions_sha256")}
            if (part["model"] != stored or len(part["extractions"]) != mark["count"]
                    or any(lookup.get(k) != v for k,v in part["extractions"].items())):
                raise ValueError("Salinan ekstraksi tidak cocok.")
        else:
            if (len(part["rows"]) != mark["count"] or part["identity"] != model["identity"]
                    or any(r["key"] != k or r["record"] != model["results"].get(k)
                           or r["digest"] != input_hash([r["record"]]) for k,r in part["rows"].items())):
                raise ValueError("Salinan arah tidak cocok.")


def evidence(folder=OUT):
    from tools import p2_l4_delivery as delivery
    manifest, requests = checked_plan(folder)
    folder = delivery.FOLDER
    if not (folder/"receipt.json").exists():
        raise ValueError("Belum ada tanda terima lengkap. Skor tidak dapat disahkan.")
    ledger = recovered_ledger(folder)
    expected = delivery.bundle()
    check_receipt(ledger, read_report(folder/"receipt.json"), expected, delivery.START)
    if (file_sha256(folder/"blind.zip") != expected["bundle"] or ledger["ram_free_mib"] < 8192
            or ledger["disk_free_bytes"] < 32*10**9
            or read_report(folder/"manifest.json") != dict(expected, success=False, revision=ledger["revision"])):
        raise ValueError("Paket T4 atau sumber daya berbeda.")
    manifest = dict(manifest, bundle=expected["bundle"])
    if (file_sha256(folder / "raw.json") != ledger["raw_sha256"]
            or file_sha256(folder / "run.log") != ledger["run_log_sha256"]):
        raise ValueError("Hasil atau sidik log belum terverifikasi.")
    raw = read_report(folder / "raw.json")
    check_copies(folder,raw)
    log = (folder / "run.log").read_text(errors="replace").splitlines()
    from tools.p2_t4_server import TAG as release, COMMIT, ARTIFACT, HASH
    if f"RELEASE {ARTIFACT} {HASH}" not in log or f"SERVER {release} {COMMIT} T4" not in log:
        raise ValueError("Versi server tidak disahkan.")
    for a in ALIASES:
        count = manifest["text_counts"][a]
        if (not any(line.startswith(a+" SHA-256 cocok "+sealion_manifest(a)["sha256"]+" ") for line in log)
                or "PAIRS "+a+" 208" not in log
                or f"TEXTS {a} {count} / {count}" not in log):
            raise ValueError("Log tidak lengkap untuk " + a)
    return raw, ledger, verify(raw, manifest, requests, ledger)
