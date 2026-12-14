"""Structural controls for proposition alignment and citation ownership."""
import json
from pathlib import Path
import unittest

from recast.propositions import align, citation_conflict
from tools import p2_claims
from tools.p2_composed import _verify


class PropositionTests(unittest.TestCase):
    def contrast(self, a, b, *changes):
        for left, right in ((a, b), (b, a)):
            with self.subTest(rewrite=right):
                proof = align(left, right)
                self.assertIsNotNone(proof)
                self.assertFalse(citation_conflict(left, right))
                for text, facts in ((left, proof.left), (right, proof.right)):
                    for fact in facts:
                        self.assertTrue(0 <= fact.start < fact.end <= len(text))
                        self.assertTrue(all(c in text[fact.start:fact.end] for c in fact.citation))
            for c in changes:
                with self.subTest(base=left, change=c):
                    self.assertIsNone(align(left, c))
                    self.assertIsNone(align(c, left))

    def test_direction_bound_value_and_owner_are_atomic(self):
        a = ("Kepatuhan pelaporan insiden meningkat 19% [6] dan "
             "keterlambatan verifikasi resep turun 11% [14].")
        b = ("Keterlambatan verifikasi resep berkurang 11 persen [14], sedangkan "
             "kepatuhan pelaporan insiden naik 19 persen [6].")
        swapped = b.replace("[14]", "[6]").replace("19 persen [6]", "19 persen [14]")
        self.contrast(a, b, swapped, b.replace("naik", "turun"),
                      b.replace("naik", "naik menjadi"), b.replace("naik", "naik hingga"),
                      b.replace("19 persen", "19 poin persentase"), b.replace("11", "12"),
                      b.replace(" [6]", ""))
        self.assertTrue(citation_conflict(a, swapped))

    def test_operators_stay_local_across_reordering(self):
        a = "Biaya belum turun 5% [1] dan mutu sudah naik 10% [2]."
        b = "Mutu telah meningkat 10% [2] dan biaya belum menurun 5% [1]."
        self.contrast(a, b, b.replace("telah meningkat", "belum meningkat").replace(
            "belum menurun", "telah menurun"), b.replace("belum ", ""))

    def test_dispatch_is_distinct_from_receipt_and_function(self):
        a = "Koordinator klinik menyerahkan salinan persetujuan etik kepada komite peninjau melalui portal terenkripsi."
        b = "Komite peninjau menerima salinan persetujuan etik dari koordinator klinik lewat portal terenkripsi."
        sent = a.replace("menyerahkan", "mengirimkan")
        self.contrast(a, b, sent,
                      "Koordinator klinik menerima salinan persetujuan etik dari komite peninjau lewat portal terenkripsi.",
                      "Portal terenkripsi digunakan untuk mengirimkan salinan persetujuan etik dari koordinator klinik kepada komite peninjau.",
                      b.replace("menerima", "akan menerima"), b.replace("lewat portal terenkripsi", "lewat kurir"))
        self.contrast(sent, "Salinan persetujuan etik dikirim oleh koordinator klinik kepada komite peninjau lewat portal terenkripsi.", b)
        self.contrast("Bidan menyerahkan buku kepada kader.", "Kader menerima buku dari bidan.",
                      "Bidan menerima buku dari kader.")

    def test_request_binding_and_deadline(self):
        a = ("Komite mutu meminta kepala laboratorium meninjau ulang prosedur kalibrasi, "
             "tetapi batas waktu peninjauan belum ditetapkan.")
        b = ("Kepala laboratorium diminta oleh komite mutu untuk meninjau ulang prosedur kalibrasi; "
             "tenggat peninjauan tersebut belum ditentukan.")
        self.contrast(a, b, b.replace("diminta", "ditugaskan"),
                      b.replace("belum", "telah"), b.replace("peninjauan", "verifikasi"),
                      b.split(";")[0] + "; penetapan tenggat peninjauan tersebut masih tertunda.",
                      "Kepala laboratorium telah meninjau ulang prosedur kalibrasi atas permintaan komite mutu;"
                      + b.split(";")[1])

    def test_nominal_action_requires_explicit_agent_and_target(self):
        self.contrast("Auditor sudah memeriksa dokumen.",
                      "Pemeriksaan terhadap dokumen telah dilakukan oleh auditor.",
                      "Pemeriksaan dokumen telah dilakukan oleh auditor.",
                      "Pemeriksaan terhadap auditor telah dilakukan oleh dokumen.",
                      "Pemeriksaan terhadap dokumen belum dilakukan oleh auditor.")
        self.contrast("Petugas memeriksa suhu ruangan.", "Petugas mengecek suhu ruangan.",
                      "Petugas mengukur suhu ruangan.")

    def test_elliptical_statistic_binds_to_one_prior_measurement(self):
        a = "Median keterisian di ruang X sebesar 12% [22]. Di ruang Y, mediannya 32% [7]."
        b = "Median keterisian di ruang Y adalah 32 persen [7], sedangkan di ruang X nilainya 12 persen [22]."
        self.contrast(a, b, b.replace("Median", "Rerata"),
                      b.replace("nilainya", "reratanya"), b.replace("ruang X", "ruang Y"))
        self.assertEqual(align(a, b).left[1].context, (1,))

    def test_fictitious_archive_swaps_and_exact_evidence_offsets(self):
        path = Path(__file__).with_name("fixtures") / "p2_scoped60.jsonl"
        rows = {r["id"]: r for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())}
        for key in ("h18", "h38", "h59"):
            row = rows[key]
            a, b, c = row["source"], row["equivalent"], row["changed"]
            with self.subTest(case=key):
                self.assertFalse(citation_conflict(a, b))
                for src in (a, b):
                    self.assertTrue(citation_conflict(src, c))
                    self.assertTrue(citation_conflict(c, src))
                    self.assertIsNone(align(src, c))
                if key == "h59":
                    self.assertIsNone(align(a, b))  # Unsupported reporting clauses.
                    continue
                proof = align(a, b)
                self.assertIsNotNone(proof)
                for d, p, h in (("forward", a, b), ("reverse", b, a)):
                    answer = p2_claims.checked(p, h, p2_claims.optimistic(p, h))
                    self.assertEqual(_verify(proof, d, p, h, answer), [])

    def test_no_proof_for_incomplete_or_ambiguous_composition(self):
        a = "Mutu meningkat 12% [3]."
        for b in (a, "", "Mutu naik 12% [3]. Bukti belum ada.",
                  "Mutu naik 12% [3]. Mutu naik 12% [3].",
                  "Jika mutu naik 12% [3].", "Mutu naik 12% [3] [7]."):
            with self.subTest(candidate=b):
                self.assertIsNone(align(a, b))
        self.assertIsNone(align("Petugas wajib mencatat suhu dan memeriksa tekanan.",
                                "Petugas wajib mencatat suhu dan petugas memeriksa tekanan."))
        self.assertIsNone(align("Biaya naik 10% dan mutu turun 5% [3].",
                                "Biaya naik 10%. Mutu turun 5% [3]."))


if __name__ == "__main__":
    unittest.main()
