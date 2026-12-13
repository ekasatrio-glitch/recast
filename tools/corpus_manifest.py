"""Read verified, already-cleaned TXT files without re-splitting the corpus."""

from __future__ import annotations

import csv
import hashlib
import io
from pathlib import Path
import re

from recast.documents import read_document
from recast.evaluation import split_paragraphs, words
from tools.pair_data import SPLITS, index_rows, input_hash, load, validate_sources

FIELDS = {"doc_id", "file_code", "group_id", "split", "paragraphs", "words", "pilot_paragraph_id", "sha256_txt"}


def _read_manifest(path: Path) -> tuple[list[dict], str]:
    if path.is_symlink() or not path.is_file():
        raise ValueError("Berkas manifest tidak sah.")
    raw = path.read_bytes()
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    header = reader.fieldnames or []
    if len(header) != len(FIELDS) or set(header) != FIELDS:
        raise ValueError("Kolom manifest tidak sesuai.")

    entries, groups, hashes = [], {}, {}
    docs, files, pilots = set(), set(), set()
    for row in reader:
        if None in row or None in row.values():
            raise ValueError("Jumlah kolom baris manifest tidak sesuai.")
        doc, group, split = row["doc_id"], row["group_id"], row["split"]
        pilot, code = row["pilot_paragraph_id"], row["file_code"]
        if not all(re.fullmatch(r"[\w-]+", key) for key in (doc, group)) or split not in SPLITS:
            raise ValueError("ID dokumen, grup, atau bagian manifest tidak sah.")
        if groups.setdefault(group, split) != split:
            raise ValueError("Grup sumber melintasi batas bagian.")
        # A code identifies one direct child. Never enumerate or search the corpus folder.
        if not re.fullmatch(r"[\w-]+(?:\.txt)?", code, re.I):
            raise ValueError("Kode berkas manifest tidak sah.")
        name = code if code.lower().endswith(".txt") else code + ".txt"
        if doc in docs or name.casefold() in files:
            raise ValueError("Dokumen atau berkas ganda dalam manifest.")
        docs.add(doc)
        files.add(name.casefold())
        row["name"] = name
        if pilot:
            if split == "test" or pilot in pilots or not re.fullmatch(r"p[0-9a-f]{12}", pilot):
                raise ValueError("ID pilot ganda atau tidak sah.")
            pilots.add(pilot)
        if not re.fullmatch(r"[0-9a-fA-F]{64}", row["sha256_txt"]):
            raise ValueError("SHA-256 dokumen tidak sah.")
        # Flag an identical held-out document without opening the held-out file.
        if hashes.setdefault(row["sha256_txt"].lower(), split) != split:
            raise ValueError("Isi dokumen identik melintasi batas bagian.")
        for field in ("paragraphs", "words"):
            if not re.fullmatch(r"[1-9][0-9]*", row[field]):
                raise ValueError("Jumlah paragraf atau kata tidak sah.")
            row[field] = int(row[field])
        entries.append(row)
    if not entries:
        raise ValueError("Manifest kosong.")
    return entries, hashlib.sha256(raw).hexdigest()


def _read_doc(root: Path, entry: dict, digest: str) -> list[dict]:
    path = root / entry["name"]
    if path.is_symlink() or not path.is_file():
        raise ValueError("Berkas TXT yang diminta tidak tersedia atau berupa symlink.")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != entry["sha256_txt"].lower():
        raise ValueError("SHA-256 berkas TXT tidak cocok.")
    text = read_document("corpus.txt", data, "reference").text
    rows = []
    for position, paragraph in enumerate(split_paragraphs(text)):
        # Match split_corpus IDs but preserve the approved paragraph boundaries.
        original = re.sub(r"\s+", " ", paragraph).strip()
        key = hashlib.sha256(original.lower().encode("utf-8")).hexdigest()
        rows.append({
            "id": "p" + key[:12], "doc": entry["doc_id"], "group_id": entry["group_id"],
            "original": original, "words": len(words(original)), "split": entry["split"],
            "manifest_hash": digest, "position": position,
        })
    if len(rows) != entry["paragraphs"] or sum(row["words"] for row in rows) != entry["words"]:
        raise ValueError("Jumlah paragraf atau kata berbeda dari manifest.")
    if entry["pilot_paragraph_id"] and not any(row["id"] == entry["pilot_paragraph_id"] for row in rows):
        raise ValueError("Paragraf pilot tidak ditemukan pada dokumen yang ditetapkan.")
    return rows


def _select_pilot(rows: list[dict], entries: list[dict], pilot: Path) -> list[dict]:
    indexed = index_rows(load(pilot))
    expected = {e["pilot_paragraph_id"] for e in entries}
    if indexed.keys() != expected:
        raise ValueError("Daftar ID pilot tidak cocok dengan manifest.")
    selected = [row for row in rows if row["id"] in expected]
    for row in selected:
        item = indexed[row["id"]]
        # Only this exact (document, paragraph) pair may carry the old pilot label.
        legacy_dev = row["split"] == "dev" and item.get("split") == "test"
        if (item.get("doc") != row["doc"] or item.get("original") != row["original"]
                or (item.get("split") != row["split"] and not legacy_dev)
                or any(item.get(k, row[k]) != row[k] for k in ("words", "group_id", "manifest_hash"))):
            raise ValueError("Paragraf pilot berbeda dari dokumen atau manifest.")
    return selected


def import_manifest(manifest: Path, corpus: Path, *, pilot: Path | None = None,
                    include_test: bool = False, test_only: bool = False) -> tuple[list[dict], dict]:
    """Validate all metadata, reading only files required for the selected job."""
    if sum((pilot is not None, include_test, test_only)) > 1:
        raise ValueError("Pilih satu mode impor manifest.")
    try:
        inventory, digest = _read_manifest(manifest)
        if pilot is not None:
            selected = [e for e in inventory if e["pilot_paragraph_id"]]
            if {e["split"] for e in selected} != {"train", "dev"}:
                raise ValueError("Pilot memerlukan bagian train dan dev.")
        elif (test_only or include_test) and not any(e["split"] == "test" for e in inventory):
            raise ValueError("Manifest tidak memuat uji akhir.")
        elif test_only:
            selected = [e for e in inventory if e["split"] == "test"]
        else:
            selected = [e for e in inventory if include_test or e["split"] != "test"]
        root = corpus.resolve(strict=True)
        rows = [row for entry in selected for row in _read_doc(root, entry, digest)]
        validate_sources(rows)
        if pilot is not None:
            rows = _select_pilot(rows, selected, pilot)
    except (OSError, UnicodeError, csv.Error, RuntimeError):
        raise ValueError("Gagal membaca manifest, berkas pilot, atau korpus.") from None

    # Keep counts for the published subset separate from the CSV inventory.
    report = {
        "manifest_hash": digest, "input_hash": input_hash(rows), "documents": len(selected),
        "pilot": pilot is not None, "include_test": include_test, "test_only": test_only, "manifest_totals": {},
    }
    for split in SPLITS:
        subset = [r for r in rows if r["split"] == split]
        report[f"{split}_paragraphs"] = len(subset)
        report[f"{split}_words"] = sum(r["words"] for r in subset)
        report[f"{split}_documents"] = len({r["doc"] for r in subset})
        docs = [e for e in inventory if e["split"] == split]
        report["manifest_totals"][split] = {
            "documents": len(docs), "groups": len({e["group_id"] for e in docs}),
            "paragraphs": sum(e["paragraphs"] for e in docs), "words": sum(e["words"] for e in docs),
            "pilots": sum(bool(e["pilot_paragraph_id"]) for e in docs),
        }
    return rows, report
