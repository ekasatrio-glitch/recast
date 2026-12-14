"""Stress the new P2 path with a judge that endorses every hypothesis."""
from unittest import TestCase
from unittest.mock import Mock
from itertools import permutations

from recast.indonesian_frames import alignment
from recast.pair_checks import PairDecision
from tools.p2_evidence import contract
from tools.pilot_semantics import screen
from tools.semantic_challenge import examples, stub


def optimistic(p, h):
    data, _, _ = contract(p, h)
    n = len(data["premise"])
    return {i: {"evidence_id": "P1" if n == 1 else f"P1-P{n}",
                "explanation": "Respons simulasi.", "verdict": "supported"}
            for i in data["hypothesis"]}


class FrameTests(TestCase):
    measurements = ("Median lama istirahat pada kelompok utara adalah 56 menit. "
                    "Median lama istirahat pada kelompok barat adalah 43 menit.")
    merged = ("Pada kelompok utara dan kelompok barat, median lama istirahat "
              "masing-masing sebesar 56 menit dan 43 menit.")

    def check_pair(self, a, b, name, bad):
        for x, y in ((a, b), (b, a)):
            result = screen(x, y, optimistic)
            self.assertEqual(result["rule"], "review")
            self.assertEqual(result.get("alignment"), name)
            self.assertEqual(result["screen"], "accept")
        for altered in bad:
            for x, y in ((a, altered), (altered, a), (b, altered), (altered, b)):
                with self.subTest(x=x, y=y):
                    self.assertIsNone(alignment(x, y))
                    self.assertNotEqual(screen(x, y, optimistic)["screen"], "accept")

    def test_numeric_roles_statistics_and_scope(self):
        b = self.merged
        self.check_pair(self.measurements, b, "paired_measurements", [
            b.replace("utara dan kelompok barat", "barat dan kelompok utara"),
            b.replace("56 menit dan 43", "43 menit dan 56"),
            b.replace("median", "rerata"), b.replace("menit", "jam", 1),
            b.replace("56", "56,5"), b.replace("sebesar", "lebih dari"),
            b.replace("istirahat", "istirahat siang"), b.replace("masing-masing", "mungkin"),
            b + " Data dikumpulkan kembali.", b[:-1] + " [4].",
        ])

    def test_distinct_actions_can_move_without_exchanging_their_arguments(self):
        a = "Analis menilai laporan semester. Operator mencatat gangguan mesin."
        b = "Pencatatan gangguan mesin dilakukan oleh operator, sedangkan laporan semester dinilai oleh analis."
        self.check_pair(a, b, "independent_actions", [
            b.replace("oleh operator", "oleh analis").replace("dinilai oleh analis", "dinilai oleh operator"),
            b.replace("dinilai", "diperiksa"), b.replace("dinilai", "belum dinilai"),
            b.replace("sedangkan", "kemudian"), b.split(",")[0] + ".",
            b.replace("gangguan mesin", "laporan semester").replace("laporan semester dinilai", "gangguan mesin dinilai"),
        ])

    def test_active_passive_and_nominal_combinations(self):
        actions = (
            ("menulis", "ditulis", "penulisan", "laporan harian"),
            ("menyusun", "disusun", "penyusunan", "jadwal kerja"),
            ("menelaah", "ditelaah", "penelaahan", "dokumen bulanan"),
            ("memeriksa", "diperiksa", "pemeriksaan", "alat ukur"),
            ("menilai", "dinilai", "penilaian", "kinerja tim"),
            ("mengukur", "diukur", "pengukuran", "jarak tempuh"),
            ("mencatat", "dicatat", "pencatatan", "waktu perjalanan"),
            ("menganalisis", "dianalisis", "analisis", "laporan mingguan"),
            ("mengumpulkan", "dikumpulkan", "pengumpulan", "lembar evaluasi"),
            ("mengamati", "diamati", "pengamatan", "arus kendaraan"),
        )
        for (v, passive, _, x), (w, _, noun, y) in permutations(actions, 2):
            a = f"Analis {v} {x}. Asisten {w} {y}."

            def merge(left, right, actor="asisten", reviewer="analis", negation=""):
                return (f"{noun.capitalize()} {left} dilakukan oleh {actor}, sedangkan "
                        f"{right} {negation}{passive} oleh {reviewer}.")

            self.check_pair(a, merge(y, x), "independent_actions", [
                merge(y, x, "analis", "asisten"), merge(x, y), merge(y, x, negation="tidak "),
            ])

    def test_declining_measure_and_significance_are_distinct(self):
        a = "Rerata waktu tunggu menurun setelah renovasi. Penurunan itu tidak signifikan secara statistik."
        b = ("Meskipun rata-rata waktu tunggu sesudah renovasi lebih rendah daripada sebelumnya, "
             "selisihnya tidak signifikan secara statistik.")
        self.check_pair(a, b, "statistical_trend", [
            b.replace("rendah", "tinggi"), b.replace("tidak ", ""), b.replace("sesudah", "sebelum"),
            b.replace("rata-rata", "median"), b.replace("renovasi", "pelatihan"),
        ])

    def test_evidence_full_and_numbered_in_both_directions(self):
        a, b = self.measurements, self.merged
        for p, h in ((a, b), (b, a)):
            partial = optimistic(p, h)
            partial["H1"]["evidence_id"] = "P1" if p == a else "P9"
            verdicts = [partial, stub("supported")(p, h)]
            for verdict in ("uncertain", "changed"):
                response = optimistic(p, h)
                response["H1"]["verdict"] = verdict
                verdicts.append(response)
            for item in verdicts:
                judge = Mock(side_effect=[item, optimistic(h, p)])
                self.assertEqual(screen(p, h, judge)["screen"], "review")
                self.assertEqual(judge.call_count, 2)
        partial = optimistic(a, b)
        partial["H1"]["evidence_id"] = "P2"
        judge = Mock(side_effect=[optimistic(b, a), partial])
        self.assertEqual(screen(b, a, judge)["hold"], "incomplete_alignment_evidence")

    def test_explicit_conflicts_and_asymmetric_rules_beat_a_match(self):
        for status, reason in (("review", "role_binding"), ("review", "comparison_changed"),
                               ("review", "citation_binding"), ("review", "value_binding"),
                               ("review", "measurement_binding"), ("review", "group_binding"),
                               ("review", "negation_binding"), ("review", "time_binding"),
                               ("reject", "quantity_changed"), ("accept", "checks_passed")):
            assess = Mock(side_effect=[PairDecision("review", "terms_changed", 60), PairDecision(status, reason, 60)])
            result = screen(self.measurements, self.merged, optimistic, assess=assess)
            self.assertEqual(result["screen"], "review")
            self.assertNotIn("alignment", result)

    def test_old_triplets_with_every_vote_supported_and_numbered(self):
        for name in ("development", "confirmation", "confirmation2", "confirmation3", "transfer", "broad"):
            for row in examples(name):
                for key in ("source", "equivalent"):
                    a, b = row[key], row["changed"]
                    for x, y in ((a, b), (b, a)):
                        self.assertNotEqual(screen(x, y, optimistic)["screen"], "accept", row["id"])
