"""Fictional development cases. Each changed relation is checked both ways."""
import unittest
from recast.indonesian_bindings import conflict
from recast.pair_checks import assess_pair
from tools.pilot_semantics import screen
from tools.semantic_challenge import stub


class BindingTests(unittest.TestCase):
    def check_contrast(self, source, valid, altered, reason, *, reject=False):
        for x, y in ((source, valid), (valid, source)):
            self.assertIsNone(conflict(x, y))
            for a, b in ((x, altered), (altered, x)):
                with self.subTest(a=a, b=b):
                    self.assertEqual(conflict(a, b), reason)
                    result = screen(a, b, stub("supported"))
                    if reject:
                        self.assertEqual((result["screen"], result["reason"]), ("reject", "quantity_changed"))
                    else:
                        self.assertEqual(result["screen"], "review")
                        self.assertEqual(result["hold"], "protected_binding")

    def test_author_and_assessor_with_third_recipient(self):
        self.check_contrast(
            "Apoteker menilai laporan yang disusun perawat. Hasilnya diterima koordinator.",
            "Koordinator menerima hasil telaah apoteker atas laporan buatan perawat.",
            "Koordinator menerima hasil telaah perawat atas laporan buatan apoteker.",
            "role_binding")

    def test_interview_passive_and_subordinate_clause(self):
        self.check_contrast(
            "Kader yang menerima formulir diwawancarai oleh koordinator.",
            "Koordinator mewawancarai kader yang menerima formulir.",
            "Koordinator yang menerima formulir diwawancarai oleh kader.",
            "role_binding")

    def test_negation_moves_between_two_topics(self):
        self.check_contrast(
            "Peneliti tidak mencatat nyeri dada tetapi mencatat nyeri kepala.",
            "Nyeri dada tidak dicatat oleh peneliti tetapi nyeri kepala dicatat oleh peneliti.",
            "Nyeri kepala tidak dicatat oleh peneliti tetapi nyeri dada dicatat oleh peneliti.",
            "negation_binding")

    def test_denial_is_distinct_from_not_denying(self):
        self.check_contrast(
            "Peserta menyangkal demam. Ia tidak menyangkal batuk.",
            "Batuk tidak ia sangkal. Demam disangkal peserta.",
            "Demam tidak ia sangkal. Batuk disangkal peserta.", "negation_binding")

    def test_endpoint_and_nominal_delta(self):
        self.check_contrast(
            "Tekanan darah turun menjadi 90 mmHg.",
            "Tekanan darah menurun menjadi 90 mmHg.",
            "Penurunan tekanan darah sebesar 90 mmHg.", "measurement_binding")

    def test_group_values_reorder_but_do_not_switch_owners(self):
        self.check_contrast(
            "Skor kelompok A adalah 7 dan skor kelompok B adalah 4.",
            "Skor kelompok B adalah 4 dan skor kelompok A adalah 7.",
            "Skor kelompok B adalah 7 dan skor kelompok A adalah 4.", "measurement_binding")

    def test_percent_points_and_inclusive_thresholds(self):
        self.check_contrast("Nilai naik 4 persen.", "Nilai meningkat 4 persen.",
                            "Nilai naik 4 poin persentase.", "measurement_binding")
        self.check_contrast("Durasi kurang dari 7 hari.", "Durasi di bawah 7 hari.",
                            "Durasi paling banyak 7 hari.", "measurement_binding", reject=True)

    def test_ambiguous_first_value_and_quantified_negation_do_not_veto(self):
        for x, y in (
            ("Tim peneliti mewawancarai pasien.", "Pasien diwawancarai oleh tim peneliti."),
            ("Tidak semua peserta melaporkan mual.", "Di antara peserta, ada yang tidak melaporkan mual."),
            ("Skor kelompok A sebesar 6 sebelum kegiatan dan 4 sesudahnya.",
             "Skor kelompok A sebesar 4 sesudah kegiatan dan 6 sebelumnya."),
        ):
            self.assertIsNone(conflict(x, y))
        for a, b in (("Skor 9 poin.", "Skor 8 poin."), ("Waktu 9 menit.", "Waktu 9 jam.")):
            self.assertEqual(assess_pair(a, b).status, "reject")
