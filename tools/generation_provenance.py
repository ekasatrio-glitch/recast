"""Private run metadata. Only draft generation reads local model weights."""

from __future__ import annotations

import configparser
import hashlib
import inspect
from pathlib import Path
import re
import subprocess

from recast import llm
from recast.model_identity import file_sha256 as _file_hash
from tools.pair_data import input_hash, load, save

ROOT = Path(__file__).resolve().parents[1]
_CODE = {
    "preparation": "tools/lora_data.py",
    "generation": "tools/draft_generation.py",
    "provenance": "tools/generation_provenance.py",
    "data": "tools/pair_data.py",
    "export": "tools/pair_export.py",
    "manifest": "tools/corpus_manifest.py",
    "overlap": "tools/corpus_overlap.py",
    "heldout": "tools/heldout.py",
    "client": "recast/llm.py",
    "messages": "recast/medical_messages.py",
    "identity": "recast/model_identity.py",
    "contracts": "recast/contracts.py",
    "documents": "recast/documents.py",
    "pipeline": "recast/pipeline.py",
    "filter": "recast/pair_checks.py",
    "indonesian": "recast/indonesian_pairs.py",
    "clauses": "recast/indonesian_clauses.py",
    "alignment": "recast/indonesian_alignment.py",
    "units": "recast/indonesian_units.py",
    "comparisons": "recast/indonesian_comparisons.py",
    "editorial": "recast/indonesian_editorial.py",
    "observations": "recast/indonesian_observations.py",
    "reports": "recast/indonesian_reports.py",
    "counts": "recast/indonesian_counts.py",
    "equivalence": "recast/equivalence.py",
    "evaluation": "recast/evaluation.py",
}
_TAG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")


def _commit():
    if not (ROOT / ".git").exists():
        return None
    try:
        command = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=ROOT,
                                 capture_output=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return None  # An unpacked checkout still has the code digests.
    sha = command.stdout.strip()
    return sha.decode("ascii") if re.fullmatch(b"[a-f0-9]{40,64}", sha) else None


def common_metadata(rows, styles, schema, options):
    """The part that build can verify directly, without a model or a router."""
    manifest = rows[0].get("manifest_hash") if rows else None
    if (manifest is not None and (not isinstance(manifest, str) or not re.fullmatch("[a-f0-9]{64}", manifest))
            or any(row.get("manifest_hash") != manifest for row in rows)):
        raise ValueError("Hash manifest tidak sah atau tidak konsisten.")
    return {
        "version": 1, "commit": _commit(),
        "code_sha256": {key: _file_hash(ROOT / filename) for key, filename in _CODE.items()},
        "input_hash": input_hash(rows), "manifest_hash": manifest,
        "prompts_sha256": input_hash([styles]), "schema_sha256": input_hash([schema]),
        "options": dict(options),
    }


def _component(settings, key, weights):
    path = settings.get(key + "-file")
    if path:
        return {"source": "file", "sha256": _file_hash(llm.ROOT / path)}
    if value := settings.get(key):
        return {"source": "preset", "sha256": hashlib.sha256(value.encode()).hexdigest()}
    return {"source": "gguf", "sha256": weights}


def _model(client, revision):
    if revision is not None and (not isinstance(revision, str) or not _TAG.fullmatch(revision)):
        raise ValueError("Gunakan tag atau hash revisi model yang sah.")
    if not hasattr(type(client), "generation_settings"):
        # Compatibility clients may have no local model files. Identify them
        # explicitly without pretending to have verified any weights.
        identity = {"type": type(client).__qualname__}
        for key in ("model", "fingerprint", "max_output"):
            value = getattr(client, key, None)
            if isinstance(value, (str, int)):
                identity[key] = value
        return {"id": "custom", "revision": revision, "identity_sha256": input_hash([identity])}

    try:
        settings = client.generation_settings()
    except (configparser.Error, llm.ModelError):
        raise ValueError("Preset model berubah atau tidak dapat dibaca.") from None
    weights = _file_hash(llm.ROOT / settings["model"])
    alias = client.model if _TAG.fullmatch(client.model) else hashlib.sha256(client.model.encode()).hexdigest()
    return {
        "id": alias, "revision": revision or weights, "weights_sha256": weights,
        "router_sha256": input_hash([{"host": client.host, "port": client.port}]),
        "preset_sha256": input_hash([settings]), "max_output": client.max_output,
        "tokenizer": _component(settings, "tokenizer", weights),
        "chat_template": _component(settings, "chat-template", weights),
    }


def describe(common, client, seed, revision):
    # llama.cpp reserves UINT32_MAX for a random seed.
    if type(seed) is not int or not 0 <= seed < 2**32 - 1:
        raise ValueError("Seed generasi harus berupa bilangan bulat 0–4294967294.")
    parameters = inspect.signature(client.complete).parameters.values()
    seeded = any(p.name == "seed" or p.kind == p.VAR_KEYWORD for p in parameters)
    run = {**common, "model": _model(client, revision), "seed": seed, "seed_sent": seeded}
    return {**run, "generation_hash": input_hash([run])}


def _read(path):
    records = load(path)
    if len(records) != 1:
        raise ValueError("Catatan generasi tidak sah.")
    record = records[0]
    digest = record.pop("generation_hash", None)
    if digest != input_hash([record]):
        raise ValueError("Hash catatan generasi tidak cocok.")
    return {**record, "generation_hash": digest}


def register(path, metadata, has_cache):
    if has_cache:
        if not path.is_file() or _read(path) != metadata:
            raise ValueError("Catatan generasi hilang atau versi berubah.")
    else:
        # A failed first request leaves no drafts to reuse. A new run may
        # replace its record, but never an unrelated file.
        if path.exists() and path.stat().st_size:
            _read(path)
        save(path, [metadata])


def verify(directory, drafts, common):
    path = directory / "generation.json"
    if path.is_symlink():
        raise ValueError("Catatan generasi tidak boleh berupa symlink.")
    if not path.exists() or not path.stat().st_size:
        if any("generation_hash" in row or "input_hash" in row for row in drafts):
            raise ValueError("Catatan generasi hilang.")
        return None  # Unstamped manual import.
    run = _read(path)
    if any(run.get(k) != v for k, v in common.items()):
        raise ValueError("Versi data, kode atau instruksi berubah sejak generasi.")
    for draft in drafts:
        if any(draft.get(k) != run[k] for k in ("input_hash", "generation_hash")):
            raise ValueError("Versi draf dan catatan generasi tidak cocok.")
    return run
