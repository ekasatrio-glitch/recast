"""Synthetic contrasts for numbered evidence attached to Indonesian claims."""

import unittest

from recast.pair_checks import assess_pair


class NumberedCitationTests(unittest.TestCase):
    def contrast(self, first, second, *changes):
        for a, b in ((first, second), (second, first)):
            with self.subTest(source=a, rewrite=b):
                self.assertEqual(assess_pair(a, b).status, "accept")
            for change in changes:
                for x, y in ((a, change), (change, a)):
                    with self.subTest(source=x, rewrite=y):
                        self.assertNotEqual(assess_pair(x, y).status, "accept")

    def test_repeated_predicate_cannot_move_evidence_to_another_sentence(self):
        for one, two in (
            ("Kelompok barat melaporkan nyeri", "Kelompok timur melaporkan nyeri"),
            ("Peserta berusia 25 tahun melaporkan ruam", "Peserta berusia 52 tahun melaporkan ruam"),
            ("Pada hari pertama, tim melaporkan mual", "Pada hari kedua, tim melaporkan mual"),
            ("Tim tidak melaporkan kram", "Tim melaporkan kram"),
            ("Studi awal membahas durasi kunjungan", "Studi akhir membahas durasi kunjungan"),
            ("Peserta menilai dokter", "Dokter menilai peserta"),
        ):
            x, y = f"{one} [9]. {two}.", f"{one}. {two} [9]."
            for a, b in ((x, y), (y, x)):
                with self.subTest(source=a, rewrite=b):
                    report = assess_pair(a, b)
                    self.assertEqual((report.status, report.reason), ("review", "citation_binding"))

    def test_independent_findings_move_with_their_time_and_group(self):
        b = ("Kelompok B melaporkan mual pada hari ketiga [2]. "
             "Kelompok A melaporkan nyeri pada hari pertama [1].")
        self.contrast(
            "Pada hari pertama, kelompok A melaporkan nyeri [1]. "
            "Pada hari ketiga, kelompok B melaporkan mual [2].", b,
            b.replace("[2]", "[1]").replace("pertama [1]", "pertama [2]"),
            b.replace("ketiga [2]", "pertama [2]").replace("pertama [1]", "ketiga [1]"),
            b.replace("B melaporkan mual", "A melaporkan mual").replace("A melaporkan nyeri", "B melaporkan nyeri"),
            b.replace("nyeri", "muntah"), b.replace("melaporkan mual", "tidak melaporkan mual"),
        )

    def test_coordinated_outcomes_cannot_leave_their_reporting_scope(self):
        for first, second in (
            ("Peneliti menduga bahwa pasien mengalami mual [2]", "peserta mengalami ruam [4]"),
            ("Peneliti melaporkan bahwa pasien mengalami mual [2]", "peserta mengalami ruam [4]"),
            ("Perawat tidak mengukur denyut jantung [2]", "tekanan darah sistolik [3]"),
            ("Pada hari ketiga [1]", "pada hari kelima [2]"),
        ):
            joined = f"{first} dan {second}."
            split = f"{second.capitalize()}. {first}."
            for x, y in ((joined, split), (split, joined)):
                with self.subTest(source=x, rewrite=y):
                    self.assertNotEqual(assess_pair(x, y).status, "accept")

    def test_swapping_whole_reports_preserves_authority_and_topic(self):
        b = ("Kebiasaan sarapan menjadi pokok ulasan laporan akhir [15]. "
             "Status pekerjaan dibahas dalam laporan awal [12].")
        self.contrast(
            "Laporan awal membahas status pekerjaan [12]. Laporan akhir mengulas kebiasaan sarapan [15].", b,
            b.replace("akhir [15]", "awal [15]").replace("awal [12]", "akhir [12]"),
            b.replace("akhir [15]", "akhir [12]").replace("awal [12]", "awal [15]"),
            b.replace("dibahas", "tidak dibahas"), b.replace("dibahas", "dinilai"),
        )

    def test_repeated_study_name_does_not_hide_changed_measurement_or_time(self):
        b = ("Pada hari ketiga, rerata skor kelompok B adalah 10 poin [2]. "
             "Pada hari kedua, rerata skor kelompok A adalah 8 poin [1].")
        self.contrast(
            "Rerata skor kelompok A adalah 8 poin pada hari kedua [1]. "
            "Rerata skor kelompok B adalah 10 poin pada hari ketiga [2].", b,
            b.replace("10 poin [2]", "8 poin [2]").replace("8 poin [1]", "10 poin [1]"),
            b.replace("10 poin [2]", "10 poin [1]").replace("8 poin [1]", "8 poin [2]"),
            b.replace("10 poin", "10 menit"),
        )

    def test_both_cited_objects_keep_the_governing_report(self):
        b = "Hasil wawancara [7] dan batas usia [8] diuraikan dalam kajian awal."
        self.contrast(
            "Kajian awal menguraikan hasil wawancara [7] dan batas usia [8].", b,
            b.replace("wawancara [7]", "wawancara [8]").replace("usia [8]", "usia [7]"),
            b.replace("awal", "akhir"), b.replace("diuraikan", "tidak diuraikan"),
        )

    def test_named_source_must_remain_named(self):
        self.contrast(
            "Survei [9] melaporkan bahwa rerata skor meningkat.",
            "Rerata skor meningkat menurut survei [9].",
            "Rerata skor meningkat menurut laporan [9].",
            "Rerata skor menurun menurut survei [9].",
            "Rerata skor meningkat menurut survei [8].",
        )

    def test_citation_counts_and_clusters_cannot_change(self):
        original = "Petugas mengukur suhu [12, 15]."
        for rewrite in ("Suhu diukur oleh petugas [12].", "Suhu diukur oleh petugas [12, 16].",
                        "Suhu diukur oleh petugas [12, 15] [12, 15]."):
            with self.subTest(rewrite=rewrite):
                result = assess_pair(original, rewrite)
                self.assertEqual((result.status, result.reason), ("reject", "citations_changed"))

    def test_new_reporting_gloss_is_not_a_paraphrase_of_a_bare_reference(self):
        # Replay the synthetic smoke proposal without invoking the model.
        source = "Perlu dicatat bahwa pada hari ketiga, rerata waktu tunggu kelompok B adalah 17 menit [4]."
        proposal = ("Pada hari ketiga, rerata waktu tunggu kelompok B tercatat sebesar 17 menit, "
                    "seperti yang dilaporkan dalam referensi [4].")
        for a, b in ((source, proposal), (proposal, source)):
            report = assess_pair(a, b)
            self.assertEqual((report.status, report.reason), ("review", "citation_binding"))
