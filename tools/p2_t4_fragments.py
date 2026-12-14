"""Read verified progress copies from one T4 folder. Never resume, score or publish.

The caller supplies checked_plan() with the verified T4 bundle hash substituted.
The runtime fingerprints below pin the b13171 build observed in t4_fact13_104b.
The local copies alone cannot authenticate a session or prove its release.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

from tools import p2_direction, p2_extraction, p2_l4_verify as proof
from tools.colab_compare import ALIASES, CONTEXT, LLAMA_REV, MAX_OUTPUT, PORT, SEED
from tools.colab_routed import payload
from tools.pair_data import input_hash


_SERVER = "d45a47b24d10ce26808e3251bb7cff0b6dae4270e5c47ec885e6fca09f715010"
_FINGERPRINTS = {
    "recast-default": ("93c0e9aa3629bbd77e68dbc0f5621f6e6b23aa8d74b932595cdb8d64684526d7",
                       "1942f10006ced69e909446849d716bc990d4648f312fb3b5d2a30d4511e5c751"),
    "recast-sealion27": ("8d9e3a3c114fb2053ec500184677af4f7e5f8ec2582443cd535834e68b3ade29",
                         "c8806bb8fe75f914532563b6932da05f05dc29c25845a53a2fd40f9ee98f1c61"),
}
_COUNTS = dict(zip(ALIASES, (120, 60)))


def _check(valid, message):
    if not valid:
        raise ValueError(message)


def _fields(obj, *keys):
    _check(isinstance(obj, dict) and obj.keys() == set(keys), "Skema salinan T4 berubah.")


def _read(path, sha=None):
    _check(not path.is_symlink() and path.is_file(), "Berkas salinan tidak sah.")
    blob = path.read_bytes()
    if sha is not None:
        _check(hashlib.sha256(blob).hexdigest() == sha, "Sidik salinan tidak cocok.")
    obj = json.loads(blob, object_pairs_hook=proof._strict_object, parse_constant=proof._invalid)
    _check(isinstance(obj, dict), "Isi salinan harus objek JSON.")
    return obj


def _plan(manifest, requests):
    _fields(requests, "pairs", "extraction", "prompt", "extraction_prompt")
    pairs = {input_hash(p): p for p in requests["pairs"]}
    _check(manifest["diagnostic_only"] is True and manifest["automatic_training"] is False
           and manifest["resumed_allowed"] is False and manifest.get("simulated", False) is False
           and type(manifest["max_process_ccu"]) in (float, int) and 0 < manifest["max_process_ccu"] <= 3
           and re.fullmatch("[a-f0-9]{64}", manifest["bundle"])
           and re.fullmatch("[a-f0-9]{40}", manifest["revision"])
           and manifest["blind"] == input_hash([requests])
           and manifest["prompt"] == requests["prompt"] == p2_direction.fingerprint()
           and manifest["extraction_prompt"] == requests["extraction_prompt"] == p2_extraction.fingerprint()
           and manifest["directions_per_model"] == len(pairs) == len(requests["pairs"]) == 208
           and all(input_hash([y, x]) in pairs and x != y for x, y in pairs.values())
           and manifest["text_counts"] == _COUNTS == {a: len(b) for a, b in requests["extraction"].items()},
           "Manifes atau permintaan diagnostik berbeda.")
    seen = set()
    for alias, batch in requests["extraction"].items():
        for key, body in batch.items():
            content = body["messages"][0]["content"].removeprefix(p2_extraction.PROMPT + "\n\n")
            text = json.loads(content)["text"]
            expected = payload(alias, p2_extraction.PROMPT, *p2_extraction.contract(text))
            _check(key not in seen and key == input_hash([text]) and input_hash([body]) == input_hash([expected]),
                   "Kunci teks atau isi permintaan ekstraksi berbeda.")
            seen.add(key)
    settings = dict(bundle=manifest["bundle"], revision=manifest["revision"], llama_cpp=LLAMA_REV,
                    server_sha256=_SERVER, blind=manifest["blind"], prompt=manifest["prompt"],
                    extraction_prompt=manifest["extraction_prompt"], seed=SEED, temperature=0,
                    context=CONTEXT, max_output=MAX_OUTPUT)
    return settings, pairs


def _identity(alias, identity):
    hw, slots = identity["gpu_loaded"], identity["slots"]
    _fields(hw, "name", "driver", "total_mib", "free_mib")
    small = alias == ALIASES[0]
    _check(hw["name"] in ("Tesla T4", "NVIDIA T4") and re.fullmatch(r"\d+(?:\.\d+)+", hw["driver"])
           and type(hw["total_mib"]) is type(hw["free_mib"]) is int
           and 14000 <= hw["total_mib"] <= 16384 and 0 <= hw["free_mib"] < hw["total_mib"]
           and type(slots) is int and slots in ((4, 2, 1) if small else (2, 1)), "Identitas GPU berbeda.")
    layers = ["33", "33"] if small else ["48" if slots == 2 else "44", "63"]
    flags = ["--host", "127.0.0.1", "--port", str(PORT), "--offline", "--no-webui", "--no-ui-mcp-proxy",
             "--verbosity", "4", "--jinja", "--reasoning", "off", "--n-gpu-layers", "99" if small else layers[0],
             "--flash-attn", "on", "--ctx-size", str(CONTEXT*slots), "--parallel", str(slots),
             "--batch-size", "512", "--ubatch-size", "128", "--timeout", "600"]
    template, tokenizer = _FINGERPRINTS[alias]
    expected = dict(alias=alias, gguf=proof.sealion_manifest(alias), gpu_loaded=hw, layers=layers,
                    template_sha256=template, tokenizer_sha256=tokenizer, slots=slots, flags=flags)
    _check(identity == expected, "Identitas model atau konfigurasi T4 berbeda.")
    return hw["name"], hw["driver"], hw["total_mib"]


def _metadata(call, extraction=False):
    _fields(call, "model", "seconds", "usage", "request_sha256", "finish", *(["content"] if extraction else []))
    usage = call["usage"]
    _fields(usage, "prompt_tokens", "completion_tokens", "total_tokens", "prompt_tokens_details")
    _fields(usage["prompt_tokens_details"], "cached_tokens")
    n, m, total = (usage[k] for k in ("prompt_tokens", "completion_tokens", "total_tokens"))
    cached = usage["prompt_tokens_details"]["cached_tokens"]
    _check(type(n) is type(m) is type(total) is type(cached) is int and n + m == total and 0 <= cached <= n
           and type(call["seconds"]) in (int, float) and call["finish"] in ("stop", "length")
           and (not extraction or call["content"] is None or isinstance(call["content"], str)),
           "Metadata panggilan tidak sah.")


def _outputs(alias, batch, stored):
    # The VM completion order can differ from submission order. Join by the
    # hash of the entire payload, never by ordinal position or model text.
    lookup = {input_hash([body]): key for key, body in batch.items()}
    _check(len(lookup) == len(batch) and stored.keys() <= lookup.keys(), "Sidik ekstraksi tidak dikenal.")
    outputs, decoded = {}, {}
    for digest, response in stored.items():
        key = lookup[digest]
        _check(response["request_sha256"] == digest, "Kunci ekstraksi berbeda.")
        _metadata(response, extraction=True)
        decoded[key] = proof.extraction(alias, batch[key], response)
        outputs[key] = response
    return outputs, decoded


def _load(folder, manifest, requests):
    settings, pairs = _plan(manifest, requests)
    index = _read(folder / "copies.json")
    allowed = {stem for alias in ALIASES for stem in (alias, "directions-" + alias)}
    _check(index and index.keys() <= allowed and {p.stem for p in folder.glob("*.partial")} == index.keys(),
           "Indeks salinan tidak lengkap atau memuat berkas asing.")
    parts, hardware = {}, set()
    for stem, mark in index.items():
        alias = stem.removeprefix("directions-")
        directions = stem != alias
        _fields(mark, "file", "sha", "count")
        count = mark["count"]
        prefix = stem if directions else "copy-" + alias
        _check(type(count) is int and (0 < count <= len(pairs) if directions
               else count in range(0, _COUNTS[alias]+1, 20))
               and mark["file"] == f"{prefix}-{count}.json" and re.fullmatch("[a-f0-9]{64}", mark["sha"]),
               "Nama, jumlah, atau sidik salinan tidak sah.")
        part = _read(folder / (stem + ".partial"), mark["sha"])
        fields = ("identity", "rows") if directions else ("model", "extractions")
        _fields(part, "partial", "settings", "alias", *fields)
        _check(part["partial"] is True and part["alias"] == alias and input_hash([part["settings"]]) == input_hash([settings]),
               "Versi atau rute salinan berbeda.")
        identity = part["identity"] if directions else part["model"]["identity"]
        hardware.add(_identity(alias, identity))
        dest = parts.setdefault(alias, dict(settings=settings.copy(), identity=identity, results={},
                                            extractions={}, decoded={}, copies={}))
        _check(dest["identity"] == identity and len(hardware) == 1, "Identitas antarfragmen berbeda.")
        dest["copies"][stem] = mark
        if directions:
            lock = input_hash([settings, {k: v for k, v in identity.items() if k != "gpu_loaded"}])
            _check(len(part["rows"]) == count, "Jumlah arah berbeda.")
            records = {}
            for key, row in part["rows"].items():
                _fields(row, "key", "record", "digest", "lock")
                _check(key == row["key"] and row["lock"] == lock and row["digest"] == input_hash([row["record"]]),
                       "Kunci, konfigurasi atau sidik arah berbeda.")
                records[key] = row["record"]
        else:
            model = part["model"]
            _fields(model, "results", "results_sha256", "identity", "resumed", "pilot_seconds", "inference_seconds")
            records = model["results"]
            pilot, elapsed = model["pilot_seconds"], model["inference_seconds"]
            _check(type(model["resumed"]) is int and model["resumed"] == 0
                   and type(pilot) in (int, float) and type(elapsed) in (int, float)
                   and 0 < pilot <= elapsed <= manifest["max_process_ccu"] * 3600
                   and records.keys() == pairs.keys() and model["results_sha256"] == input_hash([records])
                   and len(part["extractions"]) == count, "Hasil model atau jumlah ekstraksi berbeda.")
            dest.update(resumed=0, pilot_seconds=pilot, inference_seconds=elapsed)
            dest["extractions"], dest["decoded"] = _outputs(alias, requests["extraction"][alias], part["extractions"])
        previous = dest["results"]
        for key, record in records.items():
            _check(key in pairs and (key not in previous or input_hash([previous[key]]) == input_hash([record])),
                   "Arah tidak dikenal atau salinan bertentangan.")
        # A model snapshot always contains the full direction set. Preserve
        # its original order regardless of the ordering in copies.json.
        if not directions or not previous:
            dest["results"] = records
    for alias, part in parts.items():
        for key, record in part["results"].items():
            _fields(record, "calls", "replies", "error")
            for call in record["calls"]:
                _metadata(call)
            proof.validate_record(alias, pairs[key], record)
        directions_done = part["results"].keys() == pairs.keys()
        texts_done = part["extractions"].keys() == requests["extraction"][alias].keys()
        part.update(directions_complete=directions_done, extractions_complete=texts_done,
                    complete=directions_done and texts_done, results_sha256=input_hash([part["results"]]),
                    extractions_sha256=input_hash([part["extractions"]]))
    return parts


def read_parts(folder, manifest, requests):
    """Return present aliases only, with unmodified records and keyed extraction envelopes."""
    try:
        return _load(Path(folder), manifest, requests)
    except (KeyError, TypeError, IndexError, AttributeError, OSError, RecursionError) as exc:
        raise ValueError("Salinan T4 tidak dapat diverifikasi.") from exc
