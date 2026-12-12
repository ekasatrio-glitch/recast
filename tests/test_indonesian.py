from pathlib import Path
import tempfile
import unittest

from recast.pipeline import Pipeline, avoid_phrases, prompt
from recast.protection import phrase_findings, qualification_findings
from recast.storage import Store
from .helpers import FakeModel

GAYA = ("Saya memulai dari hal yang bisa diamati. Hasilnya saya jelaskan dengan kata-kata sehari-hari. "
        "Kalimat pendek cukup untuk pengamatan sederhana, sedangkan kalimat panjang dipakai untuk menghubungkan pengamatan dengan tafsiran.\n\n"
        "Penjelasan yang baik memerlukan peralihan yang jelas. Penjelasan itu juga perlu menahan diri. "
        "Sampaikan apa yang terjadi, jelaskan hubungannya, dan biarkan pertanyaan yang belum terjawab tetap terbuka.")


class IndonesianChecksTests(unittest.TestCase):
    def test_indonesian_hedge_and_negation_drift(self):
        findings = qualification_findings("Terapi ini mungkin tidak efektif.", "Terapi ini efektif.", "b1", "id")
        self.assertEqual({f["type"] for f in findings}, {"qualification", "negation"})
        self.assertEqual(qualification_findings("Terapi ini mungkin tidak efektif.", "Terapi ini kemungkinan tidak efektif.", "b1", "id"), [])

    def test_english_checks_are_unchanged_by_default(self):
        self.assertEqual(len(qualification_findings("It may not work.", "It works.", "b1")), 2)

    def test_ai_phrases_are_found_across_spacing_and_case(self):
        phrases = avoid_phrases("id")
        self.assertIn("memainkan peran penting", phrases)
        self.assertFalse(any(line.startswith("#") for line in phrases))
        found = phrase_findings("Albumin Memainkan\n peran penting dalam sepsis.", phrases, "b1")
        self.assertEqual(found[0]["type"], "ai_phrase")
        self.assertEqual(found[0]["severity"], "warning")
        self.assertEqual(phrase_findings("Albumin memainkan peranan dalam sepsis.", ["memainkan peran"], "b1"), [])
        self.assertEqual(phrase_findings("Kata lanskapnya tidak dihitung.", ["lanskap"], "b1"), [])

    def test_localized_prompts_with_english_fallback(self):
        self.assertTrue(prompt("rewrite", "id").startswith("Tulis ulang"))
        self.assertEqual(prompt("style", "fr"), prompt("style"))
        self.assertEqual(avoid_phrases("en"), [])


class IndonesianPipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.temp.name) / "jobs")

    def tearDown(self):
        self.temp.cleanup()

    def test_store_rejects_unknown_language(self):
        with self.assertRaises(ValueError):
            self.store.create("a.txt", b"Teks.", "b.txt", GAYA.encode(), "recast-default", language="fr")

    def test_indonesian_job_uses_indonesian_prompts_and_avoid_list(self):
        class Recorder(FakeModel):
            def complete(self, system, data, schema, stage, **kwargs):
                self.calls.append({"stage": stage, "system": system, "data": data})
                if stage == "style":
                    return super().complete(system, data, schema, stage, **kwargs)
                if stage == "rewrite":
                    return {"blocks": [{"id": item["id"], "text": item["text"].replace("Kami memeriksa", "Kami menelaah")} for item in data["source_blocks"]]}
                return {"claims": [{"block_id": block["block_id"], "text": block["source"]} for block in data["blocks"]], "findings": []}

        job = self.store.create("a.txt", "Kami memeriksa 24 kasus. Hasilnya mungkin membaik.".encode(), "b.txt", GAYA.encode(), "recast-default", language="id")
        model = Recorder()
        pipeline = Pipeline(self.store, job["id"], model)
        pipeline.analyze()
        result = pipeline.rewrite(repairs=0)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["report"]["language"], "id")
        rewrite_call = next(call for call in model.calls if call["stage"] == "rewrite")
        self.assertTrue(rewrite_call["system"].startswith("Tulis ulang"))
        self.assertIn("memainkan peran penting", rewrite_call["data"]["phrases_to_avoid"])
        self.assertTrue(next(call for call in model.calls if call["stage"] == "verify")["system"].startswith("Periksa"))

    def test_remaining_ai_phrase_is_a_review_warning_not_a_fallback(self):
        class Cliche(FakeModel):
            def complete(self, system, data, schema, stage, **kwargs):
                self.calls.append({"stage": stage})
                if stage == "rewrite":
                    return {"blocks": [{"id": item["id"], "text": "Di era modern ini, " + item["text"]} for item in data["source_blocks"]]}
                if stage == "verify":
                    return {"claims": [{"block_id": block["block_id"], "text": block["source"]} for block in data["blocks"]], "findings": []}
                return super().complete(system, data, schema, stage, **kwargs)

        job = self.store.create("a.txt", "Kami memeriksa 24 kasus.".encode(), "b.txt", GAYA.encode(), "recast-default", language="id")
        pipeline = Pipeline(self.store, job["id"], Cliche())
        pipeline.analyze()
        result = pipeline.rewrite(repairs=1)
        self.assertEqual(result["status"], "needs_review")
        self.assertTrue(any(f["type"] == "ai_phrase" for f in result["report"]["findings"]))
        self.assertFalse(any(f["type"] == "source_retained" for f in result["report"]["findings"]))
        self.assertIn("Di era modern ini", (self.store.folder(job["id"]) / result["output_name"]).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
