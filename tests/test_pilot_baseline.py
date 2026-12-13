"""Synthetic tests for private B0/B1 generation, blind packets and adjudication."""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from recast.llm import Cancelled, ModelError, RouterError
from tools.pair_data import input_hash, load, save
from tools.pilot_baseline import run_baseline, score_baseline


def eligible(n):
    row = {"id": f"internal-{n}", "doc": f"file-private-{n}", "group_id": f"group-{n}",
           "split": "dev", "section": "Metode" if n % 2 else "Hasil",
           "original": f"Suhu diukur ketika kunjungan ke-{n} berlangsung.",
           "draft": f"Suhu diukur pada saat kunjungan ke-{n}.",
           "draft_origin": "real" if n % 2 else "synthetic",
           "target_origin": "author" if n % 2 else "editor", "needs_edit": n % 2 == 1}
    return dict(row, pair_hash=input_hash([row]))


class FakeBase:
    model = "synthetic-test-alias"
    model_role = "base"
    fingerprint = "fixture-1"

    def __init__(self, actions=()):
        self.actions = iter(actions)
        self.seen = []

    def complete(self, system, data, schema, stage, *, seed, **kwargs):
        self.seen.append((stage, data, seed))
        if stage == "medical":
            action = next(self.actions, "edit")
            text = data["target"]
            if action == "unchanged":
                return text
            if action == "wrong":
                return text + " Ada 7 peserta."
            if action == "interrupted":
                raise Cancelled("private stop")
            if action == "outage":
                raise RouterError("private server response")
            if action == "invalid":
                raise ModelError("private model response")
            return text.replace("pada saat", "saat")
        assert stage == "verify"
        block, = data["blocks"]
        return {"claims": [{"block_id": block["block_id"], "text": block["source"]}], "findings": []}


class BaselineTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "out"
        self.rows = [eligible(n) for n in range(1, 11)]

    def test_b0_and_b1_use_approved_dev_only_and_no_reference_in_context(self):
        b0 = run_baseline(self.out, self.rows, seed=19)
        self.assertIsNone(b0["b1"])
        self.assertEqual(b0["b1_status"], "not_run")
        self.assertEqual(b0["b0"]["changed"], 0)
        raw = load(self.out / "baseline-private.jsonl")
        self.assertEqual([r["b0"] for r in raw], [p["draft"] for p in self.rows])
        self.assertFalse((self.out / "baseline-review-1.jsonl").exists())
        model = FakeBase()
        info = run_baseline(self.out, self.rows, model=model, seed=19)
        self.assertEqual(info["expected"], 10)
        self.assertEqual(info["b1_status"], "complete")
        self.assertTrue(info["simulation"])
        self.assertEqual(info["model"]["model"], model.model)
        self.assertEqual(info["by_section"]["Metode"]["expected"], 5)
        self.assertEqual(info["by_target_origin"]["editor"]["expected"], 5)
        self.assertEqual(info["by_draft_origin"]["real"]["b1"]["changed"], 5)
        self.assertEqual(info["by_need"]["already_good"]["b1"]["changed_already_good"], 5)
        self.assertEqual(info["b1"]["outcomes"], {"edited": 10})
        self.assertEqual(len(model.seen), 20)
        self.assertEqual({seed for _, _, seed in model.seen}, {19})
        for _, request, _ in model.seen:
            self.assertNotIn("ketika", str(request))
            if "target" in request:
                self.assertEqual(request["context"]["next"], "")
                self.assertEqual(request["context"]["previous"], "")
        for private in ("file-private", "internal-", "Suhu", "ketika", "group-"):
            self.assertNotIn(private, json.dumps(info))
        key = load(self.out / "baseline-key.jsonl")
        self.assertEqual(sum(r["b1_slots"][0] == "A" for r in key), 5)
        self.assertTrue(all(r["b1_slots"][0] != r["b1_slots"][1] for r in key))
        for n in (1, 2):
            form = load(self.out / f"baseline-review-{n}.jsonl")
            self.assertEqual(len(form), 10)
            for text in ("ketika", "file-private", "internal-", model.model, "b1_slots", "needs_edit", "pair_hash"):
                self.assertNotIn(text, str(form))
            self.assertTrue(all(r["ratings"]["A"]["coherence"] is None for r in form))

    def test_invalid_split_metadata_and_trained_model_rejected_without_inference(self):
        model = FakeBase()
        for change in ({"split": "test"}, {"split": "train"}, {"doc": self.rows[-1]["doc"]},
                       {"draft": "X.\n\nY."}, {"needs_edit": 1}, {"target_origin": "unknown"}):
            with self.assertRaises(ValueError):
                run_baseline(self.out, [dict(self.rows[0], **change), self.rows[-1]], model=model)
        model.model_role = "recast"
        with self.assertRaises(ValueError):
            run_baseline(self.out, self.rows, model=model)
        self.assertFalse(model.seen)

    def test_interrupted_job_resumes_exact_configuration_only(self):
        with self.assertRaises(Cancelled):
            run_baseline(self.out, self.rows[:3], model=FakeBase(["edit", "interrupted"]))
        self.assertFalse((self.out / "baseline-report.json").exists())
        with self.assertRaises(ValueError):
            run_baseline(self.out, self.rows[:3], model=FakeBase(), seed=43)
        resumed = FakeBase()
        run_baseline(self.out, self.rows[:3], model=resumed)
        self.assertEqual(len(resumed.seen), 4)
        new = FakeBase()
        run_baseline(self.out, self.rows[:3], model=new)
        self.assertFalse(new.seen)
        new.fingerprint = "changed"
        with self.assertRaises(ValueError):
            run_baseline(self.out, self.rows[:3], model=new)
        with self.assertRaises(ValueError):
            run_baseline(self.out, [dict(self.rows[0], original="Changed."), *self.rows[1:3]], model=resumed)
        (self.out / "baseline-private.jsonl").write_bytes(b"")
        with self.assertRaises(ValueError):
            run_baseline(self.out, self.rows[:3], model=resumed)

    def _review(self, path, *, tie=False):
        source = self.out / f"baseline-{path}.jsonl"
        ballots = load(source)
        for row in ballots:
            row["choice"] = "tie" if tie or row["A"] == row["B"] else "A" if row["A"] != row["draft"] else "B"
            row["reason"] = "Petugas memberi konteks sebelum menyajikan hasil."
            for rating in row["ratings"].values():
                rating.update(meaning="intact", terminology="correct", clarity=4, naturalness=5, coherence=None)
        target = self.root / f"submitted-{path}.jsonl"
        save(target, ballots)
        return target

    def test_system_failures_remain_in_denominator_and_fallback_is_distinct(self):
        actions = ["unchanged", "wrong", "wrong", "outage", "edit", "invalid", "invalid"]
        info = run_baseline(self.out, self.rows[:5], model=FakeBase(actions))
        b1 = info["b1"]
        self.assertEqual(info["b1_status"], "incomplete")
        self.assertEqual(b1["outcomes"], {"kept": 1, "source_retained": 1, "failed": 2, "edited": 1})
        self.assertEqual(b1["raw_flagged"], 1)
        self.assertEqual(b1["needs_edit_copied"], 1)
        self.assertNotIn("private server response", (self.out / "baseline-private.jsonl").read_text())
        scores = score_baseline(self.out, self._review("review-1"), self._review("review-2"))
        self.assertEqual(scores["system_failed"], 2)
        self.assertEqual(scores["expected"], 5)
        self.assertEqual(scores["rated"], 3)
        self.assertEqual(scores["wins"], 1)
        self.assertEqual(scores["ties"], 2)
        self.assertEqual(scores["preference"], 2/5)
        self.assertEqual(scores["primary"]["expected"], 3)
        self.assertEqual(scores["primary"]["preference"], 0.5/3)
        self.assertEqual(scores["primary"]["by_draft_origin"]["real"]["expected"], 3)
        self.assertEqual(scores["primary"]["group_interval_95"]["draws"], 10_000)

    def test_all_failed_is_zero_even_with_no_human_ballots(self):
        rows = [dict(p, group_id="common") for p in self.rows[:3]]
        run_baseline(self.out, rows, model=FakeBase(["outage"] * 3))
        scores = score_baseline(self.out, self._review("review-1"), self._review("review-2"))
        self.assertEqual(scores["system_failed"], 3)
        self.assertEqual(scores["rated"], 0)
        self.assertEqual(scores["primary"]["preference"], 0)
        self.assertIsNone(scores["primary"]["group_interval_95"])

    def test_disagreements_require_adjudication_and_invalid_ballots_cannot_win(self):
        run_baseline(self.out, self.rows[:3], model=FakeBase())
        one, two = self._review("review-1"), self._review("review-2", tie=True)
        pending = score_baseline(self.out, one, two)
        self.assertEqual(pending["status"], "needs_adjudication")
        self.assertEqual(pending["disagreements"], 3)
        third = self._review("adjudication")
        final = score_baseline(self.out, one, two, adjudication=third)
        self.assertEqual(final["wins"], 3)
        self.assertEqual(final["primary"]["wins"], 2)
        self.assertEqual(final["b1"]["naturalness"], 5)
        self.assertIsNone(final["b1"]["coherence"])
        self.assertNotIn("Petugas", json.dumps(final))
        valid = load(one)
        for _case in ("missing", "changed", "identical", "rating", "stale"):
            rows = deepcopy(valid)
            head = rows[0]
            if _case == "missing":
                rows.pop()
            if _case == "changed":
                head["ratings"][head["choice"]]["meaning"] = "changed"
            if _case == "identical":
                rows.append(rows[0])
            if _case == "rating":
                head["ratings"]["A"]["clarity"] = True
            if _case == "stale":
                head["A"] += " "
            save(one, rows)
            with self.assertRaises(ValueError):
                score_baseline(self.out, one, two)
        with self.assertRaises(ValueError):
            score_baseline(self.out, two, two)
