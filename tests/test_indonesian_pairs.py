"""Fictional regression cases for Indonesian grammatical variation, never model inputs."""

import unittest

from recast.pair_checks import assess_pair

# Each alteration changes a claim in the rewrite. The corresponding good
# rewrite must remain eligible even when the direction of comparison is reversed.
CONTRASTS = [
    ("Petugas meninjau laporan pasien.", "Laporan pasien ditinjau oleh petugas.",
     "Laporan petugas ditinjau oleh pasien."),
    ("Tim mengecualikan subjek dengan masa observasi kurang dari 5 hari.",
     "Subjek dengan masa observasi kurang dari 5 hari dikecualikan oleh tim.",
     "Subjek dengan masa observasi lebih dari 5 hari dikecualikan oleh tim."),
    ("Besarnya sampel diduga memengaruhi presisi estimasi.",
     "Presisi estimasi diduga dipengaruhi oleh besarnya sampel.",
     "Presisi estimasi terbukti dipengaruhi oleh besarnya sampel."),
    ("Penelitian ini melibatkan 40 peserta.",
     "Sebanyak 40 peserta dilibatkan dalam penelitian ini.",
     "Sebanyak 40 peserta dikeluarkan dari penelitian ini."),
    ("Penilaian nyeri diulang setelah 2 jam.", "Nyeri dinilai kembali setelah 2 jam.",
     "Nyeri dinilai kembali sebelum 2 jam."),
    ("Menurut Sari dkk. [4], hasil ini masih diragukan.",
     "Hasil ini masih diragukan menurut Sari dkk. [4].",
     "Hasil ini masih diragukan menurut Putri dkk. [4]."),
    ("Kajian ini membahas mortalitas [6] dan disabilitas [7].",
     "Mortalitas [6] dan disabilitas [7] dibahas dalam kajian ini.",
     "Disabilitas [6] dan mortalitas [7] dibahas dalam kajian ini."),
    ("Sebanyak 29 orang melaporkan nyeri. Dari jumlah tersebut, 5 juga melaporkan mual.",
     "Nyeri dilaporkan oleh 29 orang. Sebanyak 5 di antaranya juga melaporkan mual.",
     "Nyeri dilaporkan oleh 29 orang. Sebanyak 5 orang lain juga melaporkan mual."),
    ("Hubungan ini masih terlihat setelah penyesuaian terhadap usia dan berat badan.",
     "Setelah penyesuaian terhadap usia dan berat badan, hubungan ini masih terlihat.",
     "Sebelum penyesuaian terhadap usia dan berat badan, hubungan ini masih terlihat."),
    ("Kejadian yang tidak diharapkan menjadi luaran sekunder.",
     "Luaran sekunder mencakup kejadian yang tidak diharapkan.",
     "Luaran primer mencakup kejadian yang tidak diharapkan."),
    ("Hasil ini belum tentu berlaku untuk pasien lain.",
     "Bagi pasien lain, hasil ini belum tentu berlaku.",
     "Bagi pasien lain, hasil ini tentu berlaku."),
    ("Evaluasi ulang dilakukan pada peserta dengan skor ≥ 6.",
     "Peserta dengan skor ≥ 6 menjalani evaluasi ulang.",
     "Peserta dengan skor > 6 menjalani evaluasi ulang."),
    ("Kelompok B mengalami keluhan baru.", "Keluhan baru dialami kelompok B.",
     "Keluhan baru dialami kelompok C."),
    ("Setiap kelompok memiliki median usia 48 tahun.",
     "Median usia setiap kelompok adalah 48 tahun.",
     "Rerata usia setiap kelompok adalah 48 tahun."),
    ("Tim peneliti menganalisis data dan dokter menafsirkan hasil.",
     "Data dianalisis oleh tim peneliti, sedangkan hasil ditafsirkan oleh dokter.",
     "Data dianalisis oleh dokter, sedangkan hasil ditafsirkan oleh tim peneliti."),
    ("Dalam studi ini, sebanyak 75 peserta dewasa diikutsertakan. Dari seluruh peserta yang diikutsertakan dalam studi ini, "
     "sebanyak 12 (16%) mengalami demam. Pada peserta yang mengalami demam tersebut, didapatkan median lama rawat sebesar 4 hari.",
     "Dari 75 peserta dewasa yang diikutsertakan dalam studi ini, 12 (16%) mengalami demam. "
     "Median lama rawat pada peserta dengan demam adalah 4 hari.",
     "Dari 75 peserta dewasa yang diikutsertakan dalam studi ini, 12 (16%) mengalami demam. "
     "Median lama rawat pada seluruh peserta adalah 4 hari."),
    ("Berdasarkan hasil evaluasi yang telah dilakukan, diperoleh bahwa usia berkaitan dengan skor awal [8].",
     "Usia berkaitan dengan skor awal [8].", "Usia menentukan skor awal [8]."),
    ("Peneliti melakukan pengukuran panjang langkah dua kali.", "Peneliti mengukur panjang langkah dua kali.",
     "Peneliti mengukur panjang langkah tiga kali."),
    ("Tim mengevaluasi data secara rutin setiap dua bulan sekali.", "Tim mengevaluasi data setiap dua bulan.",
     "Tim mengevaluasi data dua kali sebulan."),
    ("Dari 40 pasien rawat jalan, 4 melaporkan batuk. Dari 20 pasien rawat inap, 2 melaporkan batuk.",
     "Batuk dilaporkan oleh 4 dari 40 pasien rawat jalan dan 2 dari 20 pasien rawat inap.",
     "Batuk dilaporkan oleh 4 dari 40 pasien rawat inap dan 2 dari 20 pasien rawat jalan."),
    ("Rerata usia pada kelompok R lebih tinggi daripada rerata usia pada kelompok S.",
     "Dibandingkan dengan kelompok S, kelompok R memiliki rerata usia yang lebih tinggi.",
     "Dibandingkan dengan kelompok R, kelompok S memiliki rerata usia yang lebih tinggi."),
    ("Perubahan nilai dihitung sebagai nilai kedua dikurangi nilai pertama.",
     "Untuk menghitung perubahan nilai, nilai pertama dikurangkan dari nilai kedua.",
     "Untuk menghitung perubahan nilai, nilai kedua dikurangkan dari nilai pertama."),
    ("Hasil studi ini sejalan dengan temuan penelitian [7] tentang mobilitas, tetapi berbeda dari temuan studi [4] tentang nyeri.",
     "Untuk mobilitas, hasil studi ini konsisten dengan temuan penelitian [7]. Untuk nyeri, hasilnya berbeda dari temuan studi [4].",
     "Untuk nyeri, hasil studi ini konsisten dengan temuan penelitian [7]. Untuk mobilitas, hasilnya berbeda dari temuan studi [4]."),
    ("Lima sampel tidak dapat diperiksa karena kerusakan alat. Dua sampel lainnya hilang.",
     "Kerusakan alat menghalangi pemeriksaan lima sampel, sedangkan dua sampel lain hilang.",
     "Kerusakan alat menghalangi pemeriksaan dua sampel, sedangkan lima sampel lain hilang."),
    ("Tim memilih klinik secara acak, lalu menilai semua catatan di klinik terpilih.",
     "Setelah memilih klinik secara acak, tim menilai semua catatan di tiap klinik terpilih.",
     "Sebelum memilih klinik secara acak, tim menilai semua catatan di tiap klinik terpilih."),
]


class IndonesianPairs(unittest.TestCase):
    def test_rewrites_and_counterexamples(self):
        for i, (a, b, c) in enumerate(CONTRASTS):
            for src, dst in ((a, b), (b, a)):
                with self.subTest(index=i, direction=src):
                    result = assess_pair(src, dst)
                    self.assertEqual(result.status, "accept", result.reason)
            for src, dst in ((a, c), (c, a), (b, c)):
                with self.subTest(index=i, changed=dst):
                    self.assertIn(assess_pair(src, dst).status, ("review", "reject"))

    def test_bindings_must_survive_same_word_counts(self):
        for a, b in [
            ("Sampel diambil sebelum terapi.", "Terapi sebelum sampel diambil."),
            ("Perawat memantau dokter.", "Perawat dipantau dokter."),
            ("Tidak demam dan batuk.", "Demam dan tidak batuk."),
            ("Luaran primer nyeri, luaran sekunder demam.",
             "Luaran sekunder nyeri, luaran primer demam."),
            ("Peneliti mengukur berat sampel.", "Peneliti diukur oleh berat sampel."),
            ("Ika mencatat 8 kejadian dan Bima mencatat 6 kejadian.",
             "Bima mencatat 8 kejadian dan Ika mencatat 6 kejadian."),
            ("Terapi X menyebabkan perubahan Y.", "Perubahan Y menyebabkan terapi X."),
            ("Pasien A mendapat 6 mg obat B.", "Pasien B mendapat 6 mg obat A."),
            ("Data dokter diperoleh dari perawat.", "Data perawat diperoleh dari dokter."),
            ("Obat X diganti dengan obat Y.", "Obat Y diganti dengan obat X."),
        ]:
            with self.subTest(source=a):
                self.assertNotEqual(assess_pair(a, b).status, "accept")

    def test_indonesian_quantifiers_and_negation_scope(self):
        for original, equivalent, changed in [
            ("Subjek berusia 45 tahun atau lebih.",
             "Usia subjek sekurang-kurangnya 45 tahun.", "Usia subjek lebih dari 45 tahun."),
            ("Tidak semua peserta menerima surat.",
             "Di antara peserta, ada yang tidak menerima surat.",
             "Di antara peserta, tidak ada yang menerima surat."),
            ("Peneliti mengecualikan pasien yang tidak hadir.",
             "Peneliti tidak menyertakan pasien yang tidak hadir.",
             "Peneliti tidak menyertakan pasien yang hadir."),
            ("Dari seluruh pasien dengan demam, 10% mengalami kejang.",
             "Proporsi pasien yang mengalami kejang di antara seluruh pasien dengan demam adalah 10%.",
             "Proporsi pasien dengan demam di antara seluruh pasien yang mengalami kejang adalah 10%."),
            ("Dokter gigi merujuk pasien ke dokter anak.",
             "Pasien dirujuk oleh dokter gigi ke dokter anak.",
             "Pasien dirujuk oleh dokter anak ke dokter gigi."),
            ("Dari 20 orang, 8 anggota kelompok A dan 12 anggota kelompok B hadir.",
             "Dari 20 orang, 12 anggota kelompok B dan 8 anggota kelompok A hadir.",
             "Dari 20 orang, 8 anggota kelompok B dan 12 anggota kelompok A hadir."),
            ("Kenaikan skor dilaporkan dalam penelitian [2]. Penelitian [3] melaporkan penurunan berat badan.",
             "Studi [3] melaporkan penurunan berat badan, sedangkan studi [2] melaporkan kenaikan skor.",
             "Studi [2] melaporkan penurunan berat badan, sedangkan studi [3] melaporkan kenaikan skor."),
        ]:
            with self.subTest(src=original):
                self.assertEqual(assess_pair(original, equivalent).status, "accept")
                self.assertEqual(assess_pair(equivalent, original).status, "accept")
                for a in (original, equivalent):
                    self.assertNotEqual(assess_pair(a, changed).status, "accept")

    def test_same_word_negation_and_comparison(self):
        for a, b in [
            ("Ada peserta yang tidak kembali.", "Tidak ada peserta yang kembali."),
            ("Usia ibu lebih tinggi daripada usia anak.", "Usia anak lebih tinggi daripada usia ibu."),
            ("Ibu mengantar anak ke klinik.", "Anak mengantar ibu ke klinik."),
            ("Gejala memburuk sebelum terapi.", "Gejala memburuk setelah terapi."),
            ("Nyeri tidak berkurang tetapi mual mereda.", "Nyeri berkurang tetapi mual tidak mereda."),
            ("Dari seluruh subjek dengan batuk, 30% mengalami pilek.",
             "Dari seluruh subjek dengan pilek, 30% mengalami batuk."),
        ]:
            with self.subTest(src=a):
                self.assertNotEqual(assess_pair(a, b).status, "accept")

    def test_nominal_actions_and_frequency(self):
        for ref, rewrite, changed in [
            ("Wawancara terhadap pasien dilakukan oleh dokter.",
             "Dokter mewawancarai pasien.", "Pasien mewawancarai dokter."),
            ("Selama tiga bulan, sampel diambil setiap dua minggu.",
             "Sampel diambil dua minggu sekali selama tiga bulan.",
             "Sampel diambil dua kali seminggu selama tiga bulan."),
            ("Perubahan pengukuran diduga memengaruhi hasil.",
             "Hasil diduga dipengaruhi oleh perubahan pengukuran.",
             "Hasil pasti dipengaruhi oleh perubahan pengukuran."),
            ("Subjek berusia sebelas tahun.", "Usia subjek adalah sebelas tahun.",
             "Usia subjek adalah delapan tahun."),
            ("Peserta dibagi menjadi kelompok pagi dan kelompok sore. Hanya kelompok pertama yang menerima surat.",
             "Peserta dibagi ke dalam dua kelompok, yaitu kelompok pagi dan kelompok sore. Surat hanya diberikan kepada kelompok pagi.",
             "Peserta dibagi ke dalam dua kelompok, yaitu kelompok pagi dan kelompok sore. Surat hanya diberikan kepada kelompok sore."),
        ]:
            with self.subTest(source=ref):
                self.assertEqual(assess_pair(ref, rewrite).status, "accept")
                self.assertNotEqual(assess_pair(ref, changed).status, "accept")
