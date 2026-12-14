"""Recovery adds a citation to uniquely bound context, never to a contradictory vote."""
from copy import deepcopy
from unittest import TestCase

from recast.indonesian_projection import match
from tools.p2_claims import checked, optimistic
from tools.p2_duel_score import evaluate
from tools.p2_projection import alternative
from tools.p2_retrieval import complete, retrieve
from tools.pair_data import input_hash


class RetrievalTest(TestCase):
    a = "Dari 117 peternak, 68 adalah peternak sapi. Sebanyak 24 dari 68 peternak sapi tersebut hadir."
    b = "Terdapat 68 peternak sapi di antara 117 peternak. Di antara semua peternak sapi itu, 24 hadir."

    def replies(self,p,h):
        raw=optimistic(p,h)[0]
        for i,item in enumerate(raw.values(),1):
            item["evidence_id"]="P"+str(i)
        return [raw]

    def test_implicit_denominator_preserves_original_votes(self):
        a,b=self.a,self.b
        replies={input_hash([x,y]):dict(replies=self.replies(x,y)) for x,y in ((a,b),(b,a))}
        row=evaluate(a,b,replies)
        projected=alternative(a,b,row["gate"],row["answers"])
        frozen=deepcopy(row)
        record=complete(a,b,row,projected)
        self.assertEqual(row,frozen)
        self.assertTrue(record["accept"])
        self.assertTrue(record["additional"])
        for span in record["additional"]:
            p=a if span["direction"]=="forward" else b
            self.assertEqual(span["provenance"],"local_relation")
            self.assertEqual(span["source_id"],"P1")
            self.assertEqual(span["target_sentence"],2)
            self.assertEqual(p[span["start"]:span["end"]],span["text"])

    def test_absent_predicate_or_wrong_evidence_stays_held(self):
        a,b=self.a,self.b
        direction="forward"
        m=match(a,b)
        for wrong in ["P1","P1+P2"]:
            r=self.replies(a,b)
            if wrong=="P1":
                r[0]["H2"]["evidence_id"]=wrong
            else:
                r[0]["H1"]["evidence_id"]=wrong
            self.assertIsNone(retrieve(m,direction,a,b,checked(a,b,r)))
        answer=checked(a,b,self.replies(a,b))
        answer["checks"][1]["evidence"][0]["start"]+=1
        self.assertIsNone(retrieve(m,direction,a,b,answer))

    def test_no_recovery_without_bidirectional_agreement(self):
        a,b=self.a,self.b
        for vote in ("uncertain","changed"):
            rows={input_hash([x,y]):dict(replies=self.replies(x,y)) for x,y in ((a,b),(b,a))}
            rows[input_hash([b,a])]["replies"][0]["H1"]["verdict"]=vote
            edge=evaluate(a,b,rows)
            projected=alternative(a,b,edge["gate"],edge["answers"])
            self.assertFalse(complete(a,b,edge,projected)["accept"])

    def test_cannot_infer_changed_number_from_extra_context(self):
        a,b=self.a,self.b.replace("24 hadir","42 hadir")
        rows={input_hash([x,y]):dict(replies=self.replies(x,y)) for x,y in ((a,b),(b,a))}
        edge=evaluate(a,b,rows)
        projected=alternative(a,b,edge["gate"],edge["answers"])
        self.assertFalse(complete(a,b,edge,projected)["accept"])
