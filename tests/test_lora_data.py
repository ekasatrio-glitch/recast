import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


lora = _load("lora_data")
answer_key = _load("answer_key")

SENTENCE = "Pasien dengan sepsis berat dirawat di ruang intensif selama {n} hari dan mendapat terapi cairan yang dipantau ketat oleh tim. "


def paragraph(n, sentences=3):
    return "".join(SENTENCE.format(n=n + i) for i in range(sentences)).strip()


def make_corpus(folder: Path, documents=10):
    for d in range(documents):
        # Keep distinct documents out of the cross-split duplicate detector.
        body = "\n\n".join(
            paragraph(d * 100 + p * 10).replace("sepsis berat", f"sepsis berat kelompok {d}")
            .replace("terapi cairan", f"terapi cairan protokol {d}").replace("oleh tim.", f"oleh tim {d}.")
            for p in range(3)
        )
        (folder / f"rahasia_penulis_{d}.md").write_text(body, encoding="utf-8")


class FakeClient:
    def __init__(self, fail_ids=()):
        self.calls = []
        self.fail_ids = set(fail_ids)

    def complete(self, system, data, schema, stage, temperature=0.2, max_tokens=2048):
        self.calls.append(data["paragraph"])
        if data["paragraph"] in self.fail_ids:
            raise RuntimeError("server error")
        return {"text": "Perlu dicatat bahwa " + data["paragraph"].replace("dipantau ketat", "diawasi ketat")}


class SplitTest(unittest.TestCase):
    def test_split_keeps_documents_apart_and_hides_file_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            corpus = Path(tmp) / "korpus"
            corpus.mkdir()
            make_corpus(corpus)
            rows, report = lora.split_corpus(corpus, test_share=0.2)
            again, _ = lora.split_corpus(corpus, test_share=0.2)
            self.assertEqual(rows, again)
            self.assertEqual(report["documents"], 10)
            self.assertEqual(report["test_documents"], 2)
            train_docs = {r["doc"] for r in rows if r["split"] == "train"}
            test_docs = {r["doc"] for r in rows if r["split"] == "test"}
            self.assertTrue(test_docs)
            self.assertFalse(train_docs & test_docs)
            self.assertNotIn("rahasia", json.dumps(rows) + json.dumps(report))

    def test_duplicates_and_short_text_are_dropped(self):
        with tempfile.TemporaryDirectory() as tmp:
            corpus = Path(tmp)
            text = paragraph(1) + "\n\n" + paragraph(1) + "\n\nTerlalu pendek untuk dipakai."
            (corpus / "a.md").write_text(text, encoding="utf-8")
            rows, _ = lora.split_corpus(corpus)
            self.assertEqual(len(rows), 1)

    def test_long_paragraph_is_cut_at_sentence_ends(self):
        long = paragraph(1, sentences=20)
        pieces = lora.chunks(long, min_words=30, max_words=60)
        self.assertGreater(len(pieces), 1)
        for piece in pieces:
            self.assertTrue(piece.endswith("tim."))
            self.assertLessEqual(len(piece.split()), 60)


class ParaphraseTest(unittest.TestCase):
    def test_resumes_and_skips_failures(self):
        rows = [{"id": f"p{i}", "original": paragraph(i)} for i in range(4)]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "ai.jsonl"
            client = FakeClient(fail_ids={rows[2]["original"]})
            made = lora.paraphrase_rows(rows, client, out, log=lambda m: None)
            self.assertEqual(made, 3)
            with out.open("a", encoding="utf-8") as handle:
                handle.write('{"id": "p3", "ai": "terpot')  # cut off mid-write
            client = FakeClient()
            made = lora.paraphrase_rows(rows, client, out, log=lambda m: None)
            self.assertEqual(made, 1)
            self.assertEqual(client.calls, [rows[2]["original"]])
            self.assertEqual({r["id"] for r in lora.load(out)}, {"p0", "p1", "p2", "p3"})

    def test_every_style_is_used(self):
        used = {lora.style_for(f"p{i}") for i in range(200)}
        self.assertEqual(used, set(lora.STYLES))


class BuildTest(unittest.TestCase):
    def test_filters_and_writes_both_formats(self):
        original = "Mortalitas turun dari 32% menjadi 24% pada 120 pasien (Rivers, 2001) setelah protokol resusitasi dini diterapkan di unit kami."
        rows = [
            {"id": "a", "doc": "d1", "split": "train", "original": original},
            {"id": "b", "doc": "d1", "split": "train", "original": original + " Ini kalimat tambahan."},
            {"id": "c", "doc": "d1", "split": "train", "original": original + " Kalimat lain."},
            {"id": "d", "doc": "d2", "split": "test", "original": "Suhu diukur saat pasien tiba di ICU."},
            {"id": "e", "doc": "d2", "split": "test", "original": "Lama tidur peserta dicatat pada kunjungan terakhir."},
        ]
        good = "Perlu dicatat bahwa mortalitas menurun dari 32% ke 24% pada 120 pasien (Rivers, 2001) sesudah protokol resusitasi dini diterapkan di unit kami."
        ai_rows = [
            {"id": "a", "style": "klise", "ai": good},
            {"id": "b", "style": "formal", "ai": good.replace("32%", "tiga puluh persen")},
            {"id": "c", "style": "ringkas", "ai": original + " Kalimat lain."},
            {"id": "d", "style": "panjang", "ai": "Suhu diukur pada saat pasien tiba di ICU."},
        ]
        train, kunci, report = lora.build(rows, ai_rows)
        self.assertEqual([t["id"] for t in train], ["a"])
        self.assertEqual(train[0]["messages"][0]["content"], lora.TRAIN_SYSTEM)
        self.assertEqual(json.loads(train[0]["messages"][1]["content"])["target"], good)
        self.assertEqual(train[0]["messages"][2]["content"], original)
        self.assertFalse(report["ready"])  # A preview is possible, but "e" has no draft.
        self.assertEqual(report["dropped"], {"numbers_changed": 1, "copy_requires_approval": 1, "not_generated": 1})
        self.assertEqual([t["id"] for t in kunci], ["d"])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "kunci.jsonl"
            lora.save(path, kunci)
            loaded = answer_key.load(path)
            self.assertEqual(len(loaded), 1)
            self.assertEqual(set(loaded[0]), {"id", "file", "original", "ai", "ai_source"})


class CommandLineTest(unittest.TestCase):
    def test_split_then_build_then_sample(self):
        with tempfile.TemporaryDirectory() as tmp:
            corpus, data = Path(tmp) / "korpus", Path(tmp) / "data"
            corpus.mkdir()
            make_corpus(corpus)
            printed = io.StringIO()
            with contextlib.redirect_stdout(printed):
                self.assertEqual(lora.main(["split", str(corpus), "--out", str(data)]), 0)
                with self.assertRaises(SystemExit):
                    lora.main(["split", str(corpus), "--out", str(data)])
                rows = lora.load(data / "paragraphs.jsonl")
                lora.paraphrase_rows(rows, FakeClient(), data / "ai.jsonl", log=lambda m: None)
                self.assertEqual(lora.main(["build", str(data)]), 0)
                self.assertEqual(lora.main(["sample", str(data), "--count", "2"]), 0)
            self.assertTrue(lora.load(data / "train.jsonl"))
            self.assertTrue(lora.load(data / "kunci.jsonl"))
            self.assertIn("Pasangan latihan", printed.getvalue())
            self.assertNotIn("rahasia", printed.getvalue())


if __name__ == "__main__":
    unittest.main()
