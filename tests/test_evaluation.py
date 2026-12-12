import importlib.util
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest

from recast.evaluation import chrf, missing_facts, score, sentences, style_features

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("answer_key", ROOT / "tools" / "answer_key.py")
answer_key = importlib.util.module_from_spec(spec)
spec.loader.exec_module(answer_key)

ASLI = [
    "Kami memeriksa 24 pasien sepsis di ICU. Separuh dari mereka mendapat albumin, separuh lagi tidak. Hasilnya belum jelas, tetapi tren laktat tampak turun lebih cepat pada kelompok albumin [3].",
    "Saya tidak menganggap hasil ini final. Jumlah pasien terlalu kecil, dan pengukuran laktat tidak seragam waktunya. Studi lanjutan dengan 120 pasien sedang kami siapkan.",
]
AI = [
    "Di era modern ini, albumin memainkan peran penting. Sebanyak 24 pasien sepsis di ICU diperiksa secara komprehensif, dengan setengahnya menerima albumin. Temuan menunjukkan tren penurunan laktat yang lebih cepat pada kelompok albumin [3].",
    "Perlu dicatat bahwa hasil ini belum final. Ukuran sampel yang terbatas serta waktu pengukuran laktat yang bervariasi menjadi keterbatasan utama. Studi lanjutan yang melibatkan 120 pasien tengah dipersiapkan.",
]


class EvaluationTests(unittest.TestCase):
    def test_sentence_split_and_features(self):
        self.assertEqual(len(sentences(ASLI[1])), 3)
        features = style_features(ASLI)
        self.assertGreater(features["sentence_length_mean"], 5)
        self.assertIn("tidak", features["function_words"])

    def test_identical_text_scores_perfectly(self):
        self.assertEqual(chrf(ASLI[0], ASLI[0]), 100.0)
        self.assertLess(chrf(AI[0], ASLI[0]), 100.0)

    def test_missing_numbers_and_citations(self):
        lost = missing_facts(AI[0], AI[0].replace("24", "dua puluh empat").replace(" [3]", ""))
        self.assertEqual(lost["numbers"], ["24"])
        self.assertEqual(lost["citations"], ["[3]"])
        self.assertEqual(missing_facts("Dosis 1,5 g dan 10 %.", "Dosis 1.5 g dan 10%."), {"numbers": [], "citations": []})

    def test_recast_equal_to_original_is_closer_than_ai(self):
        rows = [{"id": i, "original": o, "ai": a, "recast": o} for i, (o, a) in enumerate(zip(ASLI, AI))]
        result = score(rows, ["memainkan peran penting", "di era modern ini", "perlu dicatat bahwa"])
        summary = result["summary"]
        self.assertTrue(summary["closer_to_author"])
        self.assertEqual(summary["style_distance_recast"], 0.0)
        self.assertEqual(summary["ai_phrases_ai"], 3)
        self.assertEqual(summary["ai_phrases_recast"], 0)
        self.assertEqual(summary["paragraphs_losing_facts_vs_ai"], 0)

    def test_score_requires_all_three_texts(self):
        with self.assertRaises(ValueError):
            score([{"original": "a", "ai": "b", "recast": ""}])

    def test_command_line_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / "uji").mkdir()
            (folder / "uji" / "makalah.txt").write_text("JUDUL MAKALAH\n\n" + "\n\n".join(ASLI), encoding="utf-8")
            testset = folder / "kunci.jsonl"
            run = lambda *argv: answer_key.main([str(a) for a in argv])
            with redirect_stdout(io.StringIO()):
                self.assertEqual(run("split", folder / "uji", "--out", testset, "--min-words", 10, "--seed", 3), 0)
                rows = answer_key.load(testset)
                self.assertEqual(len(rows), 2)
                self.assertFalse(any("JUDUL" in row["original"] for row in rows))
                by_original = dict(zip(ASLI, AI))
                (folder / "ai.txt").write_text("\n\n".join(by_original[row["original"]] for row in rows), encoding="utf-8")
                self.assertEqual(run("import-ai", testset, folder / "ai.txt"), 0)
                self.assertEqual(run("source", testset, "--out", folder / "sumber.txt"), 0)
                # Pretend Recast returned the author's own originals.
                (folder / "recast.txt").write_text("\n\n".join(row["original"] for row in rows), encoding="utf-8")
                out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(run("score", testset, folder / "recast.txt", "--out", folder / "hasil.json"), 0)
            self.assertIn("Recast lebih dekat", out.getvalue())
            self.assertTrue(json.loads((folder / "hasil.json").read_text(encoding="utf-8"))["summary"]["closer_to_author"])


if __name__ == "__main__":
    unittest.main()
