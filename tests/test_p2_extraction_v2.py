"""Synthetic controls. Never reuse answers or expected labels from H."""
from copy import deepcopy
import json
import unittest

from tools import p2_extraction_v2 as ex
from tools.p2_v2_score import score_extraction
from tools.p2_routed import DEFAULT, FREE, ROUTE
from tools.pair_data import input_hash


def event(who, verb, obj, ids=("S1",), **kw):
    return dict({k: "" for k in ex.FIELDS}, actor=who, predicate=verb, object=obj,
                evidence=list(ids), **kw)


def complete(*events):
    return dict(facts=list(events), certainty="lengkap")


def synthetic():
    cases, replies = [], {DEFAULT: {}, FREE: {}}
    for i in range(60):
        group = ("ringan", "luas", "bebas")[i//20]
        name = "Penguji " + chr(97+i//26) + chr(97+i%26)
        a = event(name, "memeriksa", "arsip")
        b = event(name, "mencatat", "biaya")
        if i % 5 == 0:  # One source segment -> two events and back.
            items = [(f"{name} memeriksa arsip dan mencatat biaya.", complete(a,b)),
                     (f"Arsip diperiksa oleh {name}. {name} mencatat biaya.",
                      complete(a,dict(b,evidence=["S2"]))),
                     (f"{name} memeriksa arsip dan belum mencatat biaya.", complete(a,dict(b,status="belum")))]
        elif i % 5 == 1:  # Multiple segments -> a single fact.
            record = dict(a, scope="hari Senin")
            items = [(f"{name} memeriksa arsip hari Senin.", complete(record)),
                     (f"Arsip diperiksa oleh {name}. Pemeriksaan itu berlangsung hari Senin.",
                      complete(dict(record, evidence=["S1", "S2"]))),
                     (f"{name} memeriksa arsip hari Rabu.", complete(dict(a, scope="hari Rabu")))]
        elif i % 5 == 2:
            item = event(name,"memeriksa","arsip",quantity="12")
            items = [(f"{name} memeriksa 12 arsip.", complete(item)),
                     (f"12 arsip diperiksa oleh {name}.", complete(dict(item,predicate="diperiksa"))),
                     (f"{name} memeriksa 21 arsip.", complete(dict(item,quantity="21")))]
        elif i % 5 == 3:
            x,y = dict(a,citation="[1]"),dict(b,citation="[2]",evidence=["S2"])
            items = [(f"{name} memeriksa arsip [1]. {name} mencatat biaya [2].",complete(x,y)),
                     (f"{name} mencatat biaya [2]. {name} memeriksa arsip [1].",
                      complete(dict(y,evidence=["S1"]),dict(x,evidence=["S2"]))),
                     (f"{name} memeriksa arsip [2]. {name} mencatat biaya [1].",
                      complete(dict(x,citation="[2]"),dict(y,citation="[1]")))]
        else:
            item = event(name,"memeriksa","teknisi")
            items = [(f"{name} memeriksa teknisi.",complete(item)),
                     (f"Teknisi diperiksa oleh {name}.",complete(item)),
                     (f"Teknisi memeriksa {name}.",complete(event("teknisi","memeriksa",name)))]
        case = dict(id=f"h{i+1:02d}", group=group)
        for field,(text,raw) in zip(("source","equivalent","changed"),items,strict=True):
            case[field] = text
            replies[ROUTE[group]][input_hash([text])] = raw
        cases.append(case)
    return cases, replies


class FactTests(unittest.TestCase):
    def test_control_matrix(self):
        data = synthetic()
        report = score_extraction(*data)
        for stats in report["by_group"].values():
            self.assertEqual(stats["invalid_reasons"], {})
            self.assertEqual((stats["complete"],stats["b_matches"],stats["c_different"],
                              stats["c_leaks"],stats["asymmetric"]),(60,20,20,0,0))
        self.assertFalse(report["automatic_release"])
        json.dumps(report, allow_nan=False)

    def test_examples_and_text_offsets(self):
        for line in ex.PROMPT.splitlines():
            if " → " not in line:
                continue
            data, reply = map(json.loads, line.split(" → "))
            text = "  ".join(data["sources"].values())
            self.assertEqual(ex.contract(text)[0], data)
            out = ex.resolve(text,reply)
            self.assertEqual(out["complete"],reply["certainty"]=="lengkap",out)
            for fact in out["facts"]:
                for piece in fact["evidence"]:
                    self.assertEqual(text[piece["start"]:piece["end"]],piece["text"])
        for label in ("lengkap","ragu"):
            self.assertIn('certainty="'+label+'"',ex.PROMPT)

    def test_invalid_evidence_and_abstention_cannot_match(self):
        text = "Dina belum memeriksa 12 buku [8]."
        item = event("Dina","memeriksa","buku",status="belum",quantity="12",citation="[8]")
        good = ex.resolve(text,complete(item))
        self.assertTrue(good["complete"], good)
        for bad in [None, {},complete(),dict(complete(item),certainty="ragu")] + [
            complete(dict(item,**fields)) for fields in (
                {"actor":"Mira"},{"citation":"[7]"},{"citation":""},{"status":""},{"quantity":"21"},
                {"predicate":"membakar"},{"evidence":[]},{"evidence":["S1","S1"]},{"evidence":["S2"]})]:
            result = ex.resolve(text,bad)
            self.assertFalse(result["complete"],bad)
            self.assertEqual(ex.compare(good,result),"uncertain")
            self.assertEqual(ex.compare(result,good),"uncertain")

    def test_skipped_clause_and_swapped_parties(self):
        f = event("Dina","memeriksa","Rudi")
        for text in ("Rudi memeriksa Dina.", "Dina memeriksa Rudi. Rudi mencatat biaya.",
                     "Dina memeriksa Rudi dan mencatat biaya."):
            self.assertFalse(ex.resolve(text,complete(f))["complete"],text)
        raw = deepcopy(f)
        raw["evidence"].append("S2")
        self.assertFalse(ex.resolve("Dina memeriksa Rudi. Harga naik.",complete(raw))["complete"])

    def test_new_or_lost_modifier(self):
        f = event("Nina","memeriksa","buku")
        self.assertFalse(ex.resolve("Nina memeriksa buku merah.", complete(f))["complete"])
        for update in (dict(object="buku biru"),dict(scope="hari Jumat"),dict(quantity="12")):
            self.assertFalse(ex.resolve("Nina memeriksa buku.",complete(dict(f,**update)))["complete"])

    def test_time_scope_and_denominator_must_match(self):
        def resolve(count, time):
            text = f"Dari {count} guru, 12 hadir {time}."
            item = event("guru","hadir","",quantity="12",denominator=f"dari {count} guru",scope=time)
            return ex.resolve(text,complete(item))
        x = resolve(40,"sebelum rapat")
        for y in (resolve(41,"sebelum rapat"),resolve(40,"setelah rapat")):
            self.assertEqual(ex.compare(x,y),"different")
            self.assertEqual(ex.compare(y,x),"different")

    def test_matched_fact_with_different_evidence(self):
        a = ex.resolve("Teknisi memeriksa pompa.",complete(event("teknisi","memeriksa","pompa")))
        b = ex.resolve("Pompa diperiksa oleh teknisi.",complete(event("teknisi","diperiksa","pompa")))
        self.assertNotEqual(a["facts"][0]["evidence"],b["facts"][0]["evidence"])
        self.assertEqual(ex.compare(a,b),"match")


if __name__ == "__main__":
    unittest.main()
