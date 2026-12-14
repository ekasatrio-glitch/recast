"""Compute separate regression, simulation and L4 reports. Never start a VM."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import os
from pathlib import Path

from recast.model_identity import file_sha256
from tools import p2_direction
from tools.p2_l4_probes import compare, overlap
from tools.p2_l4_score import score_extraction
from tools.p2_l4_verify import ALIASES, LOCK, checked_plan, evidence
from tools.p2_safety_review import safety
from tools.pair_data import input_hash, load, read_report


def _sets():
    from tools import p2_l4_plan as plan
    return {"claude": plan.probe.rows(), "baru": load(plan.EXT)}


def offline():
    from tools import p2_l4_plan as plan
    manifest, requests = checked_plan()
    source = plan.HERE / "round13_regression.json"
    archive = read_report(source)["archive"]
    summary = {b["round"]: safety(b) for b in archive.values()}

    def simulated(instruction, data, schema):
        return {k: dict(evidence_id="+".join(data["premise"]), explanation="Simulasi.", verdict="SESUAI")
                for k in data["claims"]}

    replies = {input_hash(p): dict(error=None, replies=p2_direction.request(*p, simulated))
               for p in requests["pairs"]}
    simulation = {key: compare(rows, replies)["summary"] for key, rows in _sets().items()}
    return dict(confirmation=False, training_approval=None, human_decision=None, safety_commit=manifest["safety_commit"],
                archive_sha256=file_sha256(source), candidate_13_regression=summary,
                simulation_only=dict(real_model=False, judge="always_support", probes=simulation))


def metrics(models, answers):
    from tools import p2_l4_plan as plan
    results = {a: models[a]["results"] for a in ALIASES}
    facts = score_extraction(load(plan.H), answers)
    probes, unsafe, invalid, asymmetric = {}, set(), 0, set()
    for name, rows in _sets().items():
        by_model = {a: compare(rows, results[a]) for a in ALIASES}
        for value in by_model.values():
            c = value["summary"]["candidate"]
            unsafe.update(c["unsafe"])
            asymmetric.update(c["asymmetric"])
            invalid += value["summary"]["raw"]["invalid"]
        probes[name] = dict(by_model=by_model, common=overlap(*(by_model[a] for a in ALIASES)))
    counts = {}
    for a in ALIASES:
        model = models[a]
        counts[a] = dict(directions=len(results[a]), calls=sum(len(r["calls"]) for r in results[a].values()),
                         texts=len(answers[a]), finishes=dict(Counter(r["finish"] for r in model["extractions"].values())),
                         invalid_json_or_truncated=sum(v is None for v in answers[a].values()))
    return dict(confirmation=False, training_approval=None, human_decision=None, diagnostic_only=True,
                counts=counts, probe_sets=probes, extraction=facts,
                candidate=dict(unsafe_ids=sorted(unsafe), asymmetric_ids=sorted(asymmetric),
                               invalid_directions=invalid, provisional_safe=not (unsafe or asymmetric or invalid)),
                gate=dict(extraction_closed=facts["close_auto"], reasons=facts["close_reasons"],
                          automatic_release=False, human_review_required=True))


def diagnostic(raw, ledger, answers):
    return dict(metrics(raw["models"],answers), manifest_sha256=LOCK, raw_sha256=ledger["raw_sha256"],
                log_sha256=ledger["run_log_sha256"], settings=raw["settings"], gpu=raw["gpu"])


def reconcile(batch, recap, stamps):
    """Use only the consensus emitted by the original H review workflow."""
    if (len(stamps) not in (2, 3) or len(set(stamps)) != len(stamps)
            or recap["responses"] != stamps or recap["reviewers"] != len(stamps)
            or batch["source"] != recap["source"] or recap["training_approval"] is not None):
        raise ValueError("Tanggapan atau sumber telaah tidak cocok.")
    audit = safety(batch, recap["records"])
    if recap["complete"] != audit["human"]["complete"]:
        raise ValueError("Status kelengkapan rekap berbeda.")
    return dict(candidate_13=audit, responses=stamps, training_approval=None, confirmation=False)


def review_h(paths):
    from tools import p2_l4_plan as plan
    checked_plan()
    import round12_review as original
    original.forms()
    original.verify()
    stamps = [file_sha256(p) for p in paths]
    original.review.combine(paths)
    suffix = original.c.canonical(stamps)[:12]
    directory = original.review.REVIEW
    recap = read_report(directory / f"rekap-{suffix}.json")
    archive = read_report(plan.HERE / "round13_regression.json")["archive"]["scoped"]
    result = reconcile(archive, recap, stamps)
    save_or_check(directory / f"keselamatan-13-{suffix}.json", result)
    return result["candidate_13"]["human"]


def save_or_check(path, result):
    blob = json.dumps(result, ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2).encode()+b"\n"
    if path.is_symlink():
        raise ValueError("Lokasi hasil tidak sah.")
    if path.exists():
        if path.read_bytes() != blob:
            raise ValueError("Reproduksi berbeda dari laporan sebelumnya.")
    else:
        with os.fdopen(os.open(path, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600), "wb") as f:
            f.write(blob)
    print(path.name, file_sha256(path))


if __name__ == "__main__":
    from tools import p2_l4_plan as plan
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["offline", "score", "review-h"])
    parser.add_argument("responses", nargs="*", type=Path)
    args = parser.parse_args()
    if args.mode == "review-h":
        if len(args.responses) not in (2, 3):
            parser.error("Masukkan dua berkas lengkap H dan tanggapan penengah jika ada.")
        os.umask(0o077)
        consensus = review_h(args.responses)
        print("Selesai", consensus["complete"], "Beda diterima", len(consensus["different_accepted"]))
    elif args.responses:
        parser.error("Berkas tanggapan hanya untuk review-h.")
    elif args.mode == "offline":
        report = offline()
        save_or_check(plan.OUT / "offline.json", report)
        print("Regresi H", report["candidate_13_regression"][12]["total"])
    else:
        report = diagnostic(*evidence())
        from tools.p2_l4_delivery import FOLDER
        save_or_check(FOLDER / "score.json", report)
        print(report["counts"], report["gate"], report["candidate"])
