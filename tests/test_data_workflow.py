"""End-to-end checks for private split jobs, audits and review decisions."""

from contextlib import redirect_stderr, redirect_stdout
import csv
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from recast.evaluation import words
from tools import answer_key, lora_data as data
from tools.pair_data import prepare_pairs, read_report
from .test_pair_build import draft, source


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.work, self.test = self.root / "work", self.root / "private-evaluator"
        self.plan, self.corpus = self.root / "secret.csv", self.root / "secret"
        self.corpus.mkdir()
        self.log = io.StringIO()

    def run_cli(self, *args, success=True):
        with redirect_stdout(self.log), redirect_stderr(self.log):
            code = data.main([str(arg) for arg in args])
        self.assertEqual(code, 0 if success else 1, self.log.getvalue())

    def prepare(self):
        # The first training draft will exactly match the test target.
        body = {
            "train": ["Kadar laktat diukur saat pasien masuk ICU.",
                      "Suhu dipantau saat pasien tiba di ruang pemulihan."],
            "dev": ["Lama observasi dicatat saat kunjungan terakhir."],
            "test": ["Kadar laktat diukur pada saat pasien masuk ICU."],
        }
        with self.plan.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(("doc_id", "file_code", "group_id", "split", "paragraphs",
                             "words", "pilot_paragraph_id", "sha256_txt"))
            for split, texts in body.items():
                code = f"secret_{split}"
                content = "\n\n".join(texts).encode()
                (self.corpus / f"{code}.txt").write_bytes(content)
                writer.writerow(("doc_" + split, code, "grp_" + split, split, len(texts),
                                 sum(len(words(t)) for t in texts), "", hashlib.sha256(content).hexdigest()))
        self.run_cli("manifest", self.plan, self.corpus, "--out", self.work)
        self.run_cli("manifest", self.plan, self.corpus, "--out", self.test, "--test-only")
        self.rows = data.load(self.work / "paragraphs.jsonl")
        self.test_row, = data.load(self.test / "paragraphs.jsonl")
        self.versions = [draft(r) for r in self.rows]
        data.save(self.work / "ai.jsonl", self.versions)
        data.save(self.test / "ai.jsonl", [draft(self.test_row, ai=self.rows[0]["original"])])
        self.audit = self.work / "overlap-report.json"
        self.train = self.work / "train.jsonl"

    def test_separate_audit_keeps_test_private_and_excludes_one_pair(self):
        self.prepare()
        self.run_cli("manifest", self.plan, self.corpus, "--out", self.work, success=False)
        self.run_cli("split", self.corpus, "--out", self.work, "--force", success=False)
        self.run_cli("build", self.work, success=False)
        pending = read_report(self.work / "build-incomplete.json")
        self.assertFalse(pending["ready"])
        self.assertEqual(pending["heldout_check"], "pending")
        self.assertFalse(self.train.exists())
        self.run_cli("build", self.test)
        self.assertEqual(answer_key.load(self.test / "kunci.jsonl")[0]["id"], self.test_row["id"])
        self.run_cli("check-overlap", self.work, self.test)
        hidden = self.rows[0]["id"]
        self.assertEqual(read_report(self.audit)["conflicts"], [{"id": hidden, "reason": "exact"}])
        self.test.rename(self.root / "offline")
        self.corpus.rename(self.root / "offline-corpus")
        self.run_cli("build", self.work)
        report = read_report(self.work / "build-report.json")
        self.assertEqual(report["heldout_check"], "external")
        self.assertEqual(report["decisions"][hidden]["reason"], "overlap_exact")
        self.assertEqual([r["id"] for r in data.load(self.train)], [self.rows[1]["id"]])
        self.assertEqual(len(data.load(self.work / "dev.jsonl")), 1)
        self.assertFalse((self.work / "kunci.jsonl").exists())
        public = self.log.getvalue() + self.audit.read_text() + json.dumps(report)
        for item in ("secret", "doc_test", "grp_test", str(self.root), self.test_row["id"], "laktat", "pemulihan"):
            self.assertNotIn(item, public)
        self.run_cli("sample", self.work)

    def test_audit_must_be_current_complete_and_bound_to_both_local_inputs(self):
        self.prepare()
        self.run_cli("check-overlap", self.work, self.test)
        self.run_cli("build", self.work)
        old = self.train.read_bytes()
        original = self.audit.read_bytes()
        self.audit.write_text(json.dumps(dict(read_report(self.audit), conflicts=[])))
        self.run_cli("build", self.work, success=False)
        self.audit.unlink()
        self.run_cli("build", self.work, success=False)
        self.run_cli("sample", self.work, success=False)
        self.audit.write_bytes(original)
        with patch("tools.heldout._checker_hash", return_value="f" * 64):
            self.run_cli("build", self.work, success=False)
        self.versions[0]["ai"] += " "
        data.save(self.work / "ai.jsonl", self.versions)
        self.run_cli("build", self.work, success=False)
        self.run_cli("sample", self.work, success=False)
        self.assertNotIn("pemulihan", self.log.getvalue())
        self.assertEqual(self.train.read_bytes(), old)
        self.run_cli("check-overlap", self.work, self.test)
        self.run_cli("build", self.work)
        self.assertEqual(self.train.read_bytes(), old)

    def test_bad_test_job_does_not_replace_previous_audit(self):
        self.prepare()
        self.run_cli("check-overlap", self.work, self.test)
        old = self.audit.read_bytes()
        version, = data.load(self.test / "ai.jsonl")
        for broken in ([], [dict(version, truncated=True)], [dict(version, style="")],
                       [dict(version, group_id="grp_dev")]):
            data.save(self.test / "ai.jsonl", broken)
            self.run_cli("check-overlap", self.work, self.test, success=False)
        data.save(self.test / "ai.jsonl", [version])
        self.run_cli("check-overlap", self.work, self.work, success=False)
        other = self.root / "changed"
        self.plan.write_bytes(self.plan.read_bytes() + b"\n")
        self.run_cli("manifest", self.plan, self.corpus, "--test-only", "--out", other)
        data.save(other / "ai.jsonl", [version])
        self.run_cli("check-overlap", self.work, other, success=False)
        self.assertEqual(self.audit.read_bytes(), old)
        self.assertNotIn(self.test_row["id"], self.log.getvalue())

    def test_omitted_expert_veto_does_not_silently_restore_the_pair(self):
        rows = [source(n, "train") for n in (2, 3)]
        data.save(self.work / "paragraphs.jsonl", rows)
        data.save(self.work / "ai.jsonl", [draft(r) for r in rows])
        self.run_cli("build", self.work)
        decision = read_report(self.work / "build-report.json")["decisions"]["p2"]
        veto = self.work / "reviews.jsonl"
        data.save(veto, [{"id": "p2", "pair_hash": decision["pair_hash"], "decision": "reject"}])
        self.run_cli("build", self.work, "--reviews", veto)
        self.run_cli("build", self.work, success=False)
        self.assertEqual([r["id"] for r in data.load(self.work / "train.jsonl")], ["p3"])
        self.run_cli("build", self.work, "--reviews", veto)

    def test_reviewer_cannot_approve_away_overlap(self):
        rows = [source(2, "train"), source(3, "train"), source(4, "dev")]
        drafts = [draft(r) for r in rows]
        for reason, expected in (("exact", "reject"), ("span12", "reject"), ("near", "review")):
            conflict = [{"id": "p2", "reason": reason}]
            outputs, report = prepare_pairs(rows, drafts, "system", heldout=conflict)
            decision = report["decisions"]["p2"]
            self.assertEqual((decision["status"], decision["reason"]), (expected, "overlap_" + reason))
            self.assertEqual([r["id"] for r in outputs["train"]], ["p3"])
            approval = {"id": "p2", "pair_hash": decision["pair_hash"], "decision": "accept"}
            with self.assertRaises(ValueError):
                prepare_pairs(rows, drafts, "system", heldout=conflict, reviews=[approval])
