import unittest

from recast.indonesian_voice import compare, parse
from tools import p2_claims, p2_direction, p2_routed


def supported(instruction, data, schema):
    return {k:{"verdict":"SESUAI", "explanation":"Semua klaim didukung.",
               "evidence_id":"+".join(data["premise"])} for k in data["claims"]}


class VoiceBinding(unittest.TestCase):
    def contrast(self,a,b,*variants):
        for x,y in ((a,b),(b,a)):
            with self.subTest(pair=(x,y)):
                self.assertTrue(p2_routed.screen(x,y,p2_claims.optimistic)["accept"])
        for c in variants:
            for x,y in ((a,c),(c,a),(b,c),(c,b)):
                with self.subTest(pair=(x,y)):
                    self.assertFalse(p2_routed.screen(x,y,p2_claims.optimistic)["accept"])

    def test_roles_and_recipient(self):
        self.contrast("Teknisi menyerahkan kartu kepada mandor.",
                      "Kartu diserahkan oleh teknisi kepada mandor.",
                      "Kartu diserahkan oleh mandor kepada teknisi.",
                      "Kartu diserahkan oleh teknisi kepada pemilik.")
        self.contrast("Fotografer merekam musisi.","Musisi direkam fotografer.",
                      "Fotografer direkam musisi.","Musisi mungkin direkam fotografer.")

    def test_number_polarity_and_time(self):
        self.contrast("Pada hari Senin, perajin belum mengecat 14 topeng.",
                      "14 topeng belum dicat oleh perajin pada hari Senin.",
                      "14 topeng telah dicat oleh perajin pada hari Senin.",
                      "14 topeng belum dicat oleh perajin pada hari Rabu.",
                      "41 topeng belum dicat oleh perajin pada hari Senin.")

    def test_independent_facts(self):
        self.contrast("Editor menyunting artikel [14]. Desainer menggambar sampul [11].",
                      "Sampul digambar oleh desainer [11]. Artikel disunting oleh editor [14].",
                      "Sampul digambar oleh desainer [14]. Artikel disunting oleh editor [11].",
                      "Sampul digambar oleh desainer. Artikel disunting oleh editor [14].",
                      "Sampul digambar oleh editor [11]. Artikel disunting oleh desainer [14].")
        self.contrast("Jumlah penjualan naik [2]. Biaya turun [4].",
                      "Biaya menurun [4], sedangkan jumlah penjualan meningkat [2].",
                      "Biaya menurun [2], sedangkan jumlah penjualan meningkat [4].")

    def test_compound_markers(self):
        self.contrast("Seniman menandai sketsa [1, 3].","Sketsa ditandai oleh seniman [1, 3].",
                      "Sketsa ditandai oleh seniman [1, 4].","Sketsa ditandai oleh seniman [1].")
        self.contrast("Arsiparis menandai bundel (Kumala, 2022).",
                      "Bundel ditandai oleh arsiparis (Kumala, 2022).",
                      "Bundel ditandai oleh arsiparis (Kumala, 2023).")

    def test_joint_reference(self):
        self.contrast("Pengamat meneliti awan [7] dan kabut [3].",
                      "Kabut [3] serta awan [7] diteliti oleh pengamat.",
                      "Kabut [7] serta awan [3] diteliti oleh pengamat.")

    def test_no_unowned_context(self):
        for t in ("Penyusun membaca buku dan menyunting teks [1].",
                  "Awan dicatat berdasarkan keterangan warga.",
                  "Lagu yang dinilai oleh juri direkam penyiar.",
                  "Ketua hanya mewakili anggota.",
                  "Panitia menilai peserta. Panitia menilai peserta."):
            self.assertFalse(parse(t),t)

    def test_per_clause_evidence(self):
        a="Agen memeriksa nota. Pemasok mengukur kain."
        b="Kain diukur oleh pemasok, sedangkan nota diperiksa oleh agen."
        def swapped(p,h):
            records=p2_claims.optimistic(p,h)
            if p==a:
                for i,claim in enumerate(records[0].values(),1):
                    claim["evidence_id"]="P"+str(i)
            return records
        self.assertTrue(compare(a,b)["match"])
        self.assertFalse(p2_routed.screen(a,b,swapped)["accept"])

    def test_no_bypass(self):
        a,b="Kurator menata galeri.","Galeri ditata oleh kurator."
        for verdict in ("RAGU","KONFLIK","anonim"):
            def model(*args):
                data=supported(*args)
                data["H1"]["verdict"]=verdict
                return data
            self.assertFalse(p2_routed.infer(a,b,lambda alias:model)["accept"])

    def test_alias_selected_once(self):
        for style,expected in (("ringan",p2_routed.DEFAULT),("luas",p2_routed.DEFAULT),
                               ("bebas",p2_routed.FREE)):
            history=[]
            row=p2_routed.infer("Kurator menata galeri.","Galeri ditata oleh kurator.",
                                lambda alias:history.append(alias) or supported,style=style)
            self.assertTrue(row["accept"])
            self.assertEqual(history,[expected])
        with self.assertRaises(ValueError):
            p2_routed.infer("a","b",lambda _:supported,style="auto")

    def test_retry_and_markers(self):
        a="Agen memeriksa nota [1]. Pemasok mengukur kain [2]."
        b="Nota diperiksa oleh agen [1]. Kain diukur oleh pemasok [2]."
        def incomplete(i,d,s):
            self.assertEqual(d["sitasi"]["P2"],["[2]"])
            data=supported(i,d,s)
            if "audit" not in d:
                data["H2"]["evidence_id"]=data["H1"]["evidence_id"]="P1"
            return data
        replies=p2_direction.request(a,b,incomplete)
        self.assertEqual(len(replies),2)
        self.assertFalse(p2_direction.checked(a,b,replies)["missing"])
