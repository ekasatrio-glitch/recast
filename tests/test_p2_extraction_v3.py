from copy import deepcopy
import json
import unittest
from tools import p2_extraction_v3 as ex, p2_v3_score as audit
from tools.p2_extraction_v2 import _example as fact


class LinkTests(unittest.TestCase):
    def test_oracle_and_replay(self):
        controls=audit.controls()
        self.assertEqual([controls["oracle"][k]["correct"] for k in ("cross","separate","ambiguous")],
                         [18,10,8])
        self.assertEqual(controls["same_answers_with_duplicate_guard"]["exact"]["valid_texts"],0)

    def test_demos(self):
        for line in ex.PROMPT.splitlines():
            if " → " in line:
                sources,gold=map(json.loads,line.split(" → "))
                text=" ".join(sources["sources"].values())
                self.assertEqual(ex.contract(text)[0],sources)
                self.assertEqual(ex.inspect(text,gold)["complete"],gold["certainty"]=="lengkap")

    def test_nonadjacent_duplicate_and_multiplicity(self):
        a=fact("Nina","memeriksa","buku",["S1"])
        b=fact("Nina","mencatat","harga",["S1"])
        text="Nina memeriksa buku dan mencatat harga."
        for dup in (a,dict(a,actor="nina"),dict(a,actor=" Nina ")):
            check=ex.inspect(text,ex.encode_reply([a,b,dup]))
            self.assertEqual(check["reason"],"duplicate")
            self.assertFalse(check["facts"])
        once=ex.resolve("Nina memeriksa buku.",ex.encode_reply([a]))
        twice=ex.resolve("Nina memeriksa buku dan mengulanginya satu kali lagi.",ex.encode_reply([a,a]))
        self.assertEqual(ex.compare(once,twice),"uncertain")

    def test_distinct_repetitions(self):
        a=fact("Nina","memeriksa","buku",["S1"])
        for change in (dict(scope="Senin"),dict(quantity="2"),dict(status="belum"),dict(evidence=["S2"]),
                       dict(actor="Rudi"),dict(citation="[1]"),dict(denominator="dari 20 buku")):
            self.assertEqual(ex.repetitions([a,dict(a,**change)])["normalized"],0)

    def test_one_fact_two_sources_and_unnecessary_links(self):
        probes,_,_=audit.groups()
        row=next(x for x in probes if x["kind"]=="cross" and len(x["facts"])==2)
        gold=ex.encode_reply(row["facts"])
        self.assertTrue(audit.probe(row,gold)["target_fact"])
        for ids in ("S1","S3","S1+S2+S3","S1+S1","S3+S1","S4"):
            altered=deepcopy(gold)
            altered["facts"][0]["evidence"]=ids
            result=audit.probe(row,altered)
            self.assertFalse(result["correct"] or result["target_link"])
        altered=deepcopy(gold)
        altered["facts"][0]["scope"]=""
        out=audit.probe(row,altered)
        self.assertTrue(out["target_link"])
        self.assertFalse(out["target_fact"] or out["exact_facts"])

    def test_reject_bad_count_and_unreadable_answers(self):
        sample=audit.groups()[0][0]
        raw=ex.encode_reply(sample["facts"])
        for bad in (None, {}, dict(raw,count="0"),dict(raw,count="2"),dict(raw,facts=[]),
                    dict(raw,count=1),dict(raw,certainty="ragu"),dict(raw,extra=True)):
            self.assertEqual(ex.inspect(sample["text"],bad)["reason"],"invalid_output")
        self.assertRaises(ValueError, ex.contract,"Ayu hadir. Lina pulang. Mira pergi. Toni tiba. Ali keluar.")

    def test_abstentions_must_be_explicit(self):
        sample=next(r for r in audit.groups()[0] if r["kind"]=="ambiguous")
        self.assertFalse(audit.probe(sample,None)["correct"])
        self.assertTrue(audit.probe(sample,ex.encode_reply([],"ragu"))["correct"])

    def test_grammar_size_and_choices(self):
        for row in audit.groups()[0]:
            data,sc=ex.contract(row["text"])
            self.assertEqual(len(sc["anyOf"]),9)
            for i,branch in enumerate(sc["anyOf"][1:],1):
                facts=branch["properties"]["facts"]
                self.assertEqual(facts["minItems"],i)
                self.assertEqual(facts["maxItems"],i)
                self.assertEqual(len(facts["items"]["properties"]["evidence"]["enum"]),2**len(data["sources"])-1)
