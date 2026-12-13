"""Automatic alignment must work without a model or access to the reference corpus."""

import unittest

from recast.pair_checks import assess_pair


class AutomaticFilterTests(unittest.TestCase):
    def accepts(self, a, b):
        for x, y in ((a, b), (b, a)):
            result = assess_pair(x, y)
            self.assertEqual(result.status, "accept", (x, y, result.reason))

    def holds(self, a, b):
        for x, y in ((a, b), (b, a)):
            result = assess_pair(x, y)
            self.assertIn(result.status, {"review", "reject"}, (x, y, result.reason))

    def test_comparative_subjects_and_differences(self):
        for metric, amount, high, low in (
                ("Median lama observasi", "2 jam", "lama", "singkat"),
                ("Rerata suhu", "3 poin", "tinggi", "rendah"),
                ("Rerata jarak", "12 meter", "jauh", "dekat"),
                ("Median durasi pemantauan", "8 hari", "panjang", "pendek")):
            a = f"{metric} kelompok P {amount} lebih {high} daripada kelompok Q."
            b = f"{metric} kelompok Q lebih {low} {amount} daripada kelompok P."
            self.accepts(a, b)
            self.holds(a, b.replace(low, high))
            self.holds(a, b.replace("kelompok P", "kelompok R"))
            self.holds(a, b.replace("lebih", "tidak lebih"))
            self.holds(a, b.replace(amount, "7 menit"))
        self.holds("Skor kelompok A 20% lebih tinggi daripada kelompok B.",
                   "Skor kelompok B 20% lebih rendah daripada kelompok A.")
        self.holds("Jumlah kunjungan pasien dewasa lebih tinggi daripada jumlah pasien anak.",
                   "Jumlah kunjungan pasien dewasa lebih tinggi daripada jumlah kunjungan pasien anak.")

    def test_context_and_operands_are_preserved(self):
        a = "Pada kunjungan ketiga, median waktu tunggu pasien dewasa lebih panjang daripada median waktu tunggu pasien anak."
        b = "Median waktu tunggu pada kunjungan ketiga lebih panjang bagi pasien dewasa daripada bagi pasien anak."
        self.accepts(a, b)
        self.holds(a, b.replace("ketiga", "terakhir"))
        self.holds(a, b.replace("dewasa", "anak").replace("pasien anak.", "pasien dewasa."))
        self.holds(a, b.replace("median", "rerata").replace("Median", "Rerata"))

    def test_citation_direction_is_not_exchangeable(self):
        a = "Satu studi melaporkan peningkatan skor minat baca [2]. Studi lain melaporkan bahwa skor minat baca tidak berubah [5]."
        b = "Skor minat baca dilaporkan tetap dalam studi [5], tetapi meningkat dalam studi [2]."
        self.accepts(a, b)
        self.holds(a, b.replace("meningkat", "menurun"))
        self.holds(a, b.replace("[2]", "[5]").replace("tetap dalam studi [5]", "tetap dalam studi [2]"))
        self.holds(a, b.replace("tetap", "mungkin tetap"))
        c = "Penulis studi awal mengaitkan variasi skor dengan usia [3], sedangkan penulis studi lanjutan mengaitkannya dengan pekerjaan [4]."
        d = "Menurut penulis studi lanjutan, variasi skor terkait dengan pekerjaan [4]. Penulis studi awal mengaitkan variasi tersebut dengan usia [3]."
        self.accepts(c, d)
        self.holds(c, d.replace("pekerjaan", "usia").replace("usia [3]", "pekerjaan [3]"))
        self.holds(c, d.replace("terkait dengan", "disebabkan oleh"))

    def test_separate_statements_keep_time_and_causality(self):
        a = "Pada tahun 2019, skor minat baca meningkat. Pada tahun 2022, skor kepuasan menurun."
        b = "Skor minat baca meningkat pada tahun 2019, sedangkan skor kepuasan menurun pada tahun 2022."
        self.accepts(a, b)
        self.holds(a, b.replace("sedangkan", "sehingga"))
        self.holds(a, b.replace("menurun", "meningkat"))
        self.holds(a, b.replace("2019", "2022").replace("2022.", "2019."))

    def test_scope_and_role_hazards_that_share_vocabulary(self):
        for a, b in (
            ("Pasien tanpa nyeri menerima obat.", "Pasien menerima obat tanpa nyeri."),
            ("Peneliti tidak mengamati perubahan kadar glukosa.", "Peneliti mengamati tidak terjadi perubahan kadar glukosa."),
            ("Penderita diabetes dengan hipertensi diteliti.", "Penderita hipertensi dengan diabetes diteliti."),
            ("Pasien dipindahkan dari bangsal A ke bangsal B.", "Pasien dipindahkan ke bangsal A dari bangsal B."),
            ("Pasien terlibat dalam wawancara dokter.", "Pasien ikut mewawancarai dokter."),
            ("Penilaian dokter dilakukan saat kunjungan.", "Dokter dinilai saat kunjungan."),
            ("Pasien mengalami nyeri 2 hari setelah pengobatan.", "Pasien mengalami nyeri setelah pengobatan 2 hari."),
            ("Penurunan 20% terjadi pada kelompok biru.", "Penurunan terjadi dari 20% pada kelompok biru."),
            ("Median tekanan darah turun 1 mmHg dari pengukuran awal.", "Median tekanan darah turun menjadi 1 mmHg dari pengukuran awal."),
            ("Median usia kelompok D 41 tahun.", "Median usia kelompok D 41 bulan."),
            ("Dalam laporan mingguan, kasus meningkat.", "Dalam laporan minggu ini, kasus meningkat."),
        ):
            self.holds(a, b)

    def test_grammatical_variation_never_replaces_the_claim(self):
        self.accepts("Tidak ada perbedaan bermakna antara kedua kelompok.",
                     "Kedua kelompok tidak berbeda secara signifikan.")
        self.holds("Tidak ada perbedaan bermakna antara kedua kelompok.",
                   "Kedua kelompok terbukti setara.")
        self.accepts("Median waktu tunggu 12 menit pada kelompok A dan 8 menit pada kelompok B.",
                     "Kelompok B memiliki median waktu tunggu 8 menit, sedangkan kelompok A memiliki median waktu tunggu 12 menit.")

    def test_number_words_and_exact_ordinal_forms(self):
        for a, b in [
            ("Dua dari lima pasien kembali.", "2 dari 5 pasien kembali."),
            ("Sebanyak tiga puluh dua peserta hadir.", "32 peserta hadir."),
            ("Petugas datang pada hari keempat.", "Petugas datang pada hari ke-4."),
            ("Kunjungan pertama dilakukan pada hari kesepuluh.", "Kunjungan ke-1 dilakukan pada hari ke-10."),
            ("Dua orang dokter menilai data pasien.", "Dua dokter menilai data pasien."),
            ("Selama tujuh hari, petugas mencatat kondisi pasien.", "Petugas mencatat kondisi pasien selama 7 hari."),
            ("Dari 93 peserta yang hadir, 9 mengisi formulir.", "Sembilan dari 93 peserta yang hadir mengisi formulir."),
        ]:
            self.accepts(a, b)
        for a, b in [
            ("Dua puluh pasien pulang.", "2 pasien pulang."),
            ("Dua dari lima pasien kembali.", "5 dari 2 pasien kembali."),
            ("Tiga orang tua mendampingi pasien.", "Tiga tua mendampingi pasien."),
            ("Pada hari kedua, 3 pasien pulang.", "Pada hari ke-3, 2 pasien pulang."),
            ("Lima dokter membaca laporan [7].", "5 dokter membaca laporan [8]."),
            ("Dua pasien mendapat 8 mg.", "2 pasien mendapat 8 g."),
            ("Pasien dipantau selama enam jam.", "Pasien dipantau setiap 6 jam."),
            ("Petugas mencatat kode Tiga pasien.", "Petugas mencatat kode 3 pasien."),
            ("Tiga pasien diperiksa.", "3 pasien tidak diperiksa."),
        ]:
            self.holds(a, b)

    def test_dependency_and_subgroup_scope(self):
        source = "Karena data dari klinik timur belum tersedia, laporan hanya mencakup pasien klinik barat."
        moved = "Laporan terbatas pada pasien klinik barat karena data klinik timur belum tersedia."
        swapped = "Laporan terbatas pada pasien klinik timur karena data klinik barat belum tersedia."
        self.accepts(source, moved)
        self.holds(moved, swapped)
        self.holds(source, swapped)
        self.accepts("Jika hujan turun, pengukuran dihentikan.", "Pengukuran dihentikan jika hujan turun.")
        self.holds("Jika hujan turun, pengukuran dihentikan.", "Pengukuran dihentikan karena hujan turun.")
        self.holds("Tiga dari 8 pasien yang mengisi kuesioner mengikuti wawancara.",
                   "Tiga dari 8 pasien yang mengikuti wawancara mengisi kuesioner.")
        self.holds("3 dari 8 pasien yang mengisi kuesioner mengikuti wawancara.",
                   "3 dari 8 pasien yang mengikuti wawancara mengisi kuesioner.")

    def test_age_scope_on_inverse_comparison(self):
        a = "Pada peserta berusia kurang dari 65 tahun, prevalensi gejala lebih tinggi di wilayah selatan daripada di wilayah utara."
        b = "Di antara peserta berusia di bawah 65 tahun, prevalensi gejala di wilayah utara lebih rendah daripada di wilayah selatan."
        self.accepts(a, b)
        self.holds(a, b.replace("di bawah", "di atas"))
        self.holds(a, b.replace("lebih rendah", "lebih tinggi"))

    def test_repeated_roles_are_local_to_the_statement(self):
        for actor, obj in [("guru", "murid"), ("petugas", "pasien"), ("ibu", "anak")]:
            context = f"Peneliti mengamati interaksi {actor} dan {obj}. "
            a = f"Pada 4 kunjungan, {actor} meminta {obj} mengulang instruksi."
            b = f"Pada 4 kunjungan, {obj} meminta {actor} mengulang instruksi."
            self.holds(context + a, context + b)
            self.holds(a + " " + context, b + " " + context)
        self.holds("Kadar X tinggi dengan kadar Y normal.", "Kadar X normal dengan kadar Y tinggi.")
        self.holds("Peneliti mengurangkan rerata skor awal dari rerata skor akhir.",
                   "Peneliti mengurangkan rerata skor akhir dari rerata skor awal.")
        self.holds("Kadar protein diukur oleh dokter.", "Kadar protein diukur pada dokter.")
        self.holds("Pasien dengan asma diperiksa.", "Pasien diperiksa dengan asma.")
        self.holds("Anak dirujuk ke rumah sakit.", "Anak dirujuk dari rumah sakit.")
        self.holds("Peningkatan 2 poin ditemukan.", "Peningkatan menjadi 2 poin ditemukan.")
        self.accepts("Skor turun dari 34% menjadi 27%.", "Skor menurun dari 34% ke 27%.")

    def test_aligned_sentences_keep_their_own_claims(self):
        a = "Petugas memeriksa data setiap pekan. Sembilan pasien tidak hadir."
        b = "Data diperiksa petugas setiap minggu. Ada 9 pasien yang tidak hadir."
        self.accepts(a, b)
        self.holds(a, b.replace("tidak ", ""))
        self.holds(a, b.replace("setiap minggu", "minggu ini"))
        self.holds(a, b.replace("petugas", "pasien"))
        self.holds(a, b.replace("9", "8"))
        self.accepts("Kunjungan dilakukan dua kali seminggu.", "Kunjungan dilakukan 2 kali per minggu.")
        self.holds("Kunjungan dilakukan dua kali seminggu.", "Kunjungan dilakukan 2 minggu sekali.")
        self.accepts("Tenaga medis mendampingi keluarga.", "Keluarga didampingi tenaga medis.")
        self.holds("Tenaga medis mendampingi keluarga.", "Tenaga medis didampingi keluarga.")

    def test_introductory_frames_do_not_override_the_body(self):
        a = "Data berasal dari klinik [2]. Hanya 18 berkas ditelaah."
        b = "Dalam hal ini, data berasal dari klinik [2]. Hanya 18 berkas ditelaah."
        self.accepts(a, b)
        for change in (b.replace("18", "19"), b.replace("[2]", "[3]"),
                       b.replace("Hanya ", ""), b.replace("berasal dari", "dikirim ke")):
            self.holds(a, change)

    def test_relative_clause_preserves_denominator_in_a_paragraph(self):
        for prefix in ("Sebagian besar", "Mayoritas", "Semua", "68%", "6 dari 10"):
            intro = "Survei mencakup pekerja di 2 kota. "
            a = f"{prefix} pekerja yang bekerja malam menggunakan bus."
            b = f"{prefix} pekerja yang menggunakan bus bekerja malam."
            self.holds(a, b)
            self.holds(intro + a, intro + b)
            self.holds(a + " " + intro, b + " " + intro)
        self.holds("Sebagian besar guru yang membaca buku mengajar pagi.",
                   "Mayoritas guru yang mengajar pagi membaca buku.")
        self.holds("Dari 90 peneliti yang mengikuti pelatihan, 25 mengikuti ujian.",
                   "Dari 90 peneliti yang mengikuti ujian, 25 mengikuti pelatihan.")

    def test_explicit_counts_and_proportions(self):
        self.accepts("Jumlah murid yang mengikuti lomba adalah 7.", "Sebanyak 7 murid mengikuti lomba.")
        self.accepts("Jumlah guru yang tidak hadir adalah 6 orang.", "6 guru tidak hadir.")
        self.accepts("Sebanyak 30 anak didampingi keluarga.", "Keluarga mendampingi 30 anak.")
        a = "Persentase pasien yang melaporkan nyeri sebesar 15%."
        b = "15% pasien melaporkan nyeri."
        self.accepts(a, b)
        for wrong in ("15 pasien melaporkan nyeri.", "15% pasien tidak melaporkan nyeri.",
                      "15% pasien mengalami nyeri.", "15% pasien melaporkan pusing.",
                      "15% perawat melaporkan nyeri."):
            self.holds(a, wrong)

    def test_percentage_denominator_is_independent_of_voice(self):
        a = "Sebanyak 38% petugas yang bekerja malam melaporkan nyeri."
        b = "Nyeri dilaporkan oleh 38% petugas yang bekerja malam."
        c = "Di antara petugas yang bekerja malam, 38% melaporkan nyeri."
        wrong = "Sebanyak 38% petugas yang melaporkan nyeri bekerja malam."
        self.accepts(a, b)
        self.accepts(a, c)
        for source in (a, b, c):
            self.holds(source, wrong)
        self.holds("Kelompok usia 40–49 tahun mencakup 27% dari seluruh peserta yang pernah jatuh.",
                   "Dalam kelompok usia 40–49 tahun, 27% dari seluruh peserta pernah jatuh.")
        self.holds("30% dari seluruh penghuni dengan keluhan berjalan kaki.",
                   "30% dari seluruh penghuni yang berjalan kaki mengalami keluhan.")

    def test_event_count_and_focus_do_not_become_person_count_or_actor(self):
        for event in ("kejadian jatuh", "episode nyeri", "kunjungan ulang"):
            self.holds(f"Tercatat 9 {event} pada pasien dewasa.",
                       f"Tercatat 9 pasien dewasa yang mengalami {event}.")
        self.holds("Hanya laporan yang dikirim oleh peserta yang dibaca peneliti.",
                   "Hanya peneliti yang membaca laporan yang dikirim oleh peserta.")
