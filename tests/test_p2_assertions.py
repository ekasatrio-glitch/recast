"""Development-only property tests on independent vocabulary, with hostile support."""
import unittest

from recast.indonesian_assertions import align_assertions
from tools.p2_assertions import screen
from tools.p2_claims import optimistic


class AssertionTests(unittest.TestCase):
    def contrast(self,a,b,*faults):
        for x,y in ((a,b),(b,a)):
            with self.subTest(pair=(x,y)):
                proof=align_assertions(x,y)
                self.assertIsNotNone(proof)
                for text,side in ((x,proof.left),(y,proof.right)):
                    for fact in side:
                        self.assertTrue(0<=fact.start<fact.end<=len(text))
                        self.assertTrue(all(c in text[fact.start:fact.end] for c in fact.citation))
                self.assertTrue(screen(x,y,optimistic)["accept"])
        for z in faults:
            for x,y in ((a,z),(z,a),(b,z),(z,b)):
                with self.subTest(change=(x,y)):
                    self.assertIsNone(align_assertions(x,y))
                    self.assertFalse(screen(x,y,optimistic)["accept"])

    def test_transfer_direction_and_completion(self):
        a="Panitia menyerahkan kartu peserta kepada pelamar."
        b="Pelamar menerima kartu peserta dari panitia."
        self.contrast(a,b,"Panitia menerima kartu peserta dari pelamar.",b.replace("menerima","akan menerima"),
                      b.replace("kartu peserta","kartu identitas"),b.replace("panitia","peneliti"))
        self.assertIsNone(align_assertions(a.replace("menyerahkan","akan menyerahkan"),b.replace("menerima","akan menerima")))

    def test_reporting_channel(self):
        a="Sekretaris menyerahkan laporan tahunan kepada direktur. Penyerahan dilakukan melalui portal internal."
        b="Portal internal digunakan untuk menyampaikan laporan tahunan dari sekretaris kepada direktur."
        self.contrast(a,b,b.replace("portal internal","surat").replace("Portal internal","Surat"),
                      b.replace("dari sekretaris kepada direktur","dari direktur kepada sekretaris"),
                      b.replace("laporan tahunan","laporan awal"))

    def test_partial_negation_never_changes_to_total(self):
        a="Daftar inventaris tidak mencakup semua barang yang diminta."
        b="Tidak semua barang yang diminta tercantum dalam daftar inventaris."
        self.contrast(a,b,b.replace("Tidak semua","Semua"),b.replace("Tidak semua","Tidak ada"),
                      b.replace("yang diminta ",""),b.replace("inventaris","belanja"))

    def test_scope_remains_on_one_action(self):
        a="Selama enam bulan, teknisi mencatat suhu mesin setiap dua hari."
        b="Teknisi mencatat suhu mesin tiap dua hari selama enam bulan."
        self.contrast(a,b,b.replace("dua","tiga"),b.replace("enam","tujuh"),
                      b.replace("hari","jam"),b.replace("mencatat","mengukur"))
        self.assertIsNone(align_assertions(a,a.replace("enam","dua")))

    def test_separate_rates_and_references(self):
        a="Biaya pengiriman meningkat 14% [8]. Waktu tunggu turun 32% [4]."
        b="Waktu tunggu menurun 32% [4] dan biaya pengiriman naik 14% [8]."
        self.contrast(a,b,b.replace("[4]","[8]").replace("14% [8]","14% [4]"),
                      b.replace("menurun","naik"),b.replace("32%","14%").replace("naik 14%","naik 32%"),
                      b.replace("naik","naik hingga"),b.replace(" [4]",""))

    def test_duration_measurement(self):
        a="Pemeriksaan rata-rata membutuhkan lima menit [12]. Pencetakan membutuhkan tiga menit [7]."
        b="Pencetakan membutuhkan tiga menit [7], sedangkan rerata waktu pemeriksaan adalah lima menit [12]."
        self.contrast(a,b,b.replace("rerata","median"),b.replace("lima menit","lima jam"),
                      b.replace("[12]","[7]"),b.replace("tiga","empat"))

    def test_restricted_denominator_and_qualification(self):
        a="Sebanyak 65 peserta mengikuti lokakarya daring. Di antara mereka, 13 mengisi formulir evaluasi."
        b="Dari 65 peserta yang mengikuti lokakarya daring, 13 mengisi formulir evaluasi."
        self.contrast(a,b,b.replace("65","64"),b.replace("13","15"),b.replace("daring","luring"),
                      b.replace("mengisi","belum mengisi"),b.replace("peserta","mahasiswa"))

    def test_embedded_description_is_bound_to_item(self):
        a="Penulis menyerahkan naskah kepada editor. Naskah tersebut memuat tabel dan grafik."
        b="Naskah yang memuat tabel dan grafik diserahkan oleh penulis kepada editor."
        # Only explicit document heads licensed by the reader can take a relative clause.
        self.assertIsNone(align_assertions(a,b))
        a=a.replace("naskah","laporan").replace("Naskah","Laporan")
        b=b.replace("Naskah","Laporan")
        self.contrast(a,b,b.replace("dan grafik ",""),b.replace("editor","asisten"),
                      b.replace("penulis kepada editor","editor kepada penulis"))

    def test_two_proportions_require_own_anchors_and_references(self):
        a="Dalam diskusi kelas, 9 dari 21 siswa berpartisipasi aktif [6]. Dalam lokakarya, 15 dari 20 siswa berpartisipasi aktif [9]."
        b="Partisipasi aktif tercatat pada 15 dari 20 siswa dalam lokakarya [9] dan pada 9 dari 21 siswa dalam diskusi kelas [6]."
        self.contrast(a,b,b.replace("20 siswa","21 siswa"),b.replace("aktif","pasif"),
                      b.replace("lokakarya","kuliah"),b.replace("[9]","[6]").replace("kelas [6]","kelas [9]"))
        def wrong(p,h):
            v=optimistic(p,h)
            if p==a:
                for item in v[0].values():
                    item["evidence_id"]="P1"
            return v
        self.assertFalse(screen(a,b,wrong)["accept"])

    def test_no_acceptance_without_authorization_from_both_model_directions(self):
        a="Bendahara menyerahkan dokumen pajak kepada pengurus."
        b="Pengurus menerima dokumen pajak dari bendahara."
        def unsure(p,h):
            v=optimistic(p,h)
            if p==b:
                v[0]["H1"]["verdict"]="uncertain"
            return v
        self.assertFalse(screen(a,b,unsure)["accept"])
        self.assertFalse(screen(a,b,lambda *_:[])["accept"])
        self.assertFalse(screen(a,a,optimistic)["accept"])
        self.assertIsNone(align_assertions(a,b+" Selesai."))
        self.assertIsNone(align_assertions("X"*901,b))

if __name__=="__main__":
    unittest.main()
