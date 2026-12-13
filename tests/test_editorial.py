"""Invented publication edits with minimally different adverse readings."""

from operator import eq
import unittest

from recast.indonesian_editorial import editorial_match
from recast.pair_checks import assess_pair


class EditorialAlignmentTests(unittest.TestCase):
    def assert_edit(self, source, edit, *changes):
        for x, y in ((source, edit), (edit, source)):
            with self.subTest(source=x, edit=y):
                self.assertTrue(editorial_match(x, y, eq))
                self.assertEqual(assess_pair(x, y).status, "accept")
                for change in changes:
                    for a, b in ((x, change), (change, x)):
                        with self.subTest(original=a, alteration=b):
                            self.assertFalse(editorial_match(a, b, eq))
                            self.assertNotEqual(assess_pair(a, b).status, "accept")

    def test_agent_patient_and_instrument_are_bound(self):
        self.assert_edit(
            "Dalam survei ini, proses verifikasi alamat dilakukan oleh tim lapangan.",
            "Tim lapangan memverifikasi alamat dalam survei ini.",
            "Tim lapangan memverifikasi alamat dalam survei sebelumnya.",
            "Alamat diverifikasi dalam survei ini.",
            "Tim lapangan diverifikasi oleh petugas dalam survei ini.",
        )
        self.assert_edit(
            "Petugas sekolah belum mengukur kepuasan siswa dengan menggunakan angket.",
            "Kepuasan siswa belum diukur oleh petugas sekolah melalui angket.",
            "Kepuasan siswa diukur oleh petugas sekolah melalui angket.",
            "Kepuasan petugas sekolah belum diukur oleh siswa melalui angket.",
            "Kepuasan siswa belum diukur oleh petugas sekolah melalui wawancara.",
        )

    def test_explicit_recipient_and_time(self):
        self.assert_edit(
            "Setiap dokumen diberi nomor oleh staf administrasi setelah diarsipkan.",
            "Staf administrasi memberi nomor pada setiap dokumen setelah dokumen tersebut diarsipkan.",
            "Staf administrasi memberi nomor pada setiap dokumen sebelum dokumen tersebut diarsipkan.",
            "Staf administrasi memberi nomor pada setiap dokumen setelah berkas tersebut diarsipkan.",
        )

    def test_report_and_source(self):
        self.assert_edit(
            "Dari hasil evaluasi awal dapat dilihat bahwa durasi perjalanan tidak berubah.",
            "Hasil evaluasi awal menunjukkan bahwa durasi perjalanan tetap sama.",
            "Hasil evaluasi akhir menunjukkan bahwa durasi perjalanan tetap sama.",
            "Hasil evaluasi awal menunjukkan bahwa durasi perjalanan berubah.",
        )
        self.assert_edit(
            "Daftar hadir menjadi sumber informasi waktu kedatangan.",
            "Informasi tentang waktu kedatangan diperoleh dari daftar hadir.",
            "Informasi tentang daftar hadir diperoleh dari waktu kedatangan.",
        )
        self.assert_edit(
            "Menurut penulis, biaya mungkin menjelaskan partisipasi. Penulis belum menguji hipotesis itu.",
            "Penulis belum menguji hipotesis mereka bahwa biaya mungkin menjelaskan partisipasi.",
            "Penulis belum menguji hipotesis mereka bahwa biaya menjelaskan partisipasi.",
            "Penulis telah menguji hipotesis mereka bahwa biaya mungkin menjelaskan partisipasi.",
        )

    def test_authorization_and_document_scope(self):
        self.assert_edit(
            "Akses terhadap data mentah dibatasi hanya bagi tim pengolah.",
            "Hanya tim pengolah yang diizinkan mengakses data mentah.",
            "Hanya tim lapangan yang diizinkan mengakses data mentah.",
            "Tim pengolah hanya diizinkan mengakses data mentah.",
        )
        self.assert_edit(
            "Sebanyak 8 dari 24 dokumen belum mencantumkan kode wilayah.",
            "Kode wilayah belum tercantum dalam 8 dari 24 dokumen.",
            "Kode wilayah belum tercantum dalam 24 dari 8 dokumen.",
            "Kode wilayah tercantum dalam 8 dari 24 dokumen.",
        )

    def test_conditions_do_not_distribute_negation(self):
        self.assert_edit(
            "Kami mengecualikan laporan lapangan jika tanggal tidak ada atau alamat tidak jelas.",
            "Jika alamat tidak jelas atau tanggal tidak ada, laporan lapangan kami keluarkan dari studi.",
            "Jika alamat tidak jelas dan tanggal tidak ada, laporan lapangan kami keluarkan dari studi.",
            "Jika tanggal tidak jelas atau alamat tidak ada, laporan lapangan kami keluarkan dari studi.",
        )

    def test_each_method_retains_its_target(self):
        self.assert_edit(
            "Kami menggunakan skala visual untuk menilai kenyamanan. Untuk mengukur suhu, kami menggunakan alat digital.",
            "Kami mengukur suhu dengan alat digital dan menilai kenyamanan dengan skala visual.",
            "Kami mengukur kenyamanan dengan alat digital dan menilai suhu dengan skala visual.",
            "Kami mengukur suhu dengan skala visual dan menilai kenyamanan dengan alat digital.",
        )

    def test_stage_order_and_shared_antecedent(self):
        self.assert_edit(
            "Dua penilai memeriksa setiap naskah secara mandiri. Seorang editor kemudian meninjau hasil pemeriksaan kedua penilai tersebut.",
            "Setiap naskah diperiksa secara mandiri oleh dua penilai, lalu hasil pemeriksaan keduanya ditinjau oleh seorang editor.",
            "Setiap naskah diperiksa secara mandiri oleh dua penilai, lalu hasil pemeriksaan keduanya ditinjau oleh seorang penulis.",
            "Setiap naskah diperiksa secara mandiri oleh dua penilai, lalu hasil pemeriksaan salah satu penilai ditinjau oleh seorang editor.",
        )

    def test_outcome_and_evidence_qualifiers(self):
        self.assert_edit(
            "Hanya pada kelompok pekerja ditemukan korelasi antara durasi istirahat dan kelelahan. Korelasi ini tetap teramati setelah penyesuaian terhadap usia.",
            "Korelasi antara durasi istirahat dan kelelahan ditemukan hanya pada kelompok pekerja dan masih teramati setelah penyesuaian terhadap usia.",
            "Korelasi antara durasi istirahat dan kelelahan ditemukan pada kelompok pekerja dan masih teramati setelah penyesuaian terhadap usia.",
            "Korelasi antara durasi istirahat dan kelelahan ditemukan hanya pada kelompok pekerja dan masih teramati sebelum penyesuaian terhadap usia.",
        )
        self.assert_edit(
            "Dua kajian menyimpulkan bahwa bukti belum memadai untuk memastikan apakah edukasi membantu [6, 9].",
            "Menurut kesimpulan dua kajian [6, 9], bukti belum cukup untuk menentukan apakah edukasi membantu.",
            "Menurut kesimpulan dua kajian [6, 9], bukti cukup untuk menentukan apakah edukasi membantu.",
            "Menurut kesimpulan dua kajian [6, 8], bukti belum cukup untuk menentukan apakah edukasi membantu.",
        )

    def test_ordinal_time_and_causality(self):
        self.assert_edit(
            "Berkas pertama dikirim saat loket dibuka, sedangkan berkas kedua dikirim dua jam setelah loket ditutup.",
            "Pengiriman berkas kedua dilakukan dua jam setelah loket ditutup. Berkas pertama dikirim saat loket dibuka.",
            "Pengiriman berkas kedua dilakukan dua jam sebelum loket ditutup. Berkas pertama dikirim saat loket dibuka.",
        )
        self.assert_edit(
            "Penulis menemukan hubungan antara jarak dan keterlambatan siswa, tetapi tidak menyimpulkan bahwa jarak menyebabkan keterlambatan siswa.",
            "Penulis mendapati bahwa jarak berkaitan dengan keterlambatan siswa. Mereka tidak menyimpulkan bahwa jarak merupakan penyebab keterlambatan tersebut.",
            "Penulis mendapati bahwa jarak berkaitan dengan keterlambatan siswa. Mereka menyimpulkan bahwa jarak merupakan penyebab keterlambatan tersebut.",
            "Penulis mendapati bahwa jarak berkaitan dengan keterlambatan siswa. Mereka tidak menyimpulkan bahwa keterlambatan siswa merupakan penyebab jarak.",
        )

    def test_checks_and_nonmatching_complements(self):
        self.assertFalse(editorial_match("Kami mengambil data.", "Data diambil oleh kami.", lambda *_: False))
        for first, second in (
            ("Petugas memeriksa nama peserta.", "Nama diperiksa oleh petugas peserta."),
            ("Uji ini menggunakan metode baru.", "Metode ini menggunakan uji baru."),
            ("Kami melakukan pengukuran dengan kamera.", "Kami mengukur kamera."),
            ("Dari hasil survei dapat dilihat bahwa harga naik.", "Harga naik."),
            ("Semua peserta tidak mengisi catatan.", "Tidak seluruh peserta mengisi catatan."),
            ("Semua naskah tidak disunting oleh editor.", "Editor tidak menyunting seluruh naskah."),
            ("Penilaian dokter dilakukan saat kunjungan.", "Dokter dinilai saat kunjungan."),
            ("Nama tidak tercantum dalam semua dokumen.", "Semua dokumen tidak mencantumkan nama."),
            ("Diagnosis dikonfirmasi melalui tes.", "Diagnosis diverifikasi melalui tes."),
            ("Peserta hadir pada tahun 2021.", "Peserta hadir selama tahun 2021."),
            ("Siswa dinilai sebelum ujian berakhir.", "Siswa dinilai sebelum dimulainya ujian."),
        ):
            with self.subTest(source=first, edit=second):
                self.assertFalse(editorial_match(first, second, lambda *_: True))

    def test_calendar_and_event_boundaries(self):
        self.assert_edit(
            "Guru menilai ulang catatan kelas pada Januari–Maret 2024.",
            "Guru menilai kembali catatan kelas selama Januari–Maret 2024.",
            "Guru menilai kembali catatan kelas selama Januari–Mei 2024.",
            "Guru menilai catatan kelas selama Januari–Maret 2024.",
        )
        self.assert_edit(
            "Evaluasi dilaksanakan sebelum kelas sore dimulai.",
            "Evaluasi dilakukan sebelum dimulainya kelas sore.",
            "Evaluasi dilakukan setelah dimulainya kelas sore.",
            "Evaluasi dilakukan sebelum dimulainya kelas pagi.",
        )
        self.assert_edit(
            "Petugas mencatat suhu dua jam pascaintervensi.",
            "Petugas mencatat suhu dua jam setelah intervensi.",
            "Petugas mencatat suhu dua jam sebelum intervensi.",
        )

    def test_scores_and_paired_observations(self):
        self.assert_edit(
            "Skor 7 atau kurang tercatat pada empat siswa.",
            "Empat siswa memperoleh skor 7 atau kurang.",
            "Empat siswa memperoleh skor 7 atau lebih.",
            "Empat siswa memperoleh skor kurang dari 7.",
        )
        self.assert_edit(
            "Retakan teridentifikasi pada lima sampel, sedangkan goresan ditemukan pada dua sampel.",
            "Retakan ditemukan pada lima sampel dan goresan pada dua sampel.",
            "Retakan ditemukan pada dua sampel dan goresan pada lima sampel.",
            "Retakan ditemukan pada lima sampel dan goresan pada dua kemasan.",
        )
        self.assert_edit(
            "Tim menyimpan sampel pada suhu −5 °C selama 12 jam.",
            "Tim menyimpan sampel selama 12 jam pada suhu −5 °C.",
            "Tim menyimpan sampel selama 12 jam pada suhu 5 °C.",
            "Tim menyimpan sampel selama 12 hari pada suhu −5 °C.",
        )

    def test_study_membership_and_per_person_selection(self):
        self.assert_edit(
            "Peserta dengan cedera pada bahu kanan belum diikutsertakan dalam studi.",
            "Studi ini belum mengikutsertakan peserta dengan cedera bahu kanan.",
            "Studi ini belum mengikutsertakan peserta dengan cedera bahu kiri.",
            "Studi ini mengikutsertakan peserta dengan cedera bahu kanan.",
        )
        self.assert_edit(
            "Untuk setiap peserta, skor yang digunakan dalam evaluasi ialah skor kebugaran yang paling tinggi.",
            "Evaluasi menggunakan skor kebugaran tertinggi setiap peserta.",
            "Evaluasi menggunakan skor kebugaran terendah setiap peserta.",
            "Evaluasi menggunakan skor kebugaran tertinggi seluruh peserta.",
        )

    def test_explicit_source_and_modifier(self):
        self.assert_edit(
            "Persetujuan lisan diperoleh dari wali peserta setelah konsultasi.",
            "Wali peserta memberikan persetujuan lisan setelah konsultasi.",
            "Peserta memberikan persetujuan lisan setelah konsultasi.",
            "Wali peserta memberikan persetujuan lisan sebelum konsultasi.",
        )
        self.assert_edit(
            "Menurut tinjauan terbaru [3], suhu mungkin berperan dalam peningkatan konsumsi air.",
            "Tinjauan terbaru [3] menyebutkan bahwa suhu mungkin turut meningkatkan konsumsi air.",
            "Tinjauan terbaru [3] menyebutkan bahwa suhu turut meningkatkan konsumsi air.",
            "Tinjauan terbaru [3] menyebutkan bahwa suhu mungkin turut menurunkan konsumsi air.",
        )
        self.assert_edit(
            "Pengukuran terhadap intensitas suara dilakukan dengan menggunakan alat ukur digital [8].",
            "Intensitas suara diukur menggunakan alat ukur digital [8].",
            "Intensitas suara diukur menggunakan alat ukur analog [8].",
            "Intensitas suara diukur menggunakan alat ukur digital [9].",
        )
