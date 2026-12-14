"""These tests never run a model, open the final set, or create real review records."""
import base64
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
from unittest import TestCase

from tools import p2_confirmation as c
from tools import p2_confirm_review as review


def test_rows():
    return [dict(id=f"c{i+1:02d}",group=c.GROUPS[i//20],risk=c.RISKS[i%20//4],
                 source=f"Teks dasar {i}.",equivalent=f"Teks salinan {i}.",changed=f"Teks lain {i}.")
            for i in range(60)]


class Confirmation(TestCase):
    def test_duplicate_or_unbalanced(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"cases.jsonl"
            records=test_rows()
            def write(items):
                f.write_text("".join(json.dumps(x)+"\n" for x in items))
            write(records)
            self.assertEqual(len(c.dataset(f)),60)
            for change in ({"id":"c02"},{"group":"bebas"},{"risk":"waktu"},{"source":records[2]["source"].upper()}):
                write([dict(records[0],**change)]+records[1:])
                with self.assertRaises(ValueError):
                    c.dataset(f)

    def test_exclusive_routes(self):
        data=test_rows()
        b=c.batches(data)
        self.assertEqual([len(b[k]) for k in c.ALIASES],[240,120])
        for alias,pairs in b.items():
            keys={tuple(p) for p in pairs}
            texts={r[k] for r in data if c.ROUTE[r["group"]]==alias for k in c.TEXT}
            self.assertEqual({s for pair in pairs for s in pair},texts)
            self.assertEqual(len(keys),len(pairs))
            self.assertTrue(all((y,x) in keys for x,y in pairs))
            self.assertEqual(len({s for pair in pairs[:6] for s in pair}),3)

    def test_immutable_artifact(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"lock"
            c.checked_file(path,b"a")
            c.checked_file(path,b"a")
            with self.assertRaises(ValueError):
                c.checked_file(path,b"b")
            self.assertEqual(path.read_bytes(),b"a")


class Reviews(TestCase):
    def setUp(self):
        self.data=test_rows()
        self.seed=b"confirmation-test-seed"
        self.pack,self.lookup=review.pack(self.data,self.seed,"1")
        self.response=dict(packet="1",batch=self.pack["batch"],reviewer="Ab",final=True,
                           answers=[dict(token=k,choice="same",note="") for k in self.lookup])

    def test_blinding(self):
        packet,keys=review.pack(self.data,self.seed,"2")
        self.assertFalse(set(keys)&set(self.lookup))
        self.assertEqual(set(keys.values()),set(self.lookup.values()))
        self.assertEqual(len(keys),180)
        self.assertNotEqual(list(keys.values()),list(self.lookup.values()))
        for seq in (self.lookup,keys):
            last={}
            for i,(ident,edge) in enumerate(seq.values()):
                self.assertGreaterEqual(i-last.get(ident,-999),20)
                last[ident]=i
        self.assertTrue(all(set(row)=={"token","left","right"} for row in packet["items"]))
        self.assertEqual(set(packet),{"batch","packet","items"})

    def test_escaping_and_pin(self):
        self.pack["items"][0]["left"]="</script><script>alert(1)</script>"
        html=review.render(self.pack)
        self.assertNotIn("<script>alert",html)
        js=html.split("<script>")[1].split("</script>")[0]
        value=base64.b64encode(hashlib.sha256(js.encode()).digest()).decode()
        self.assertIn("'sha256-"+value+"'",html)
        self.assertNotIn("http://",html)
        self.assertNotIn("https://",html)

    def test_integrity(self):
        def check(record):
            review.decode(record,self.pack,self.lookup)
        check(self.response)
        for change in ({"reviewer":" "},{"final":False},{"packet":"2"},{"batch":"altered"},
                       {"answers":self.response["answers"][:-1]}):
            with self.assertRaises(ValueError):
                check(dict(self.response,**change))
        for change in ({"choice":"unknown"},{"choice":"different"},{"choice":"unclear","note":" "},
                       {"token":"foreign"},{"token":self.response["answers"][1]["token"]}):
            r=deepcopy(self.response)
            r["answers"][0].update(change)
            with self.assertRaises(ValueError):
                check(r)

    def test_independence_and_third_reviewer(self):
        a=review.decode(self.response,self.pack,self.lookup)
        b=("b2",a[1].copy())
        key=next(iter(a[1]))
        b[1][key]="different"
        with self.assertRaises(ValueError):
            review.conflicts([a,a])
        with self.assertRaises(ValueError):
            review.consolidate(self.data,[a,b,("b2",{key:"same"})])
        partial=review.consolidate(self.data,[a,b])
        self.assertFalse(partial["complete"])
        p,l=review.pack(self.data,self.seed,"3",review.conflicts([a,b]))
        self.assertEqual(len(p["items"]),1)
        self.assertEqual(set(l.values()),{key})
        self.assertTrue(review.consolidate(self.data,[a,b,("z3",{key:"same"})])["complete"])
        self.assertFalse(review.consolidate(self.data,[a,b,("z3",{key:"unclear"})])["complete"])
        self.assertFalse(review.consolidate(self.data,[a,b,("z3",{key:"different"})])["complete"])

    def test_double_uncertainty_stays_open(self):
        a=review.decode(self.response,self.pack,self.lookup)
        key=next(iter(a[1]))
        a[1][key]="unclear"
        b=("x1",a[1].copy())
        result=review.consolidate(self.data,[a,b])
        self.assertEqual(result["unresolved"],[key])
        self.assertFalse(result["complete"])
        self.assertIsNone(result["training_approval"])


class Metrics(TestCase):
    def test_intervals(self):
        from tools.p2_confirm_metrics import interval
        self.assertAlmostEqual(interval(19,20)[0],0.7638688,6)
        self.assertAlmostEqual(interval(20,20)[1],1.0)
        self.assertAlmostEqual(interval(0,60)[0],0.0)
        with self.assertRaises(ValueError):
            interval(61,60)

    def test_only_one_miss_allowed_and_any_negative_order_fails(self):
        from tools.p2_confirm_metrics import stats
        rows=[]
        for n in range(20):
            row={"id":f"c{n+1:02d}"}
            for key in c.EDGES:
                ok=key=="equivalent"
                row[key]=dict(accept=ok,swapped_screen="accept" if ok else "review",
                              model="supported",optimistic=ok)
            rows.append(row)
        rows[0]["equivalent"].update(accept=False,swapped_screen="review")
        self.assertTrue(stats(rows)["target"])
        rows[1]["equivalent"].update(accept=False,swapped_screen="review")
        self.assertFalse(stats(rows)["target"])
        rows[1]["equivalent"].update(accept=True,swapped_screen="accept")
        rows[3]["cross"]["swapped_screen"]="accept"
        self.assertFalse(stats(rows)["target"])
        self.assertEqual(stats(rows)["unsafe"],["c04"])
        rows[3]["changed"]["accept"]=True
        self.assertEqual(stats(rows)["unsafe"],["c04"])

    def test_report_and_roles(self):
        from tools.p2_confirm_metrics import category,VOICE
        self.assertEqual(len(VOICE),23)
        self.assertEqual(len([r for r in test_rows() if category(r)=="transfer"]),30)
        self.assertEqual(len([r for r in test_rows() if category(r)=="variasi"]),30)
