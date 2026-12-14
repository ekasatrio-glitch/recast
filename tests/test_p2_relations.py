"""Contrasts use texts independent of the measured sets."""
import unittest

from recast.indonesian_relations import align
from tools.p2_claims import optimistic
from tools.p2_relations import screen


class TestRelations(unittest.TestCase):
    def contrast(self,a,b,*changed):
        self.assertIsNotNone(align(a,b))
        for x,y in ((a,b),(b,a)):
            with self.subTest(x=x,y=y):
                self.assertTrue(screen(x,y,optimistic)["accept"])
        for c in changed:
            for x,y in ((a,c),(c,a),(b,c),(c,b)):
                with self.subTest(x=x,y=y):
                    self.assertIsNone(align(x,y))
                    self.assertFalse(screen(x,y,optimistic)["accept"])

    def test_scope(self):
        self.contrast("Semua penyelam membawa senter. Tidak ada penyelam yang membawa jaring.",
                      "Senter dibawa oleh setiap penyelam, sedangkan jaring tidak dibawa oleh seorang penyelam pun.",
                      "Senter dibawa oleh setiap penyelam, sedangkan jaring tidak dibawa oleh setiap penyelam.",
                      "Tidak ada penyelam yang membawa senter. Semua penyelam membawa jaring.")

    def test_affix(self):
        self.contrast("Sebelum apel, koordinator belum pernah menyewa tenda.",
                      "Tenda belum pernah disewa oleh koordinator sebelum apel.",
                      "Tenda belum pernah disewakan oleh koordinator sebelum apel.",
                      "Tenda belum pernah disewa oleh koordinator setelah apel.")

    def test_finding(self):
        self.contrast("Audit sektor utara menemukan selisih harga [310]. Audit sektor selatan menemukan selisih jumlah [311].",
                      "Selisih jumlah terungkap dalam audit sektor selatan [311], sedangkan selisih harga merupakan temuan audit sektor utara [310].",
                      "Selisih jumlah terungkap dalam audit sektor utara [311], sedangkan selisih harga merupakan temuan audit sektor selatan [310].",
                      "Selisih jumlah terungkap dalam audit sektor selatan [310], sedangkan selisih harga merupakan temuan audit sektor utara [311].")

    def test_subgroup(self):
        self.contrast("Sebanyak 305 pohon diteliti. Sebanyak 110 di antaranya menghasilkan apel. Dari 110 pohon apel itu, 36 memiliki tunas.",
                      "Dari 305 pohon yang diteliti, 110 menghasilkan apel dan 36 di antaranya memiliki tunas.",
                      "Dari 305 pohon yang diteliti, 110 menghasilkan apel dan 36 dari 305 pohon memiliki tunas.",
                      "Dari 305 pohon yang diteliti, 110 menghasilkan apel dan 136 di antaranya memiliki tunas.")

    def test_setting(self):
        a="Dari 310 regu, 81 lolos seleksi awal. Pertandingan diadakan di Blitar. Sebanyak 32 dari 81 regu yang lolos mengikuti pertandingan."
        b="Sebanyak 81 dari 310 regu lolos seleksi awal dan 32 di antaranya mengikuti pertandingan yang diadakan di Blitar."
        self.contrast(a,b,b.replace("Blitar","Kendal"),b.replace("81 dari","82 dari"),
                      b.replace("32 di antaranya","32 dari 310 regu"))
        def wrong(x,y):
            r=optimistic(x,y)
            if x==a:
                for v in r[0].values():
                    v["evidence_id"]="P2"
            return r
        self.assertFalse(screen(a,b,wrong)["accept"])

    def test_closed_window(self):
        a="Hanya paket yang masuk setelah pembukaan kios yang ditimbang. Ada 40 paket yang masuk setelah pembukaan kios. Sebanyak 7 dari 40 paket itu berisi kain."
        b="Penimbangan terbatas pada 40 paket yang masuk setelah kios buka. Kain terdapat dalam 7 di antaranya."
        self.contrast(a,b,b.replace("setelah","sebelum"),b.replace("40","47"),b.replace("kain","batu").replace("Kain","Batu"))

    def test_percentage_points(self):
        a="Pada survei pertama, 64% murid menggunakan bus. Survei kedua mencatat 61% untuk bus yang sama."
        b="Persentase murid yang menggunakan bus turun 3 poin persentase, dari 64% pada survei pertama menjadi 61% pada survei kedua."
        self.contrast(a,b,b.replace("3 poin persentase","3 persen"),b.replace("turun","naik"),
                      b.replace("64%","63%"),b.replace("3 poin","2 poin"))

    def test_clock(self):
        a="Kereta pagi tiba pukul 06.15. Gerbang barat buka tiga puluh menit sebelum kedatangan kereta pagi."
        b="Tepat 30 menit sebelum kereta pagi tiba pukul 06.15, yaitu pukul 05.45, gerbang barat dibuka."
        self.contrast(a,b,b.replace("05.45","06.45"),b.replace("30 menit","20 menit"),
                      b.replace("barat","timur"))
        self.assertIsNone(align(a.replace("06.15","00.15"),b.replace("06.15","00.15").replace("05.45","23.45")))

    def test_repeat(self):
        a="Petugas memeriksa papan dua kali. Pemeriksaan pertama berlangsung sebelum badai. Tekanan dicatat tiap menit. Pemeriksaan kedua berlangsung setelah badai."
        b="Pemeriksaan papan oleh petugas berlangsung dua kali, sebelum dan sesudah badai. Tekanan dicatat setiap menit."
        self.contrast(a,b,b.replace("menit","jam"),b.replace("sesudah","saat"),b.replace("petugas","pengemudi"))

    def test_two_transfers(self):
        a="Roni menitipkan kotak pena kepada Sari. Diah mencatat jenis pena. Tono menerima kotak itu dari Sari."
        b="Melalui Sari, kotak pena titipan Roni sampai ke Tono. Jenis pena dicatat oleh Diah."
        self.contrast(a,b,b.replace("Tono","Sari").replace("Melalui Sari","Melalui Tono"),
                      b.replace("Tono","Roni"),b.replace("Jenis","Warna"))

    def test_delegate(self):
        a="Sekretaris menugaskan bendahara untuk mengundang peserta. Asisten hanya mencatat undangan."
        b="Atas penugasan sekretaris, peserta diundang oleh bendahara. Peran asisten terbatas pada mencatat undangan."
        self.contrast(a,b,b.replace("peserta diundang oleh bendahara","bendahara diundang oleh peserta"),
                      b.replace("terbatas pada","juga"))
