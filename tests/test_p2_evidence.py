"""Sentence references are local to one direction and cannot supply new text."""
import unittest
from unittest.mock import Mock

from recast.pair_checks import PairDecision
from tools.p2_evidence import contract, resolve
from tools.pilot_semantics import model_judge, screen


def response(index="P1", verdict="supported"):
    return {"evidence_id": index, "explanation": "Contoh pembanding.", "verdict": verdict}


class EvidenceTests(unittest.TestCase):
    a = "  Kadar awal 3,5 mg [9].\n  Kadar akhir 4 mg [7].  "
    b = "Kadar akhir 4 mg [7]. Kadar awal 3,5 mg [9]."

    def test_exact_excerpts_even_with_whitespace_and_reordered_targets(self):
        data, schema, options = contract(self.a, self.b)
        self.assertEqual(data["premise"]["P2"], "Kadar akhir 4 mg [7].")
        self.assertEqual(list(schema["properties"]), ["H1", "H2"])
        self.assertEqual(set(options), {"P1", "P2", "P1-P2"})
        checks = resolve(self.a, self.b, {"H2": response("P1"), "H1": response("P2")})["checks"]
        for i, check in enumerate(checks):
            self.assertEqual(self.a[check["start"]:check["end"]], check["evidence"])
            self.assertEqual(check["sentence"], check["evidence"])
            self.assertEqual(check["sentence"], data["hypothesis"][f"H{i+1}"])
        both = resolve(self.a, "Kadar berubah.", {"H1": response("P1-P2")})["checks"][0]
        self.assertEqual(both["evidence"], self.a.strip())

    def test_foreign_reversed_truncated_or_edited_evidence_cannot_pass(self):
        for first in (response("H1"), response("P3"), response("P2-P1"), response("P1+P2"),
                      dict(response(), evidence="Teks baru."), dict(response(), explanation="  ")):
            with self.assertRaises(ValueError):
                resolve(self.a, self.b, {"H1": first, "H2": response()})
        for raw in ({}, {"H1": response()}, {"H1": response(), "H2": response(), "H3": response()}):
            with self.assertRaises(ValueError):
                resolve(self.a, self.b, raw)
        with self.assertRaises(ValueError):
            resolve("Singkat.", self.a, {"H1": response(), "H2": response()})
        with self.assertRaises(ValueError):
            contract("Satu kalimat. " * 21, self.a)

    def test_one_changed_claim_is_enough(self):
        vote = resolve(self.a, self.b, {"H1": response(), "H2": response("P2", "changed")})
        self.assertEqual(vote["verdict"], "changed")

    def test_irrelevant_number_or_citation_prevents_a_positive_screen(self):
        ok = PairDecision("accept", "checks_passed", 100)
        for a in (self.a, "Tercatat nilai 4 mg [9]. Kadar akhir 4 mg [7].",
                  "Tercatat nilai 9 mg [7]. Kadar akhir 4 mg [7]."):
            r = screen(a, self.b, lambda p, h: {"H1": response(), "H2": response("P2")},
                       assess=lambda p, h: ok)
            self.assertEqual(set(r["directions"].values()), {"supported"})
            self.assertEqual(r["hold"], "missing_evidence_anchor")
            self.assertEqual(r["screen"], "review")

    def test_bad_id_is_not_repaired_or_sent_to_the_next_request(self):
        client = Mock()
        client.complete.side_effect = [{"H1": response("P7")}, {"H1": response()}]
        r = screen("Dokter menilai pasien.", "Pasien dinilai oleh dokter.", model_judge(client))
        self.assertEqual(r["directions"], {"forward": "invalid", "reverse": "supported"})
        self.assertEqual(r["screen"], "review")
        self.assertNotIn("P7", str(client.complete.call_args))
