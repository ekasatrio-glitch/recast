import io
import json
import os
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from recast.documents import reference_files
from tools import lora_data
from .test_lora_data import paragraph


class CorpusPathTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.corpus = self.root / "korpus"
        self.corpus.mkdir()
        self.source = self.corpus / "naskah.txt"
        self.source.write_text(paragraph(10), encoding="utf-8")

    def test_document_ids_are_stable_for_relative_and_linked_roots(self):
        alias = self.root / "alias"
        alias.symlink_to(self.corpus, target_is_directory=True)
        expected = lora_data.split_corpus(self.corpus.resolve())
        self.assertEqual(len(expected[0]), 1)
        for path in (Path(os.path.relpath(self.corpus)), alias, self.source):
            with self.subTest(path=path):
                self.assertEqual(lora_data.split_corpus(path), expected)

    def test_directory_discovery_does_not_open_linked_files_outside_corpus(self):
        extra = self.root / "extra"
        extra.mkdir()
        other = extra / "luar.txt"
        other.write_text(paragraph(90), encoding="utf-8")
        (self.corpus / "file.txt").symlink_to(other)
        (self.corpus / "folder").symlink_to(extra, target_is_directory=True)
        self.assertEqual(reference_files([self.corpus]), [self.source.resolve()])
        with patch.object(lora_data, "read_path", wraps=lora_data.read_path) as read:
            rows, report = lora_data.split_corpus(self.corpus)
        read.assert_called_once_with(self.source.resolve(), "reference")
        self.assertEqual(report["documents"], 1)
        self.assertEqual([r["original"] for r in rows], [paragraph(10)])

    def test_missing_root_error_does_not_identify_corpus(self):
        with self.assertRaises(SystemExit) as caught:
            lora_data.split_corpus(self.root / "nama_privat")
        self.assertNotIn("nama_privat", str(caught.exception))

    def test_split_report_and_cli_do_not_include_file_names_or_read_errors(self):
        bad = self.corpus / "nama_privat.txt"
        bad.write_text("invalid", encoding="utf-8")
        (self.corpus / "rusak_privat.docx").write_bytes(b"bad zip")
        read = lora_data.read_path

        def simulate_error(path, role):
            if path.name == bad.name:
                raise OSError("pesan_privat")
            return read(path, role)

        output = self.root / "data"
        console = io.StringIO()
        with patch.object(lora_data, "read_path", side_effect=simulate_error), redirect_stdout(console):
            self.assertEqual(lora_data.main(["split", str(self.corpus), "--out", str(output)]), 0)
        report = (output / "split-report.json").read_text(encoding="utf-8")
        self.assertNotIn("privat", console.getvalue() + report)
        skipped = json.loads(report)["skipped"]
        self.assertEqual(len(skipped), 2)
        self.assertRegex(skipped[0], r"^d[0-9a-f]{10}: read_error$")
        self.assertRegex(skipped[1], r"^d[0-9a-f]{10}: invalid_document$")
