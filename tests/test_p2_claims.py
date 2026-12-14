"""Counterexamples for Indonesian claim matching and distributed evidence."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import Mock

from recast.indonesian_claims import count_chain, units
from tools.p2_claims import checked, optimistic, request, resolve, screen
from tools.semantic_challenge import examples


class ClaimsTest(TestCase):
    def contrast(self, a, b, bad):
        for x, y in [(a,b), (b,a)]:
            self.assertEqual(screen(x, y, optimistic)["screen"], "accept", (x,y))
        for c in bad:
            for x, y in [(a,c), (c,a), (b,c), (c,b)]:
                self.assertNotEqual(screen(x, y, optimistic)["screen"], "accept", (x,y))

    def test_implicit_denominator_requires_unique_bound_subset(self):
        a = "Dari 92 peserta, 28 merupakan pengajar. Sebanyak 9 dari 28 pengajar tersebut hadir."
        b = "Terdapat 28 pengajar di antara 92 peserta. Dari semua pengajar itu, 9 hadir."
        self.assertEqual(count_chain(a), count_chain(b))
        self.contrast(a,b,[b.replace("semua pengajar", "semua peserta"), b.replace("9 hadir","9 tidak hadir"),
                           a.replace("9 dari 28","9 dari 92"), b.replace("9 hadir","10 hadir"),
                           b.replace("peserta.", "peserta. Ada 30 pengajar."), b.replace("28","8")])

    def test_regression_implicit_replies_and_false_agreement(self):
        row, = [e for e in examples("broad") if e["id"]=="h11"]
        self.contrast(row["source"],row["equivalent"],[row["changed"]])
        self.assertEqual(screen(row["source"],row["equivalent"],optimistic)["rule"],"reject")

    def test_compound_actions_do_not_swap_owners(self):
        a = "Analis memverifikasi berkas. Peneliti mengukur suhu. Operator menyalin laporan."
        b = "Laporan disalin oleh operator, sedangkan analis memverifikasi berkas dan suhu diukur oleh peneliti."
        self.assertEqual(len(units(b)),3)
        self.contrast(a,b,[b.replace("analis","operator").replace("oleh operator","oleh analis"),
                           b.replace("suhu diukur","suhu tidak diukur"),b.split(",")[0]+".",
                           b.replace("mengukur","menilai").replace("diukur","dinilai"),
                           b.replace("dan suhu","lalu suhu")])

    def test_nonadjacent_evidence_never_glued_into_single_quote(self):
        p = "Analis memeriksa data. Operator mencatat suhu. Dosen menguji alat."
        h = "Pemeriksaan data dan pengujian alat selesai."
        v = optimistic(p,h)[0]
        v["H1"]["evidence_id"]="P1+P3"
        answer = resolve(p,h,v)
        self.assertEqual(answer["missing"],["P2"])
        self.assertEqual([r["text"] for r in answer["checks"][0]["evidence"]],
                         ["Analis memeriksa data.","Dosen menguji alat."])
        for invalid in ("P1+P1","P3+P1","P1+P4","P2-P3","H1"):
            v["H1"]["evidence_id"]=invalid
            with self.assertRaises(ValueError):resolve(p,h,v)

    def test_only_retry_positive_missing_coverage_once(self):
        p = "Data pertama disimpan. Data kedua dikirim."
        h = "Penyimpanan data pertama dan pengiriman data kedua tercatat."
        full=optimistic(p,h)[0]
        gap=deepcopy(full)
        gap["H1"]["evidence_id"]="P1"
        complete=Mock(side_effect=[gap,full])
        replies=request(p,h,complete)
        self.assertEqual(complete.call_count,2)
        self.assertEqual(checked(p,h,replies)["initial_missing"],["P2"])
        self.assertEqual(checked(p,h,[gap,gap])["missing"],["P2"])
        changed=deepcopy(gap)
        changed["H1"]["verdict"]="changed"
        self.assertEqual(request(p,h,Mock(return_value=changed)),[changed])
        with self.assertRaises(ValueError):checked(p,h,[changed,full])
        with self.assertRaises(ValueError):checked(p,h,[full,full])
        self.assertEqual(checked(p,h,[gap,changed])["verdict"],"changed")

    def test_each_claim_gets_its_own_evidence(self):
        a = "Peneliti memeriksa jadwal. Petugas mencatat suhu."
        b = "Jadwal diperiksa oleh peneliti, sedangkan suhu dicatat oleh petugas."
        raw=optimistic(a,b)[0]
        raw["H1"]["evidence_id"], raw["H2"]["evidence_id"]="P2","P1"
        self.assertEqual(resolve(a,b,raw)["missing"],["H1","H2"])
        self.assertEqual(screen(a,b,lambda p,h: [raw] if p==a else optimistic(p,h))["screen"],"review")
        del raw["H1"]
        with self.assertRaises(ValueError):resolve(a,b,raw)

    def test_protected_sources_and_quantitative_claims(self):
        for name in ("confirmation3","transfer","broad"):
            for item in examples(name):
                for x in ("source","equivalent"):
                    for a,b in ((x,"changed"),("changed",x)):
                        self.assertNotEqual(screen(item[a],item[b],optimistic)["screen"],"accept",item["id"])

    def test_subject_ellipsis_and_scope(self):
        a = "Arsiparis menyalin daftar. Arsiparis memeriksa tanda tangan."
        b = "Arsiparis memeriksa tanda tangan dan menyalin daftar."
        self.contrast(a, b, [b.replace("dan", "atau"), b.replace("dan", "dan tidak"),
                             b.replace("dan", "dan kurir"), b.replace("menyalin", "menghapus")])

    def test_citation_and_count_notation(self):
        self.assertEqual(len(units("Survei Taman dkk. [6] mencatat hal ini. Data diperiksa.")),2)
        a,b = "Tujuh pasien datang.","7 pasien datang."
        self.assertFalse(resolve(a,b,optimistic(a,b)[0])["missing"])
        self.assertTrue(resolve("Enam pasien datang.",b,optimistic(a,b)[0])["missing"])

    def test_chain_requires_defining_sentence(self):
        p = "Terdapat 25 pengajar di antara 99 peserta. Dari semua pengajar itu, 12 hadir."
        h = "Dari 99 peserta, 25 adalah pengajar. Dari pengajar itu, 12 hadir."
        reply = optimistic(p, h)[0]
        reply["H2"]["evidence_id"] = "P2"
        self.assertEqual(resolve(p,h,reply)["missing"],["H2"])
