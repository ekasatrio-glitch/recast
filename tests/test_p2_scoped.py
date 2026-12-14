"""Regression targets and minimal counterexamples independent of the new L4 batch."""
import json
import unittest
from pathlib import Path

from recast.indonesian_predicates import align
from tools.p2_claims import optimistic
from tools.p2_scoped import screen, infer


class ScopeTests(unittest.TestCase):
    def contrast(self, a, b, *changed):
        for x,y in ((a,b),(b,a)):
            with self.subTest(pair=(x,y)):
                self.assertTrue(screen(x,y,optimistic)["accept"])
        for c in changed:
            for x,y in ((a,c),(c,a),(b,c),(c,b)):
                with self.subTest(pair=(x,y)):
                    self.assertFalse(screen(x,y,optimistic)["accept"])

    def test_request_cannot_be_performed_or_reassigned(self):
        a = "Dokter meminta perawat mencatat suhu tubuh."
        b = "Perawat diminta oleh dokter untuk mencatat suhu tubuh."
        self.contrast(a,b,"Dokter diminta oleh perawat untuk mencatat suhu tubuh.",
                      "Perawat mencatat suhu tubuh.", "Perawat diminta untuk mencatat suhu tubuh.",
                      b.replace("suhu tubuh","denyut nadi"), b.replace("diminta","ditugaskan"),
                      b.replace("diminta","tidak diminta"), b.replace("untuk","untuk tidak"))

    def test_different_agent_and_recipient(self):
        a = "Petugas menyerahkan berkas kepada peneliti. Peneliti memeriksa berkas itu dengan teliti."
        b = "Berkas yang diserahkan petugas kepada peneliti diperiksa dengan teliti oleh peneliti."
        self.contrast(a,b,b.replace("oleh peneliti","oleh petugas"),
                      b.replace("kepada peneliti","kepada staf"), b.replace("dengan teliti ",""),
                      b.replace("diperiksa","belum diperiksa"))

    def test_scope_of_two_negatives(self):
        a = "Pengelola melarang petugas mengirim berkas. Ia tidak menjamin berkas itu bisa diperbaiki."
        b = "Petugas tidak diizinkan mengirim berkas oleh pengelola yang juga tidak menjamin berkas itu dapat diperbaiki."
        self.contrast(a,b,b.replace("tidak ","",1),b.replace("tidak menjamin","menjamin"),
                      b.replace("tidak diizinkan","belum diizinkan"), b.replace("pengelola","penerima"))

    def test_no_backfill_from_other_claim(self):
        a = "Analis meminta asisten memeriksa berkas. Petugas menelaah laporan."
        b = "Asisten diminta analis untuk memeriksa berkas. Laporan ditelaah petugas."
        self.contrast(a,b,b.replace("Asisten diminta analis","Analis diminta asisten"))
        def swap(p,h):
            raw = optimistic(p,h)
            if p == a:
                raw[0]["H1"]["evidence_id"] = "P2"
                raw[0]["H2"]["evidence_id"] = "P1"
            return raw
        self.assertFalse(screen(a,b,swap)["accept"])

    def test_calculated_denominator(self):
        a = "Analis meninjau 9 berkas. Tujuh berkas berisi data awal dan dua berkas lainnya memuat hasil survei."
        b = "Dari sembilan berkas yang ditinjau analis, dua memuat hasil survei dan tujuh sisanya berisi data awal."
        self.contrast(a,b,b.replace("sembilan","delapan"),b.replace("dua","tujuh").replace("tujuh sisanya","dua sisanya"),
                      b.replace("data awal","data akhir"),b.replace("analis","dokter"),
                      b.replace("tujuh","enam"),b.replace("sisanya","kelompok lain"))
        self.assertEqual(align(a,b).family,"calculated")

    def test_same_total_does_not_make_groups_exclusive(self):
        a = ("Sebanyak 15 pasien memberi masukan tentang ruang tunggu. "
             "Sebanyak 11 pasien mengeluhkan suhu dan 8 pasien mengeluhkan pencahayaan.")
        b = ("Keluhan tentang suhu disampaikan oleh 11 dari 15 pasien yang memberi masukan mengenai ruang tunggu. "
             "Di antara 15 pasien itu, 8 mengeluhkan pencahayaan.")
        self.contrast(a,b,b.replace("antara 15","antara 11"), b.replace("8 mengeluhkan","4 mengeluhkan"),
                      b.replace("11 dari","8 dari").replace("8 mengeluhkan","11 mengeluhkan"),
                      b.replace("15 pasien itu","15 staf itu"))

    def test_claim_owns_reference(self):
        a = "Pusat studi dibuka pada Juni [7]. Setelah pembukaan, kunjungan meningkat [3]."
        b = "Kunjungan meningkat [3] setelah pusat studi dibuka pada Juni [7]."
        self.contrast(a,b,b.replace("[3]","[9]"),b.replace("[3]","[7]"),
                      b.replace("[3] setelah","[7] setelah").replace("Juni [7]","Juni [3]"),
                      b.replace("setelah","sebelum"),b.replace("setelah","karena"))

    def test_same_reference_is_local_to_the_methods(self):
        a = "Dosen membimbing peserta melalui diskusi [6]. Dosen juga menggunakan video untuk membimbing peserta [6]."
        b = "Peserta dibimbing oleh dosen melalui diskusi dan dengan bantuan video [6]."
        self.contrast(a,b,b.replace("[6]","[8]"), b.replace("melalui diskusi dan ",""),
                      a.replace("video","rekaman").replace("[6]. Dosen","[8]. Dosen"),
                      a.replace("Dosen juga","Penguji juga"),a.replace("[6]","[9]",1))

    def test_evidence_and_hypothesis(self):
        a = "Pengamat meneliti pola tidur peserta. Mereka tidak menguji hipotesis bahwa jadwal kerja menyebabkan pola itu."
        b = "Penelitian tentang pola tidur peserta dilakukan oleh pengamat tanpa menguji hipotesis bahwa pola itu disebabkan oleh jadwal kerja."
        self.contrast(a,b,b.replace("tanpa","dengan"), b.replace("menguji","membuktikan"),
                      b.replace("pola itu disebabkan oleh jadwal kerja","jadwal kerja disebabkan oleh pola itu"),
                      b.replace("dilakukan","tidak dilakukan"),b.replace("pengamat","penulis"))

    def test_observation_never_proves_causality(self):
        a = ("Jumlah kunjungan naik setelah gedung dibuka. "
             "Tim audit tidak menguji apakah pembukaan gedung menyebabkan kenaikan itu.")
        b = ("Setelah pembukaan gedung, jumlah kunjungan meningkat. Hubungan sebab akibat antara "
             "pembukaan gedung dan peningkatan jumlah kunjungan tidak diuji oleh tim audit.")
        self.contrast(a,b,b.replace("tidak diuji","dibuktikan"),b.replace("tidak diuji","tidak diteliti"),
                      b.replace("tim audit","tim riset"),b.replace("Setelah","Akibat"),
                      b.replace("peningkatan","penurunan"),b.replace("tidak diuji","belum diuji"))

    def test_medicine(self):
        a = "Pada kelompok A, rata-rata usia pasien adalah 54 tahun [5]."
        b = "Rerata usia pasien sebesar 54 tahun pada kelompok A [5]."
        self.contrast(a,b,b.replace("Rerata","Median"),b.replace("54","45"),b.replace("kelompok A","kelompok B"),
                      b.replace("tahun","bulan"),b.replace("[5]","[6]"))
        a = "Dari 80 responden, 24 mengalami gejala."
        b = "Sebanyak 24 dari 80 responden mengalami gejala."
        self.contrast(a,b,b.replace("80","81"),b.replace("mengalami","tidak mengalami"))
        self.contrast("Dua petugas melakukan pemeriksaan sampel.", "Sampel diperiksa oleh dua petugas.",
                      "Dua sampel diperiksa oleh petugas.", "Sampel belum diperiksa oleh dua petugas.")

    def test_association_is_not_cause(self):
        a = "Tidak ada hubungan antara durasi tidur dan konsentrasi."
        b = "Durasi tidur tidak berhubungan dengan konsentrasi."
        self.contrast(a,b,b.replace("tidak ",""),b.replace("tidak berhubungan dengan","menyebabkan"),
                      b.replace("tidak berhubungan dengan","belum terbukti berhubungan dengan"))

    def test_time_window(self):
        a = "Studi berlangsung tiga bulan. Selama dua minggu pertama, perawat memeriksa tekanan darah setiap hari dan menelaah catatan pasien setiap pagi."
        b = "Dalam dua minggu pertama dari studi tiga bulan, perawat setiap pagi meninjau catatan pasien dan setiap hari memeriksa tekanan darah."
        self.contrast(a,b,b.replace("pertama","terakhir"),b.replace("setiap hari","setiap minggu"),
                      b.replace("setiap pagi","setiap malam"), b.replace("tiga bulan","tiga minggu"),
                      b.replace("meninjau","menulis"), b.replace("perawat","peneliti"))

    def test_safeguards(self):
        a = "Petugas membantu peserta mencari dokumen."
        b = "Peserta dibantu petugas mencari dokumen."
        for verdict in ("changed","uncertain"):
            def judge(p,h):
                v = optimistic(p,h)
                if p==b:
                    v[0]["H1"]["verdict"] = verdict
                return v
            self.assertFalse(screen(a,b,judge)["accept"])
        self.assertFalse(screen(a,b,lambda *_:[])["accept"])
        self.assertFalse(screen(a,a,optimistic)["accept"])
        self.assertFalse(screen(a,b+" Data hilang.",optimistic)["accept"])
        self.assertIsNone(align("A"*1201,b))
        with self.assertRaises(ValueError):
            infer(a,b,None,style="lain")

    def test_round11_triplets(self):
        path = Path(__file__).with_name("fixtures")/"p2_independent60.jsonl"
        for row in map(json.loads,path.read_text().splitlines()):
            a,b,c = (row[k] for k in ("source","equivalent","changed"))
            with self.subTest(case=row["id"]):
                for x,y in ((a,b),(b,a)):
                    self.assertEqual(screen(x,y,optimistic)["accept"], row["id"]!="g43")
                for x,y in ((a,c),(c,a),(b,c),(c,b)):
                    self.assertFalse(screen(x,y,optimistic)["accept"])
