from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from tools import draft_generation as drafts
from tools.pair_data import input_hash, load, save


class DraftGenerationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / "ai.jsonl"
        self.rows = [{"id": str(i), "split": split, "original": f"Data pengamatan ke-{i}."}
                     for i, split in enumerate(["train"] * 5 + ["dev", "test"])]
        self.client = Mock(model="local", fingerprint="version-1")
        self.client.complete.return_value = {"text": "Draf uji."}
        self.logs = []

    def generate(self, limit=None):
        return drafts.paraphrase_rows(self.rows, self.client, self.out, limit, self.logs.append)

    def test_limits_spread_calls_across_splits_even_when_resuming_one_at_a_time(self):
        self.assertEqual(self.generate(1), 1)
        self.assertEqual(self.generate(1), 1)
        self.assertEqual(self.generate(2), 2)
        self.assertEqual([r["id"] for r in load(self.out)], ["0", "5", "6", "1"])
        self.assertEqual(self.generate(), 3)
        self.assertEqual(self.generate(), 0)
        saved = load(self.out)
        self.assertEqual({r["input_hash"] for r in saved}, {input_hash(self.rows)})
        self.assertEqual(len({r["generation_hash"] for r in saved}), 1)
        self.assertEqual(self.client.complete.call_count, 7)

    def test_failed_first_draft_cannot_starve_other_splits_with_limit_one(self):
        def attempt(system, data, *args, **kwargs):
            if data["paragraph"] == self.rows[0]["original"]:
                raise RuntimeError("unavailable")
            return {"text": "Draf lengkap."}

        self.client.complete.side_effect = attempt
        self.assertEqual(self.generate(1), 0)
        self.assertEqual(self.generate(1), 1)
        self.assertEqual(load(self.out)[0]["id"], "5")  # dev
        self.assertEqual(self.generate(2), 2)
        self.assertEqual(self.generate(3), 3)
        self.assertEqual(self.client.complete.call_count, 7)
        self.assertEqual([r["id"] for r in load(self.out)], ["5", "6", "1", "2", "3", "4"])
        self.client.complete.side_effect = None
        self.assertEqual(self.generate(1), 1)
        self.assertEqual(load(self.out)[-1]["id"], "0")

    def test_cursor_after_total_failure_is_private_and_bound_to_the_run(self):
        self.rows[0]["id"] = "unpublished-id"
        self.client.complete.side_effect = RuntimeError("private")
        self.assertEqual(self.generate(2), 0)
        state = load(self.out.with_suffix(".cursor.json"))
        self.assertEqual(set(state[0]), {"generation_hash", "next"})
        self.assertEqual(state[0]["next"], 2)
        self.client.complete.side_effect = None
        self.client.fingerprint = "new-version"
        self.assertEqual(self.generate(1), 1)
        self.assertEqual(load(self.out)[0]["id"], self.rows[0]["id"])

    def test_bad_results_never_count_and_do_not_leak_in_logs(self):
        self.client.complete.side_effect = [
            {}, {"text": " "}, {"text": "Pengukuran…"}, {"text": "X", "finish_reason": "length"},
            {"text": "X", "status": "failed"}, RuntimeError("sensitive"), {"text": "Draf lengkap."},
        ]
        self.assertEqual(self.generate(), 1)
        self.assertEqual([r["id"] for r in load(self.out)], ["6"])
        self.assertNotIn("sensitive", str(self.logs))
        self.client.complete.side_effect = None
        self.assertEqual(self.generate(), 6)

    def test_resume_retries_incomplete_records_without_duplicate_ids(self):
        self.generate()
        rows = load(self.out)
        rows[1]["truncated"] = True
        rows[2]["ai"] = ""
        save(self.out, rows)
        self.assertEqual(self.generate(), 2)
        self.assertEqual(sorted(r["id"] for r in load(self.out)), sorted(r["id"] for r in self.rows))

    def test_incompatible_cache_never_modified_even_with_a_cut_tail(self):
        self.generate(1)
        old = self.out.read_bytes() + b'{"id": "2", "ai": "cut'
        self.out.write_bytes(old)
        for change in (patch.object(self.client, "model", "other"),
                       patch.object(self.client, "fingerprint", "version-2"),
                       patch.dict(drafts.STYLES, formal="changed"),
                       patch.dict(drafts._OPTIONS, temperature=0.1),
                       patch.dict(self.rows[-1], original="Berbeda.")):
            with change, self.assertRaises(ValueError):
                self.generate()
            self.assertEqual(self.out.read_bytes(), old)
        self.client.complete.assert_called_once()

    def test_jsonl_recovery_handles_cut_utf8_and_absent_newline(self):
        self.generate(1)
        self.out.write_bytes(self.out.read_bytes().rstrip(b"\n"))
        self.assertEqual(self.generate(1), 1)
        self.out.write_bytes(self.out.read_bytes() + b'{"id": "6", "ai": "\xe2\x80')
        self.assertEqual(self.generate(), 5)
        self.assertEqual(len(load(self.out)), 7)

    def test_malformed_record_cannot_be_silently_dropped(self):
        self.generate(1)
        line = self.out.read_bytes()
        for raw in (line + b'{"ai":\n', line + b'{"ai":\n' + line, line + b'{"ai": bad}'):
            self.out.write_bytes(raw)
            with self.assertRaises(ValueError):
                self.generate()
            self.assertEqual(self.out.read_bytes(), raw)
        self.client.complete.assert_called_once()

    def test_duplicate_unknown_legacy_and_invalid_ids(self):
        self.generate(1)
        row = load(self.out)[0]
        for cache in ([row, row], [{**row, "id": "unknown"}], [{"id": "0", "ai": "Legacy"}]):
            save(self.out, cache)
            with self.assertRaises(ValueError):
                self.generate()
            self.assertEqual(load(self.out), cache)
        self.out.unlink()
        for source in ({"id": "0"}, {"id": ""}, {"split": "invalid"}):
            with patch.dict(self.rows[1], source), self.assertRaises(ValueError):
                self.generate()
        self.client.complete.assert_called_once()
