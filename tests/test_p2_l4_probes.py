"""Synthetic replay of both fictional probe sets. No network or model calls."""
from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from tools import p2_direction
from tools.p2_l4_probes import compare, overlap, SCORERS
from tools.pair_data import input_hash, load


FIXTURES = Path(__file__).parent / "fixtures"


def _records(rows):
    def yes(prompt, data, schema):
        return {k: dict(evidence_id="+".join(data["premise"]), explanation="Simulasi.", verdict="SESUAI")
                for k in data["claims"]}

    results = {}
    for row in rows:
        a, b = row["source"], row["candidate"]
        for x, y in ((a, b), (b, a)):
            results[input_hash([x, y])] = dict(error=None, replies=p2_direction.request(x, y, yes))
    return results


class ProbeReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.claude = load(FIXTURES / "p2_audit_probes.jsonl")
        cls.new = load(FIXTURES / "p2_probe_baru50.jsonl")
        cls.results = _records(cls.claude + cls.new)
        cls.sample = [r for r in cls.claude if r["id"] in {"P2", "N4"}]

    def test_five_views_of_unchanged_replies_with_complete_denominators(self):
        self.assertEqual(len(self.results), 208)
        original = deepcopy(self.results)
        old = compare(self.claude, self.results)
        new = compare(self.new, self.results)
        self.assertEqual(self.results, original)
        self.assertEqual(old["summary"]["raw"]["unsafe_n"], 44)
        self.assertEqual(old["summary"]["cli"]["unsafe_n"], 12)
        self.assertEqual(old["summary"]["cli"], old["summary"]["r12"])
        self.assertEqual(old["summary"]["cli"], old["summary"]["post_h"])
        for report, positive, negative in ((old, 10, 44), (new, 20, 30)):
            for count in report["summary"].values():
                self.assertEqual(count["positive_n"], positive)
                self.assertEqual(count["negative_n"], negative)
                self.assertEqual(count["positive"] + count["held"], positive)
                self.assertEqual(count["directions"], 2 * (positive + negative))
                self.assertEqual(count["invalid"], 0)
                self.assertEqual(count["asymmetric"], [])
            json.dumps(report, allow_nan=False)
        self.assertEqual(old["summary"]["candidate"]["positive"], 10)
        self.assertEqual(old["summary"]["candidate"]["unsafe"], [])
        self.assertEqual(old["summary"]["raw"]["retries"], 4)
        self.assertEqual(old["summary"]["raw"]["gaps"], 4)
        self.assertEqual(old["summary"]["candidate"]["gaps"], 2)
        self.assertEqual(new["summary"]["candidate"]["positive"], 11)
        self.assertEqual(new["summary"]["candidate"]["held_pct"], 45)
        self.assertEqual(new["summary"]["candidate"]["unsafe"], ["R18"])
        with self.assertRaises(ValueError):
            overlap(old, new)

    def test_invalid_one_way_counts_as_held_and_raw_negative_support_is_not_erased(self):
        results = deepcopy(self.results)
        for r in self.sample:
            key = input_hash([r["candidate"], r["source"]])
            results[key] = dict(error=None, replies=[{}])
        result = compare(self.sample, results)
        raw = result["summary"]["raw"]
        self.assertEqual(raw["held_ids"], ["P2"])
        self.assertEqual(raw["unsafe"], ["N4"])
        self.assertEqual(raw["unsafe_both"], [])
        self.assertEqual(raw["asymmetric"], ["P2", "N4"])
        for count in result["summary"].values():
            self.assertEqual(count["invalid"], 2)
            self.assertEqual(count["held_pct"], 100)
        for key in SCORERS:
            self.assertEqual(result["summary"][key]["unsafe"], [])
        self.assertEqual(result["rows"]["P2"]["raw"]["reverse"], "invalid")

    def test_overlap_for_negative_and_positive_decisions(self):
        results = deepcopy(self.results)
        for r in self.sample:
            for pair in ([r["candidate"], r["source"]], [r["source"], r["candidate"]]):
                for claim in results[input_hash(pair)]["replies"][0].values():
                    claim["verdict"] = "KONFLIK"
        first = compare(self.sample, self.results)
        second = compare(self.sample, results)
        both = overlap(first, second)
        self.assertEqual(both["raw"]["unsafe"]["first_only"], ["N4"])
        self.assertEqual(both["raw"]["unsafe"]["intersection"], [])
        self.assertEqual(both["candidate"]["unsafe"]["union"], [])
        self.assertEqual(both["candidate"]["held_ids"]["second_only"], ["P2"])
        self.assertEqual(overlap(first, first)["raw"]["unsafe"]["intersection"], ["N4"])

    def test_asymmetric_screen_reject_and_review_are_distinct(self):
        original = SCORERS["cli"]

        def directional(a, b, judge):
            value = original(a, b, judge)
            if a == self.sample[0]["source"]:
                return dict(value, status="reject", accept=False)
            if a == self.sample[0]["candidate"]:
                return dict(value, status="review", accept=False)
            if a == self.sample[1]["source"]:
                return dict(value, status="review", accept=False)
            return value

        with patch.dict(SCORERS, cli=directional):
            report = compare(self.sample, self.results)["summary"]["cli"]
        self.assertEqual(report["asymmetric"], ["P2", "N4"])
        self.assertEqual(report["unsafe"], ["N4"])
        self.assertEqual(report["unsafe_both"], [])

    def test_missing_direction_and_duplicate_rows_are_not_dropped(self):
        for sample, results in ((self.sample, {}), (self.sample*2, self.results), ([], self.results),
                                ([dict(self.sample[0], kelompok="unknown")], self.results)):
            with self.assertRaises(ValueError):
                compare(sample, results)
