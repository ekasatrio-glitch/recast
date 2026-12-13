"""Independent synthetic contrasts for local observation parses."""

from itertools import permutations
import unittest

from recast.indonesian_observations import observations_match, population_reversed


class ObservationTests(unittest.TestCase):
    def check(self, first, second, *changed):
        for a, b in ((first, second), (second, first)):
            with self.subTest(a=a, b=b):
                self.assertTrue(observations_match(a, b))
            for bad in changed:
                with self.subTest(a=a, bad=bad):
                    self.assertFalse(observations_match(a, bad))
                    self.assertFalse(observations_match(bad, a))

    def test_permutations_only_move_whole_records(self):
        def passage(owners, values, references):
            return " ".join(f"Median dosis pada kelompok {owner} {value} [{ref}]."
                            for owner, value, ref in zip(owners, values, references))

        owners = ("J", "K", "L")
        values = ("4 mg", "8 mg", "4 g")
        references = ("11", "12", "17")
        original = passage(owners, values, references)
        for order in permutations(range(3)):
            names = [owners[i] for i in order]
            for doses in permutations(values):
                for refs in permutations(references):
                    expected = all((doses[j], refs[j]) == (values[i], references[i]) for j, i in enumerate(order))
                    candidate = passage(names, doses, refs)
                    with self.subTest(candidate=candidate):
                        self.assertEqual(observations_match(original, candidate), expected)
                        self.assertEqual(observations_match(candidate, original), expected)

    def test_owner_time_and_sign(self):
        first = ("Rerata perubahan skor kelompok C sebesar -2 poin pada minggu ke-2 "
                 "dan +1 poin pada minggu ke-5.")
        second = ("Pada minggu ke-5, rerata perubahan skor kelompok C adalah +1 poin. "
                  "Pada minggu ke-2, reratanya -2 poin.")
        self.check(first, second, second.replace("minggu ke-5", "bulan ke-5"),
                   second.replace("+1", "-2").replace("-2 poin.", "+1 poin."),
                   second.replace("-2 poin", "2 poin"), second.replace("reratanya", "mediannya"),
                   second.replace("kelompok C", "kelompok D"))

    def test_counts_and_shared_unit(self):
        self.check(
            "Median durasi terapi di unit barat dan unit timur masing-masing 7 dan 9 hari.",
            "Di unit timur, median durasi terapi 9 hari. Di unit barat, mediannya 7 hari.",
            "Di unit timur, median durasi terapi 7 hari. Di unit barat, mediannya 9 hari.",
            "Di unit timur, median durasi terapi 9 hari. Di unit barat, mediannya 7 jam.",
            "Di unit timur, median durasi terapi 9 hari. Di unit barat, 7 hari.",
        )
        self.check(
            "Selama bulan Maret, puskesmas barat mencatat 23 kasus dan puskesmas timur mencatat 31 kasus.",
            "Pada bulan Maret, jumlah kasus yang tercatat di puskesmas timur 31 dan di puskesmas barat jumlahnya 23.",
            "Pada bulan Maret, jumlah kasus yang tercatat di puskesmas timur 23 dan di puskesmas barat jumlahnya 31.",
            "Pada bulan Maret, jumlah kasus yang tercatat di puskesmas timur 31. Di puskesmas barat jumlahnya 23.",
        )

    def test_attribution_never_floats(self):
        source = "Studi barat melaporkan insidensi flu 6% [2]. Studi timur melaporkan insidensi flu 9% [7]."
        target = ("Insidensi flu yang dilaporkan dalam studi timur 9% [7], "
                  "sedangkan dalam studi barat 6% [2].")
        self.check(source, target, target.replace("9% [7]", "9% [2]").replace("6% [2]", "6% [7]"),
                   target.replace("timur", "barat"), target.replace(" [7]", ""),
                   target.replace("flu", "batuk"), target.replace("9%", "6%").replace("6% [2]", "9% [2]"))

    def test_duration_pairing(self):
        self.check(
            "Konsultasi dengan bidan berlangsung selama 4–9 menit. Konsultasi dengan perawat berlangsung selama 5–8 menit.",
            "Durasi konsultasi berkisar antara 5 dan 8 menit untuk perawat serta antara 4 dan 9 menit untuk bidan.",
            "Durasi konsultasi berkisar antara 5 dan 9 menit untuk perawat serta antara 4 dan 8 menit untuk bidan.",
            "Durasi konsultasi berkisar antara 4 dan 9 menit untuk perawat serta antara 5 dan 8 menit untuk bidan.",
        )

    def test_event_counts_and_denominator(self):
        self.check(
            "Sebanyak 8 dari 99 laporan tidak mencantumkan nomor kasus.",
            "Nomor kasus tidak tercantum pada 8 dari 99 laporan.",
            "Nomor kasus tercantum pada 8 dari 99 laporan.",
            "Nomor kasus tidak tercantum pada 99 dari 8 laporan.",
        )
        source = "5 dari 40 peserta mengalami mual dan 8 dari 40 peserta tersebut mengalami kram."
        target = "Kram dialami oleh 8 dari 40 peserta dan mual oleh 5 dari 40 peserta yang sama."
        self.check(source, target, target.replace("dialami", "dilaporkan"), target.replace(" yang sama", ""),
                   target.replace("8 dari", "5 dari").replace("5 dari 40 peserta yang", "8 dari 40 peserta yang"),
                   target.replace("40 peserta yang", "42 peserta yang"))

    def test_explicit_total(self):
        self.check(
            "Dari 35 pasien yang diperiksa ulang, 15 memerlukan terapi dan 20 menolak terapi.",
            "20 pasien menolak terapi dan 15 memerlukan terapi. Ke-35 pasien tersebut diperiksa ulang.",
            "15 pasien menolak terapi dan 20 memerlukan terapi. Ke-35 pasien tersebut diperiksa ulang.",
            "20 pasien menolak terapi dan 15 memerlukan terapi. Ke-35 pasien tersebut dihubungi ulang.",
        )

    def test_schedule_preserves_actor_and_frequency(self):
        source = ("Perawat mencatat suhu saat pasien datang dan 4 jam kemudian. "
                  "Frekuensi napas dinilai oleh dokter setiap 2 jam.")
        second = ("Setiap 2 jam dokter menilai frekuensi napas, sedangkan pencatatan suhu "
                  "oleh perawat dilakukan saat pasien datang dan 4 jam kemudian.")
        self.check(source, second, second.replace("2 jam", "4 jam").replace("dan 4", "dan 2"),
                   second.replace("dokter", "perawat").replace("oleh perawat", "oleh dokter"),
                   second.replace("kemudian", "sebelumnya"), second.replace("Setiap", "Selama"))

    def test_age_threshold_keeps_its_boundary(self):
        first = ("Responden berusia kurang dari 18 tahun mengisi angket C. "
                 "Responden berusia 18 tahun atau lebih mengisi angket D.")
        second = ("Angket D diisi oleh responden berusia minimal 18 tahun, "
                  "sedangkan angket C diisi oleh responden yang lebih muda dari 18 tahun.")
        self.check(first, second, second.replace("minimal", "lebih dari"),
                   second.replace("Angket D", "Angket C").replace("angket C", "angket D"),
                   second.replace("muda", "tua"))

    def test_model_outcome_and_adjustment(self):
        source = ("Sebelum penyesuaian, risiko relatif untuk asma adalah 1,9. "
                  "Setelah penyesuaian terhadap jenis kelamin, risiko relatif menjadi 1,5.")
        target = ("Untuk asma, risiko relatif setelah penyesuaian terhadap jenis kelamin sebesar 1,5, "
                  "sedangkan risiko relatif tanpa penyesuaian sebesar 1,9.")
        self.check(source, target, target.replace("jenis kelamin", "status gizi"),
                   target.replace("asma", "batuk"), target.replace("risiko relatif", "rasio odds"),
                   target.replace("1,5,", "1,9,").replace("1,9.", "1,5."))

    def test_change_preserves_reference_and_direction(self):
        first = ("Dibandingkan dengan pengukuran awal, median tekanan darah menurun "
                 "9 mmHg pada grup C dan 1 mmHg pada grup D.")
        second = ("Pada grup D, median tekanan darah turun 1 mmHg dari pengukuran awal. "
                  "Penurunan dari pengukuran awal pada grup C sebesar 9 mmHg.")
        self.check(first, second, second.replace("Penurunan", "Kenaikan"),
                   second.replace("turun 1", "turun menjadi 1"),
                   second.replace("pengukuran awal", "pengukuran pertama"),
                   second.replace("1 mmHg", "9 mmHg").replace("sebesar 9", "sebesar 1"))

    def test_unresolved_scope(self):
        for text in (
            "Pada kelompok B, median usia 23 tahun dan 25 tahun.",
            "Pada kelompok B, median usia 23 tahun. Median usia kelompok B 25 tahun.",
            "Mediannya 14 hari pada kelompok A dan 11 hari pada kelompok B.",
            "Jumlah kasus kelompok C 21 dan kelompok D 12 [8].",
            "Jumlah kasus kelompok C mungkin 21 dan kelompok D 12.",
            "Pada kelompok C, rerata skor 4 atau 7 pada kelompok D.",
            "Pada kelompok C, rerata skor 4. Sebelum terapi, rerata skor kelompok D 7.",
            "Pada kelompok C, rerata usia 4 tahun. Rerata usia 7 tahun.",
        ):
            with self.subTest(text=text):
                self.assertFalse(observations_match(text, text))

    def test_population_qualifier_defines_denominator(self):
        for count in ("5", "Lima", "Dua belas"):
            first = f"{count} dari 33 responden yang mengalami vertigo juga mengalami mual."
            swapped = f"{count} dari 33 responden yang mengalami mual juga mengalami vertigo."
            self.assertTrue(population_reversed(first, swapped))
            self.assertTrue(population_reversed(swapped, first))
            self.assertFalse(population_reversed(first, first.replace("juga ", "")))
            self.assertFalse(observations_match(first, swapped))
        self.assertTrue(population_reversed(
            "Tiga dari 22 pasien yang masih dirawat pada minggu kedua membutuhkan oksigen.",
            "Tiga dari 22 pasien yang membutuhkan oksigen pada minggu kedua masih dirawat.",
        ))

    def test_single_interval_and_reporting_modifier(self):
        self.check(
            "Waktu yang diperlukan untuk menyelesaikan pemeriksaan berkisar antara 3 hingga 8 menit.",
            "Pemeriksaan berlangsung selama 3–8 menit.",
            "Pemeriksaan berlangsung selama 8–3 menit.", "Pemeriksaan berlangsung selama 3–8 jam.",
        )
        self.check(
            "Sebanyak 8 peserta menjalani konseling dalam kurun waktu 24 jam sebelum operasi.",
            "Dalam 24 jam sebelum operasi, 8 peserta menjalani konseling.",
            "Dalam 24 jam setelah operasi, 8 peserta menjalani konseling.",
        )
        self.check(
            "Pada hari pertama, keluhan berupa nyeri dada masih dilaporkan oleh 9 dari 24 pasien.",
            "Pada hari pertama, 9 dari 24 pasien masih melaporkan nyeri dada.",
            "Pada hari pertama, 9 dari 24 pasien melaporkan nyeri dada.",
            "Pada hari pertama, 9 dari 24 pasien masih mengalami nyeri dada.",
        )

    def test_summary_function_and_spread(self):
        self.check(
            "Simpangan baku berat badan adalah 2 kg dengan rerata 63 kg pada kelompok Q.",
            "Pada kelompok Q, rerata berat badan 63 kg (simpangan baku 2 kg).",
            "Pada kelompok Q, median berat badan 63 kg (simpangan baku 2 kg).",
            "Pada kelompok Q, rerata berat badan 2 kg (simpangan baku 63 kg).",
            "Pada kelompok R, rerata berat badan 63 kg (simpangan baku 2 kg).",
        )

    def test_tabulated_counts_move_with_both_dimensions(self):
        rows = ("Kelompok K terdiri atas 8 anak dan 5 remaja. "
                "Kelompok L terdiri atas 9 remaja dan 11 anak.")
        columns = ("Jumlah remaja pada kelompok L dan K berturut-turut 9 dan 5 orang. "
                   "Jumlah anak pada kedua kelompok tersebut masing-masing 11 dan 8 orang.")
        self.check(rows, columns, columns.replace("9 dan 5", "5 dan 9"),
                   columns.replace("L dan K", "K dan L"), columns.replace("anak", "bayi"),
                   columns.replace("11 dan 8", "8 dan 11"), columns.replace("anak", "remaja"))

    def test_initial_and_final_levels(self):
        first = "Pada kelompok M, rerata skor naik dari 3 sebelum latihan menjadi 7 setelah latihan."
        second = "Setelah latihan, rerata skor kelompok M meningkat menjadi 7 dari nilai awal 3 sebelum latihan."
        self.check(first, second, second.replace("meningkat", "menurun"), second.replace("skor", "usia"),
                   second.replace("menjadi 7", "menjadi 3").replace("awal 3", "awal 7"))
