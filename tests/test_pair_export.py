import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.pair_export import publish, recover


class PairExportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.files = {"train.jsonl": "Teks baru – Δ\n", "dev.jsonl": "Baru\n", "build-report.json": "{}\n"}
        (self.root / "train.jsonl").write_bytes(b"original\r\n")
        (self.root / "build-report.json").write_bytes(b"prior")
        (self.root / "untouched").write_bytes(b"separate")
        self.before = self.hashes()

    def hashes(self):
        return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in self.root.iterdir()}

    def test_replace_and_create_together(self):
        publish(self.root, self.files)
        recover(self.root)
        self.assertEqual(set(self.hashes()), set(self.files) | {"untouched"})
        self.assertEqual(self.hashes()["untouched"], self.before["untouched"])
        for name, content in self.files.items():
            self.assertEqual((self.root / name).read_bytes(), content.encode("utf-8"))

    def test_failed_staging_never_starts_a_swap(self):
        write = Path.write_bytes

        def truncate(path, data):
            return write(path, data[:-1] if path.name == "new-build-report.json" else data)

        with patch.object(Path, "write_bytes", truncate), patch.object(Path, "replace") as swap, self.assertRaises(OSError):
            publish(self.root, self.files)
        swap.assert_not_called()
        self.assertEqual(self.hashes(), self.before)

    def test_interrupted_swap_restores_old_files_and_removes_only_new_exports(self):
        replace = Path.replace

        def fail(source, target):
            if target == self.root / "build-report.json":
                raise KeyboardInterrupt
            return replace(source, target)

        with patch.object(Path, "replace", fail), self.assertRaises(KeyboardInterrupt):
            publish(self.root, self.files)
        self.assertEqual(self.hashes(), self.before)

    def test_parallel_publisher_cannot_undo_live_batch(self):
        replace = Path.replace

        def race(source, target):
            replace(source, target)
            if target.name == "train.jsonl":
                with self.assertRaises(OSError):
                    publish(self.root, {"train.jsonl": "racing writer"})

        with patch.object(Path, "replace", race):
            publish(self.root, self.files)
        self.assertEqual((self.root / "train.jsonl").read_bytes(), self.files["train.jsonl"].encode())

    def interrupt_process(self):
        script = """
from pathlib import Path
import os, sys
from tools.pair_export import publish
replace = Path.replace
def interrupt(source, target):
    replace(source, target)
    if target.name == "dev.jsonl":
        os._exit(17)
Path.replace = interrupt
publish(Path(sys.argv[1]), {"train.jsonl": "partial", "dev.jsonl": "partial", "build-report.json": "{}"})
"""
        result = subprocess.run([sys.executable, "-B", "-c", script, str(self.root)],
                                cwd=Path(__file__).resolve().parents[1], timeout=10)
        self.assertEqual(result.returncode, 17)
        self.assertEqual((self.root / "train.jsonl").read_bytes(), b"partial")

    def test_recover_even_if_rollback_was_interrupted(self):
        self.interrupt_process()
        with patch.object(Path, "unlink", side_effect=OSError), self.assertRaises(OSError):
            recover(self.root)
        recover(self.root)
        self.assertEqual(self.hashes(), self.before)

    def test_next_publish_reverts_previous_partial_batch(self):
        self.interrupt_process()
        publish(self.root, {"new-report.json": "{}"})
        self.assertEqual(self.hashes(), {**self.before, "new-report.json": hashlib.sha256(b"{}").hexdigest()})

    def test_recovery_refuses_to_discard_user_edits(self):
        self.interrupt_process()
        edited = self.root / "dev.jsonl"
        edited.write_bytes(b"edited by user")
        with self.assertRaises(ValueError):
            recover(self.root)
        self.assertEqual(edited.read_bytes(), b"edited by user")

    def test_reject_path_components_and_aliased_names(self):
        for files in ({}, {"../x": ""}, {".": ""}, {"a/b": ""}, {"a": "1", "A": "2"}):
            with self.subTest(files=files), self.assertRaises(ValueError):
                publish(self.root, files)
        self.assertEqual(self.hashes(), self.before)

    def test_refuse_symlink_targets(self):
        link = self.root / "dev.jsonl"
        try:
            link.symlink_to(self.root / "untouched")
        except OSError:
            self.skipTest("symlink unavailable")
        with self.assertRaises(ValueError):
            publish(self.root, self.files)
        self.assertTrue(link.is_symlink())
        link.unlink()
        self.assertEqual(self.hashes(), self.before)
