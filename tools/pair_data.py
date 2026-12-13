"""Strict input validation and split-aware training pair preparation."""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import re

from recast.evaluation import words
from recast.equivalence import confirm_wording
from recast.medical_messages import paragraph_input, training_messages, validate_context
from recast.pair_checks import PairDecision, assess_pair
from tools.pair_export import publish
from tools.corpus_overlap import find_conflicts

SPLITS = {"train": "train.jsonl", "dev": "dev.jsonl", "test": "kunci.jsonl"}


def _unique_fields(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Kunci JSON ganda.")
    return obj


def _invalid_number(value):
    raise ValueError("Konstanta angka JSON tidak sah.")


def parse_jsonl(content: bytes) -> list[dict]:
    rows = []
    for n, line in enumerate(content.split(b"\n"), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line.decode("utf-8"), object_pairs_hook=_unique_fields, parse_constant=_invalid_number)
            if not isinstance(row, dict):
                raise ValueError
        except ValueError:
            raise ValueError(f"JSONL tidak sah pada baris {n}.") from None
        rows.append(row)
    return rows


def load(path: Path) -> list[dict]:
    if path.is_symlink():
        raise ValueError("Berkas data tidak boleh berupa symlink.")
    return parse_jsonl(path.read_bytes())


def jsonl(rows: list[dict]) -> str:
    return "".join(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n" for row in rows)


def save(path: Path, rows: list[dict]) -> None:
    publish(path.parent, {path.name: jsonl(rows)})


def input_hash(rows: list[dict]) -> str:
    payload = json.dumps(rows, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()


def index_rows(rows: list[dict]) -> dict[str, dict]:
    indexed = {}
    for row in rows:
        key = row.get("id")
        if not isinstance(key, str) or not key.strip() or key != key.strip():
            raise ValueError("ID tidak sah.")
        if key in indexed:
            raise ValueError("ID ganda.")
        indexed[key] = row
    return indexed


def generation_complete(row: dict) -> bool:
    text = row.get("ai")
    return (isinstance(text, str) and bool(text.strip()) and not text.rstrip().endswith(("...", "…"))
            and "\ufffd" not in text and not row.get("error") and not row.get("truncated")
            and row.get("finish_reason", "stop") == "stop"
            and row.get("status", "ok") in ("ok", "success", "complete", "completed"))


def validate_sources(rows: list[dict]) -> None:
    if not index_rows(rows):
        raise ValueError("Tidak ada paragraf sumber.")
    documents, groups = {}, {}
    positions = set()
    manifest = rows[0].get("manifest_hash")
    if manifest is not None and (not isinstance(manifest, str) or not re.fullmatch(r"[0-9a-f]{64}", manifest)):
        raise ValueError("Hash manifest tidak sah.")
    for row in rows:
        split = row.get("split")
        if not isinstance(split, str) or split not in SPLITS:
            raise ValueError("Bagian data tidak dikenal.")
        for field in ("doc", "original"):
            if not isinstance(row.get(field), str) or not row[field].strip():
                raise ValueError("Dokumen atau teks acuan kosong.")
        if row.get("manifest_hash") != manifest:
            raise ValueError("Versi manifest bercampur.")
        group = row.get("group_id", None if manifest else row["doc"])
        if not isinstance(group, str) or not group.strip():
            raise ValueError("Grup dokumen tidak sah.")
        if groups.setdefault(group, split) != split:
            raise ValueError("Grup dokumen yang sama terdapat di dua bagian.")
        if documents.setdefault(row["doc"], (split, group)) != (split, group):
            raise ValueError("Dokumen yang sama terdapat di dua bagian.")
        validate_context(row.get("section", ""), row.get("glossary", {}))
        if "position" in row:
            position = row["position"]
            if type(position) is not int or position < 0 or (row["doc"], position) in positions:
                raise ValueError("Posisi paragraf tidak sah atau ganda dalam dokumen.")
            positions.add((row["doc"], position))


def read_report(path: Path) -> dict:
    if path.is_symlink():
        raise ValueError("Berkas laporan tidak boleh berupa symlink.")
    report = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_fields,
                        parse_constant=_invalid_number)
    if not isinstance(report, dict):
        raise ValueError("Laporan tidak sah.")
    return report


def read_inventory(directory: Path) -> tuple[list[dict], dict]:
    """Check the input against split's original inventory, before generation or build."""
    rows = load(directory / "paragraphs.jsonl")
    validate_sources(rows)
    path = directory / "split-report.json"
    manifest = rows[0].get("manifest_hash")
    if manifest and not path.is_file():
        raise ValueError("Laporan manifest tidak tersedia.")
    report = {}
    if path.exists():
        report = read_report(path)
        sizes = Counter(row["split"] for row in rows)
        if (report.get("manifest_hash") != manifest
                or (("input_hash" in report or "manifest_hash" in report) and report.get("input_hash") != input_hash(rows))
                or any(report.get(f"{s}_paragraphs", None if manifest else sizes[s]) != sizes[s] for s in SPLITS)):
            raise ValueError("Paragraf tidak sesuai dengan laporan pembagian.")
        if manifest:
            totals = report.get("manifest_totals")
            if not isinstance(totals, dict) or type(report.get("pilot")) is not bool:
                raise ValueError("Inventaris manifest tidak lengkap.")
            selected = {"train", "dev"}
            if report.get("test_only"):
                selected = {"test"}
            elif report.get("include_test"):
                selected.add("test")
            for split in SPLITS:
                part = totals.get(split)
                if not isinstance(part, dict) or type(part.get("paragraphs")) is not int or part["paragraphs"] < 0:
                    raise ValueError("Inventaris bagian tidak sah.")
                if report["pilot"]:
                    expected = part.get("pilots")
                else:
                    expected = part["paragraphs"] if split in selected else 0
                if sizes[split] != expected:
                    raise ValueError("Bagian yang diminta tidak sesuai dengan inventaris.")
    return rows, report


def read_sources(directory: Path) -> list[dict]:
    return read_inventory(directory)[0]


def validate_drafts(rows: list[dict], drafts: dict[str, dict]) -> None:
    if drafts.keys() - {r["id"] for r in rows}:
        raise ValueError("Ada ID draf di luar pekerjaan.")
    # Old, manually prepared files can still be checked as a single batch.
    # Never mix them with a stamped generation or combine incompatible runs.
    if any("input_hash" in d or "generation_hash" in d for d in drafts.values()):
        source = input_hash(rows)
        run = next(iter(drafts.values())).get("generation_hash")
        if not isinstance(run, str) or not run or any(
            d.get("input_hash") != source or d.get("generation_hash") != run for d in drafts.values()
        ):
            raise ValueError("Versi data atau generasi tidak cocok.")

    for row in rows:
        draft = drafts.get(row["id"], {})
        if draft.get("split", row["split"]) != row["split"]:
            raise ValueError("Bagian draf dan acuan berbeda.")
        if draft.get("doc", row["doc"]) != row["doc"]:
            raise ValueError("Dokumen draf dan acuan berbeda.")
        for field in ("group_id", "manifest_hash"):
            if field in draft and draft[field] != row.get(field):
                raise ValueError("Grup atau manifest draf dan acuan berbeda.")


def _overlap_reasons(rows, drafts, external):
    # Preserve test over dev and dev over train. Keep one reason per ID,
    # even if it collides with many paragraphs or on both sides of a pair.
    priority = {"near": 1, "span12": 2, "exact": 3}
    reasons = {}
    for conflict in find_conflicts(rows, drafts) + external:
        key, code = conflict["id"], conflict["reason"]
        if key not in reasons or priority[code] > priority[reasons[key]]:
            reasons[key] = code
    return reasons


def _assess(original: str, draft: dict) -> PairDecision:
    if not draft:
        return PairDecision("incomplete", "not_generated", 0.0)
    if not generation_complete(draft):
        return PairDecision("incomplete", "generation_incomplete", 0.0)
    if not isinstance(draft.get("style"), str) or not draft["style"].strip():
        return PairDecision("incomplete", "missing_style", 0.0)
    return assess_pair(original, draft["ai"])


def _reviewed(decision: PairDecision, review: dict, pair_hash: str) -> PairDecision:
    if review.get("pair_hash") != pair_hash:
        raise ValueError("Tinjauan tidak cocok dengan versi pasangan.")
    verdict = review.get("decision")
    # Hard failures require a fresh draft. A reviewer may also veto an automatic pass.
    if (verdict not in ("accept", "reject") or decision.status in ("reject", "incomplete")
            or (verdict == "accept" and decision.status != "review")):
        raise ValueError("Putusan penelaah tidak berlaku untuk status pasangan.")
    return PairDecision(verdict, f"reviewer_{verdict}", decision.chrf)


def prepare_pairs(rows: list[dict], ai_rows: list[dict], system: str, *, reviews=None, heldout=None,
                  semantic_model=None):
    """Account for every expected ID. Only the CLI publishes complete batches."""
    validate_sources(rows)
    drafts = index_rows(ai_rows)
    validate_drafts(rows, drafts)
    overlaps = _overlap_reasons(rows, drafts, heldout or [])
    by_id = index_rows(reviews or [])
    if by_id.keys() - {row["id"] for row in rows}:
        raise ValueError("ID tinjauan di luar pekerjaan.")
    outputs = {row["split"]: [] for row in rows}
    decisions = {}
    counts = dict.fromkeys(("accept", "reject", "review", "incomplete"), 0)
    dropped = Counter()
    for row in rows:
        key, split = row["id"], row["split"]
        draft = drafts.get(key, {})
        auto = _assess(row["original"], draft)
        if key in overlaps and auto.status not in ("incomplete", "reject"):
            code = overlaps[key]
            status = "review" if code == "near" else "reject"
            auto = PairDecision(status, "overlap_" + code, auto.chrf)
        if key in overlaps and by_id.get(key, {}).get("decision") == "accept":
            raise ValueError("Konflik antarbagian harus diselesaikan sebelum persetujuan isi.")
        pair_hash = input_hash([row, draft])
        decision = _reviewed(auto, by_id[key], pair_hash) if key in by_id else auto
        # Human decisions, test keys, incomplete work and split conflicts are never adjudicated here.
        if (semantic_model is not None and split != "test" and key not in by_id and key not in overlaps
                and auto.reason == "terms_changed" and confirm_wording(semantic_model, row["original"], draft["ai"])):
            decision = PairDecision("accept", "bidirectional_evidence", auto.chrf)
        decisions[key] = {"split": split, "pair_hash": pair_hash, **asdict(decision)}
        if key in by_id or decision.reason == "bidirectional_evidence":
            decisions[key].update(auto_status=auto.status, auto_reason=auto.reason)
        counts[decision.status] += 1
        if decision.status != "accept":
            dropped[decision.reason] += 1
            continue
        if split in ("dev", "test"):
            outputs[split].append({"id": key, "file": row["doc"], "original": row["original"],
                                   "ai": draft["ai"], "ai_source": f"lora-data:{draft['style']}"})
    # Provide the same context available at inference. Never expose a neighbouring
    # gold target, a rejected draft, or a non-adjacent paragraph from a sparse pilot.
    eligible = [r for r in rows if r["split"] == "train" and decisions[r["id"]]["status"] == "accept"]
    context = {(r["doc"], r["position"]): drafts[r["id"]]["ai"] for r in eligible if "position" in r}
    for row in eligible:
        key, pos, doc = row["id"], row.get("position"), row["doc"]
        draft = drafts[key]
        data = paragraph_input(draft["ai"], section=row.get("section", ""), glossary=row.get("glossary"),
                               previous=context.get((doc, pos - 1), "") if pos is not None else "",
                               following=context.get((doc, pos + 1), "") if pos is not None else "")
        outputs["train"].append({"id": key, "style": draft["style"],
                                 "messages": training_messages(data, row["original"], system)})
    report = {
        "expected": len(rows), "counts": counts, "decisions": decisions, "dropped": dict(dropped),
        "ready": counts["incomplete"] == 0 and all(outputs.values()),
        "input_hash": input_hash(rows), "drafts_hash": input_hash(ai_rows),
        "manifest_hash": rows[0].get("manifest_hash"), "overlaps": overlaps,
        "training_prompt_sha256": hashlib.sha256(system.encode("utf-8")).hexdigest(),
        "generation_hash": ai_rows[0].get("generation_hash") if ai_rows else None,
        "files": [SPLITS[s] for s in outputs],
        **{f"{s}_pairs": len(outputs.get(s, [])) for s in SPLITS},
        "train_words": sum(len(words(t["messages"][2]["content"])) for t in outputs.get("train", [])),
    }
    return outputs, report
