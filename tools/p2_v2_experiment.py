"""Freeze, run or independently replay the extraction-only Recast v2 diagnostic."""
from __future__ import annotations
import argparse
from collections import Counter
from hashlib import sha256
import io
import json
import math
from pathlib import Path
import tempfile
from types import SimpleNamespace
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from recast.model_identity import file_sha256
from tools import p2_extraction_v2 as engine, p2_v2_worker as worker, p2_v2_delivery as delivery
from tools import p2_l4_verify as proof, p2_t4_fragments as fragments, p2_t4_server as server
from tools.colab_compare import ALIASES, SEED, CONTEXT, MAX_OUTPUT, LLAMA_REV
from tools.colab_routed import payload
from tools.p2_l4_plan import H, ROOT, HERE, git
from tools.p2_l4_report import save_or_check
from tools.p2_routed import ROUTE
from tools.p2_v2_score import score_extraction
from tools.pair_data import input_hash, load, read_report

FOLDER = HERE / "l4_extraction_v2"
TAG = "recast-p2-extraction-v2"
PINNED = ("tools/p2_extraction_v2.py", "tools/p2_v2_score.py", "tools/p2_v2_worker.py",
          "tools/p2_v2_delivery.py", "tools/p2_v2_experiment.py", "tools/p2_l4_verify.py",
          "tools/p2_t4_fragments.py", "tools/p2_t4_server.py", "tools/p2_l4_delivery.py",
          "tools/p2_t4_series.py", "tests/test_p2_extraction_v2.py", "docs/P2_EXTRACTION_V2.md")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()


def plan(cases):
    batches = {alias: {} for alias in ALIASES}
    for row in cases:
        alias = ROUTE[row["group"]]
        for field in ("source", "equivalent", "changed"):
            text = row[field]
            data, schema = engine.contract(text)
            key = input_hash([text])
            require(all(key not in rows for rows in batches.values()), "Teks ganda.")
            batches[alias][key] = payload(alias, engine.PROMPT, data, schema)
    require({k:len(v) for k,v in batches.items()} == worker.COUNTS, "Jumlah teks berbeda.")
    return dict(extraction={a:dict(sorted(b.items())) for a,b in batches.items()}, prompt=engine.fingerprint())


def controls():
    from tests.test_p2_extraction_v2 import synthetic
    cases, answers = synthetic()
    result = score_extraction(cases, answers)
    total = result["total"]
    require((total["complete"], total["b_matches"], total["c_different"], total["c_leaks"],
             total["asymmetric"], result["automatic_release"]) == (180,60,60,0,0,False),
            "Kontrol pembanding gagal.")
    return dict(synthetic=True, model_calls=0, cases_sha256=input_hash(cases), replies_sha256=input_hash([answers]),
                total=total, by_group=result["by_group"])


def archive(plan, revision):
    # Reuse only the attested VM dependencies. Always replace both requests and snapshot.
    with ZipFile(proof.OUT/"blind.zip") as original:
        files = {k: original.read(k) for k in original.namelist() if k not in ("requests.json","snapshot.json")}
    files["requests.json"] = encode(plan)
    files["snapshot.json"] = encode(dict(revision=revision, files={k:sha256(b).hexdigest() for k,b in files.items()}))
    stream = io.BytesIO()
    with ZipFile(stream, "w") as z:
        for k,b in sorted(files.items()):
            z.writestr(ZipInfo(k), b, compress_type=ZIP_DEFLATED)
    with ZipFile(io.BytesIO(stream.getvalue())) as z, tempfile.TemporaryDirectory() as tmp:
        z.extractall(tmp)
        stub = SimpleNamespace(ROOT=Path(tmp), read_report=read_report, file_sha256=file_sha256,
                               ALIASES=ALIASES, SEED=SEED, MAX_OUTPUT=MAX_OUTPUT)
        require(worker.read_inputs(stub)[1] == plan, "Paket tidak dapat dibaca di VM.")
    return stream.getvalue()


def build():
    original, _ = proof.checked_plan()
    revision = git("rev-parse", "refs/tags/"+TAG+"^{commit}")
    for k in PINNED:
        require((ROOT/k).read_text().rstrip("\n") == git("show", revision+":"+k), "Kode berubah " + k)
    check = controls()
    requests = plan(load(H))
    blob = archive(requests, revision)
    manifest = dict(revision=revision, bundle=sha256(blob).hexdigest(), blind=input_hash([requests]),
                    files={k:file_sha256(ROOT/k) for k in PINNED}, text_counts=worker.COUNTS,
                    prior_package=original["bundle"], cases_sha256=file_sha256(H), prompt=requests["prompt"],
                    controls_sha256=input_hash([check]), platform="L4", layers=worker.LAYERS,
                    close_if=dict(minimum_free_matches=10, max_c_matches=0, max_asymmetric=0),
                    diagnostic_only=True, automatic_release=False, training_approval=None)
    return manifest, requests, blob, check


def check(folder, built):
    manifest, requests, blob, local = built
    require(read_report(folder/"manifest.json") == manifest and read_report(folder/"controls.json") == local
            and (folder/"blind.zip").read_bytes() == blob, "Paket atau catatan lokal berbeda.")
    return requests


def prepare(folder, built):
    require(not git("status", "--porcelain") and git("rev-parse","HEAD") == built[0]["revision"],
            "Siapkan dari komit terkunci.")
    folder.mkdir(mode=0o700)
    (folder/"blind.zip").write_bytes(built[2])
    save_or_check(folder/"controls.json", built[3])
    save_or_check(folder/"manifest.json", built[0])
    check(folder, built)


def verify_panel(alias, model, hardware, batch, lines):
    ident = model["identity"]
    loaded, flags = ident["gpu_loaded"], ident["flags"]
    require(ident["alias"] == alias and ident["gguf"] == proof.sealion_manifest(alias)
            and ident["layers"] == worker.LAYERS[alias] and ident["slots"] == 4
            and all(loaded[k] == hardware[k] for k in ("name","driver","total_mib"))
            and 0 <= loaded["free_mib"] < hardware["free_mib"]
            and (ident["template_sha256"],ident["tokenizer_sha256"]) == fragments._FINGERPRINTS[alias],
            "Identitas model atau GPU berbeda.")
    for flag, value in (("--n-gpu-layers","99"), ("--parallel","4"), ("--ctx-size",str(CONTEXT*4)),
                        ("--reasoning","off"), ("--flash-attn","on")):
        require(flags.count(flag)==1 and flags[flags.index(flag)+1]==value, "Opsi server berubah.")
    require(any(line.startswith(alias+" SHA-256 cocok "+ident["gguf"]["sha256"]+" ") for line in lines)
            and lines.count(f"READY {alias} {worker.LAYERS[alias]} 4") == 1
            and lines.count(f"TEXTS {alias} {len(batch)} / {len(batch)}") == 1, "Log model tidak lengkap.")
    entries = model["extractions"]
    require(set(entries) == set(batch) and model["extractions_sha256"] == input_hash([entries]),
            "Keluaran ekstraksi berbeda.")
    decoded = {}
    for k, response in entries.items():
        fragments._metadata(response, extraction=True)
        decoded[k] = proof.extraction(alias, batch[k], response)
    return decoded


def report(folder, built):
    requests = check(folder, built)
    record = read_report(folder/"session.json")
    expected, _ = delivery.payload(folder)
    proof.check_receipt(record, read_report(folder/"receipt.json"), expected, delivery.START)
    for k,path in (("raw_sha256","raw.json"), ("run_log_sha256","run.log")):
        require(file_sha256(folder/path) == record[k], "Sidik hasil atau log berbeda.")
    lines = (folder/"run.log").read_text(errors="replace").splitlines()
    require(f"SERVER {server.TAG} {server.COMMIT} L4" in lines and
            f"RELEASE {server.ARTIFACT} {server.HASH}" in lines and
            all(x==f"RELEASE cudart-{server.ARTIFACT} {server.CUDA_HASH}" for x in lines if x.startswith("RELEASE cudart-")),
            "Versi server tidak cocok.")
    raw = read_report(folder/"raw.json")
    proof.check_copies(folder,raw)
    hw = raw["gpu"]
    require(raw["settings"] == dict(bundle=record["bundle"], revision=record["revision"], llama_cpp=LLAMA_REV,
            server_sha256=fragments._SERVER, blind=input_hash([requests]), prompt=engine.fingerprint(),
            seed=SEED, temperature=0, context=CONTEXT, max_output=MAX_OUTPUT), "Konfigurasi inferensi berbeda.")
    require(hw["name"] == record["gpu"] == "NVIDIA L4" and hw["total_mib"]==record["total_mib"]
            and 18000 <= hw["free_mib"] <= hw["total_mib"] and set(raw["models"])==set(ALIASES)
            and raw["diagnostic_only"] is True and raw["simulated"] is False and raw["human_decision"] is None
            and raw["balance"]==record["active"]["balance"] and raw["cap"] == record["cap"]
            and 0 < raw["hourly"] == record["active"]["hourly"] <= 6
            and 0 < raw["preparation_seconds"] <= raw["elapsed_seconds"] <= record["wall_seconds"]
            and math.isclose(raw["estimated_ccu"], raw["elapsed_seconds"]*raw["hourly"]/3600), "Sesi tidak sah.")
    decoded = {a:verify_panel(a,raw["models"][a],hw,requests["extraction"][a],lines) for a in ALIASES}
    result = score_extraction(load(H),decoded)
    result["runtime"] = dict(gpu=hw["name"], layers=worker.LAYERS, raw_sha256=record["raw_sha256"],
                             log_sha256=record["run_log_sha256"], revision=record["revision"],
                             manifest_sha256=record["manifest_sha256"],
                             finishes={a:dict(Counter(r["finish"] for r in m["extractions"].values()))
                                       for a,m in raw["models"].items()})
    save_or_check(folder/"score.json",result)
    for k,v in result["by_group"].items():
        print(k, v["raw_certainty"], "valid", v["complete"], "B", v["b_matches"], "C", v["c_leaks"])
    print("Alasan penutupan", result["close_reasons"])
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode", choices=("control","prepare","check","run-l4","resume","report"))
    p.add_argument("--folder",type=Path,default=FOLDER)
    args=p.parse_args()
    if args.mode=="control":
        print(controls()["total"])
    else:
        package = build()
        if args.mode=="prepare":
            prepare(args.folder, package)
        else:
            check(args.folder,package)
            if args.mode=="run-l4":
                delivery.run(args.folder,package[0]["revision"])
            elif args.mode=="resume":
                delivery.resume(args.folder)
            if args.mode in ("run-l4","resume","report"):
                report(args.folder,package)
            else:
                print(package[0]["bundle"], package[0]["text_counts"])
