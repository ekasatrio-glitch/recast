"""Private, offline corpus pilot. This command never trains or exports training data."""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from recast.evaluation import split_paragraphs, style_features, words  # noqa: E402
from recast.llm import LocalModel, ModelError  # noqa: E402
from recast.medical import _engine  # noqa: E402
from recast.pair_checks import assess_pair  # noqa: E402
from recast.pipeline import ENGINE_FINGERPRINT  # noqa: E402
from tools.colab_setup import sealion_manifest  # noqa: E402
from tools.corpus_overlap import find_conflicts  # noqa: E402
from tools.pair_data import (  # noqa: E402
    generation_complete, index_rows, input_hash, jsonl, load, read_inventory, read_report,
)
from tools.pair_export import publish, recover  # noqa: E402
from tools.pilot_baseline import run_baseline, score_baseline  # noqa: E402
from tools.pilot_semantics import audit  # noqa: E402


def _json(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2) + "\n"


def _line(value, limit=200):
    return (isinstance(value, str) and bool(value.strip()) and len(value) <= limit
            and not re.search(r"[\x00-\x1f\x7f\x85\u2028\u2029]", value))


def _inventory(directory, provisional):
    rows, report = read_inventory(directory)
    other = "test" if provisional else "dev"
    if (Counter(r["split"] for r in rows) != {"train": 40, other: 10}
            or len({r["doc"] for r in rows}) != 50):
        raise ValueError("Pilot memerlukan 40 dan 10 paragraf dari 50 dokumen berbeda.")
    if provisional:
        if (rows[0].get("manifest_hash") or report.get("pilot") or report.get("documents") != 50
                or report.get("test_documents") != 10 or type(report.get("seed_pilot")) is not int):
            raise ValueError("Mode sementara hanya untuk inventaris pilot lama beserta laporannya.")
    elif (not rows[0].get("manifest_hash") or report.get("pilot") is not True
          or report.get("include_test") or report.get("test_only")):
        raise ValueError("Siapkan inventaris pilot terverifikasi melalui perintah manifest --pilot.")
    for r in rows:
        source = r["original"]
        digest = hashlib.sha256(source.lower().encode()).hexdigest()
        if (r["id"] != "p" + digest[:12] or len(split_paragraphs(source)) != 1
                or r.get("words") != len(words(source))):
            raise ValueError("Teks, ID atau jumlah kata pilot tidak cocok.")
    return rows


# Use document-independent, deterministic versions so that an exactly matched
# legacy pair can keep its blind reviews when the manifest becomes available.
def _variant(text, ordinal):
    if ordinal % 5 == 0:
        return text, "unchanged"
    # Insert redundant wording only. Do not move clauses or substitute content.
    for old, new in (("agar", "agar supaya"), ("seperti", "seperti misalnya"),
                     ("berdasarkan", "berdasarkan pada"), ("adalah", "adalah merupakan"),
                     ("merupakan", "adalah merupakan")):
        if " " + old + " " in text and " " + new + " " not in text:
            return text.replace(" " + old + " ", " " + new + " ", 1), "redundancy"
    # Preserve names, abbreviations, quoted strings and mixed case terms.
    prefix = ("Dalam hal ini, ", "Perlu dicatat bahwa ", "Perlu dikemukakan bahwa ")[ordinal % 3]
    if re.match(r"^(?:Di|Hal|Pada|Penelitian|Dalam|Untuk|Dari|Data|Hasil|Secara|Berdasarkan|Pasien|"
                r"Sebanyak|Setelah|Sebelum|Selain|Terdapat|Salah|Faktor|Jumlah|Menurut|Metode|Tujuan|"
                r"Dengan|Sebagian|Penggunaan|Proses|Kelompok|Pemeriksaan|Adapun|Responden|Semua)\b", text):
        text = text[0].lower() + text[1:]
    elif prefix.endswith("bahwa "):
        prefix = "Dalam hal ini, "
    return prefix + text, "opener"


def _pair(src, note, ordinal):
    allowed = {"id", "doc", "draft", "section", "role", "editor_target", "editor_reason", "editor_approved"}
    if note.keys() - allowed or (note and note.get("doc") != src["doc"]):
        raise ValueError("Anotasi asing atau dokumen tidak cocok.")
    editorial = "editor_target" in note
    if editorial:
        if (note.get("editor_approved") is not True or not _line(note.get("editor_reason"), 1000)
                or note["editor_target"] == src["original"]):
            raise ValueError("Perubahan penyunting membutuhkan teks berbeda, alasan dan persetujuan.")
    elif {"editor_approved", "editor_reason"} & note.keys():
        raise ValueError("Teks revisi penyunting tidak tersedia.")
    target = note.get("editor_target", src["original"])
    section, role = note.get("section", src.get("section", "")), note.get("role", "")
    if any(s != "" and not _line(s) for s in (section, role)):
        raise ValueError("Label bagian atau fungsi tidak sah.")
    if "draft" in note:
        draft, kind = note["draft"], "real"
    else:
        # Synthetic inputs are derived only from the author's own paragraph.
        draft, kind = _variant(src["original"], ordinal)
    if any(not generation_complete({"ai": s}) or len(split_paragraphs(s)) != 1 for s in (target, draft)):
        raise ValueError("Teks harus berupa satu paragraf lengkap.")
    content = {"id": src["id"], "doc": src["doc"], "author_text": src["original"], "original": target,
               "section_hint": section, "role_hint": role, "draft": draft, "draft_kind": kind,
               "draft_origin": "real" if kind == "real" else "synthetic",
               "target_origin": "editor" if editorial else "author",
               "editor_reason": note.get("editor_reason"), "editor_approved": editorial}
    return {**content, "pair_hash": input_hash([content]), "group_id": src.get("group_id"),
            "split": src["split"], "position": src.get("position")}


def _build(rows, notes):
    if notes.keys() - index_rows(rows).keys():
        raise ValueError("Anotasi di luar pilot.")
    sequence = Counter()
    pairs = []
    for r in sorted(rows, key=lambda r: r["id"]):
        pairs.append(_pair(r, notes.get(r["id"], {}), sequence[r["split"]]))
        sequence[r["split"]] += 1
    return pairs


_BLANK = dict(reviewer="", section="", role="", meaning=None, terminology=None,
              needs_edit=None, critical=None, approve=None, reason="")


def _forms(pairs, number):
    columns = ("id", "pair_hash", "draft", "original", "author_text", "section_hint", "role_hint")
    forms = [dict({k: p[k] for k in columns}, packet=str(number), **_BLANK) for p in pairs]
    random.Random(4013 + number).shuffle(forms)
    return forms


def _packet(pairs, number, provisional):
    from tools.pilot_form import render_form
    forms = _forms(pairs, number)
    stem = f"pilot-review-{number}"
    return {stem + ".jsonl": jsonl(forms), stem + ".html": render_form(forms, provisional=provisional)}


def _checks(pairs):
    checks = {}
    for p in pairs:
        comparisons = [assess_pair(p["original"], p["draft"])]
        if p["target_origin"] == "editor":
            comparisons.append(assess_pair(p["author_text"], p["original"]))
        checks[p["id"]] = max(comparisons, key=lambda c: ["accept", "review", "reject", "incomplete"].index(c.status))
    conflicts = find_conflicts(pairs, {p["id"]: {"ai": p["draft"]} for p in pairs})
    if any(p["target_origin"] == "editor" for p in pairs):
        authors = [dict(p, original=p["author_text"]) for p in pairs]
        conflicts += find_conflicts(authors, {p["id"]: {"ai": p["original"]} for p in pairs})
        conflicts += find_conflicts(authors, {p["id"]: {"ai": p["draft"]} for p in pairs})
    return checks, {c["id"] for c in conflicts}


# These cues are for the coordinator's coverage check only. Do not infer
# manuscript sections from isolated paragraphs or prime either reviewer.
_CUES = {
    "tujuan": r"bertujuan|tujuan (?:studi|penelitian|kajian)",
    "definisi": r"didefinisikan|diartikan|adalah|merupakan",
    "metode": r"kriteria (?:inklusi|eksklusi)|pengambilan sampel|dikumpulkan|dianalisis|diukur|instrumen",
    "temuan": r"hasil (?:analisis|uji|penelitian|studi)|didapatkan|ditemukan|sebesar|sebanyak",
    "rujukan": r"menurut|berdasarkan (?:penelitian|studi)|penelitian (?:sebelumnya|terdahulu)",
    "interpretasi": r"sejalan dengan|berbeda dengan|dapat dijelaskan|mengindikasikan|diduga",
    "keterbatasan": r"keterbatasan|terbatas pada",
    "simpulan": r"disimpulkan|kesimpulan|simpulan",
}


def _coverage(pairs):
    coverage, indicators = {}, []
    for split in sorted({p["split"] for p in pairs}):
        rows = [p for p in pairs if p["split"] == split]
        counts = Counter()
        for row in rows:
            cues = [k for k, pattern in _CUES.items()
                    if re.search(r"\b(?:" + pattern + r")\b", row["author_text"], re.I)]
            counts.update(cues or ["unknown"])
            indicators.append({"id": row["id"], "split": split, "cues": cues})
        style = style_features([r["author_text"] for r in rows])
        coverage[split] = {"cues": dict(counts), "drafts": dict(Counter(r["draft_kind"] for r in rows)),
                           "author": {k: style[k] for k in ("words", "sentences", "sentence_length_mean")}}
    return coverage, indicators


def prepare(source: Path, directory: Path, *, provisional=False, annotations=None):
    rows = _inventory(source, provisional)
    notes = index_rows(load(annotations)) if annotations else {}
    pairs = _build(rows, notes)
    checks, conflicts = _checks(pairs)
    coverage, indicators = _coverage(pairs)
    report = {"provisional": provisional, "manifest_hash": rows[0].get("manifest_hash"),
              "coverage": coverage, "engine": _engine(ENGINE_FINGERPRINT),
              "source_hash": input_hash(rows), "pairs_hash": input_hash(pairs),
              "status": "awaiting_two_reviews", "eligible_for_baseline": False,
              "documents": len(rows), "cross_split_excluded": len(conflicts),
              "split": dict(Counter(p["split"] for p in pairs)),
              "drafts": dict(Counter(p["draft_kind"] for p in pairs)),
              "targets": dict(Counter(p["target_origin"] for p in pairs)),
              "section_unlabelled": sum(not p["section_hint"] for p in pairs),
              "checks": dict(Counter(c.status for c in checks.values())),
              "check_reasons": dict(Counter(c.reason for c in checks.values()))}
    files = {"pilot-pairs.jsonl": jsonl(pairs), "pilot-report.json": _json(report),
             "pilot-indicators.jsonl": jsonl(indicators)}
    for n in (1, 2):
        files.update(_packet(pairs, n, provisional))
    if directory.is_symlink():
        raise ValueError("Lokasi pilot tidak boleh berupa symlink.")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    recover(directory)
    if any(directory.iterdir()):
        raise ValueError("Gunakan folder kosong untuk melindungi hasil telaah terdahulu.")
    publish(directory, files)
    return report


def _answers(path, pairs, number):
    rows = index_rows(load(path))
    expected = index_rows(_forms(pairs, number))
    if not rows or rows.keys() != expected.keys():
        raise ValueError("Lembar telaah harus mencakup tepat semua ID yang diminta.")
    reviewers = set()
    for key, row in rows.items():
        template = expected[key]
        if (row.keys() != template.keys()
                or any(row[k] != template[k] for k in template.keys() - _BLANK.keys())):
            raise ValueError("Teks, identitas atau versi paket berubah.")
        if (any(not _line(row[k], limit) for k, limit in (("reviewer", 64), ("section", 200),
                                                          ("role", 200), ("reason", 1000)))
                or row["meaning"] not in ("intact", "uncertain", "changed")
                or row["terminology"] not in ("correct", "review", "wrong")
                or any(type(row[k]) is not bool for k in ("needs_edit", "critical", "approve"))):
            raise ValueError("Putusan, identitas penelaah, atau alasan belum lengkap.")
        if (row["approve"] and (row["critical"] or row["meaning"] != "intact"
                               or row["terminology"] != "correct"
                               or (row["needs_edit"] and row["draft"] == row["original"]))):
            raise ValueError("Persetujuan bertentangan dengan penilaian.")
        if row["critical"] and row["meaning"] == "intact" and row["terminology"] != "wrong":
            raise ValueError("Jelaskan dampak kritis lewat penilaian makna atau istilah.")
        for field in ("section", "role"):
            row[field] = " ".join(row[field].casefold().split())
        reviewers.add(" ".join(row["reviewer"].casefold().split()))
    if len(reviewers) != 1:
        raise ValueError("Satu kode penelaah per paket.")
    return rows, reviewers.pop()


def _summary(rows, field):
    result = {}
    for row in rows:
        item = result.setdefault(row[field], {"total": 0, "eligible": 0, "critical_auto": 0})
        item["total"] += 1
        item["eligible"] += row["eligible"]
        item["critical_auto"] += row["critical_auto"]
    return result


def _eligible(results, provisional):
    counts = Counter(r["split"] for r in results if r["eligible"] is True)
    return (not provisional and counts["train"] >= 30 and counts["dev"] >= 8
            and all(r["critical_auto"] is False for r in results))


def review(source: Path, directory: Path, first: Path, second: Path, *, adjudication=None):
    recover(directory)
    plan = read_report(directory / "pilot-report.json")
    provisional = plan["provisional"]
    sources = _inventory(source, provisional)
    pairs = load(directory / "pilot-pairs.jsonl")
    if plan["source_hash"] != input_hash(sources) or plan["pairs_hash"] != input_hash(pairs):
        raise ValueError("Sumber atau pasangan pilot berbeda dari saat persiapan.")
    a, name_a = _answers(first, pairs, 1)
    b, name_b = _answers(second, pairs, 2)
    if name_a == name_b:
        raise ValueError("Diperlukan dua penelaah berbeda.")
    fields = _BLANK.keys() - {"reviewer", "reason"}
    disputes = [p for p in pairs if any(a[p["id"]][k] != b[p["id"]][k] for k in fields)]
    report = {"pairs_hash": plan["pairs_hash"], "provisional": provisional,
              "engine": _engine(ENGINE_FINGERPRINT),
              "agreements": len(pairs) - len(disputes), "disputes": len(disputes),
              "eligible_for_baseline": False, "reviews": [input_hash(list(x.values())) for x in (a, b)]}
    checks, conflicts = _checks(pairs)
    verdicts = dict(a)
    files = {}
    third = {}
    if disputes and not adjudication:
        report["status"] = "needs_adjudication"
        files = _packet(disputes, 3, provisional)
        results = []
    else:
        if adjudication:
            third, name_c = _answers(adjudication, disputes, 3)
            if name_c in (name_a, name_b):
                raise ValueError("Sengketa memerlukan penelaah ketiga.")
            report["reviews"].append(input_hash(list(third.values())))
            verdicts.update(third)
        results = []
        for p in pairs:
            key = p["id"]
            vote, check = verdicts[key], checks[key]
            critical = any(ballot.get(key, {}).get("critical") for ballot in (a, b, third))
            eligible = vote["approve"] and check.status in ("accept", "review") and key not in conflicts
            results.append({**p, **{k: vote[k] for k in fields}, "eligible": eligible,
                            "critical_auto": critical and check.status == "accept",
                            "overlap": key in conflicts, "filter": check.status, "filter_reason": check.reason})
        by_split = _summary(results, "split")
        critical_auto = sum(r["critical_auto"] for r in results)
        report.update(status="provisional_reviewed" if provisional else "reviewed",
                      critical_auto=critical_auto, by_split=by_split, eligible_for_baseline=_eligible(results, provisional),
                      by_section=_summary(results, "section"), by_role=_summary(results, "role"),
                      by_draft=_summary(results, "draft_origin"), by_target=_summary(results, "target_origin"),
                      by_need=_summary(results, "needs_edit"))
    # Invalidate old decisions even if an updated review now needs a third opinion.
    report["decisions_hash"] = input_hash(results)
    publish(directory, {**files, "pilot-decisions.jsonl": jsonl(results), "pilot-score.json": _json(report)})
    return report


def baseline(source: Path, directory: Path, out: Path, *, sea_lion=False, seed=42):
    recover(directory)
    plan = read_report(directory / "pilot-report.json")
    if plan["provisional"] is not False:
        raise ValueError("Pilot sementara tidak boleh dipakai sebagai dev.")
    rows = _inventory(source, False)
    approved = read_report(directory / "pilot-score.json")
    decisions = load(directory / "pilot-decisions.jsonl")
    pairs = load(directory / "pilot-pairs.jsonl")
    if (approved.get("eligible_for_baseline") is not True or approved.get("status") != "reviewed"
            or approved.get("engine") != _engine(ENGINE_FINGERPRINT)
            or approved.get("provisional") is not False or approved["pairs_hash"] != plan["pairs_hash"]
            or plan["pairs_hash"] != input_hash(pairs) or plan["source_hash"] != input_hash(rows)
            or approved["decisions_hash"] != input_hash(decisions) or not _eligible(decisions, False)
            or approved["by_split"] != _summary(decisions, "split")
            or len(decisions) != len(pairs)
            or any(not p.items() <= r.items() for p, r in zip(pairs, decisions))):
        raise ValueError("Pilot belum memenuhi syarat atau versinya berubah.")
    dev = [row for row in decisions if row["split"] == "dev" and row["eligible"]]
    model = None
    if sea_lion:
        model = LocalModel("recast-default")
        expected = sealion_manifest()
        if (Path(model.generation_settings()["model"]).name != expected["file"]
                or model.medical_identity().get("weights_sha256") != expected["sha256"]):
            raise ValueError("Periksa preset dan SHA-256 bobot SEA-LION v3 8B IT Q6_K untuk B1.")
    return run_baseline(out, dev, model=model, seed=seed)


def semantic(source, directory, *, model, claims=False):
    recover(directory)
    rows = _inventory(source, False)
    plan = read_report(directory / "pilot-report.json")
    if plan["source_hash"] != input_hash(rows) or plan["provisional"] is not False:
        raise ValueError("Versi pilot berbeda dari inventaris terverifikasi.")
    return audit(directory, model=LocalModel(model), claims=claims)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, action in (("prepare", prepare), ("review", review), ("semantic", semantic),
                         ("baseline", baseline), ("score", score_baseline)):
        cmd = commands.add_parser(name)
        cmd.set_defaults(action=action)
        if name != "score":
            cmd.add_argument("source", type=Path, help="Folder inventaris yang memuat paragraphs.jsonl")
        cmd.add_argument("directory", type=Path)
        if name == "prepare":
            cmd.add_argument("--provisional", action="store_true", help="Pertahankan label asli pilot lama")
            cmd.add_argument("--annotations", type=Path)
        elif name == "semantic":
            cmd.add_argument("--model", required=True, help="Alias pemeriksa makna lokal")
            cmd.add_argument("--claims", action="store_true", help="Periksa bukti tiap klaim dan penyebut tersirat")
        elif name in ("review", "score"):
            cmd.add_argument("first", type=Path)
            cmd.add_argument("second", type=Path)
            cmd.add_argument("--adjudication", type=Path)
        else:
            cmd.add_argument("--out", type=Path, required=True)
            cmd.add_argument("--sea-lion", action="store_true", help="Jalankan juga B1 melalui router lokal")
            cmd.add_argument("--seed", type=int, default=42)
    args = vars(parser.parse_args(argv))
    func = args.pop("action")
    args.pop("command")
    try:
        report = func(**args)
    except (ValueError, OSError, TypeError, KeyError, ModelError) as e:
        # Avoid echoing private text, paths and model responses to the terminal.
        print(str(e) if type(e) is ValueError else "Periksa berkas, format atau konfigurasi pilot.", file=sys.stderr)
        return 2
    print(_json({k: report[k] for k in ("status", "provisional", "documents", "split", "drafts", "targets",
                                        "checks", "cross_split_excluded", "agreements", "disputes", "by_split",
                                        "eligible_for_baseline", "critical_auto", "expected", "b1_status",
                                        "simulation") if k in report}), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
