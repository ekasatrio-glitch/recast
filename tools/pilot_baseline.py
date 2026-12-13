"""Paired B0/B1 development pilot. All text-bearing artifacts are private."""

from __future__ import annotations

from collections import Counter
import hashlib
import inspect
import json
from pathlib import Path
import random
import statistics
from tempfile import TemporaryDirectory

from recast.evaluation import split_paragraphs, style_distance, style_features
from recast.llm import Cancelled, LocalModel, ModelError, ModelMismatch
from recast.medical import _engine
from recast.medical_messages import MEDICAL_SYSTEM, validate_context
from recast.pair_checks import assess_pair
from recast.pipeline import ENGINE_FINGERPRINT, Pipeline
from recast.storage import Store
from tools.pair_data import index_rows, input_hash, jsonl, load, read_report
from tools.pair_export import publish, recover

REPORT = "baseline-report.json"
PRIVATE = "baseline-private.jsonl"
KEY = "baseline-key.jsonl"
PROGRESS = "baseline-progress.json"
FIELDS = {"by_section": "section", "by_draft_origin": "draft_origin", "by_target_origin": "target_origin"}
BALLOT = {"meaning": None, "terminology": None, "clarity": None, "coherence": None, "naturalness": None}


def _json(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n"


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _validate(pairs, seed):
    if type(seed) is not int or not 0 <= seed < 2**32 - 1:
        raise ValueError("Seed pilot tidak sah.")
    if not pairs or not all(isinstance(p, dict) and p.get("split") == "dev" for p in pairs):
        raise ValueError("Pembanding hanya menerima paragraf dev yang sudah disetujui.")
    index_rows(pairs)
    for p in pairs:
        if (any(not isinstance(p.get(k), str) or not p[k].strip()
                for k in ("group_id", "doc", "draft", "original", "pair_hash"))
                or p.get("draft_origin") not in ("real", "synthetic")
                or p.get("target_origin") not in ("author", "editor")
                or type(p.get("needs_edit")) is not bool
                or any(len(split_paragraphs(p[k])) != 1 for k in ("draft", "original"))):
            raise ValueError("Data pasangan pilot tidak lengkap atau tidak sah.")
        validate_context(p.get("section", ""), {})
    for key in ("doc", "pair_hash"):
        if len({p[key] for p in pairs}) != len(pairs):
            raise ValueError("Pilot hanya memakai satu pasangan unik per dokumen.")


def _identity(client):
    alias = getattr(client, "model", type(client).__name__)
    info = client.medical_identity() if hasattr(client, "medical_identity") else {}
    if (info.get("model", alias) != alias or info.get("model_role", "base") != "base"
            or getattr(client, "model_role", "base") != "base" or info.get("training_version")
            or getattr(client, "training_version", None)):
        raise ValueError("B1 harus menggunakan model dasar tanpa pelatihan Recast.")
    if not isinstance(alias, str) or not alias:
        raise ValueError("Identitas model dasar tidak sah.")
    return {"model": alias, "model_role": "base", "training_version": None,
            "weights_sha256": info.get("weights_sha256"), "config_sha256": info.get("config_sha256"),
            "fingerprint": getattr(client, "fingerprint", None)}


class _Trace:
    """Inject one seed per call and retain raw rewrite attempts only in the private results."""

    def __init__(self, model, identity, seed):
        self.client, self.model = model, identity["model"]
        self.identity = identity
        self.seed = seed
        self.calls, self.raw, self.errors = [], [], 0
        self.fingerprint = input_hash([identity, {"seed": seed}])

    def medical_identity(self):
        return self.identity

    def check_cancelled(self):
        if hasattr(self.client, "check_cancelled"):
            self.client.check_cancelled()

    def complete(self, system, data, schema, stage, **options):
        self.calls.append({"stage": stage})
        try:
            result = self.client.complete(system, data, schema, stage, seed=self.seed, **options)
        except ModelError:
            self.errors += 1
            raise
        if stage == "medical" and isinstance(result, str) and result.strip():
            self.raw.append(result)
        return result


def _generate(store, pair, model, identity, seed):
    trace = _Trace(model, identity, seed)
    # The reference target, labels, other pilot documents and annotation history
    # are intentionally absent from the model's job and all model messages.
    job = store.create("dev.txt", pair["draft"].encode(), mode="medical", model=trace.model,
                       section=pair.get("section", ""))
    try:
        run = Pipeline(store, job["id"], trace).rewrite()
    except (Cancelled, ModelMismatch):
        raise
    except ModelError:
        return {"b1": None, "outcome": "failed", "raw": trace.raw, "findings": ["model_error"]}
    report = run["report"]
    outcome, = report["outcomes"].values()
    output = store.public(job["id"])["output_text"]
    if not trace.raw or (trace.errors and outcome == "source_retained" and not any(
            r.get("reason") not in ("validation", None) for r in report["findings"])):
        outcome = "failed"
    return {"b1": output, "outcome": outcome, "raw": trace.raw,
            "retention_reasons": [item["reason"] for item in report["findings"] if item.get("reason")],
            "findings": [item["type"] for item in report["findings"]]}


def _diagnostic(reference, text):
    decision = assess_pair(reference, text, approved_copy=True)
    return {"status": decision.status, "reason": decision.reason, "chrf": decision.chrf}


def _record(pair, generated):
    row = {k: pair[k] for k in ("id", "group_id", "pair_hash", "draft_origin", "target_origin", "needs_edit")}
    row.update(section=pair.get("section", ""), original=pair["original"], b0=pair["draft"],
               b0_check=_diagnostic(pair["original"], pair["draft"]), **generated)
    if row.get("b1") is not None:
        row["b1_check"] = _diagnostic(pair["original"], row["b1"])
        row["preservation"] = _diagnostic(pair["draft"], row["b1"])
    row["raw_checks"] = [_diagnostic(pair["draft"], t) for t in row.get("raw", [])]
    return row


def _summary(rows, key):
    valid = [r for r in rows if key == "b0" or r["outcome"] != "failed"]
    checks = [r[key + "_check"] for r in valid]
    result = {"expected": len(rows), "available": len(valid), "failed": len(rows) - len(valid),
              "changed": sum(r[key] != r["b0"] for r in valid),
              "reference_checks": dict(Counter(c["status"] for c in checks)),
              "mean_chrf": round(statistics.fmean(c["chrf"] for c in checks), 2) if valid else None,
              "style_distance": style_distance(style_features([r[key] for r in valid]),
                                               style_features([r["original"] for r in valid])) if valid else None}
    if key == "b1":
        result.update(outcomes=dict(Counter(r["outcome"] for r in rows)),
                      retention_reasons=dict(Counter(reason for r in rows for reason in r.get("retention_reasons", []))),
                      needs_edit_copied=sum(r["needs_edit"] and r["outcome"] in {"kept", "unchanged_needs_edit"}
                                           for r in valid),
                      changed_already_good=sum(not r["needs_edit"] and r["outcome"] == "edited" for r in valid),
                      source_retained=sum(r["outcome"] == "source_retained" for r in valid),
                      raw_flagged=sum(any(c["status"] != "accept" for c in r["raw_checks"]) for r in rows))
    return result


def _totals(rows, has_b1):
    return {"expected": len(rows), "groups": len({r["group_id"] for r in rows}),
            "b0": _summary(rows, "b0"), "b1": _summary(rows, "b1") if has_b1 else None}


def _breakdowns(rows, reduce):
    metrics = reduce(rows)
    for name, field in FIELDS.items():
        metrics[name] = {v: reduce([r for r in rows if r[field] == v]) for v in sorted({r[field] for r in rows})}
    metrics["by_need"] = {label: reduce([r for r in rows if r["needs_edit"] == value])
                          for value, label in ((True, "needs_edit"), (False, "already_good"))}
    return metrics


def _ballot(row, token, b1_slot):
    return {"case": token, "section": row["section"], "draft": row["b0"],
            "A": row["b1"] if b1_slot == "A" else row["b0"],
            "B": row["b1"] if b1_slot == "B" else row["b0"],
            "ratings": {"A": BALLOT, "B": BALLOT}, "choice": None, "reason": ""}


def _blind(rows, seed, run_key):
    # Exclude only technical failures from human ballots. They still count as
    # losses in preference scores; retaining the source is a separate outcome.
    eligible = [r for r in rows if r["outcome"] != "failed"]
    rng = random.Random(seed)
    rng.shuffle(eligible)
    packets = [[], []]
    key = []
    for n, row in enumerate(eligible):
        token = _sha(f"{run_key}-{n}".encode())[:24]
        slots = ["A", "B"] if n % 2 == 0 else ["B", "A"]
        key.append({"case": token, "id": row["id"], "b1_slots": slots})
        for number, (packet, slot) in enumerate(zip(packets, slots), 1):
            packet.append({"packet": number, **_ballot(row, token, slot)})
    for packet in packets:
        rng.shuffle(packet)
    return {KEY: jsonl(key), **{f"baseline-review-{n}.jsonl": jsonl(p) for n, p in enumerate(packets, 1)}}


def _check_artifacts(directory, report):
    expected = {PRIVATE}
    if report["b1_status"] != "not_run":
        expected.update((KEY, "baseline-review-1.jsonl", "baseline-review-2.jsonl"))
    if set(report.get("artifacts", {})) != expected:
        raise ValueError("Daftar berkas pembanding tidak cocok.")
    for name, digest in report["artifacts"].items():
        path = directory / name
        if path.is_symlink() or not path.is_file() or _sha(path.read_bytes()) != digest:
            raise ValueError("Berkas pembanding berubah. Isi salinan lembar penilaian saja.")


def run_baseline(directory: Path, pairs: list[dict], *, model=None, seed=42) -> dict:
    """Run on adjudicated dev pairs. A new configuration needs a fresh output directory."""
    _validate(pairs, seed)
    directory = Path(directory)
    if directory.is_symlink():
        raise ValueError("Lokasi pembanding tidak boleh berupa symlink.")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    recover(directory)
    identity = _identity(model) if model is not None else None
    if model is not None:
        params = inspect.signature(model.complete).parameters
        if "seed" not in params and not any(p.kind == p.VAR_KEYWORD for p in params.values()):
            raise ValueError("Klien B1 harus mendukung seed.")
    simulation = model is not None and not isinstance(model, LocalModel)
    reusable = model is None or simulation or bool(identity["weights_sha256"])
    common = {"seed": seed, "input_hash": input_hash(pairs), "engine": _engine(ENGINE_FINGERPRINT),
              "prompt_sha256": _sha(MEDICAL_SYSTEM.encode()), "tool_sha256": _sha(Path(__file__).read_bytes())}
    run_key = input_hash([common, identity, simulation])
    report_path = directory / REPORT
    if report_path.exists():
        previous = read_report(report_path)
        if any(previous.get(k) != v for k, v in common.items()):
            raise ValueError("Versi pembanding tidak cocok. Gunakan folder baru.")
        _check_artifacts(directory, previous)
        if previous["run_key"] == run_key:
            if not reusable:
                raise ValueError("Bobot model tidak terverifikasi. Gunakan folder baru.")
            return previous
        if previous["b1_status"] != "not_run":
            raise ValueError("Model pembanding berubah. Gunakan folder baru.")
    elif (directory / PRIVATE).exists() or (directory / KEY).exists():
        raise ValueError("Laporan pembanding hilang. Gunakan folder baru.")
    cached = {}
    checkpoint = directory / PROGRESS
    if checkpoint.exists():
        state = read_report(checkpoint)
        if (state.get("run_key") != run_key or input_hash(state.get("rows")) != state.get("digest")
                or not reusable):
            raise ValueError("Proses terhenti tidak dapat dilanjutkan dengan konfigurasi ini.")
        cached = index_rows(state["rows"])
    rows = []
    with TemporaryDirectory(dir=directory) as tmp:
        store = Store(Path(tmp) / "jobs") if model is not None else None
        for pair in pairs:
            if pair["id"] in cached:
                row = cached[pair["id"]]
            elif model is None:
                row = _record(pair, {})
            else:
                row = _record(pair, _generate(store, pair, model, identity, seed))
            rows.append(row)
            if model is not None:
                publish(directory, {PROGRESS: _json({"run_key": run_key, "rows": rows, "digest": input_hash(rows)})})
    files = {PRIVATE: jsonl(rows)}
    status = "not_run"
    if model is not None:
        files.update(_blind(rows, seed, run_key))
        status = "incomplete" if any(r["outcome"] == "failed" for r in rows) else "complete"
    metrics = _breakdowns(rows, lambda part: _totals(part, model is not None))
    report = {**common, **metrics, "run_key": run_key, "model": identity, "simulation": simulation,
              "b1_status": status, "context_available": False,
              "artifacts": {name: _sha(body.encode()) for name, body in files.items()}}
    publish(directory, {**files, REPORT: _json(report)})
    return report


def _forms(path, expected, number, mapping):
    """Validate exact text, order-independent coverage and both ratings before unmasking."""
    rows = load(Path(path))
    if len(rows) != len(expected):
        raise ValueError("Lembar penilaian belum lengkap.")
    results = {}
    for row in rows:
        case = row.get("case")
        if not isinstance(case, str) or case not in expected or case in results:
            raise ValueError("ID kasus penilaian tidak sah atau ganda.")
        template = expected[case]
        if (set(row) != set(template) or any(row[k] != template[k] for k in template
                                               if k not in ("ratings", "choice", "reason"))):
            raise ValueError("Lembar penilaian berbeda dari paket pembanding.")
        ratings, choice, reason = row["ratings"], row["choice"], row["reason"]
        if (choice not in ("A", "B", "tie", "both_failed")
                or not isinstance(reason, str) or not reason.strip()
                or not isinstance(ratings, dict) or set(ratings) != {"A", "B"}):
            raise ValueError("Lengkapi pilihan, alasan dan kedua penilaian.")
        if row["A"] == row["B"] and choice in ("A", "B"):
            raise ValueError("Teks identik hanya dapat seri atau gagal bersama.")
        slot = mapping[case]["b1_slots"][number]
        unmasked = {}
        for label, item in ratings.items():
            if (not isinstance(item, dict) or set(item) != set(BALLOT)
                    or item["meaning"] not in ("intact", "uncertain", "changed")
                    or item["terminology"] not in ("correct", "review", "wrong")
                    or item["coherence"] is not None
                    or any(type(item[k]) is not int or not 1 <= item[k] <= 5 for k in ("clarity", "naturalness"))):
                raise ValueError("Nilai aspek naskah tidak sah. Koherensi memerlukan paragraf sekitar.")
            if choice in (label, "tie") and (item["meaning"] != "intact" or item["terminology"] != "correct"):
                raise ValueError("Keluaran dengan masalah makna atau istilah tidak dapat menang atau seri.")
            unmasked["b1" if slot == label else "b0"] = item
        if choice in ("A", "B"):
            choice = "b1" if choice == slot else "b0"
        results[case] = {"choice": choice, **unmasked}
    return results


def _votes(rows):
    votes = Counter(r["verdict"]["choice"] for r in rows)
    result = {"expected": len(rows), "groups": len({r["group_id"] for r in rows}),
              "wins": votes["b1"], "ties": votes["tie"], "losses": votes["b0"],
              "both_failed": votes["both_failed"], "system_failed": votes["failed"],
              "preference": (votes["b1"] + 0.5 * votes["tie"]) / len(rows) if rows else None}
    for label in ("b0", "b1"):
        ratings = [r["verdict"][label] for r in rows if label in r["verdict"]]
        result[label] = {
            "rated": len(ratings), "coherence": None,
            **{field: dict(Counter(r[field] for r in ratings)) for field in ("meaning", "terminology")},
            **{field: round(statistics.fmean(r[field] for r in ratings), 2) if ratings else None
               for field in ("clarity", "naturalness")},
        }
    return result


def _interval(rows, seed):
    """Paired percentile bootstrap, always drawing whole groups with replacement."""
    points, counts = Counter(), Counter()
    for row in rows:
        group = row["group_id"]
        counts[group] += 1
        points[group] += {"b1": 1, "tie": 0.5}.get(row["verdict"]["choice"], 0)
    if len(counts) < 2:
        return None
    rng = random.Random(seed)
    groups = sorted(counts)
    values = []
    for _ in range(10_000):
        drawn = rng.choices(groups, k=len(groups))
        values.append(sum(points[g] for g in drawn) / sum(counts[g] for g in drawn))
    values.sort()
    return {"seed": seed, "draws": len(values), "low": values[249], "high": values[9749]}


def score_baseline(directory: Path, first: Path, second: Path, *, adjudication: Path | None = None) -> dict:
    """Resolve blind reviews and retain system failures in the fixed dev denominator."""
    directory = Path(directory)
    recover(directory)
    report = read_report(directory / REPORT)
    if report["b1_status"] not in ("complete", "incomplete"):
        raise ValueError("Jalankan B1 sebelum menilai pembanding.")
    _check_artifacts(directory, report)
    mapping = {k["case"]: k for k in load(directory / KEY)}
    paths = [Path(first), Path(second)] + ([Path(adjudication)] if adjudication else [])
    if any(p.samefile(q) for i, p in enumerate(paths) for q in paths[:i]):
        raise ValueError("Gunakan lembar penelaah yang terpisah.")
    templates = [{r["case"]: r for r in load(directory / f"baseline-review-{n}.jsonl")} for n in (1, 2)]
    a, b = (_forms(paths[n], templates[n], n, mapping) for n in (0, 1))
    disputed = {case: templates[0][case] for case in a if a[case] != b[case]}
    summary = {"run_key": report["run_key"], "simulation": report["simulation"],
               "expected": report["expected"], "rated": len(a), "disagreements": len(disputed),
               "preference_agreements": sum(a[k]["choice"] == b[k]["choice"] for k in a)}
    if disputed and not adjudication:
        summary.update(status="needs_adjudication")
        publish(directory, {"baseline-adjudication.jsonl": jsonl([dict(r, packet=3) for r in disputed.values()]),
                            "baseline-score.json": _json(summary)})
        return summary
    final = dict(a)
    if adjudication:
        final.update(_forms(adjudication, {k: dict(r, packet=3) for k, r in disputed.items()}, 0, mapping))
    votes = {mapping[k]["id"]: v for k, v in final.items()}
    rows = load(directory / PRIVATE)
    for row in rows:
        row["verdict"] = {"choice": "failed"} if row["outcome"] == "failed" else votes[row["id"]]
    editable = [r for r in rows if r["needs_edit"]]
    primary = _breakdowns(editable, _votes)
    primary["group_interval_95"] = _interval(editable, report["seed"])
    summary.update(status="complete", reviews_sha256=[_sha(p.read_bytes()) for p in paths],
                   primary=primary, **_breakdowns(rows, _votes))
    publish(directory, {"baseline-score.json": _json(summary)})
    return summary
