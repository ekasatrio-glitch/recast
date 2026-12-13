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
REFERENCE = "Kadar laktat meningkat saat pemantauan 20 pasien [7]."
DRAFT = REFERENCE.replace("saat", "pada saat")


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
        for invalid in ("", "   ", None, 42):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                score([{"original": "a", "ai": "b", "recast": invalid}])

    def test_reversal_blocks_style_gain_even_if_other_paragraphs_pass(self):
        safe = {"original": REFERENCE, "ai": DRAFT, "recast": REFERENCE}
        changed = {**safe, "recast": REFERENCE.replace("meningkat", "menurun")}
        result = score([safe, changed])
        summary = result["summary"]
        self.assertTrue(summary["closer_to_author"])  # Diagnostic only.
        self.assertFalse(summary["content_eligible"])
        self.assertFalse(summary["eligible_style_gain"])
        self.assertEqual(summary["paragraphs_flagged"], 1)
        self.assertTrue(result["paragraphs"][0]["content_eligible"])
        checks = result["paragraphs"][1]["content_checks"]
        self.assertEqual(checks["ai_vs_original"]["status"], "accept")
        for comparison in ("recast_vs_ai", "recast_vs_original"):
            self.assertNotEqual(checks[comparison]["status"], "accept")
            self.assertTrue(checks[comparison]["reason"])

    def test_number_and_citation_swaps_are_reported_in_both_directions(self):
        changed = REFERENCE.replace("20", "21").replace("[7]", "[8]")
        result = score([{"original": REFERENCE, "ai": DRAFT, "recast": changed}])
        summary = result["summary"]
        self.assertTrue(summary["closer_to_author"])
        self.assertFalse(summary["eligible_style_gain"])
        self.assertEqual(summary["paragraphs_adding_facts_vs_ai"], 1)
        self.assertEqual(summary["paragraphs_losing_facts_vs_ai"], 1)
        detail = result["paragraphs"][0]
        for source in ("ai", "original"):
            self.assertEqual(detail[f"missing_vs_{source}"], {"numbers": ["20"], "citations": ["[7]"]})
            self.assertEqual(detail[f"added_vs_{source}"], {"numbers": ["21"], "citations": ["[8]"]})

    def test_corrupt_draft_cannot_win_even_if_output_matches_original(self):
        result = score([{"original": REFERENCE, "ai": DRAFT.replace("20", "30"), "recast": REFERENCE}])
        checks = result["paragraphs"][0]["content_checks"]
        self.assertNotEqual(checks["ai_vs_original"]["status"], "accept")
        self.assertEqual(checks["recast_vs_original"]["status"], "accept")
        self.assertFalse(result["summary"]["eligible_style_gain"])

    def test_command_line_reserves_positive_result_for_eligible_comparison(self):
        with tempfile.TemporaryDirectory() as tmp:
            testset, output = Path(tmp) / "key.jsonl", Path(tmp) / "result.txt"
            answer_key.save(testset, [{"original": REFERENCE, "ai": DRAFT}])
            for eligible, text in [(True, REFERENCE), (False, REFERENCE.replace("20", "30"))]:
                output.write_text(text, encoding="utf-8")
                with self.subTest(eligible=eligible), redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(answer_key.main(["score", str(testset), str(output)]), 0)
                    self.assertEqual("Recast lebih dekat" in out.getvalue(), eligible)
                    self.assertEqual("Penilaian ditahan" in out.getvalue(), not eligible)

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
            # These AI drafts omit some of the original claims. Style remains measurable.
            self.assertIn("Penilaian ditahan", out.getvalue())
            summary = json.loads((folder / "hasil.json").read_text(encoding="utf-8"))["summary"]
            self.assertTrue(summary["closer_to_author"])
            self.assertFalse(summary["eligible_style_gain"])


if __name__ == "__main__":
    unittest.main()
