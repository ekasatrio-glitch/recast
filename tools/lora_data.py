"""Prepare Indonesian training pairs from original writing. No model training occurs here.

    python tools/lora_data.py manifest PLAN.csv CORPUS_FOLDER --out DATA_FOLDER [--pilot PILOT.jsonl]
    python tools/lora_data.py split NEW_CORPUS_FOLDER --out DATA_FOLDER
    python tools/lora_data.py paraphrase DATA_FOLDER --model recast-default
    python tools/lora_data.py build DATA_FOLDER
    python tools/lora_data.py sample DATA_FOLDER --count 20

Only use authorized data. All files, including generated drafts and reports,
belong in a private directory outside the repository. See docs/LORA_DATA.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import random
import re
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from recast.documents import read_path, reference_files  # noqa: E402
from recast.evaluation import sentences, split_paragraphs, words  # noqa: E402
from recast.medical_messages import MEDICAL_SYSTEM as TRAIN_SYSTEM  # noqa: E402
from recast.pair_checks import assess_pair  # noqa: E402
from recast.pipeline import _looks_like_prose  # noqa: E402

from tools.draft_generation import SCHEMA, STYLES, paraphrase_rows, style_for, verify_generation  # noqa: E402,F401
from tools.pair_data import (  # noqa: E402
    SPLITS, generation_complete, input_hash, jsonl, load, prepare_pairs, read_inventory, read_report,
    read_sources, save, validate_sources,
)
from tools.pair_export import publish, recover  # noqa: E402

def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def chunks(paragraph: str, min_words: int, max_words: int) -> list[str]:
    """Keep prose paragraphs of a useful length; cut long ones at sentence ends."""
    if not _looks_like_prose(paragraph):
        return []
    text = re.sub(r"\s+", " ", paragraph).strip()
    if len(words(text)) <= max_words:
        return [text] if len(words(text)) >= min_words else []
    pieces, current = [], []
    for sentence in sentences(text):
        if current and len(words(" ".join(current + [sentence]))) > max_words:
            pieces.append(" ".join(current))
            current = []
        current.append(sentence)
    if current:
        pieces.append(" ".join(current))
    return [p for p in pieces if min_words <= len(words(p)) <= max_words * 2]


def split_corpus(corpus: Path, test_share=0.12, test_max=60, min_words=30, max_words=220, seed=1):
    """Return (rows, report). Documents, not paragraphs, are split, so no test document leaks into training."""
    try:
        # reference_files returns resolved paths, including on macOS (/var -> /private/var).
        corpus = Path(corpus).resolve()
        paths = reference_files([corpus])
    except (ValueError, OSError, RuntimeError):
        raise SystemExit("Korpus tidak dapat dibuka. Periksa lokasi, format dan jumlah berkas.") from None
    base = corpus if corpus.is_dir() else corpus.parent
    documents, skipped = [], []
    for path in paths:
        if not path.is_relative_to(base):
            raise SystemExit("Berkas di luar korpus tidak dapat digunakan.")
        doc = "d" + _hash(path.relative_to(base).as_posix())[:10]
        try:
            text = read_path(path, "reference").text
        except (ValueError, OSError) as exc:
            code = "read_error" if isinstance(exc, OSError) else "invalid_document"
            skipped.append(f"{doc}: {code}")
            continue
        documents.append({"doc": doc, "text": text})
    if not documents:
        raise SystemExit("Tidak ada dokumen yang bisa dibaca di folder korpus.")

    ranked = sorted(documents, key=lambda d: _hash(f"{seed}:{d['doc']}"))
    test_count = 0 if len(documents) < 2 or test_share == 0 else max(1, round(test_share * len(documents)))
    test_docs = {d["doc"] for d in ranked[:test_count]}

    seen, train, test = set(), [], []
    for document in documents:
        for position, paragraph in enumerate(split_paragraphs(document["text"])):
            pieces = chunks(paragraph, min_words, max_words)
            for piece in pieces:
                key = _hash(re.sub(r"\s+", " ", piece.lower()))
                if key in seen:
                    continue
                seen.add(key)
                row = {"id": "p" + key[:12], "doc": document["doc"], "words": len(words(piece)), "original": piece}
                if len(pieces) == 1:
                    row["position"] = position
                (test if document["doc"] in test_docs else train).append(row)
    random.Random(seed).shuffle(test)
    rows = [{**r, "split": "train"} for r in train] + [{**r, "split": "test"} for r in test[:test_max]]
    report = {
        "documents": len(documents), "test_documents": len(test_docs), "skipped": skipped,
        "train_paragraphs": len(train), "train_words": sum(r["words"] for r in train),
        "test_paragraphs": min(len(test), test_max), "test_paragraphs_available": len(test),
    }
    return rows, report


def check_pair(original: str, ai: str, *, approved_copy=False) -> str | None:
    """Compatibility wrapper: only accepted pairs return None."""
    decision = assess_pair(original, ai, approved_copy=approved_copy)
    return None if decision.status == "accept" else decision.reason


def build(rows: list[dict], ai_rows: list[dict]):
    """Legacy train/test preview. For three splits use prepare_pairs instead."""
    outputs, report = prepare_pairs(rows, ai_rows, TRAIN_SYSTEM)
    if "dev" in outputs:
        raise ValueError("Gunakan prepare_pairs atau CLI build untuk bagian dev.")
    return outputs.get("train", []), outputs.get("test", []), report


def cmd_manifest(args) -> int:
    from tools.corpus_manifest import import_manifest
    if args.out.exists():
        recover(args.out)
        if any(args.out.iterdir()):
            raise ValueError("Gunakan folder kosong untuk impor agar pekerjaan lama tetap utuh.")
    rows, report = import_manifest(args.plan, args.corpus, pilot=args.pilot,
                                   include_test=args.include_test, test_only=args.test_only)
    publish(args.out, {"paragraphs.jsonl": jsonl(rows),
                       "split-report.json": json.dumps(report, ensure_ascii=False, indent=2) + "\n"})
    print(f"Manifest terverifikasi. Dokumen terpilih {report['documents']}. "
          f"Latih {report['train_paragraphs']}, dev {report['dev_paragraphs']}, uji {report['test_paragraphs']}.")
    return 0


def cmd_overlap(args) -> int:
    from tools.heldout import audit
    result = audit(args.data, args.heldout)
    print(f"Perbandingan selesai. ID yang ditandai: {len({c['id'] for c in result['conflicts']})}.")
    return 0


def cmd_split(args) -> int:
    if args.out.exists():
        recover(args.out)
    if not 0 <= args.test_share < 1 or args.test_max < 0 or not 0 < args.min_words <= args.max_words:
        raise ValueError("Batas pembagian tidak sah.")
    out = args.out / "paragraphs.jsonl"
    if out.exists() and not args.force:
        raise SystemExit("Pembagian sudah ada. Gunakan folder baru atau --force untuk korpus tanpa manifest.")
    if (args.out / "overlap-report.json").exists():
        raise ValueError("Folder ini terkait pemeriksaan uji akhir. Gunakan folder baru.")
    inventory = args.out / "split-report.json"
    if ((inventory.exists() and read_report(inventory).get("manifest_hash"))
            or (out.exists() and any(row.get("manifest_hash") for row in load(out)))):
        raise ValueError("Pembagian manifest tidak dapat diganti melalui split.")
    rows, report = split_corpus(args.corpus, args.test_share, args.test_max, args.min_words, args.max_words, args.seed)
    validate_sources(rows)
    if not report["train_paragraphs"] or (report["test_documents"] and args.test_max and not report["test_paragraphs"]):
        raise ValueError("Ada bagian yang kosong setelah seleksi paragraf.")
    report["input_hash"] = input_hash(rows)
    report["split_options"] = {"seed": args.seed, "test_share": args.test_share, "test_max": args.test_max,
                               "min_words": args.min_words, "max_words": args.max_words}
    files = {out.name: jsonl(rows), "split-report.json": json.dumps(report, ensure_ascii=False, indent=2)}
    # Archive a matching set of prior drafts and provenance, even when
    # re-splitting the same text. Never leave an old run active by accident.
    archive = uuid4().hex
    for name in ("ai.jsonl", "generation.json", "ai.cursor.json"):
        path = args.out / name
        if path.exists() or path.is_symlink():
            if not args.force or path.is_symlink():
                raise ValueError("Folder sudah memuat draf. Gunakan folder baru.")
            files[f"{path.stem}-backup-{archive}{path.suffix}"] = path.read_bytes().decode("utf-8")
            files[name] = ""
    publish(args.out, files)
    print(f"Dokumen terbaca: {report['documents']} (untuk ujian: {report['test_documents']})")
    for item in report["skipped"]:
        print("  dilewati:", item)
    print(f"Paragraf latihan: {report['train_paragraphs']} (sekitar {report['train_words']:,} kata)".replace(",", "."))
    print(f"Paragraf ujian: {report['test_paragraphs']} dari {report['test_paragraphs_available']}")
    print("Pembagian disimpan di paragraphs.jsonl.")
    return 0


def cmd_paraphrase(args) -> int:
    from recast.llm import LocalModel, ModelError
    from configparser import Error as ConfigError
    recover(args.data)
    rows = read_sources(args.data)
    try:
        client = LocalModel(args.model, args.base_url)
    except (ModelError, ConfigError, ValueError):
        raise ValueError("Periksa preset dan alamat router lokal.") from None
    path = args.data / "ai.jsonl"
    made = paraphrase_rows(rows, client, path, args.limit, seed=args.seed, revision=args.revision,
                           log=lambda m: print(m, file=sys.stderr, flush=True))
    versions = load(path) if path.exists() else []
    verify_generation(args.data, rows, versions)
    have = sum(generation_complete(r) for r in versions)
    print(f"Versi AI baru: {made}. Selesai {have} dari {len(rows)} paragraf.")
    if have != len(rows):
        print("Belum lengkap. Jalankan kembali untuk melanjutkan.", file=sys.stderr)
        return 1
    return 0


def _check_previous_decisions(directory, report):
    """A missing review file must not silently re-admit a previously vetoed pair."""
    for name in ("build-report.json", "build-incomplete.json"):
        path = directory / name
        if not path.exists():
            continue
        previous = read_report(path)
        if previous.get("overlap_report_hash") and not report["overlap_report_hash"]:
            raise ValueError("Laporan tumpang tindih hilang. Jalankan ulang check-overlap.")
        old = previous.get("decisions", {})
        if not isinstance(old, dict):
            raise ValueError("Putusan pada laporan lama tidak sah.")
        for key, prior in old.items():
            current = report["decisions"].get(key)
            if not isinstance(prior, dict):
                raise ValueError("Putusan pada laporan lama tidak sah.")
            if (current and prior.get("reason") == "reviewer_reject"
                    and current["pair_hash"] == prior.get("pair_hash")
                    and current["status"] == "accept" and current["reason"] != "reviewer_accept"):
                raise ValueError("Sertakan kembali penolakan penelaah lewat --reviews.")


def cmd_build(args) -> int:
    from tools.heldout import checked_report
    recover(args.data)
    rows, inventory = read_inventory(args.data)
    ai_path = args.data / "ai.jsonl"
    reviews = load(args.reviews) if args.reviews else None
    versions = load(ai_path) if ai_path.exists() else []
    run = verify_generation(args.data, rows, versions)
    heldout = checked_report(args.data, rows, versions)
    reviewer = identity = None
    from recast.llm import ModelError, LocalModel
    from configparser import Error as ConfigError
    try:
        if args.semantic_model:
            reviewer = LocalModel(args.semantic_model, args.base_url)
            identity = reviewer.medical_identity()
        outputs, report = prepare_pairs(rows, versions, TRAIN_SYSTEM, reviews=reviews, semantic_model=reviewer,
                                        heldout=heldout["conflicts"] if heldout else None)
    except (ModelError, ConfigError):
        raise ValueError("Pemeriksaan makna lokal gagal. Periksa model dan router.") from None
    report["semantic_model"] = identity
    report["source"] = "generated" if run else "manual"
    report["heldout_check"] = "external" if heldout else (
        "internal" if "test" in outputs and len(outputs) > 1 else "not_run"
    )
    report["heldout_hash"] = heldout["heldout_hash"] if heldout else None
    report["overlap_report_hash"] = input_hash([heldout]) if heldout else None
    _check_previous_decisions(args.data, report)
    if (report["manifest_hash"] and not inventory["pilot"] and "test" not in outputs
            and inventory["manifest_totals"]["test"]["paragraphs"] and not heldout):
        report["ready"] = False
        report["heldout_check"] = "pending"
        print("Ekspor penuh memerlukan laporan check-overlap dari pemeriksa terpisah.", file=sys.stderr)
    counts = report["counts"]
    print(f"Diharapkan {report['expected']}, diterima {counts['accept']}, ditolak {counts['reject']}, "
          f"perlu tinjauan {counts['review']}, belum selesai {counts['incomplete']}.")
    if not report["ready"]:
        details = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        publish(args.data, {"build-incomplete.json": details})
        print("Ekspor ditahan. Periksa build-incomplete.json.", file=sys.stderr)
        return 1
    files = {SPLITS[split]: jsonl(items) for split, items in outputs.items()}
    report["sha256"] = {name: _hash(content) for name, content in files.items()}
    details = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    publish(args.data, {**files, "build-report.json": details})
    print(f"Pasangan latihan: {report['train_pairs']}. Dev: {report['dev_pairs']}. Ujian: {report['test_pairs']}.")
    return 0


def cmd_sample(args) -> int:
    from tools.heldout import checked_report
    recover(args.data)
    report_path = args.data / "build-report.json"
    path = args.data / "train.jsonl"
    if not report_path.is_file() or path.is_symlink():
        raise ValueError("Berkas ekspor tidak sah.")
    report = read_report(report_path)
    rows = read_sources(args.data)
    drafts = load(args.data / "ai.jsonl")
    verify_generation(args.data, rows, drafts)
    heldout = checked_report(args.data, rows, drafts)
    if (report.get("ready") is not True or report.get("input_hash") != input_hash(rows)
            or report.get("drafts_hash") != input_hash(drafts)
            or report.get("overlap_report_hash") != (input_hash([heldout]) if heldout else None)
            or not isinstance(report.get("sha256"), dict)
            or report["sha256"].get(path.name) != hashlib.sha256(path.read_bytes()).hexdigest()):
        raise ValueError("Ekspor tidak sesuai dengan data saat ini. Jalankan build kembali.")
    train = load(path)
    if not train:
        raise SystemExit("train.jsonl masih kosong. Jalankan build dulu.")
    for number, row in enumerate(random.Random(args.seed).sample(train, min(args.count, len(train))), 1):
        _, ai, original = row["messages"]
        print(f"\n===== Pasangan {number} (gaya AI: {row['style']}) =====")
        print("VERSI AI:\n" + json.loads(ai["content"])["target"])
        print("\nASLI (jawaban yang dipelajari):\n" + original["content"])
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("manifest", help="import an approved CSV split without resampling the corpus")
    p.add_argument("plan", type=Path)
    p.add_argument("corpus", type=Path)
    p.add_argument("--out", type=Path, required=True)
    selection = p.add_mutually_exclusive_group()
    selection.add_argument("--pilot", type=Path, help="only verified pilot IDs from this JSONL")
    selection.add_argument("--include-test", action="store_true", help="explicitly include test in the full import")
    selection.add_argument("--test-only", action="store_true", help="isolated test job for the authorized evaluator")
    p.set_defaults(handler=cmd_manifest)
    p = sub.add_parser("check-overlap", help="check train/dev against a separate, complete test job")
    p.add_argument("data", type=Path)
    p.add_argument("heldout", type=Path)
    p.set_defaults(handler=cmd_overlap)
    p = sub.add_parser("split", help="cut the corpus into paragraphs and set test documents apart")
    p.add_argument("corpus", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--test-share", type=float, default=0.12)
    p.add_argument("--test-max", type=int, default=60)
    p.add_argument("--min-words", type=int, default=30)
    p.add_argument("--max-words", type=int, default=220)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--force", action="store_true")
    p.set_defaults(handler=cmd_split)
    p = sub.add_parser("paraphrase", help="make AI versions with the local router (resumable)")
    p.add_argument("data", type=Path)
    p.add_argument("--model", default="recast-default")
    p.add_argument("--base-url", default="http://127.0.0.1:8017")
    p.add_argument("--limit", type=int, help="make at most this many in this run")
    p.add_argument("--seed", type=int, default=42, help="reproducible generation seed")
    p.add_argument("--revision", help="model tag or commit (defaults to the weight digest)")
    p.set_defaults(handler=cmd_paraphrase)
    p = sub.add_parser("build", help="validate and publish the requested train, dev and test splits")
    p.add_argument("data", type=Path)
    p.add_argument("--semantic-model", help="optional local model to verify restricted wording changes in train/dev")
    p.add_argument("--base-url", default="http://127.0.0.1:8017")
    p.add_argument("--reviews", type=Path, help="explicit reviewer decisions bound to pair hashes (JSONL)")
    p.set_defaults(handler=cmd_build)
    p = sub.add_parser("sample", help="print random training pairs to check by eye")
    p.add_argument("data", type=Path)
    p.add_argument("--count", type=int, default=20)
    p.add_argument("--seed", type=int, default=7)
    p.set_defaults(handler=cmd_sample)
    args = parser.parse_args(argv)
    try:
        return args.handler(args)
    except (OSError, UnicodeError):
        print("Gagal membaca atau menyimpan data. Periksa berkas, izin dan ruang disk.", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"Data tidak sah. {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
