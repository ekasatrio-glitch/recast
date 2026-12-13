import csv
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from recast.evaluation import words
from tools.corpus_manifest import import_manifest
from tools.lora_data import split_corpus
from tools.pair_data import input_hash, jsonl, read_sources


def digest(data):
    return hashlib.sha256(data).hexdigest()


class CorpusManifestTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.manifest = self.root / "manifest.csv"
        self.corpus = self.root / "corpus"
        self.corpus.mkdir()
        self.pilot = self.root / "pilot.jsonl"
        self.entries, self.pairs = [], []
        for i, split in enumerate(("train", "dev", "train", "test")):
            name = f"privat_{i}.txt"
            body = [f"Pada hari ke-{n}, tim {i} mencatat hasil wawancara dengan setiap peserta dalam buku penelitian."
                    for n in (1, 2)]
            data = "\r\n\r\n".join(body).replace("tim ", "tim   ").encode("utf-8-sig")
            (self.corpus / name).write_bytes(data)
            doc = "d" + digest(name.encode())[:10]
            pid = "p" + digest(body[1].lower().encode())[:12]
            self.entries.append({
                "doc_id": doc, "file_code": name if i % 2 else name[:-4], "group_id": f"group_{split}",
                "split": split, "paragraphs": 2, "words": sum(len(words(p)) for p in body),
                "pilot_paragraph_id": pid if i < 2 else "", "sha256_txt": digest(data),
            })
            if i < 2:
                self.pairs.append({"doc": doc, "id": pid, "original": body[1], "words": len(words(body[1])),
                                   "split": "test" if split == "dev" else split})
        self.pilot.write_text(jsonl(self.pairs), encoding="utf-8")
        self.write_manifest(self.entries)

    def write_manifest(self, entries):
        with self.manifest.open("w", encoding="utf-8-sig", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=list(self.entries[0]))
            writer.writeheader()
            writer.writerows(entries)

    def test_all_rows_match_clean_split_ids_and_report_matches_published_subset(self):
        expected, _ = split_corpus(self.corpus, test_share=0, min_words=1)
        rows, report = import_manifest(self.manifest, self.corpus, include_test=True)
        self.assertEqual(len(rows), 8)
        self.assertEqual([(r["doc"], r["id"], r["original"]) for r in rows],
                         [(r["doc"], r["id"], r["original"]) for r in expected])
        self.assertEqual(report["manifest_hash"], digest(self.manifest.read_bytes()))
        self.assertTrue(all(r["manifest_hash"] == report["manifest_hash"] for r in rows))
        self.assertEqual(report["manifest_totals"]["train"]["groups"], 1)
        self.assertEqual(report["dev_paragraphs"], 2)
        self.assertEqual(report["test_paragraphs"], 2)
        self.assertEqual(report["documents"], 4)
        self.assertEqual(report["input_hash"], input_hash(rows))
        self.assertNotIn("privat", json.dumps([rows, report]))
        self.assertNotIn("wawancara", json.dumps(report))
        (self.root / "paragraphs.jsonl").write_text(jsonl(rows), encoding="utf-8")
        (self.root / "split-report.json").write_text(json.dumps(report), encoding="utf-8")
        self.assertEqual(read_sources(self.root), rows)

    def test_only_selected_files_are_read(self):
        read = Path.read_bytes
        for options, allowed in (({}, {0, 1, 2}), ({"pilot": self.pilot}, {0, 1}), ({"test_only": True}, {3})):
            opened = set()

            def record(path):
                if path.suffix == ".txt":
                    opened.add(path.name)
                return read(path)

            with self.subTest(options=options), patch.object(Path, "read_bytes", record):
                rows, report = import_manifest(self.manifest, self.corpus, **options)
                self.assertEqual(opened, {f"privat_{i}.txt" for i in allowed})
                self.assertEqual(report["documents"], len(allowed))
                self.assertEqual({r["split"] for r in rows}, {"test"} if allowed == {3} else {"train", "dev"})

    def test_pilot_maps_only_verified_pairs_and_does_not_need_unselected_files(self):
        for i in (2, 3):
            (self.corpus / f"privat_{i}.txt").unlink()
        for dev_label in ("test", "dev"):
            self.pairs[1]["split"] = dev_label
            self.pilot.write_text(jsonl(self.pairs[::-1]), encoding="utf-8")
            rows, report = import_manifest(self.manifest, self.corpus, pilot=self.pilot)
            self.assertEqual([r["id"] for r in rows], [p["id"] for p in self.pairs])
            self.assertEqual([r["split"] for r in rows], ["train", "dev"])
            self.assertEqual([report[s + "_paragraphs"] for s in ("train", "dev", "test")], [1, 1, 0])
            self.assertEqual(report["manifest_totals"]["test"]["paragraphs"], 2)
            self.assertEqual(report["manifest_totals"]["train"]["pilots"], 1)

    def test_missing_duplicate_foreign_and_altered_pilot_rows_fail(self):
        a, b = self.pairs
        cases = {
            "missing": [a], "duplicate": [a, a, b], "foreign": [a, b, dict(b, id="other")],
            "train_as_test": [dict(a, split="test"), b], "document": [dict(a, doc=b["doc"]), b],
            "text": [a, dict(b, original="teks privat berubah")], "words": [dict(a, words=999), b],
            "swapped": [dict(a, id=b["id"]), dict(b, id=a["id"])],
        }
        for name, pairs in cases.items():
            with self.subTest(case=name):
                self.pilot.write_text(jsonl(pairs), encoding="utf-8")
                with self.assertRaises(ValueError) as caught:
                    import_manifest(self.manifest, self.corpus, pilot=self.pilot)
                self.assertNotIn("privat", str(caught.exception))

    def test_metadata_checks_include_unread_test_entries(self):
        first = self.entries[0]
        for change in ({"doc_id": first["doc_id"]}, {"file_code": first["file_code"] + ".txt"},
                       {"group_id": first["group_id"]}, {"split": "validation"},
                       {"sha256_txt": first["sha256_txt"].upper()},
                       {"sha256_txt": "broken"}, {"words": "0"}, {"paragraphs": "-1"},
                       {"file_code": "../privat_9"}, {"file_code": "other.md"}, {"doc_id": ""},
                       {"pilot_paragraph_id": "p123456789abc"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.write_manifest([*self.entries[:-1], dict(self.entries[-1], **change)])
                import_manifest(self.manifest, self.corpus)

    def test_metadata_must_match_selected_file(self):
        for change in ({"paragraphs": 1}, {"words": 100}, {"sha256_txt": "0" * 64},
                       {"pilot_paragraph_id": "p123456789abc"},
                       {"pilot_paragraph_id": self.entries[1]["pilot_paragraph_id"]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.write_manifest([dict(self.entries[0], **change), *self.entries[1:]])
                import_manifest(self.manifest, self.corpus)

    def test_rejects_duplicate_source_paragraphs(self):
        original = self.corpus / "privat_0.txt"
        (self.corpus / "privat_2.txt").write_bytes(original.read_bytes())
        self.entries[2]["sha256_txt"] = digest(original.read_bytes())
        self.write_manifest(self.entries)
        with self.assertRaises(ValueError):
            import_manifest(self.manifest, self.corpus)

    def test_csv_shape_encoding_and_mode_conflicts(self):
        for options in ({"pilot": self.pilot, "include_test": True},
                        {"pilot": self.pilot, "test_only": True}, {"test_only": True, "include_test": True}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                import_manifest(self.manifest, self.corpus, **options)
        self.write_manifest(self.entries[:-1])
        with self.assertRaises(ValueError):
            import_manifest(self.manifest, self.corpus, test_only=True)
        with self.assertRaises(ValueError):
            import_manifest(self.manifest, self.corpus, include_test=True)
        header = self.manifest.read_bytes().splitlines()[0]
        for payload in (b"", b"\xff", header, header + b",words", header + b"\nshort,line", b"doc_id,words"):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                self.manifest.write_bytes(payload)
                import_manifest(self.manifest, self.corpus)

    def test_symlink_and_missing_file_are_rejected_without_names(self):
        path = self.corpus / "privat_0.txt"
        other = self.root / "other.txt"
        path.rename(other)
        for link in (False, True):
            if link:
                path.symlink_to(other)
            with self.assertRaises(ValueError) as caught:
                import_manifest(self.manifest, self.corpus)
            self.assertNotIn("privat", str(caught.exception))
