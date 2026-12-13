"""Local synthetic minimal pairs for the alternate Indonesian analysis."""

import unittest

from recast.pair_checks import assess_pair


class IndonesianAlignmentTests(unittest.TestCase):
    def check_pair(self, source, paraphrase, *alterations):
        for a, b in [(source, paraphrase), (paraphrase, source)]:
            with self.subTest(source=a, rewrite=b):
                self.assertEqual(assess_pair(a, b).status, "accept")
        for alteration in alterations:
            for a, b in [(source, alteration), (alteration, source)]:
                with self.subTest(source=a, rewrite=b):
                    self.assertNotEqual(assess_pair(a, b).status, "accept")

    def test_productive_voice_requires_an_explicit_actor(self):
        for active, passive, obj in [
            ("menyalin", "disalin", "nama peserta"),
            ("mengarsipkan", "diarsipkan", "daftar peserta"),
            ("membaca", "dibaca", "catatan pasien"),
            ("menerjemahkan", "diterjemahkan", "surat persetujuan"),
            ("memproses", "diproses", "berkas pasien"),
            ("mengodekan", "dikodekan", "status pekerjaan"),
        ]:
            self.check_pair(
                f"Petugas {active} {obj}.", f"{obj} {passive} oleh petugas.",
                f"{obj} {passive} oleh perawat.", f"Petugas {passive} oleh {obj}.",
                f"{obj} belum {passive} oleh petugas.", f"{obj} {passive}.",
            )

    def test_bound_direction_and_level_ratio(self):
        self.check_pair(
            "Frekuensi gejala lebih rendah pada fase awal daripada fase akhir.",
            "Frekuensi gejala pada fase akhir lebih tinggi dibandingkan dengan fase awal.",
            "Frekuensi gejala pada fase awal lebih tinggi dibandingkan dengan fase akhir.",
            "Frekuensi gejala pada fase akhir mungkin lebih tinggi dibandingkan dengan fase awal.",
        )
        self.check_pair(
            "Jumlah keluhan pada kelompok kontrol dua kali jumlah keluhan pada kelompok intervensi.",
            "Jumlah keluhan pada kelompok intervensi setengah dari jumlah keluhan pada kelompok kontrol.",
            "Jumlah keluhan pada kelompok kontrol setengah dari jumlah keluhan pada kelompok intervensi.",
            "Jumlah keluhan pada kelompok intervensi setengah dari jumlah kunjungan pada kelompok kontrol.",
            "Jumlah keluhan pada kelompok intervensi sepertiga dari jumlah keluhan pada kelompok kontrol.",
        )

    def test_source_attribution_direction(self):
        self.check_pair(
            "Dewi dkk. [3] mencatat penurunan waktu tempuh, sedangkan Ali dkk. [7] melaporkan peningkatan.",
            "Waktu tempuh dilaporkan menurun oleh Dewi dkk. [3] dan meningkat oleh Ali dkk. [7].",
            "Waktu tempuh dilaporkan meningkat oleh Dewi dkk. [3] dan menurun oleh Ali dkk. [7].",
            "Waktu tempuh dilaporkan menurun oleh Ali dkk. [3] dan meningkat oleh Dewi dkk. [7].",
            "Waktu tempuh dilaporkan menurun oleh Dewi dkk. [7] dan meningkat oleh Ali dkk. [3].",
        )

    def test_qualification_and_covariates(self):
        self.check_pair(
            "Setelah memperhitungkan usia dan pendidikan, peneliti tetap menemukan korelasi antara skor dan pendapatan.",
            "Korelasi antara skor dan pendapatan masih teramati setelah penyesuaian untuk umur dan pendidikan.",
            "Korelasi antara skor dan pendidikan masih teramati setelah penyesuaian untuk umur dan pendapatan.",
            "Korelasi antara skor dan pendapatan tidak teramati setelah penyesuaian untuk umur dan pendidikan.",
        )

    def test_ordinal_repetition_and_temporal_scope(self):
        self.check_pair(
            "Perawat mengukur lingkar lengan dua kali, yaitu saat kunjungan awal dan dua minggu setelah kontrol.",
            "Lingkar lengan pertama kali diukur oleh perawat saat kunjungan awal. Pengukuran kedua dilakukan dua minggu setelah kontrol.",
            "Lingkar lengan pertama kali diukur oleh perawat saat kunjungan awal. Pengukuran kedua dilakukan dua minggu sebelum kontrol.",
            "Lingkar lengan pertama kali diukur oleh perawat saat kunjungan awal. Pengukuran kedua dilakukan tiga minggu setelah kontrol.",
        )

    def test_predicate_and_argument_ownership(self):
        self.check_pair(
            "Bidan mewawancarai ibu perihal akses transportasi.",
            "Akses transportasi menjadi topik wawancara bidan dengan ibu.",
            "Akses transportasi menjadi topik wawancara ibu dengan bidan.",
        )
        self.check_pair(
            "Dokter memilih kenyamanan sebagai indikator primer dan kecepatan sebagai indikator sekunder.",
            "Indikator primer dan sekunder yang dipilih dokter masing-masing yaitu kenyamanan dan kecepatan.",
            "Indikator primer dan sekunder yang dipilih dokter masing-masing yaitu kecepatan dan kenyamanan.",
        )
        self.check_pair(
            "Kedua klinik memilih metode yang berbeda, tetapi menggunakan pedoman yang sama.",
            "Pedoman yang digunakan kedua klinik sama. Metode yang dipilih keduanya berbeda.",
            "Pedoman yang digunakan kedua klinik berbeda. Metode yang dipilih keduanya sama.",
        )

    def test_quantifiers_and_negation(self):
        self.check_pair(
            "Sebagian besar responden berumur minimal 21 tahun.",
            "Mayoritas responden berusia setidaknya 21 tahun.",
            "Sebagian kecil responden berusia setidaknya 21 tahun.",
            "Seluruh responden berusia setidaknya 21 tahun.",
            "Mayoritas responden berusia lebih dari 21 tahun.",
            "Mayoritas responden berusia setidaknya 12 tahun.",
        )
        self.check_pair(
            "Berdasarkan hasil survei, sebagian besar catatan tidak memuat nama pendamping.",
            "Survei menunjukkan bahwa nama pendamping tidak tercantum dalam mayoritas catatan.",
            "Survei menunjukkan bahwa nama pendamping tercantum dalam mayoritas catatan.",
            "Survei menunjukkan bahwa mayoritas catatan tidak tercantum dalam nama pendamping.",
        )

    def test_ambiguous_claims_still_require_review(self):
        for a, b in [
            ("Petugas menyalin nama peneliti ke daftar perawat.",
             "Nama perawat disalin oleh petugas ke daftar peneliti."),
            ("Kadar gula pada fase awal dua kali lipat kadar gula pada fase akhir.",
             "Kadar gula pada fase awal setengah dari kadar gula pada fase akhir."),
            ("Mayoritas pasien yang tidak bergejala diawasi.",
             "Sebagian besar pasien yang bergejala tidak diawasi."),
            ("Mayoritas pasien tidak bergejala.", "Tidak sebagian besar pasien bergejala."),
            ("Petugas menyalin catatan dokter.", "Catatan disalin oleh petugas dokter."),
            ("Usia mungkin menjelaskan perbedaan skor.", "Perbedaan skor mungkin disebabkan oleh umur."),
            ("Usia berkorelasi dengan skor.", "Umur menentukan skor."),
            ("Mayoritas pasien tidak demam tetapi batuk.", "Sebagian besar pasien demam tetapi tidak batuk."),
            ("Skor tidak berubah setelah kontrol.", "Skor tetap sama sebelum kontrol."),
            ("Skor membaik setelah terapi.", "Skor membaik karena terapi."),
            ("Pasien mengisi formulir saat masuk rumah sakit.", "Pasien mengisi formulir saat pulang."),
            ("Seluruh pasien menerima 5 mg.", "Keseluruhan pasien menerima 5 g."),
            ("Sebagian besar pasien menurun 5%.", "Mayoritas pasien menurun 5 poin persentase."),
        ]:
            with self.subTest(source=a, rewrite=b):
                self.assertNotEqual(assess_pair(a, b).status, "accept")
