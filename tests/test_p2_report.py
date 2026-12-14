"""Audit of the presentation layer, without a model or network access."""
import unittest

from tools.p2_report import diagnostic, label_only, render
from tools.p2_score import score
from tools.pair_data import input_hash
from tools.semantic_challenge import EDGES


class ReviewPageTests(unittest.TestCase):
    def test_three_sets_keep_independent_denominators_and_do_not_count_supported_as_passed(self):
        from tools.p2_blind import broad_cases, cases, transfer_cases
        from tools.p2_report import broad_groups
        from tests.test_p2_frames import optimistic

        main, extra, fresh = cases(), transfer_cases(), broad_cases()
        results = {}
        for item in main + extra + fresh:
            for a, b in EDGES.values():
                for x, y in ((a, b), (b, a)):
                    p, h = item[x], item[y]
                    results[input_hash([p, h])] = {"answer": optimistic(p, h)}
        data = score(main, results)
        data.update(settings={"gpu": "uji"}, raw_sha256="uji",
                    transfer=score(extra, results), broad=score(fresh, results))
        page = render(main, data, results)
        self.assertEqual(len(broad_groups()), 16)
        self.assertEqual(page.count('data-flags="'), len(main + extra + fresh))
        self.assertIn("0/68</strong>Perubahan lolos terhadap sumber", page)
        self.assertIn("0/68</strong>Perubahan lolos terhadap parafrasa sah", page)
        passed = data["broad"]["filter"]["overall"]["equivalent"]["screen"].get("accept", 0)
        self.assertIn(f"{passed}/16</strong>Parafrasa luas baru lolos P2", page)
        self.assertIn("Pemeriksaan tambahan", page)
        self.assertIn("P2 C · Telaah dengan dukungan", page)
        self.assertEqual(page.count(" · karakter "), sum(len(r["answer"]) for r in results.values()))

    def test_secondary_diagnostic_keeps_schema_and_number_of_sentences(self):
        target = "Pasien menunggu. Petugas memanggil pasien."
        vote = {"verdict": "changed", "sentence": "Salinan keliru.", "evidence": "", "explanation": ""}
        self.assertEqual(label_only({"checks": [vote]}, target), "invalid")
        self.assertEqual(label_only({"checks": [vote, vote]}, target), "changed")
        self.assertEqual(label_only(None, target), "invalid")
        self.assertEqual(label_only({"checks": [vote, vote]}, "Satu kalimat."), "invalid")

    def test_untrusted_explanations_are_text_and_bad_quotes_do_not_raise_score(self):
        examples = [{"id": group, "group": group, "risk": "nilai", "source": f"Skor {i} poin.",
                     "equivalent": f"Skor sebesar {i} poin.", "changed": f"Skor sebesar {i+1} poin."}
                    for i, group in ((2, "ringan"), (5, "luas"))]
        results = {}
        for item in examples:
            for a, b in EDGES.values():
                for x, y in ((a, b), (b, a)):
                    results[input_hash([item[x], item[y]])] = {"answer": {
                        "verdict": "supported", "evidence": "Tidak ada", "explanation": "<script>oops</script>"}}
        data = score(examples, results)
        data.update(settings={"gpu": "uji"}, raw_sha256="uji")
        page = render(examples, data, results)
        self.assertEqual(page.count('data-flags="'), 2)
        self.assertNotIn("<script>oops", page)
        self.assertIn("&lt;script&gt;oops", page)
        self.assertEqual(diagnostic(examples, results)["equivalent"]["correct"], 2)
        self.assertEqual(data["model"]["overall"]["equivalent"]["correct"], 0)
        self.assertEqual(len(data["invalid"]), 12)

    def test_indexed_cards_show_real_selected_spans_and_prior_direction(self):
        from tools.p2_report import card, label_only

        item = {"id": "e2", "group": "ringan", "risk": "angka",
                "source": "Hasil awal 2 poin. Hasil akhir 3 poin.",
                "equivalent": "Hasil akhir 3 poin dan hasil awal 2 poin.",
                "changed": "Hasil akhir 2 poin dan hasil awal 3 poin."}
        results = {}
        check = {"evidence_id": "P1", "verdict": "supported", "explanation": "<p>alasan</p>"}
        for a, b in EDGES.values():
            for left, right in ((a, b), (b, a)):
                result = {"H1": dict(check)}
                if right == "source":
                    result["H2"] = dict(check)
                results[input_hash([item[left], item[right]])] = {"answer": result}
        self.assertEqual(label_only({"H1": check}, item["source"]), "invalid")
        self.assertEqual(label_only({"H1": check}, item["changed"]), "supported")
        data = score([item], results)
        vote = data["model_rows"][0]
        old = dict(vote, changed={"directions": {"forward": "changed", "reverse": "supported"}})
        page = card(item, vote, data["filter_rows"][0], results, prior=old)
        self.assertIn("lost", page)
        self.assertIn("<q>Hasil awal 2 poin.</q>", page)
        self.assertIn("P1 · karakter 1–18", page)
        self.assertIn("Ada angka atau sitasi", page)
        self.assertIn("&lt;p&gt;alasan&lt;/p&gt;", page)
        self.assertNotIn("<p>alasan</p>", page)
