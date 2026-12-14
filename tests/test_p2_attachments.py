"""Modifier attachment under permutations, with and without a change of voice."""
import json
from pathlib import Path
import unittest

from recast.attachments import conflict


class AttachmentTests(unittest.TestCase):
    def check_orders(self, source, candidate, changed):
        expected = "attachment_changed" if changed else None
        for a, b in ((source, candidate), (candidate, source)):
            with self.subTest(a=a, b=b):
                self.assertEqual(conflict(a, b), expected)

    def test_audited_permutations_and_controls(self):
        path = Path(__file__).parent / "fixtures" / "p2_audit_probes.jsonl"
        probes = [json.loads(s) for s in path.read_text(encoding="utf-8").splitlines()]
        previous_leaks = {"N4", "N21", "M3", "M4", "M5", "M7", "M8", "M10",
                          "M12", "M13", "M15", "M20"}
        self.assertTrue(previous_leaks <= {r["id"] for r in probes})
        for item in probes:
            if item["id"] in previous_leaks or item["kelompok"] == "positif":
                self.check_orders(item["source"], item["candidate"], item["id"] in previous_leaks)

    def test_qualifiers_travel_with_participant_in_passive_voice(self):
        a = "Sebanyak 17 kurator belum menilai ilustrasi."
        self.check_orders(a, "Ilustrasi belum dinilai oleh 17 kurator.", False)
        self.check_orders(a, "17 ilustrasi belum dinilai oleh kurator.", True)
        b = "Penyunting yang lulus seleksi mengawasi ilustrator."
        self.check_orders(b, "Ilustrator diawasi oleh penyunting yang lulus seleksi.", False)
        self.check_orders(b, "Ilustrator yang lulus seleksi diawasi oleh penyunting.", True)

    def test_repeated_clause_and_altered_context_do_not_mask_attachment(self):
        clause = "Semua pemahat membimbing magang."
        changed = "Pemahat membimbing semua magang."
        self.check_orders(clause + " " + clause, clause + " " + changed, True)
        self.check_orders(clause + " Catatan diarsipkan.", changed + " Arsip disimpan.", True)
        self.check_orders("Sebagian pemahat menyusun sketsa dan pengrajin memahat pola.",
                          "Pemahat menyusun sketsa dan sebagian pengrajin memahat pola.", True)

    def test_reordering_is_whole_clause_only(self):
        a = "Pada bulan Mei, teknisi mengetes sensor dan operator menguji kamera."
        self.check_orders(a, "Operator menguji kamera dan teknisi mengetes sensor pada bulan Mei.", False)
        self.check_orders(a, "Operator menguji sensor dan teknisi mengetes kamera pada bulan Mei.", True)
        b = "Dari 60 peserta yang diwawancarai, 18 mengelola koperasi."
        self.check_orders(b, "Sebanyak 18 dari 60 peserta yang diwawancarai mengelola koperasi.", False)
        self.check_orders(b, "Sebanyak 60 dari 18 peserta yang diwawancarai mengelola koperasi.", True)

    def test_symmetric_relation_keeps_each_argument_intact(self):
        a = "Kebisingan luar berkaitan dengan kesalahan pencatatan."
        self.check_orders(a, "Kesalahan pencatatan berkaitan dengan kebisingan luar.", False)
        self.check_orders(a, "Kesalahan pencatatan luar berkaitan dengan kebisingan.", True)
