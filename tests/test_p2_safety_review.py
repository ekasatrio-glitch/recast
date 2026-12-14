from unittest import TestCase

from tools.p2_safety_review import GROUPS, safety


def pair(status):
    return dict(status=status, model="supported", missing={})


def batch(status="accept"):
    rows = [dict(id=f"case-{i}", group=GROUPS[i//20], equivalent=pair(status),
                 changed=pair("reject"), cross=pair("reject")) for i in range(60)]
    return dict(n=60, directions=360, asymmetric=0, rows=rows)


def labels(data):
    return [dict(id=r["id"], decisions=dict(equivalent="same", changed="different", cross="different"))
            for r in data["rows"]]


class SafetyReview(TestCase):
    def test_consensus_requires_original_source_and_both_verified_responses(self):
        from tools.p2_l4_report import reconcile
        data = dict(batch(), source="s"*64)
        stamps = ["a"*64, "b"*64]
        recap = dict(source=data["source"], reviewers=2, responses=stamps, complete=True,
                     training_approval=None, records=labels(data))
        result = reconcile(data, recap, stamps)
        self.assertTrue(result["candidate_13"]["human"]["complete"])
        self.assertIsNone(result["training_approval"])
        self.assertRaises(ValueError, reconcile, data, recap, stamps[::-1])
        for changes in (dict(reviewers=1), dict(source="z"*64), dict(complete=False), dict(training_approval=True)):
            self.assertRaises(ValueError, reconcile, data, dict(recap, **changes), stamps)

    def test_zero_b_is_compatible_with_provisional_safety(self):
        data = batch("review")
        data["rows"][1]["equivalent"]["missing"] = {"forward": ["H1"]}
        data["rows"][2]["changed"] = pair("review")
        result = safety(data)
        self.assertTrue(result["provisional_safe"])
        self.assertEqual(result["total"]["held"], 60)
        self.assertEqual(result["by_group"]["bebas"]["held_pct"], 100)
        self.assertEqual(result["controls"], dict(leaked=0, rejected=59, review=1))
        self.assertIsNone(result["human"])
        self.assertTrue(result["review_required"])

    def test_two_edges_count_one_leak_despite_all_b_accepted(self):
        data = batch()
        data["rows"][0].update(changed=pair("accept"), cross=pair("accept"))
        result = safety(data, labels(data))
        self.assertFalse(result["provisional_safe"])
        self.assertEqual(result["total"]["accepted"], 60)
        self.assertEqual(result["unsafe"], ["case-0"])
        self.assertEqual(result["human"]["unsafe"], ["case-0"])
        self.assertEqual(len(result["human"]["different_accepted"]), 2)

    def test_reverse_only_acceptance_is_unsafe(self):
        data = batch()
        data["rows"][3]["cross"]["swapped_screen"] = "accept"
        result = safety(data)
        self.assertEqual(result["asymmetric"], 1)
        self.assertEqual(result["unsafe"], ["case-3"])

    def test_missing_evidence_and_invalid_outputs_stay_in_denominator(self):
        data = batch()
        data["rows"][0]["equivalent"]["missing"] = {"reverse": ["P1"]}
        data["rows"][1]["equivalent"].update(status="review", model="invalid")
        del data["rows"][2]["equivalent"]
        result = safety(data)
        self.assertFalse(result["provisional_safe"])
        self.assertEqual(result["by_group"]["ringan"], dict(n=20, accepted=17, held=3, held_pct=15))
        self.assertEqual(result["invalid"], 2)
        self.assertEqual(result["incomplete_accepted"], [["case-0", "equivalent"]])

    def test_incomplete_or_asymmetric_archive(self):
        for change in (dict(directions=359), dict(asymmetric=1), dict(invalid=1)):
            self.assertFalse(safety(dict(batch(), **change))["provisional_safe"])
        with self.assertRaises(ValueError):
            safety(dict(batch(), unsafe=["case-4"]))
        data = batch()
        data["rows"].pop()
        with self.assertRaises(ValueError):
            safety(data)

    def test_human_reconciliation_keeps_provisional_and_open_cases(self):
        data = batch()
        records = labels(data)
        records[0]["decisions"]["equivalent"] = "different"
        records[1]["decisions"]["changed"] = "unclear"
        records[2]["decisions"]["cross"] = "same"
        result = safety(data, records[::-1])
        self.assertTrue(result["provisional_safe"])
        self.assertTrue(result["review_required"])
        human = result["human"]
        self.assertFalse(human["complete"])
        self.assertEqual(human["different_accepted"], [["case-0", "equivalent"]])
        self.assertEqual(human["open"], [["case-1", "changed"]])
        self.assertEqual(human["inconsistent"], ["case-2"])
        self.assertEqual(human["same_held"], [["case-2", "cross"]])

    def test_incomplete_duplicates_or_missing_edges_cannot_be_used_as_consensus(self):
        data = batch()
        records = labels(data)
        for bad in (records[:59], records[:59] + [records[0]]):
            with self.assertRaises(ValueError):
                safety(data, bad)
        del records[0]["decisions"]["cross"]
        with self.assertRaises(ValueError):
            safety(data, records)
