"""Other topics, reversed roles, minimal changes and missing supports."""
from unittest import TestCase

from recast.indonesian_projection import match
from tools.p2_claims import checked, optimistic
from tools.p2_projection import stress, verify_links


class ProjectionTests(TestCase):
    def check(self,a,b,*bad):
        for x,y in ((a,b),(b,a)):
            self.assertIsNotNone(match(x,y),(x,y))
            self.assertTrue(stress(x,y)["accept"],(x,y))
        for c in bad:
            for x,y in ((a,c),(c,a),(b,c),(c,b)):
                self.assertFalse(stress(x,y)["accept"],(x,y))

    def test_nonconsecutive_actor_and_subordinate_predicate(self):
        a="Analis mendata dermaga. Kurator menyusun katalog. Analis mencatat panjang perahu."
        b="Analis mencatat panjang perahu dan mendata dermaga, sedangkan kurator menyusun katalog."
        self.check(a,b,b.replace("dan mendata","dan tidak mendata"),b.replace("dan mendata","dan kurator mendata"),
                   b.replace("dan mendata","lalu mendata"),b.replace("kurator","analis"))
        links=match(a,b)
        self.assertEqual({link.left for link in links.links},{(1,),(2,),(3,)})
        raw = optimistic(a,b)[0]
        for item in raw.values():
            item["evidence_id"]="P1+P2"
        self.assertEqual(verify_links(links,checked(a,b,[raw]),"forward"),"insufficient_links")

    def test_cited_agent_and_trend(self):
        a="Volume air meningkat [31]. Luas lahan tidak berubah [32]. Harga benih meningkat [33]."
        b="Kenaikan tercatat untuk volume air [31] dan harga benih [33], sedangkan luas lahan tetap sama [32]."
        self.check(a,b,b.replace("31","34"),b.replace("31","99").replace("33","31").replace("99","33"),
                   b.replace("Kenaikan","Penurunan"),b.replace(" [31]",""))
        c="Tim inti memetakan rawa [9]. Petugas mengamati burung [5]."
        d="Burung diamati oleh petugas [5] dan rawa dipetakan oleh tim inti [9]."
        self.check(c,d,d.replace("oleh petugas","oleh tim inti"),d.replace("[5]","[9]"))

    def test_count_chain_multiword_and_conflict(self):
        a="Dari 167 pohon, 79 adalah pohon buah. Sebanyak 27 dari 79 pohon buah tersebut berbunga."
        b="Tercatat 79 pohon buah dari 167 pohon. Di antara seluruh pohon buah itu, 27 berbunga."
        self.check(a,b,b.replace("seluruh pohon buah","seluruh pohon"),b.replace("berbunga","belum berbunga"),
                   a.replace("27 dari 79","27 dari 167"),b.replace("79","17"),b.replace("pohon.","pohon. Ada 39 pohon lain."))

    def test_multistep_count_does_not_use_other_cohort(self):
        a="Sebanyak 174 ladang diamati. Sebanyak 51 di antaranya ditanami kedelai. Dari 51 ladang kedelai itu, 28 memiliki pagar."
        b="Dari 174 ladang yang diamati, 51 ditanami kedelai dan 28 di antara ladang kedelai tersebut memiliki pagar."
        self.check(a,b,b.replace("ladang kedelai","ladang jagung"),b.replace("ladang kedelai","semua ladang"),
                   b.replace("51","21"),b.replace("28","29"),b.replace("diamati","dipotret"))

    def test_distributed_mode_proof(self):
        a="Dari 280 siswa, 85 lulus ujian. Pelatihan dilakukan secara luring. Sebanyak 66 dari 85 siswa yang lulus mengikuti pelatihan."
        b="Sebanyak 85 dari 280 siswa lulus ujian dan 66 di antaranya mengikuti pelatihan yang dilakukan secara luring."
        self.check(a,b,b.replace("luring","daring"),b.replace("di antaranya","dari seluruh siswa"),
                   b.replace("66","85"),b.replace("66","65"),b.replace("pelatihan","rapat"))

    def test_percentage_points_must_be_exact_and_bound(self):
        a="Pada survei pertama, 62% responden memilih akses selatan. Survei kedua mencatat 49% untuk akses yang sama."
        b="Pilihan responden atas akses selatan turun 13 poin persentase, dari 62% pada survei pertama ke 49% pada survei kedua."
        self.check(a,b,b.replace("13","12"),b.replace("poin persentase","persen"),b.replace("turun","naik"),
                   b.replace("49%","48%"),b.replace("selatan","utara"))
        reply=optimistic(a,b)[0]
        reply["H1"]["evidence_id"]="P1"
        self.assertIsNotNone(verify_links(match(a,b),checked(a,b,[reply]),"forward"))

    def test_time_math_and_rollover(self):
        a="Kapal penumpang berangkat pukul 13.12. Penjualan kupon berakhir setengah jam sebelum keberangkatan kapal penumpang."
        b="Kupon berhenti dijual pukul 12.42, yaitu 30 menit sebelum kapal penumpang berangkat pukul 13.12."
        self.check(a,b,b.replace("12.42","12.52"),b.replace("30","20"),b.replace("sebelum","setelah"),
                   b.replace("12.42","12.72"))
        self.assertIsNone(match(a.replace("13.12","00.12"),b.replace("13.12","00.12").replace("12.42","23.42")))

    def test_denial_and_absence_of_evidence(self):
        a="Evaluasi produk masih berlangsung. Lapisan karet belum terbukti mengurangi getaran."
        b="Selama evaluasi produk yang masih berlangsung ini, kemampuan lapisan karet untuk mengurangi getaran belum terbukti."
        self.check(a,b,b.replace("belum terbukti","terbukti"),b.replace("mengurangi","meningkatkan"))
        x="Tidak ada siswa yang membawa topi merah. Semua siswa membawa topi biru."
        y="Topi biru dibawa oleh setiap siswa, sedangkan topi merah tidak dibawa seorang siswa pun."
        self.check(x,y,y.replace("biru","merah").replace("merah tidak","biru tidak"),y.replace("setiap","sebagian"))

    def test_transfer_keeps_every_named_person(self):
        a="Laras menitipkan gulungan kertas kepada Bima. Indra mencatat panjang kertas. Dian menerima gulungan itu dari Bima."
        b="Gulungan kertas titipan Laras sampai ke Dian lewat Bima. Panjangnya dicatat Indra."
        self.check(a,b,b.replace("Dian lewat Bima","Bima lewat Dian"),
                   b.replace("Panjangnya","Lebarnya"),b.replace("Indra","Dian"))

    def test_two_times_and_independent_event(self):
        a="Petugas memeriksa jembatan dua kali. Pemeriksaan pertama berlangsung sebelum festival. Beban diukur tiap hari. Pemeriksaan kedua berlangsung setelah festival."
        b="Pemeriksaan jembatan oleh petugas berlangsung dua kali, sebelum dan sesudah festival. Beban diukur setiap hari."
        self.check(a,b,b.replace("sebelum dan sesudah","sesudah dan sebelum"),
                   b.replace("hari","bulan"),b.replace("dua","tiga"),b.split(". ")[0]+".")

    def test_repeated_subset(self):
        a="Semua penguji mengukur kain sebelum pencucian. Setelah pencucian, hanya penguji senior yang kembali mengukurnya."
        b="Pengukuran kain sebelum dicuci dilakukan semua penguji, sedangkan sesudah dicuci hanya penguji senior yang mengulangi pengukuran."
        self.check(a,b,b.replace("senior","junior"),b.replace("semua","sebagian"),b.replace("dicuci","dikemas"))
