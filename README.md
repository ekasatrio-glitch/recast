# Recast

Recast is an AI rewriting project for Indonesian academic medical writing. The goal is to learn how authors develop ideas, present evidence and connect paragraphs from a corpus of original writing. The user's draft supplies the claims, numerical results and citations.

**Development status.** [Medical mode](docs/MEDICAL.md) accepts a draft by itself. It supports a base model for comparison and a registered model trained on original writing. All bundled presets are treated as base models unless registered. This checkout includes no Recast-trained weights. The [data preparation tools](docs/LORA_DATA.md) use the same paragraph messages as medical inference. The older `profile` and `direct` modes still take a style reference.

The [50-paragraph pilot](docs/PILOT.md) includes two offline review forms, a separate meaning audit and a development-only B0/B1 comparison. The legacy pilot can be reviewed before its split is verified.

The [P2 Colab guide](docs/COLAB_P2.md) covers a single synthetic rewrite and a separate two-way meaning check on 40 fictional cases, with an optional 12-case challenge on L4. The evaluator selects source sentences by ID and Recast extracts the original evidence locally. The notebook requires an explicit start before downloading weights. No private documents or model weights are bundled.

## Project documents

- [P2 independent evaluation](docs/P2_INDEPENDEN.md) covers the locked comparison on 60 new fictional cases, raw evidence from an L4, and the separate two-person review.
- [P3 writing style experiments](docs/P3_GAYA.md) covers the offline data audit, synthetic QLoRA probe on T4 or L4, and development comparisons with SEA-LION 8B. The optional Gemma 4 31B probe is restricted to L4. No author data or adapters are included.
- [Serah terima Recast dalam Bahasa Indonesia](docs/RECAST_HANDOFF.md) covers the current stage, independent evaluation, limitations and next experiment.
- [Initial research](docs/RESEARCH.md): alternatives, evidence, model choices, and evaluation.
- [Implementation plan](docs/IMPLEMENTATION_PLAN.md): architecture, milestones, contracts, and acceptance criteria.
- [Local runtime](docs/LOCAL_RUNTIME.md): machine inventory and limited llama.cpp router setup.
- [Real-document evaluation](docs/REAL_DOCUMENT_EVALUATION.md): four complete LaTeX sections with reading-list PDF references, outputs, measurements, and review findings.
- [Bahasa Indonesia](docs/BAHASA_INDONESIA.md): multi-file style references, Indonesian models and prompts, an answer-key evaluation, and a Google Colab notebook (this fork).

## Current status

A working local browser app and CLI are implemented, with reference extraction, an editable style profile, protected rewriting, model-assisted verification, bounded repair, and resumable sections. The router includes Gemma 4 26B A4B and Sage-A1.5 alongside three Qwen baselines. See [application validation](docs/IMPLEMENTATION_STATUS.md) and [router validation](docs/RUNTIME_VALIDATION.md).

## Run the app

Requires Python 3.10+ (Windows, Linux, or macOS), a llama.cpp `llama-server` binary, and the model files named in `config/models.ini`. Set `RECAST_LLAMA_SERVER` to the `llama-server` path (or pass `--server-path` to the launcher); the launcher otherwise look for `llama-server` on PATH. Put your GGUF files (or symlinks) under `models/` using the file names in `config/models.ini`. No additional Python packages, Node installation, or frontend build are required to run from this checkout. PDF references use the installed `pdftotext`; set `RECAST_PDFTOTEXT` if it is not on PATH. An installed `pypdf` is an optional fallback.

```sh
cd <checkout-directory>
python scripts/launch.py start
```

The GPU settings in `config/models.ini` (`n-gpu-layers`, `tensor-split`, `split-mode`) are tuned for a dual-16-GB-GPU machine; adjust them for your hardware (for example, remove `tensor-split` on a single GPU). The launcher is tested on Windows and Linux; macOS uses the same code paths but is untested.

Open **http://127.0.0.1:8020**. The launcher starts the router if necessary, then runs the app. Ctrl+C stops the app and a router it started itself. An already running router is reused and left running.

From a separate terminal, `python scripts/launch.py stop` also stops the managed app. It checks the recorded process identity before stopping its process tree. Completed sections remain saved for resuming interrupted jobs.

1. In **Naskah medis**, paste your Indonesian draft or open a TXT, Markdown, or LaTeX file.
2. Optionally enter a manuscript section and one glossary entry per line, such as `AKI = acute kidney injury`.
3. Select the local model. Check whether the interface lists a base model or a registered training version.
4. Select **Tulis ulang naskah**. Review both texts and download the output and the separate JSON report.

For reference-based editing, choose **Profil gaya** to review an editable style profile, or **Referensi langsung** to use excerpts directly. Upload the reference, then select language and strength. Both accept DOCX, text-layer PDF, TXT and Markdown. Starting a new job leaves existing work on disk. Delete local jobs you do not want to retain.

## CLI

```powershell
python -X utf8 -m recast inspect .\voice.pdf
python -X utf8 -m recast rewrite --source .\naskah.md --section Hasil --output .\hasil.md
python -X utf8 -m recast rewrite --source .\article.tex --reference .\voice.docx --output .\article-recast.tex --model recast-gemma
python -X utf8 -m recast rewrite --source .\draft.md --reference .\voice.pdf --output .\draft-recast.md
python -X utf8 -m recast rewrite --resume JOB_ID --output .\resumed-output.md
```

Start the router first when using the CLI independently. Existing output files are preserved. A successful run returns `0` with no findings or `2` when the output needs review. A failed or cancelled run returns `1`. Without a reference the default mode is `medical`. Adding `--reference` selects `profile` unless you explicitly select `direct`. Use `--section` and `--glossary terms.json` for medical drafts. Run `python -m recast rewrite --help` for the full option list.

Jobs are saved under `data/jobs/JOB_ID/`, excluded from version control. A process lock prevents the CLI and browser worker from generating simultaneously. Interrupted jobs retain completed sections; changing the profile, model weights, prompts, engine code, strength, or mode invalidates incompatible checkpoints.

## Format support and current limits

| Role | Supported formats | Handling |
| --- | --- | --- |
| Content A | UTF-8 text | Rewrite prose; protect numbers, URLs, direct quotations, and numeric citations. |
| Content A | Markdown | Preserve headings, fences, code, tables, block quotes, links, citation markers, inline emphasis, and math. |
| Content A | LaTeX | Rewrite ordinary prose; preserve the preamble, commands with arguments, equations, comments, citations, verbatim/unknown environments, and syntax boundaries. |
| Style B | DOCX | Read body paragraphs, hyperlinks, and table-cell text in order; ignore tracked deletions. |
| Style B | PDF | Extract the text layer; show reading-order and missing-text notes. Image-only PDFs require OCR, which is not included. |

LaTeX support is deliberately conservative: macro arguments and opaque environments remain unchanged. External `\\input`/`\\include` files are not expanded, and no source is compiled or executed. Markdown/LaTeX parsers cover common constructs rather than every dialect or macro package. DOCX/PDF references supply writing style, not output layout.

Protected-span damage or a substantiated material semantic issue retains the original section after bounded repair. Unanchored verifier concerns are marked as uncertain review findings with exact block context. A valid model response is not proof of factual preservation; review the output. Style-transfer quality across models and languages has not yet been benchmarked.

## Checks

```powershell
python -m unittest discover -v
node --check recast/static/app.js
```

Node is only needed for the optional JavaScript syntax check. Automated tests cover extraction, OCR-required rejection, syntax retention, numeric/qualification drift, fallback, checkpoint invalidation, process locking, uploads, and local request boundaries.

## Start the local router

```sh
cd <checkout-directory>
python scripts/launch.py router --validate-only
python scripts/launch.py router
```

The router binds to `127.0.0.1:8017`, advertises five explicitly configured models, and permits one loaded model at a time. Startup does not load model weights. See the runtime document for requests and resource limits.

## Initial product decisions

- Writing style only; preserve A's organization by default.
- Local inference through llama.cpp; use the installed model files first.
- Start with a style profile plus selected examples; retain direct prompting as a baseline.
- Preserve original source passages throughout generation and verification.
- Treat automated preservation checks as evidence for review, not a guarantee.
- Collect accepted rewrites before considering fine-tuning.
