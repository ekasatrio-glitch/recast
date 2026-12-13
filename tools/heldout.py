"""Compare private test material in a separate process, exposing only affected development IDs."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

from tools.corpus_overlap import compare_heldout
from tools.draft_generation import verify_generation
from tools.pair_data import (generation_complete, index_rows, input_hash, load, read_report, read_sources,
                             validate_drafts)
from tools.pair_export import publish, recover

REPORT = "overlap-report.json"


def _checker_hash():
    paths = (Path(__file__), Path(__file__).with_name("corpus_overlap.py"))
    return input_hash([{p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}])


def _batch(directory: Path, allowed: set[str]):
    if directory.is_symlink() or (directory / ".recast-export.pending").exists():
        raise ValueError("Folder data tidak sah atau masih menunggu pemulihan.")
    rows = read_sources(directory)
    if any(r["split"] not in allowed for r in rows):
        raise ValueError("Pisahkan sumber latih dan pengembangan dari uji akhir.")
    versions = load(directory / "ai.jsonl")
    drafts = index_rows(versions)
    validate_drafts(rows, drafts)
    verify_generation(directory, rows, versions)
    if len(drafts) != len(rows) or not all(
        generation_complete(d) and isinstance(d.get("style"), str) and d["style"].strip() for d in versions
    ):
        raise ValueError("Draf harus lengkap untuk memeriksa kedua sisi pasangan.")
    return rows, drafts


def audit(data: Path, test: Path) -> dict:
    """Run in the authorized environment only. Never publish text or test IDs."""
    recover(data)
    rows, drafts = _batch(data, {"train", "dev"})
    test_rows, test_drafts = _batch(test, {"test"})
    if rows[0].get("manifest_hash") != test_rows[0].get("manifest_hash"):
        raise ValueError("Kedua folder harus memakai manifest yang sama.")
    if ({r["doc"] for r in rows} & {r["doc"] for r in test_rows}
            or {r.get("group_id", r["doc"]) for r in rows} & {r.get("group_id", r["doc"]) for r in test_rows}):
        raise ValueError("Dokumen atau grup melintasi batas uji akhir.")
    collisions = compare_heldout(rows, drafts, test_rows, test_drafts)
    unique = sorted({(item["id"], item["reason"]) for item in collisions})
    report = {
        "version": 1, "checker_hash": _checker_hash(),
        "input_hash": input_hash(rows), "drafts_hash": input_hash(list(drafts.values())),
        "heldout_hash": input_hash([{"sources": test_rows, "drafts": test_drafts}]),
        "conflicts": [{"id": key, "reason": reason} for key, reason in unique],
    }
    report["report_hash"] = input_hash([report])
    publish(data, {REPORT: json.dumps(report, ensure_ascii=False, indent=2) + "\n"})
    return report


def checked_report(data: Path, rows: list[dict], drafts: list[dict]) -> dict | None:
    """Build needs only this report. Refuse stale decisions after any local change."""
    path = data / REPORT
    if path.is_symlink():
        raise ValueError("Laporan tumpang tindih tidak sah.")
    if not path.exists():
        return None
    report = read_report(path)
    ids = {r["id"] for r in rows if r["split"] != "test"}
    if (report.get("version") != 1
            or report.get("checker_hash") != _checker_hash()
            or report.get("report_hash") != input_hash([{k: v for k, v in report.items() if k != "report_hash"}])
            or report.get("input_hash") != input_hash(rows)
            or report.get("drafts_hash") != input_hash(drafts)
            or not isinstance(report.get("heldout_hash"), str)
            or not re.fullmatch(r"[a-f0-9]{64}", report["heldout_hash"])
            or not isinstance(report.get("conflicts"), list)):
        raise ValueError("Pemeriksaan uji akhir tidak cocok. Jalankan ulang check-overlap.")
    for item in report["conflicts"]:
        if (not isinstance(item, dict) or not isinstance(item.get("id"), str) or item["id"] not in ids
                or item.get("reason") not in ("exact", "span12", "near")):
            raise ValueError("Hasil pemeriksaan uji akhir tidak sah.")
    return report
