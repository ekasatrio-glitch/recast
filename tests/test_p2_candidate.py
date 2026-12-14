"""End-to-end safety properties of the R13 development arbiter."""
from __future__ import annotations

import json
from pathlib import Path
import unittest

from recast.quantity_context import covered, inventory, notation
from tools import p2_candidate, p2_validated
from tools.p2_claims import optimistic

FIXTURES = Path(__file__).with_name("fixtures")


def trial(a, b):
    return p2_candidate.screen(a, b, optimistic)


def supported(prompt, data, schema):
    return {k:dict(evidence_id="+".join(data["premise"]), explanation="Uji.", verdict="SESUAI")
            for k in data["claims"]}


class CandidateTests(unittest.TestCase):
    def contrast(self, a, b, *negative):
        for x, y in ((a, b), (b, a)):
            with self.subTest(x=x, y=y):
                result = trial(x, y)
                self.assertEqual(result["status"], "accept", result["basis"])
                for d, p, h in (("forward", x, y), ("reverse", y, x)):
                    reply = result["answers"][d]
                    self.assertEqual(reply["missing"], [])
                    for check in reply["checks"]:
                        self.assertEqual(h[check["start"]:check["end"]], check["claim"])
                        for e in check["evidence"]:
                            self.assertEqual(p[e["start"]:e["end"]], e["text"])
            for other in negative:
                with self.subTest(change=other):
                    self.assertFalse(trial(x, other)["accept"])
                    self.assertFalse(trial(other, x)["accept"])

    def test_all_54_in_both_orders(self):
        rows = list(map(json.loads, (FIXTURES/"p2_audit_probes.jsonl").read_text().splitlines()))
        self.assertEqual(len(rows), 54)
        for item in rows:
            with self.subTest(case=item["id"]):
                a, b = item["source"], item["candidate"]
                x, y = trial(a, b), trial(b, a)
                self.assertEqual(x["status"], y["status"])
                self.assertEqual(x["accept"], item["kelompok"] == "positif")

    def test_duration_units_and_percent_points(self):
        self.contrast("Pemantauan berlangsung selama 14 hari.", "Pemantauan berlangsung selama dua minggu.",
                      "Pemantauan berlangsung selama tiga minggu.", "Pemantauan berlangsung selama dua hari.",
                      "Pemantauan berlangsung selama 14 hari kerja.")
        self.contrast("Mutu naik 7,5% [2].", "Mutu meningkat 7,5 persen [2].",
                      "Mutu meningkat 7,5 poin persentase [2].", "Mutu naik menjadi 7,5% [2].",
                      "Mutu naik 75 persen [2].", "Mutu naik 7,5% [3].")
        self.assertFalse(covered("Nilai 22 persen.", "Nilai 22."))
        self.assertFalse(covered("Dua minggu.", "21 hari."))
        self.assertFalse(covered("Nilai 3%.", "Nilai 3% dan 3%."))
        self.assertFalse(covered("Angka 22%.", "Angka 22 persentase."))
        self.assertNotEqual(notation("1 bulan"), notation("30 hari"))
        self.assertNotEqual(notation("2 minggu kerja"), notation("14 hari kerja"))
        self.assertNotEqual(notation("Kode 78 persen"), notation("Kode 78%"))

    def test_anaphora_requires_same_base_population_and_predicate(self):
        a = "Sebanyak 52 pengrajin diwawancarai. Dari 52 pengrajin itu, 9 memiliki kios."
        b = "Dari 52 pengrajin yang diwawancarai, 9 memiliki kios."
        self.contrast(a, b, a.replace("Dari 52", "Dari 51"), a.replace("pengrajin itu", "nelayan itu"),
                      b.replace("diwawancarai", "diundang"), b.replace("9", "10"),
                      b.replace("memiliki", "belum memiliki"))
        self.assertEqual(inventory(a), inventory(b))
        self.assertNotEqual(inventory(a.replace("pengrajin itu", "nelayan itu")), inventory(b))

    def test_evidence_must_be_present_even_for_calculated_proofs(self):
        a = "Sebanyak 160 formulir diperiksa. Sebanyak 24 di antaranya tidak lengkap."
        b = "Dari 160 formulir yang diperiksa, 15% atau 24 formulir tidak lengkap."
        self.assertEqual(trial(a, b)["basis"], "incomplete_claim_evidence")
        a = "Tim mencatat hasil. Dosen menyusun laporan."
        b = "Laporan disusun oleh dosen. Hasil dicatat oleh tim."
        def omitted(x, y):
            replies = optimistic(x, y)
            for check in replies[0].values():
                check["evidence_id"] = "P1"
            return replies
        self.assertEqual(p2_candidate.screen(a, b, omitted)["basis"], "incomplete_claim_evidence")
        self.assertFalse(p2_candidate.screen(a, b, lambda *_: [])["accept"])
        self.assertFalse(trial(a, a)["accept"])

    def test_old_retries_are_audited_without_new_calls(self):
        calls = []
        def complete(prompt, data, schema):
            calls.append(data)
            return supported(prompt, data, schema)
        a, b = "Sebanyak 78% responden hadir.", "Sebanyak 78 persen responden hadir."
        result = p2_candidate.infer(a, b, lambda alias: complete)
        self.assertEqual(len(calls), 2)
        self.assertTrue(result["accept"])
        self.assertEqual(result["answers"]["forward"]["legacy_missing"], ["H1"])
        raw = optimistic(a, b)*2
        self.assertEqual(p2_validated.checked(a, b, raw, archived=True)["missing"], [])
        with self.assertRaises(ValueError):
            p2_validated.checked(a, b, raw)
        with self.assertRaises(ValueError):
            p2_validated.checked(a, a, optimistic(a, a)*2, archived=True)
        def dissent(p, h):
            r = optimistic(p, h)
            if p == b:
                r[0]["H1"]["verdict"] = "uncertain"
            return r
        self.assertFalse(p2_candidate.screen(a, b, dissent)["accept"])

    def test_evidence_and_citation_owner_are_separate(self):
        cases = {r["id"]:r for r in map(json.loads, (FIXTURES/"p2_scoped60.jsonl").read_text().splitlines())}
        for code in ("h54", "h57", "h59", "h60"):
            r = cases[code]
            pair = trial(r["source"], r["equivalent"])
            self.assertFalse(any(ans["missing"] for ans in pair["answers"].values()), code)
            self.assertNotEqual(pair["basis"], "numbers_changed")
        for code in ("h18", "h38", "h59"):
            r = cases[code]
            for text in (r["source"], r["equivalent"]):
                self.assertEqual(trial(text, r["changed"])["basis"], "citation_owner")
        r = cases["h41"]
        self.assertEqual(trial(r["source"], r["equivalent"])["basis"], "function_vs_event")

    def test_dispatch_and_authorization_do_not_imply_delivery(self):
        a = "Bidan menyerahkan buku kepada kader."
        b = "Kader menerima buku dari bidan."
        self.contrast(a, b, "Bidan menerima buku dari kader.", "Bidan boleh menyerahkan buku kepada kader.",
                      "Bidan mengirimkan buku kepada kader.", "Kader akan menerima buku dari bidan.")

    def test_unsupported_denominator_stays_held(self):
        a = "Dari 90 perawat yang mengikuti lokakarya, 20% atau 18 orang menuntaskan modul dalam 14 hari."
        b = "Sebanyak 18 orang, yakni 20 persen dari kelompok perawat tersebut, menuntaskan modul dalam dua minggu."
        self.assertEqual(trial(a, b)["basis"], "incomplete_claim_evidence")
        self.assertFalse(trial(a, b.replace("kelompok perawat tersebut", "seluruh perawat"))["accept"])
