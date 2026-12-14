"""Invented P2 minimal pairs. Check both versions against each altered claim."""

import unittest

from recast.pair_checks import assess_pair


class ParaphraseTests(unittest.TestCase):
    def contrast(self, original, paraphrase, *changes):
        for first, second in ((original, paraphrase), (paraphrase, original)):
            with self.subTest(source=first, candidate=second):
                self.assertEqual(assess_pair(first, second).status, "accept")
            for change in changes:
                for a, b in ((first, change), (change, first)):
                    with self.subTest(source=a, candidate=b):
                        self.assertNotEqual(assess_pair(a, b).status, "accept")

    def test_ambiguous_attendance_and_within_group_statements_stay_in_review(self):
        for x, y in [
            ("13 dari 23 peserta mengikuti seluruh sesi latihan.",
             "Dari 23 peserta, 13 orang menghadiri semua sesi latihan."),
            ("Durasi tidur tidak berbeda secara bermakna antara kedua kelompok.",
             "Tidak terdapat perbedaan bermakna dalam durasi tidur di kedua kelompok."),
        ]:
            for a, b in ((x, y), (y, x)):
                self.assertNotEqual(assess_pair(a, b).status, "accept")

    def test_selection_threshold_and_total_negation(self):
        b = "Studi ini hanya mengikutsertakan pekerja berusia minimal 31 tahun."
        self.contrast(
            "Hanya pekerja yang berusia minimal 31 tahun yang diikutsertakan dalam studi ini.", b,
            b.replace("minimal", "lebih dari"), b.replace("hanya ", ""), b.replace("tahun", "bulan"),
        )
        b = "Tidak satu pun dari 19 berkas pasien memuat tanggal lahir."
        self.contrast(
            "Tidak ada satu pun dari 19 berkas pasien yang memuat tanggal lahir.", b,
            b.replace("Tidak satu pun", "Satu"), b.replace("lahir", "pulang"),
        )

    def test_month_comparison_and_scope(self):
        self.contrast(
            "Pada bulan Februari, petugas menjadwalkan 3 pemeriksaan.",
            "Pada Februari, petugas menjadwalkan 3 pemeriksaan.",
            "Sejak Februari, petugas menjadwalkan 3 pemeriksaan.",
        )
        self.contrast(
            "Skrining hanya dilakukan di tiga klinik saja.",
            "Skrining hanya dilakukan di tiga klinik.",
            "Skrining dilakukan di tiga klinik.",
        )
        self.contrast(
            "Rerata skor lebih rendah pada pekerja malam jika dibandingkan dengan pekerja siang.",
            "Rerata skor lebih rendah pada pekerja malam daripada pekerja siang.",
            "Rerata skor lebih rendah pada pekerja siang daripada pekerja malam.",
        )

    def test_estimated_rate_retains_uncertainty_and_bounds(self):
        b = ("Perkiraan proporsi keluhan berdasarkan studi terhadap 274 anggota klub adalah "
             "30% (interval kepercayaan 99% sebesar 22–38%).")
        self.contrast(
            "Studi melibatkan 274 anggota klub. Proporsi keluhan pada kelompok tersebut diperkirakan "
            "sebesar 30% dengan interval kepercayaan 99% sebesar 22–38%.", b,
            b.replace("Perkiraan proporsi", "Proporsi"), b.replace("99%", "95%"),
            b.replace("22–38", "38–22"), b.replace("anggota", "pengurus"),
        )
        self.contrast(
            "Survei mencakup 230 pelajar. Prevalensi anemia pada kelompok ini sebesar 14%.",
            "Prevalensi anemia berdasarkan survei terhadap 230 pelajar adalah 14%.",
            "Perkiraan prevalensi anemia berdasarkan survei terhadap 230 pelajar adalah 14%.",
        )

    def test_rate_order_requires_named_owners_and_correct_comparison(self):
        b = ("Berdasarkan survei regional 2025, proporsi pasien yang bekerja lebih tinggi "
             "di Klinik Wulan (71%) daripada di Klinik Banyu (53%).")
        self.contrast(
            "Di Klinik Banyu, 53% pasien bekerja, sedangkan di Klinik Wulan proporsinya 71%. "
            "Data tersebut berasal dari survei regional 2025.", b,
            b.replace("tinggi", "rendah"), b.replace("2025", "2024"),
            b.replace("Wulan (71%)", "Banyu (71%)").replace("Banyu (53%)", "Wulan (53%)"),
        )
        self.contrast(
            "Pada kelompok D, 23% siswa hadir, sedangkan pada kelompok E proporsinya 34%.",
            "Proporsi siswa yang hadir lebih rendah pada kelompok D (23%) daripada pada kelompok E (34%).",
            "Proporsi siswa yang hadir lebih tinggi pada kelompok D (23%) daripada pada kelompok E (34%).",
        )

    def test_point_change_preserves_units_and_order(self):
        b = ("Antara April dan Juni, cakupan pemeriksaan menurun sebesar 6,5 poin persentase, "
             "dari 89% menjadi 82,5%.")
        self.contrast(
            "Cakupan pemeriksaan turun dari 89% pada April menjadi 82,5% pada Juni. "
            "Penurunan ini sebesar 6,5 poin persentase.", b,
            b.replace("poin persentase", "persen"), b.replace("menurun", "meningkat"),
            b.replace("April dan Juni", "Juni dan April"), b.replace("6,5", "6,6"),
        )

    def test_scope_and_origin_of_distribution(self):
        b = ("Untuk kunjungan yang berlangsung pada pagi hari saja, register klinik menunjukkan bahwa "
             "rerata durasi konsultasi adalah 12 menit (simpangan baku 3 menit).")
        self.contrast(
            "Menurut register klinik, rerata durasi konsultasi sebesar 12 menit dengan simpangan baku 3 menit. "
            "Perhitungan hanya mencakup kunjungan yang berlangsung pada pagi hari.", b,
            b.replace("pagi", "sore"), b.replace("saja", "juga"),
            b.replace("simpangan baku", "varians"), b.replace("register klinik", "data apotek"),
        )

    def test_attributed_document_review_keeps_reporter_and_finding(self):
        b = "Dari 64 laporan yang ditelaah oleh Yuni (2023), 38 memuat tanggal rujukan."
        self.contrast(
            "Yuni (2023) menelaah 64 laporan. Tanggal rujukan tercantum dalam 38 laporan tersebut.", b,
            b.replace("Yuni", "Hesti"), b.replace("38 memuat", "38 tidak memuat"),
            b.replace("laporan", "kunjungan"), b.replace("2023", "2024"),
        )

    def test_counted_people_keep_their_denominator(self):
        b = "Sebanyak 13 orang dari 91 peserta yang diwawancarai masih menggunakan kacamata [7]."
        self.contrast(
            "Di antara 91 peserta yang diwawancarai, 13 orang masih menggunakan kacamata [7].", b,
            b.replace("orang", "kunjungan"), b.replace("masih", "belum"),
            b.replace("91", "92"), b.replace("[7]", "[2]"),
            "13 orang dari 91 peserta yang masih menggunakan kacamata diwawancarai [7].",
        )
        self.contrast(
            "Dari 49 responden laki-laki, 7 orang bekerja sebagai dokter.",
            "Di antara 49 responden laki-laki, 7 orang berprofesi sebagai dokter.",
            "Di antara 49 responden yang bekerja sebagai dokter, 7 orang adalah laki-laki.",
        )

    def test_grouped_outcomes_keep_both_fractions(self):
        b = "8 dari 27 peserta kelompok B dan 5 dari 31 peserta kelompok A mengalami kesemutan."
        self.contrast(
            "Kelompok A terdiri atas 31 peserta. Lima di antaranya mengalami kesemutan. "
            "Pada kelompok B, 8 dari 27 peserta mengalami kesemutan.", b,
            b.replace("8 dari 27", "5 dari 27").replace("5 dari 31", "8 dari 31"),
            b.replace("27 peserta", "31 peserta").replace("31 peserta kelompok A", "27 peserta kelompok A"),
            b.replace("kelompok A", "kelompok B"),
            b.replace("mengalami", "melaporkan"), b.replace("dan", "atau"),
        )

    def test_baseline_and_endpoint_owners_are_independent(self):
        a = ("Dari awal hingga akhir program, median durasi tidur naik dari 5 jam menjadi 7 jam "
             "pada kelompok P dan dari 4 jam menjadi 6 jam pada kelompok Q.")
        b = ("Pada awal program, median durasi tidur kelompok P adalah 5 jam dan kelompok Q adalah 4 jam. "
             "Pada akhir program, median tersebut meningkat menjadi 6 jam pada kelompok Q dan 7 jam pada kelompok P.")
        self.contrast(
            a, b, b.replace("kelompok P adalah", "kelompok Q adalah"),
            b.replace("6 jam pada kelompok Q dan 7 jam pada kelompok P",
                      "7 jam pada kelompok Q dan 6 jam pada kelompok P"),
            b.replace("meningkat", "menurun"), b.replace("6 jam", "6 hari"),
            b.replace("median", "rerata"),
        )

    def test_subtraction_keeps_the_sign(self):
        b = ("Untuk tiap peserta, tim menghitung selisih skor nyeri dengan rumus skor nyeri "
             "hari kedua dikurangi skor nyeri hari pertama.")
        self.contrast(
            "Pada setiap peserta, tim menghitung selisih skor nyeri dengan mengurangkan "
            "skor nyeri hari pertama dari skor nyeri hari kedua.", b,
            b.replace("kedua dikurangi skor nyeri hari pertama", "pertama dikurangi skor nyeri hari kedua"),
            b.replace("peserta", "kelompok"), b.replace("skor nyeri hari kedua", "skor lelah hari kedua"),
        )

    def test_age_group_is_a_subgroup_of_the_full_denominator(self):
        b = "64% dari seluruh peserta yang pernah dirawat berada dalam kelompok usia 40–59 tahun."
        self.contrast(
            "Kelompok usia 40–59 tahun mencakup 64% dari seluruh peserta yang pernah dirawat.", b,
            b.replace("pernah", "belum pernah"), b.replace("tahun", "bulan"),
            "Dalam kelompok usia 40–59 tahun, 64% dari seluruh peserta pernah dirawat.",
        )
        self.contrast(
            "Pasien tanpa asuransi menyumbang 11% dari seluruh kunjungan ke poliklinik bedah.",
            "11% dari seluruh kunjungan ke poliklinik bedah dilakukan oleh pasien tanpa asuransi.",
            "11% dari seluruh pasien tanpa asuransi melakukan kunjungan ke poliklinik bedah.",
        )

    def test_referrals_are_distinct_from_treatment(self):
        self.contrast(
            "Dari 41 anak yang menjalani skrining, 8 anak dirujuk untuk fisioterapi.",
            "Di antara 41 anak yang menjalani skrining, 8 anak mendapat rujukan untuk fisioterapi.",
            "Di antara 41 anak yang menjalani skrining, 8 anak menjalani fisioterapi.",
        )

    def test_examiner_is_not_the_examinee(self):
        for event in ("pengukuran suhu", "pemeriksaan tekanan darah", "penilaian nyeri", "evaluasi kebugaran"):
            a = f"Perawat melakukan {event}."
            b = f"Perawat menjalani {event}."
            with self.subTest(event=event):
                for x, y in ((a, b), (b, a)):
                    self.assertNotEqual(assess_pair(x, y).status, "accept")

    def test_comparative_reporting_and_common_factor(self):
        b = "Petugas sif pagi lebih sering melaporkan nyeri bahu dibandingkan petugas sif siang."
        self.contrast(
            "Nyeri bahu lebih sering dilaporkan oleh petugas sif pagi daripada petugas sif siang.", b,
            b.replace("sering", "jarang"), b.replace("melaporkan", "mengalami"),
            "Petugas sif siang lebih sering melaporkan nyeri bahu daripada petugas sif pagi.",
        )
        b = "Korelasi usia dengan tinggi badan lebih lemah daripada korelasinya dengan berat badan."
        self.contrast(
            "Usia berkorelasi lebih lemah dengan tinggi badan daripada dengan berat badan.", b,
            b.replace("lemah", "kuat"), b.replace("usia dengan tinggi badan", "tinggi badan dengan usia"),
            "Usia lebih memengaruhi berat badan daripada tinggi badan.",
        )

    def test_range_frequency_and_endpoint(self):
        b = "Pada malam hari, suhu ruangan berkisar dari 19 °C hingga 24 °C."
        self.contrast(
            "Suhu ruangan berkisar antara 19 °C dan 24 °C pada malam hari.", b,
            b.replace("malam", "siang"), b.replace("19", "18"), b.replace("°C", "°F"),
        )
        self.contrast(
            "Pemantauan frekuensi napas berlangsung hingga hari ke-6.",
            "Frekuensi napas dipantau hingga hari ke-6.",
            "Frekuensi napas dipantau sejak hari ke-6.",
        )
        self.contrast(
            "Pengukuran di klinik berlangsung tiga kali seminggu selama 4 bulan.",
            "Selama 4 bulan, pengukuran di klinik dilakukan tiga kali per minggu.",
            "Selama 4 bulan, pengukuran di klinik dilakukan tiga kali per hari.",
        )

    def test_significance_and_attribution(self):
        b = "Tidak ada perbedaan signifikan dalam durasi tidur antara kedua kelompok (Senja, 2022)."
        self.contrast(
            "Durasi tidur tidak berbeda secara bermakna antara kedua kelompok (Senja, 2022).", b,
            b.replace("signifikan ", ""), b.replace("Tidak ada", "Ada"), b.replace("Senja", "Awal"),
        )
        b = "Hasil analisis regresi memperlihatkan asosiasi positif antara usia dan tekanan darah."
        self.contrast(
            "Analisis regresi menunjukkan adanya asosiasi positif antara usia dan tekanan darah.", b,
            b.replace("positif", "negatif"), b.replace("asosiasi", "hubungan kausal"),
        )

    def test_modality_participants_and_complaints(self):
        self.contrast(
            "Responden tidak diwajibkan menyerahkan bukti saat pendaftaran.",
            "Saat pendaftaran, responden tidak wajib menyerahkan bukti.",
            "Saat pendaftaran, responden wajib menyerahkan bukti.",
        )
        self.contrast(
            "Survei ini mencakup 92 keluarga yang memiliki akses ke klinik.",
            "92 keluarga dengan akses ke klinik tercakup dalam survei ini.",
            "92 keluarga tanpa akses ke klinik tercakup dalam survei ini.",
        )
        self.contrast(
            "Sebanyak 9 pekerja mengeluhkan nyeri leher.",
            "Keluhan nyeri leher dilaporkan oleh 9 pekerja.",
            "Keluhan nyeri leher disangkal oleh 9 pekerja.",
        )
        self.contrast(
            "Hasil skrining menjadi dasar penentuan jadwal kontrol.",
            "Jadwal kontrol ditentukan berdasarkan hasil skrining.",
            "Hasil skrining ditentukan berdasarkan jadwal kontrol.",
        )

    def test_fronted_phrases_do_not_mask_negation_or_statistic_swaps(self):
        self.contrast(
            "Pada kunjungan pertama, pasien melaporkan batuk tetapi tidak melaporkan sesak napas.",
            "Pasien melaporkan batuk tetapi tidak melaporkan sesak napas pada kunjungan pertama.",
            "Pasien melaporkan sesak napas tetapi tidak melaporkan batuk pada kunjungan pertama.",
        )
        self.contrast(
            "Pada fase awal, peneliti melaporkan median skor nyeri dan rerata skor kecemasan.",
            "Peneliti melaporkan median skor nyeri dan rerata skor kecemasan pada fase awal.",
            "Peneliti melaporkan median skor kecemasan dan rerata skor nyeri pada fase awal.",
        )

    def test_reversing_a_reference_or_time_window(self):
        for source, changed in [
            ("Peneliti menggunakan data kunjungan ulang sebagai acuan bagi data wawancara awal.",
             "Peneliti menggunakan data wawancara awal sebagai acuan bagi data kunjungan ulang."),
            ("Durasi dihitung dari saat peserta dipanggil sampai saat formulir dikembalikan.",
             "Durasi dihitung dari saat formulir dikembalikan sampai saat peserta dipanggil."),
        ]:
            for left, right in ((source, changed), (changed, source)):
                self.assertNotEqual(assess_pair(left, right).status, "accept")

    def test_required_condition_and_form_contents(self):
        self.contrast(
            "Petugas menerima berkas hanya jika pemeriksaan selesai.",
            "Hanya jika pemeriksaan selesai, petugas menerima berkas.",
            "Jika pemeriksaan selesai, petugas menerima berkas.",
            "Hanya jika petugas menerima berkas, pemeriksaan selesai.",
        )
        self.contrast(
            "Angket berisi 3 pertanyaan tentang stres dan 4 pertanyaan tentang tidur.",
            "Dalam angket terdapat 3 pertanyaan tentang stres dan 4 pertanyaan tentang tidur.",
            "Dalam angket terdapat 3 pertanyaan tentang tidur dan 4 pertanyaan tentang stres.",
        )
