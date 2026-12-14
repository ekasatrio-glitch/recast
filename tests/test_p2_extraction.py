"""Injected completions only. No model or network is used here."""
import unittest
from unittest.mock import Mock

from tools.p2_extraction import PROMPT, contract, infer, resolve
from tools.p2_routed import ROUTE


def fact(actor, predicate, obj="", **slots):
    return dict({"actor": actor, "predicate": predicate, "object": obj, "partner": "", "status": "",
                 "scope": "", "number": "", "denominator": "", "citation": "", "certainty": "lengkap"},
                **slots)


class ExtractionTests(unittest.TestCase):
    def check(self, first, second, expected, style="ringan"):
        for (a, left), (b, right) in ((first, second), (second, first)):
            with self.subTest(a=a, b=b):
                complete = Mock(side_effect=[left, right])
                factory = Mock(return_value=complete)
                result = infer(a, b, factory, style=style)
                factory.assert_called_once_with(ROUTE[style])
                self.assertEqual(complete.call_count, 2)
                for text, call, extraction in zip((a, b), complete.call_args_list, result["extractions"]):
                    self.assertEqual(call.args, (PROMPT, *contract(text)))
                    for item in extraction["facts"]:
                        for span in item["spans"].values():
                            self.assertEqual(text[span["start"]:span["end"]], span["text"])
                self.assertEqual(result["comparison"], expected)
                self.assertEqual(result["status"], "review")
                self.assertFalse(result["accept"])

    def test_blind_converse_but_not_role_reversal_or_future_event(self):
        a = ("Bidan menyerahkan buku kepada kader.",
             {"K1": fact("Bidan", "menyerahkan", "buku", partner="kepada kader")})
        b = ("Kader menerima buku dari bidan.",
             {"K1": fact("Kader", "menerima", "buku", partner="dari bidan")})
        self.check(a, b, "match", "bebas")
        self.check(a, ("Bidan menerima buku dari kader.",
                       {"K1": fact("Bidan", "menerima", "buku", partner="dari kader")}), "different")
        self.check(b, ("Bidan mengirim buku kepada kader.",
                       {"K1": fact("Bidan", "mengirim", "buku", partner="kepada kader")}), "different")
        self.check(a, ("Bidan akan menyerahkan buku kepada kader.",
                       {"K1": dict(a[1]["K1"], status="akan")}), "different")

    def test_number_owner_denominator_and_status_scope(self):
        a = ("12 perawat melatih relawan.", {"K1": fact("perawat", "melatih", "relawan", number="12")})
        self.check(a, ("Perawat melatih 12 relawan.", {"K1": dict(a[1]["K1"], actor="Perawat")}),
                   "different")
        b = ("Dari 80 guru, 23 hadir.", {"K1": fact("", "hadir", denominator="Dari 80 guru", number="23")})
        self.check(b, ("23 dari 80 guru hadir.", {"K1": dict(b[1]["K1"], denominator="dari 80 guru")}),
                   "match")
        self.check(b, ("Dari 90 guru, 23 hadir.", {"K1": dict(b[1]["K1"], denominator="Dari 90 guru")}),
                   "different")
        self.check(b, ("Dari 80 guru, 32 hadir.", {"K1": dict(b[1]["K1"], number="32")}), "different")
        self.check(("Tidak semua guru hadir.", {"K1": fact("semua guru", "hadir", status="Tidak")}),
                   ("Semua guru tidak hadir.", {"K1": fact("Semua guru", "hadir", status="tidak")}),
                   "different", "luas")

    def test_same_labels_do_not_hide_changed_slot_positions(self):
        self.check(("Guru membimbing siswa.", {"K1": fact("Guru", "membimbing", "siswa")}),
                   ("Siswa membimbing guru.", {"K1": fact("guru", "membimbing", "Siswa")}), "different")
        self.check(("Hanya guru membimbing siswa.", {"K1": fact("guru", "membimbing", "siswa", scope="Hanya")}),
                   ("Guru hanya membimbing siswa.", {"K1": fact("Guru", "membimbing", "siswa", scope="hanya")}),
                   "different")

    def test_reordered_citations_stay_on_their_own_facts(self):
        a = ("Harga naik 4% [3]. Biaya turun [7].",
             {"K1": fact("Harga", "naik", number="4%", citation="[3]"),
              "K2": fact("Biaya", "turun", citation="[7]")})
        b = ("Biaya turun [7] dan harga naik 4 persen [3].",
             {"K1": a[1]["K2"], "K2": dict(a[1]["K1"], actor="harga", number="4 persen")})
        self.check(a, b, "match")
        self.check(a, ("Biaya turun [3] dan harga naik 4 persen [7].",
                       {"K1": dict(b[1]["K1"], citation="[3]"),
                        "K2": dict(b[1]["K2"], citation="[7]")}), "different")
        self.check(a, (b[0].replace(" dan ", " tetapi "), b[1]), "uncertain")

    def test_missing_ambiguous_and_invented_evidence_cannot_match(self):
        row = fact("Ketua", "mencatat", "suara", number="12", citation="[2]")
        a = ("Ketua mencatat 12 suara [2].", {"K1": row})
        for reply in ({}, {"K1": dict(row, certainty="ragu")}, {"K1": dict(row, actor="Ket")},
                      {"K1": dict(row, citation="")}, {"K1": dict(row, object="hasil")},
                      {"K1": dict(row, number="")}, {"K1": dict(row, scope="Ketua")},
                      {"K1": dict(row, number="", object="12 suara")}):
            self.check(a, (a[0], reply), "uncertain")
        with self.assertRaises(ValueError):
            resolve("Ketua mencatat suara ketua.", {"K1": fact("Ketua", "mencatat", "suara")})
        with self.assertRaises(ValueError):
            resolve("Guru menilai guru dan guru.", {"K1": fact("Guru", "menilai", "guru")})

    def test_preflight_before_spending_either_call(self):
        factory = Mock()
        for invalid in ("", " " * 3, "X" * 1201, None):
            with self.assertRaises(ValueError):
                infer("Kurator memeriksa bingkai.", invalid, factory)
        with self.assertRaises(ValueError):
            infer("Guru mengajar.", "Siswa belajar.", factory, style="unknown")
        factory.assert_not_called()
