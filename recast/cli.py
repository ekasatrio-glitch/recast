from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from .documents import build_corpus, read_path
from .llm import DEFAULT_URL, LocalModel, configured_models
from .pipeline import Pipeline
from .storage import Store


def _read_glossary(path):
    def unique(pairs):
        if len(pairs) != len(dict(pairs)):
            raise ValueError("Duplicate term.")
        return dict(pairs)
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
        if not isinstance(value, dict):
            raise ValueError
    except (OSError, ValueError):
        raise ValueError("Gunakan glosarium JSON berisi pasangan istilah dan padanan yang unik.") from None
    return value


def report_corpus(corpus):
    print(f"Style reference built from {len(corpus.used)} file(s).", file=sys.stderr)
    for name, reason in corpus.skipped:
        print(f"  skipped {name}: {reason}", file=sys.stderr)
    for warning in corpus.warnings:
        print(f"  note: {warning}", file=sys.stderr)


def load_reference(paths):
    """Return (name, bytes) for one reference file, or a combined text reference for several files/folders."""
    if len(paths) == 1 and paths[0].is_file():
        read_path(paths[0], "reference")
        return paths[0].name, paths[0].read_bytes()
    corpus = build_corpus(paths)
    report_corpus(corpus)
    return "style-corpus.txt", corpus.to_bytes()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Recast rewrites Indonesian medical drafts or follows a style reference.")
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("inspect", help="Extract text without loading a model")
    inspect.add_argument("path", type=Path)
    inspect.add_argument("--role", choices=["source", "reference"], default="reference")
    corpus = commands.add_parser("corpus", help="Combine many style references (files or folders) into one UTF-8 text reference")
    corpus.add_argument("paths", type=Path, nargs="+", help="Reference files and/or folders (searched recursively)")
    corpus.add_argument("--output", type=Path, required=True, help="Combined .txt file to write")
    rewrite = commands.add_parser("rewrite", help="Analyze, rewrite, check, and export")
    rewrite.add_argument("--source", type=Path)
    rewrite.add_argument("--reference", type=Path, nargs="+", help="One style reference, or several files/folders combined into one style")
    rewrite.add_argument("--resume", help="Resume a stored job ID")
    rewrite.add_argument("--model", choices=list(configured_models()))
    rewrite.add_argument("--strength", choices=["subtle", "balanced", "strong"])
    rewrite.add_argument("--mode", choices=["medical", "profile", "direct"],
                         help="Defaults to medical without a reference, profile with a reference")
    rewrite.add_argument("--language", choices=["en", "id"], help="Medical mode uses Bahasa Indonesia")
    rewrite.add_argument("--section", help="Manuscript section in medical mode")
    rewrite.add_argument("--glossary", type=Path, help="UTF-8 JSON object mapping terms to definitions")
    rewrite.add_argument("--profile", type=Path, help="Use an edited style-profile JSON file")
    rewrite.add_argument("--repairs", type=int, choices=[0, 1, 2], default=1)
    rewrite.add_argument("--output", type=Path, required=True)
    rewrite.add_argument("--base-url", default=DEFAULT_URL)
    rewrite.add_argument("--data-dir", type=Path)
    web = commands.add_parser("serve", help="Start the local browser application")
    web.add_argument("--port", type=int, default=8020)
    web.add_argument("--base-url", default=DEFAULT_URL)
    web.add_argument("--data-dir", type=Path)
    args = parser.parse_args(argv)
    store, job_id = None, None
    try:
        if args.command == "inspect":
            print(json.dumps(read_path(args.path, args.role).to_dict(), ensure_ascii=False, indent=2))
            return 0
        if args.command == "corpus":
            if args.output.suffix.lower() != ".txt":
                raise ValueError("Write the combined reference as a .txt file.")
            if args.output.exists():
                raise ValueError("The output already exists. Choose a new path; existing files are not overwritten.")
            combined = build_corpus(args.paths)
            report_corpus(combined)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_bytes(combined.to_bytes())
            print(json.dumps({"output": str(args.output.resolve()), "files_used": len(combined.used), "files_skipped": len(combined.skipped), "words": len(combined.text.split())}, indent=2))
            return 0
        if args.command == "serve":
            from .web import serve
            serve(args.port, args.base_url, args.data_dir)
            return 0
        if not args.resume and not args.source:
            parser.error("rewrite requires --source or --resume JOB_ID")
        if args.source and args.output.resolve() == args.source.resolve():
            raise ValueError("Choose a different output path to preserve the source file.")
        if args.output.exists():
            raise ValueError("The output already exists. Choose a new path; existing files are not overwritten.")
        store = Store(args.data_dir)
        if args.resume:
            job = store.get(args.resume)
            if job["status"] in {"queued", "analyzing", "rewriting", "cancelling"}:
                raise ValueError("This job is active in another Recast process. Wait for it to finish.")
            if (args.source or args.reference or args.glossary or args.section is not None
                    or any(getattr(args, key) not in (None, job.get(key)) for key in ("mode", "language", "model", "strength"))
                    or (job["mode"] == "medical" and args.profile)):
                raise ValueError("Resume uses the stored inputs, mode and model. Start a new job for different settings.")
            job_id = args.resume
        else:
            read_path(args.source, "source")  # Check sizes before reading file bytes.
            mode = args.mode or ("profile" if args.reference else "medical")
            if mode == "medical":
                if args.reference or args.profile or args.strength:
                    raise ValueError("Mode medis tidak menggunakan contoh gaya, profil, atau intensitas gaya.")
                reference_name = reference_data = None
            else:
                if not args.reference or args.section is not None or args.glossary:
                    raise ValueError("Reference modes require --reference and cannot use --section or --glossary.")
                reference_name, reference_data = load_reference(args.reference)
            job = store.create(args.source.name, args.source.read_bytes(), reference_name, reference_data,
                               args.model or "recast-default", args.strength or "balanced", mode, args.language,
                               section=args.section or "", glossary=_read_glossary(args.glossary) if args.glossary else {})
            job_id = job["id"]
        expected_extensions = {"latex": {".tex", ".latex"}, "markdown": {".md", ".markdown"}, "txt": {".txt"}}[job["source"]["format"]]
        if args.output.suffix.lower() not in expected_extensions:
            raise ValueError("Use an output extension matching the source format: " + ", ".join(sorted(expected_extensions)))
        client = LocalModel(job["model"], args.base_url)
        pipeline = Pipeline(store, job_id, client, lambda message: print(message, file=sys.stderr, flush=True))
        profile = json.loads(args.profile.read_text(encoding="utf-8")) if args.profile else job.get("profile")
        if not profile and job["mode"] == "profile":
            profile = pipeline.analyze()
        result = pipeline.rewrite(profile, args.repairs)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes((store.folder(job_id) / result["output_name"]).read_bytes())
        summary = {"job_id": job_id, "status": result["status"], "output": str(args.output.resolve()),
                   "report": str(store.folder(job_id) / "report.json")}
        if job["mode"] == "medical":
            summary.update({key: result["report"][key] for key in ("model", "model_role", "training_version")})
        else:
            summary["profile"] = str(store.folder(job_id) / "profile.json")
        print(json.dumps(summary, indent=2))
        return 2 if result["status"] == "needs_review" else 0
    except (Exception, KeyboardInterrupt) as exc:
        if isinstance(exc, KeyboardInterrupt):
            if "client" in locals():
                client.cancel()
            message, status = "Cancelled. Resume using the stored job ID.", "cancelled"
        else:
            message, status = str(exc), "failed"
        if store is not None and job_id is not None:
            try:
                store.update(job_id, status=status, stage=message, error=message)
                print(f"Job ID: {job_id}", file=sys.stderr)
            except (ValueError, OSError):
                pass
        print(message, file=sys.stderr)
        return 1
