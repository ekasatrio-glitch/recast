"""Contrast tests for the composition layer. No new confirmation data."""
import unittest

from recast.indonesian_composition import align
from tools.p2_claims import optimistic
from tools.p2_composed import screen


class CompositionTests(unittest.TestCase):
    def contrast(self,a,b,*changes):
        for x,y in ((a,b),(b,a)):
            with self.subTest(x=x,y=y):
                self.assertIsNotNone(align(x,y))
                self.assertTrue(screen(x,y,optimistic)["accept"])
        for c in changes:
            for x,y in ((a,c),(c,a),(b,c),(c,b)):
                with self.subTest(x=x,y=y):
                    self.assertFalse(screen(x,y,optimistic)["accept"])

    def test_compound(self):
        a="Asisten mendengarkan dosen. Petugas mengukur lebar kain."
        b="Pengukuran lebar kain dilakukan oleh petugas, sedangkan dosen didengarkan asisten."
        self.contrast(a,b,b.replace("dosen didengarkan asisten","asisten didengarkan dosen"),
                      b.replace("lebar","panjang"),b.replace("dosen","peserta"),b+" Asisten berangkat.")
        def swapped(x,y):
            out=optimistic(x,y)
            if x==a:
                for i,v in enumerate(out[0].values(),1):
                    v["evidence_id"]=f"P{i}"
            return out
        self.assertFalse(screen(a,b,swapped)["accept"])

    def test_scope(self):
        a="Staf boleh menyalin daftar saat pameran."
        b="Saat pameran, staf diizinkan menyalin daftar."
        self.contrast(a,b,*(b.replace("diizinkan",m) for m in ("diwajibkan","harus","dilarang","tidak","belum")),
                      b.replace("Saat","Setelah"),b.replace("staf","pengunjung"))
        for verdict in ("changed","uncertain"):
            def disagree(x,y):
                v=optimistic(x,y)
                if x==b:
                    v[0]["H1"]["verdict"]=verdict
                return v
            self.assertFalse(screen(a,b,disagree)["accept"])
        self.assertFalse(screen(a,b,lambda *_:[])["accept"])

    def test_appointment(self):
        a="Tim juri menunjuk kurator sebagai ketua panitia."
        b="Kurator ditunjuk sebagai ketua panitia oleh tim juri."
        self.contrast(a,b,b.replace("ketua","anggota"),"Tim juri ditunjuk sebagai ketua panitia oleh kurator.")

    def test_measurements(self):
        a="Rerata usia mencapai 31 tahun [1]. Rerata masa kerja mencapai 9 tahun [2]."
        b="Rata-rata masa kerja mencapai 9 tahun [2]. Rata-rata usia mencapai 31 tahun [1]."
        self.contrast(a,b,b.replace("Rata-rata","Median",1),b.replace("[1]","[2]"),
                      b.replace("[1]","[3]"),b.replace("9 tahun","9 bulan"),
                      b.replace("[2]","@").replace("[1]","[2]").replace("@","[1]"))
        self.assertIsNone(align(a,b+" Rata-rata usia mencapai 31 tahun [1]."))

    def test_limit(self):
        a="Lebar minimum papan adalah 81 sentimeter."
        b="Papan memiliki lebar sekurang-kurangnya 81 sentimeter."
        self.contrast(a,b,*(b.replace("sekurang-kurangnya",m) for m in ("lebih dari","maksimum","kurang dari")),
                      b.replace("81","82"),b.replace("sentimeter","meter"))

    def test_rate(self):
        a="Sebanyak 48 berkas diperiksa. Dua belas di antaranya tidak lengkap."
        b="Dari 48 berkas yang diperiksa, 25% tidak lengkap."
        self.contrast(a,b,b.replace("25%","26%"),b.replace("48","24"),b.replace("tidak ",""),
                      b.replace("25%","25% atau 11 berkas"))
        self.assertIsNone(align(a,b.replace("25%","25% atau 12 surat")))

    def test_nested(self):
        a="Ada kalimat asing. Sebanyak 96 surat dikirim. Tim menerima 48 tanggapan. Dari tanggapan itu, 12 tidak valid."
        b="Setengah dari 96 surat yang dikirim mendapat tanggapan. Dari 48 tanggapan yang diterima tim, 25% atau 12 tanggapan tidak valid."
        self.assertIsNone(align(a,b))
        self.contrast(a.split(". ",1)[1],b,b.replace("25%","12,5%"),b.replace("tim","juri"),
                      b.replace("48","96"),b.replace("12 tanggapan","24 tanggapan"))

    def test_clock(self):
        a="Diskusi berakhir pukul 09.49. Evaluasi dimulai 25 menit kemudian."
        b="Setelah diskusi selesai pukul 09.49, evaluasi dimulai pukul 10.14."
        self.contrast(a,b,b.replace("10.14","10.24"),b.replace("Setelah","Sebelum"),
                      b.replace("10.14","09.14"))
        self.assertIsNone(align(a.replace("09.49","23.49"),b.replace("09.49","23.49").replace("10.14","00.14")))

    def test_modality(self):
        a="Peneliti tidak menguji apakah suhu menyebabkan perubahan warna."
        b="Apakah suhu menyebabkan perubahan warna tidak diuji oleh peneliti."
        self.contrast(a,b,b.replace("tidak diuji","dibuktikan"),b.replace("tidak ",""),
                      b.replace("suhu","tekanan"))
        a="Direktur menugaskan petugas untuk memeriksa panel. Petugas belum memulai pemeriksaan."
        b="Petugas mendapat tugas dari direktur untuk memeriksa panel, tetapi pemeriksaan itu belum dimulai oleh petugas."
        self.contrast(a,b,b.replace("belum","sudah"),b.replace("belum dimulai","telah diselesaikan"))

    def test_intervals(self):
        a="Suhu ruangan diperbarui setiap empat jam."
        b="Pembaruan suhu ruangan dilakukan tiap empat jam."
        self.contrast(a,b,b.replace("tiap empat jam","empat kali setiap jam"),b.replace("jam","hari"))
