"""Synthetic diagnostic contrasts, never training data."""

import unittest

from tools.lora_data import check_pair

# Label, reference, equivalent draft, fragment and meaning-changing replacement.
CASES = [
    ("populasi",
     "Sebanyak 120 neonatus prematur memenuhi kriteria inklusi.",
     "Kriteria inklusi dipenuhi oleh 120 neonatus prematur.",
     "prematur", "cukup bulan"),
    ("definisi_luaran",
     "Mortalitas 28 hari merupakan luaran primer penelitian ini.",
     "Penelitian ini menetapkan mortalitas 28 hari sebagai luaran primer.",
     "mortalitas 28 hari", "mortalitas selama perawatan di ICU"),
    ("waktu_pengukuran",
     "Kadar laktat diukur 6 jam setelah pasien masuk ICU.",
     "Pengukuran kadar laktat dilakukan 6 jam setelah pasien masuk ICU.",
     "setelah", "sebelum"),
    ("satuan",
     "Median kadar kreatinin serum pada awal penelitian adalah 1,2 mg/dL.",
     "Pada awal penelitian, median kadar kreatinin serum tercatat sebesar 1,2 mg/dL.",
     "mg/dL", "mg/L"),
    ("variabel",
     "Peneliti mencatat tekanan darah sistolik saat pasien masuk ICU.",
     "Tekanan darah sistolik dicatat pada saat pasien masuk ICU.",
     "sistolik", "diastolik"),
    ("negasi",
     "Pasien yang tidak menjalani dialisis diikutsertakan dalam analisis.",
     "Analisis mencakup pasien yang tidak menjalani dialisis.",
     "tidak menjalani", "menjalani"),
    ("kepastian",
     "Perbedaan karakteristik awal mungkin menjelaskan temuan ini.",
     "Temuan ini mungkin dapat dijelaskan oleh perbedaan karakteristik awal.",
     "mungkin dapat", "pasti dapat"),
    ("kausalitas",
     "Durasi ventilasi mekanis berhubungan dengan lama rawat di ICU.",
     "Terdapat hubungan antara durasi ventilasi mekanis dan lama rawat di ICU.",
     "Terdapat hubungan antara durasi ventilasi mekanis dan", "Durasi ventilasi mekanis menentukan"),
    ("ukuran_efek",
     "Analisis multivariat menghasilkan OR 1,6 (IK 95% 1,1–2,3).",
     "Berdasarkan analisis multivariat, diperoleh OR 1,6 (IK 95% 1,1–2,3).",
     "OR", "RR"),
    ("batas",
     "Analisis mencakup pasien dengan laju filtrasi glomerulus < 60 mL/menit.",
     "Pasien dengan laju filtrasi glomerulus < 60 mL/menit masuk dalam analisis.",
     "< 60", "≤ 60"),
    ("kelompok",
     "Sepsis ditemukan pada 8 pasien kelompok A dan 12 pasien kelompok B.",
     "Sebanyak 8 pasien di kelompok A dan 12 pasien di kelompok B mengalami sepsis.",
     "8 pasien di kelompok A dan 12 pasien di kelompok B",
     "12 pasien di kelompok A dan 8 pasien di kelompok B"),
    ("ringkasan_statistik",
     "Median lama rawat di ICU adalah 7 hari.",
     "Di ICU, median lama perawatan tercatat sebesar 7 hari.",
     "median", "rerata"),
    ("desain",
     "Penelitian ini menggunakan desain kohort retrospektif.",
     "Desain yang digunakan dalam penelitian ini adalah kohort retrospektif.",
     "retrospektif", "prospektif"),
    ("penyesuaian",
     "Model akhir memperhitungkan usia dan jenis kelamin.",
     "Usia dan jenis kelamin dimasukkan sebagai kovariat dalam model akhir.",
     "dan jenis kelamin", "dan indeks massa tubuh"),
    ("sitasi",
     "Studi pertama menilai mortalitas [2], sedangkan studi kedua menilai lama rawat [5].",
     "Mortalitas dinilai pada studi pertama [2] dan lama rawat pada studi kedua [5].",
     "[2] dan lama rawat pada studi kedua [5]", "[5] dan lama rawat pada studi kedua [2]"),
    ("arah",
     "Kadar hemoglobin menurun selama masa pengamatan.",
     "Selama masa pengamatan, terjadi penurunan kadar hemoglobin.",
     "penurunan", "peningkatan"),
    ("tafsir_statistik",
     "Perbedaan mortalitas antarkelompok tidak bermakna secara statistik.",
     "Analisis tidak menunjukkan perbedaan mortalitas yang bermakna secara statistik antarkelompok.",
     "tidak menunjukkan perbedaan mortalitas yang bermakna secara statistik antarkelompok",
     "membuktikan bahwa mortalitas kedua kelompok setara"),
    ("rujukan_antarkalimat",
     "Sebanyak 20 pasien mengalami cedera ginjal akut. Dari 20 pasien tersebut, 6 menjalani dialisis.",
     "Cedera ginjal akut terjadi pada 20 pasien. Di antara 20 pasien ini, 6 menjalani dialisis.",
     "Di antara 20 pasien ini", "Di antara 20 pasien lain"),
    ("penyebut",
     "Dari 80 pasien yang menjalani operasi, 12 mengalami komplikasi.",
     "Komplikasi ditemukan pada 12 dari 80 pasien yang menjalani operasi.",
     "dari 80 pasien yang menjalani operasi", "dari 80 pasien pada daftar tunggu operasi"),
    ("tambahan_klaim",
     "Lama rawat di rumah sakit dicatat untuk setiap pasien.",
     "Peneliti mencatat durasi perawatan setiap pasien di rumah sakit.",
     "di rumah sakit.", "di rumah sakit dan mengonfirmasi tidak ada kematian."),
]


class PairChecks(unittest.TestCase):
    def test_synthetic_controls_and_contrasts(self):
        for name, original, draft, old, new in CASES:
            with self.subTest(case=name):
                self.assertEqual(draft.count(old), 1)
                self.assertIsNone(check_pair(original, draft))
                altered = draft.replace(old, new)
                self.assertIsNotNone(check_pair(original, altered))
                self.assertIsNotNone(check_pair(altered, original))

    def test_preserve_content_and_bindings(self):
        for before, after in [
            ("Berat badan 10 kg.", "Berat badan 10 g."),
            ("Dosis 0,1 µg/kg/menit.", "Dosis 0,1 mg/kg/menit."),
            ("Dosis 10 mg.", "Dosis 10 Mg."),
            ("Perubahan −2,5 mmHg.", "Perubahan 2,5 mmHg."),
            ("Uji p<0,05.", "Uji p>0,05."),
            ("Uji p≤0,05.", "Uji p<0,05."),
            ("Ika menilai respons, sedangkan Budi mencatat waktu.",
             "Respons dinilai oleh Budi dan waktu dicatat oleh Ika."),
            ("Nyeri pada 7 pasien dan demam pada 4 pasien.",
             "Demam pada 7 pasien dan nyeri pada 4 pasien."),
            ("Perawat tidak demam tetapi batuk.", "Perawat demam tetapi tidak batuk."),
            ("Kadar ureum menurun sedangkan kadar kalium meningkat.",
             "Kadar kalium menurun sedangkan kadar ureum meningkat."),
            ("Nilai p < 0,05.", "Nilai p > 0,05."),
            ("Waktu 2–4 jam.", "Waktu 2 dan 4 jam."),
            ("Batas ≥5 hari.", "Batas >5 hari."),
            ("Pengamatan selama 4 jam.", "Pengamatan selama 4 jam pada 12 pasien."),
            ("Kelompok A 15%, kelompok B 25%.", "Kelompok B 15%, kelompok A 25%."),
            ("Pasien A mendapat 2 mg.", "Pasien A mendapat 2 mg [8]."),
            ("Nyeri [1] dan mual [2].", "Mual [1] dan nyeri [2]."),
            ("Nyeri [1]. Mual.", "Nyeri. Mual [1]."),
            ("OR 1,5 dan RR 2,1.", "RR 1,5 dan OR 2,1."),
            ("Dosis insulin 5 unit.", "Dosis heparin 5 unit."),
            ("Pasien mengalami AKI.", "Pasien mengalami CKD."),
            ("Anita mewawancarai Budi.", "Budi mewawancarai Anita."),
            ("Dokter memeriksa perawat.", "Perawat memeriksa dokter."),
            ("Dokter memeriksa perawat.", "Dokter diperiksa oleh perawat."),
            ("Sebagian pasien membaik.", "Semua pasien membaik."),
            ("Infeksi dapat meningkatkan risiko.", "Infeksi meningkatkan risiko."),
            ("Kadar ureum turun.", "Kadar ureum tidak turun."),
            ("Tidak ada nyeri. Ada demam.", "Ada nyeri. Tidak ada demam."),
            ("Pasien mengeluh mual.", "Pasien mengeluh mual dan nyeri."),
            ("Temuan membaik.", "Temuan membaik. Pasien pulang."),
        ]:
            with self.subTest(before=before):
                self.assertIsNotNone(check_pair(before, after))
                self.assertIsNotNone(check_pair(after, before))

    def test_parallel_clauses_allow_voice_change_without_swapping_actors(self):
        self.assertIsNone(check_pair("Dokter memeriksa perawat.", "Perawat diperiksa oleh dokter."))
        reference = "Ika menilai respons, sedangkan Budi mencatat waktu."
        equivalent = "Respons dinilai oleh Ika dan waktu dicatat oleh Budi."
        self.assertIsNone(check_pair(reference, equivalent))
        self.assertIsNone(check_pair(equivalent, reference))

    def test_small_edits_copy_review_and_incomplete(self):
        from recast.pair_checks import assess_pair
        text = "Kadar laktat serum diukur saat pasien masuk ICU dan 6 jam setelah pengukuran pertama."
        edit = assess_pair(text, text.replace("saat", "pada saat"))
        self.assertEqual(edit.status, "accept")
        self.assertGreater(edit.chrf, 90)
        self.assertEqual(assess_pair(text, text).status, "review")
        self.assertEqual(assess_pair(text, text, approved_copy=True).status, "accept")
        self.assertEqual(assess_pair(text, "", approved_copy=True).status, "incomplete")
        self.assertEqual(assess_pair(text, text[:32] + "...").status, "incomplete")
        self.assertEqual(assess_pair(text, text.replace("6", "5"), approved_copy=True).status, "reject")
        self.assertIsNone(check_pair("Dosis 1,5 mg dan kadar 10 %.", "Dosis 1.5 mg dan kadar 10%."))
