"""Offline regressions for build, ID accounting and partial generation."""

from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import lora_data as data
from tools.pair_data import input_hash, prepare_pairs
from .test_lora_data import FakeClient, make_corpus, paragraph


def source(n, split):
    if split == "dev":
        return {"id": f"p{n}", "doc": f"d{n}", "split": split,
                "original": f"Median durasi observasi dicatat saat kunjungan ke-{n}."}
    return {"id": f"p{n}", "doc": f"d{n}", "split": split,
            "original": f"Kadar laktat diukur saat pasien masuk ICU dan {n} jam kemudian."}


def draft(row, **changes):
    return {"id": row["id"], "style": "formal",
            "ai": row["original"].replace("saat", "pada saat"), **changes}


class BuildTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.rows = [source(2, "train"), source(3, "train"), source(4, "dev")]
        self.drafts = [draft(r) for r in self.rows]
        self.prior = {}
        for name in ("train.jsonl", "dev.jsonl", "kunci.jsonl", "build-report.json"):
            path = self.root / name
            path.write_bytes(b'{"id":"previous"}\n')
            self.prior[path] = hashlib.sha256(path.read_bytes()).digest()
        data.save(self.root / "paragraphs.jsonl", self.rows)

    def invoke(self, command="build", *options):
        self.console = io.StringIO()
        with redirect_stderr(self.console), redirect_stdout(self.console):
            return data.main([command, str(self.root), *options])

    def assert_unchanged(self):
        for path, old in self.prior.items():
            self.assertEqual(hashlib.sha256(path.read_bytes()).digest(), old)

    def test_no_missing_partial_failed_or_truncated_exports(self):
        self.assertNotEqual(self.invoke(), 0)
        self.assert_unchanged()
        for versions in ([], self.drafts[:1], self.drafts[1:],
                         *([draft(self.rows[0], **changes), *self.drafts[1:]] for changes in (
                             {"ai": " "}, {"status": "failed"}, {"finish_reason": "length"},
                             {"truncated": True}, {"style": None}, {"ai": "Potongan…"},
                             {"error": "private error", "approved_copy": True, "ai": self.rows[0]["original"]}))):
            with self.subTest(count=len(versions)):
                data.save(self.root / "ai.jsonl", versions)
                self.assertNotEqual(self.invoke(), 0)
                self.assert_unchanged()
                self.assertNotIn("private error", self.console.getvalue())

    def test_invalid_jsonl_is_not_a_quality_rejection(self):
        data.save(self.root / "ai.jsonl", self.drafts)
        for name in ("paragraphs.jsonl", "ai.jsonl"):
            path = self.root / name
            valid = path.read_bytes()
            for raw in (b'{broken}\n' + valid, valid + b'{"id":"unfinished', valid + b'\xf0\x9f',
                        valid + b'[]\n', valid + b'{"id":"a","id":"b"}\n'):
                path.write_bytes(raw)
                self.assertNotEqual(self.invoke(), 0)
                self.assert_unchanged()
            path.write_bytes(valid)

    def test_nonstandard_numeric_constants_are_invalid_json(self):
        path = self.root / "ai.jsonl"
        path.write_text('{"id":"p2","score":NaN}')
        with self.assertRaises(ValueError):
            data.load(path)

    def test_mismatched_and_duplicate_ids_or_labels_are_fatal(self):
        first = self.drafts[0]
        for sources, versions in [
            ([], []),
            (self.rows * 2, self.drafts),
            (self.rows, self.drafts + [first]),
            (self.rows, self.drafts + [{**first, "ai": "Beda."}]),
            (self.rows, self.drafts + [{**first, "id": "unexpected"}]),
            (self.rows, [{**first, "split": "dev"}, *self.drafts[1:]]),
            ([{**self.rows[0], "split": "other"}, *self.rows[1:]], self.drafts),
            (self.rows, [dict(d, input_hash="stale", generation_hash="run") for d in self.drafts]),
            (self.rows, [dict(d, input_hash=input_hash(self.rows), generation_hash=d["id"]) for d in self.drafts]),
        ]:
            with self.assertRaises(ValueError):
                prepare_pairs(sources, versions, "system")
        data.save(self.root / "ai.jsonl", self.drafts * 2)
        self.assertNotEqual(self.invoke(), 0)
        self.assert_unchanged()

    def test_duplicates_across_splits_include_both_sides(self):
        for left in (self.rows[0]["original"], self.drafts[0]["ai"]):
            for right in (self.rows[2], self.drafts[2]):
                key = "original" if "original" in right else "ai"
                original = right[key]
                right[key] = "  " + left.upper().replace(" ", "   ")
                output, report = prepare_pairs(self.rows, self.drafts, "system")
                self.assertEqual(report["overlaps"]["p2"], "exact")
                self.assertEqual(report["decisions"]["p2"]["status"], "reject")
                self.assertNotIn("p4", report["overlaps"])
                self.assertNotIn("p2", [r["id"] for r in output["train"]])
                right[key] = original

    def test_explicit_copy_review_and_complete_accounting(self):
        rows = self.rows + [source(8, "train"), source(9, "train")]
        versions = [self.drafts[0], draft(rows[1], ai="Dosis 11 mg."), self.drafts[2],
                    draft(rows[3], ai=rows[3]["original"])]
        outputs, report = prepare_pairs(rows, versions, "system")
        self.assertEqual(report["counts"], {"accept": 2, "review": 1, "incomplete": 1, "reject": 1})
        self.assertEqual(sum(report["counts"].values()), report["expected"])
        self.assertEqual(set(report["decisions"]), {r["id"] for r in rows})
        self.assertFalse(report["ready"])
        self.assertEqual(len(outputs["train"]), 1)
        approval = {"id": "p8", "pair_hash": report["decisions"]["p8"]["pair_hash"], "decision": "accept"}
        versions.append(draft(rows[-1]))
        outputs, report = prepare_pairs(rows, versions, "system", reviews=[approval])
        self.assertTrue(report["ready"])
        self.assertEqual(report["decisions"]["p8"]["reason"], "reviewer_accept")
        self.assertEqual(report["decisions"]["p8"]["auto_reason"], "copy_requires_approval")
        self.assertEqual(len(outputs["train"]), 3)
        self.assertNotIn("laktat", json.dumps(report))

    def test_one_split_without_accepted_pairs_prevents_publication(self):
        self.drafts[-1]["ai"] = self.rows[-1]["original"]
        data.save(self.root / "ai.jsonl", self.drafts)
        self.assertNotEqual(self.invoke(), 0)
        self.assert_unchanged()

    def test_pilot_does_not_read_or_write_test(self):
        data.save(self.root / "ai.jsonl", self.drafts)
        self.assertEqual(self.invoke(), 0)
        self.assertEqual([r["id"] for r in data.load(self.root / "dev.jsonl")], ["p4"])
        self.assertEqual(data.load(self.root / "kunci.jsonl"), [{"id": "previous"}])
        report = json.loads((self.root / "build-report.json").read_text())
        self.assertEqual(report["files"], ["train.jsonl", "dev.jsonl"])
        self.assertTrue(report["ready"])
        self.assertEqual(report["test_pairs"], 0)

    def test_cli_generation_failure_and_resume(self):
        for failures in (self.rows, self.rows[:1]):
            with patch("recast.llm.LocalModel", return_value=FakeClient(r["original"] for r in failures)):
                self.assertNotEqual(self.invoke("paraphrase"), 0)
            self.assertNotIn("server error", self.console.getvalue())
            self.assertNotEqual(self.invoke(), 0)
            self.assert_unchanged()
        client = FakeClient()
        with patch("recast.llm.LocalModel", return_value=client):
            self.assertEqual(self.invoke("paraphrase"), 0)
        self.assertEqual(client.calls, [self.rows[0]["original"]])
        self.assertEqual(self.invoke(), 0)

    def test_generated_split_and_sample_cannot_silently_shrink_or_reuse_old_work(self):
        corpus = self.root / "corpus"
        corpus.mkdir()
        make_corpus(corpus, 3)
        folder = self.root / "generated"
        options = ["split", str(corpus), "--out", str(folder)]
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(data.main(options), 0)
            rows = data.load(folder / "paragraphs.jsonl")
            data.paraphrase_rows(rows, FakeClient(), folder / "ai.jsonl")
            self.assertEqual(data.main(["build", str(folder)]), 0)
            train = (folder / "train.jsonl").read_bytes()
            backup = (folder / "ai.jsonl").read_bytes()
            metadata = (folder / "generation.json").read_bytes()
            cursor = folder / "ai.cursor.json"
            data.save(cursor, [{"generation_hash": json.loads(metadata)["generation_hash"], "next": 2}])
            old_cursor = cursor.read_bytes()
            data.save(folder / "paragraphs.jsonl", [r for r in rows if r["split"] == "train"])
            data.save(folder / "ai.jsonl", [draft(r) for r in rows if r["split"] == "train"])
            self.assertNotEqual(data.main(["build", str(folder)]), 0)
            self.assertNotEqual(data.main(["sample", str(folder)]), 0)
            (folder / "ai.jsonl").write_bytes(backup)
            self.assertEqual(data.main(options + ["--force"]), 0)
            saved = next(folder.glob("ai-backup-*.jsonl"))
            self.assertEqual(saved.read_bytes(), backup)
            suffix = saved.stem.removeprefix("ai-backup-")
            self.assertEqual((folder / f"generation-backup-{suffix}.json").read_bytes(), metadata)
            self.assertEqual((folder / f"ai.cursor-backup-{suffix}.json").read_bytes(), old_cursor)
            self.assertEqual((folder / "generation.json").read_bytes(), b"")
            self.assertEqual(cursor.read_bytes(), b"")
            self.assertFalse(data.load(folder / "ai.jsonl"))
            self.assertNotEqual(data.main(["sample", str(folder)]), 0)
            self.assertEqual((folder / "train.jsonl").read_bytes(), train)
            self.assertEqual(data.paraphrase_rows(rows, FakeClient(), folder / "ai.jsonl", limit=1), 1)
            self.assertEqual(data.load(folder / "ai.jsonl")[0]["id"], rows[0]["id"])

    def test_split_rejects_empty_requested_partition_after_deduplication(self):
        corpus = self.root / "corpus"
        corpus.mkdir()
        for name in ("a.txt", "b.txt"):
            (corpus / name).write_text(paragraph(5))
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            folder = self.root / "generated"
            self.assertNotEqual(data.main(["split", str(corpus), "--out", str(folder)]), 0)
            self.assertFalse((folder / "paragraphs.jsonl").exists())

    def test_review_decision_bound_to_exact_version_and_explicit_file(self):
        self.drafts[-1]["ai"] = self.rows[-1]["original"]
        self.drafts[-1]["approved_copy"] = True  # The model cannot approve its own text.
        data.save(self.root / "ai.jsonl", self.drafts)
        self.assertNotEqual(self.invoke(), 0)
        attempt = json.loads((self.root / "build-incomplete.json").read_text())
        key = attempt["decisions"]["p4"]["pair_hash"]
        path = self.root / "reviews.jsonl"
        review = {"id": "p4", "pair_hash": key, "decision": "accept"}
        for invalid in ([review, review], [{**review, "decision": "yes"}], [{**review, "id": "extra"}]):
            data.save(path, invalid)
            self.assertNotEqual(self.invoke("build", "--reviews", str(path)), 0)
            self.assert_unchanged()
        data.save(path, [review])
        self.assertEqual(self.invoke("build", "--reviews", str(path)), 0)
        published = (self.root / "build-report.json").read_bytes()
        self.drafts[-1]["ai"] += " "
        data.save(self.root / "ai.jsonl", self.drafts)
        self.assertNotEqual(self.invoke("build", "--reviews", str(path)), 0)
        self.assertEqual((self.root / "build-report.json").read_bytes(), published)

    def test_reviewer_can_veto_but_not_override_reject_or_incomplete(self):
        versions = [self.drafts[0], draft(self.rows[1], ai="Ada 9 kasus.")]
        _, report = prepare_pairs(self.rows, versions, "system")
        for key in ("p3", "p4"):
            approval = {"id": key, "pair_hash": report["decisions"][key]["pair_hash"], "decision": "accept"}
            with self.assertRaises(ValueError):
                prepare_pairs(self.rows, versions, "system", reviews=[approval])
        veto = {"id": "p2", "pair_hash": report["decisions"]["p2"]["pair_hash"], "decision": "reject"}
        outputs, report = prepare_pairs(self.rows, versions, "system", reviews=[veto])
        self.assertFalse(outputs["train"])
        self.assertEqual(report["counts"]["reject"], 2)
        self.assertEqual(report["counts"]["incomplete"], 1)
