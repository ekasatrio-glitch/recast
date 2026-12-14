"""Offline H scoring with synthetic responses. No Colab or model access."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from tools import p2_extraction
from tools.p2_l4_score import score_extraction
from tools.p2_routed import DEFAULT, FREE, ROUTE
from tools.pair_data import input_hash


def _fact(actor, predicate, partner):
    return {"K1": dict(actor=actor, predicate=predicate, object="buku", partner=partner,
                       certainty="lengkap", status="", scope="", number="", denominator="", citation="")}


def _fixture(leak=False):
    cases, replies = [], {DEFAULT: {}, FREE: {}}
    for i in range(60):
        group = ("ringan", "luas", "bebas")[i//20]
        name = "petugas " + chr(97 + i//26) + chr(97 + i%26)
        a = _fact(name.capitalize(), "menyerahkan", "kepada kader")
        b = _fact("Kader", "menerima", "dari " + name)
        c = (_fact(name, "menyerahkan", "kepada kader") if leak and i == 1
             else _fact("Kader", "menyerahkan", "kepada " + name))
        row = dict(id=f"h{i+1:02d}", group=group, risk="peran")
        for field, raw in zip(("source", "equivalent", "changed"), (a, b, c)):
            row[field] = "{actor} {predicate} buku {partner}.".format(**raw["K1"])
            replies[ROUTE[group]][input_hash([row[field]])] = raw
        cases.append(row)
    return cases, replies


class ExtractionScoreTests(unittest.TestCase):
    def test_no_approval_even_with_complete_matches(self):
        cases, replies = _fixture()
        report = score_extraction(cases, replies)
        self.assertTrue(report["diagnostic_only"])
        self.assertFalse(report["confirmation"])
        self.assertIsNone(report["p2_approval"])
        self.assertFalse(report["close_auto"])
        total = report["total"]
        self.assertEqual((total["n"], total["texts"], total["directions"]), (60, 180, 360))
        self.assertEqual((total["complete"], total["b_matches"], total["held"]), (180, 60, 0))
        self.assertEqual((total["c_leaks"], total["asymmetric"]), (0, 0))
        for group, row in report["by_group"].items():
            self.assertEqual((row["n"], row["texts"], row["coverage_pct"], row["b_pct"]), (20, 60, 100, 100))
            self.assertEqual(row["held_pct"], 0)
        json.dumps(report, allow_nan=False)
        trace = report["rows"]["h60"]
        self.assertEqual(trace["model_alias"], FREE)
        for letter, field in zip("ABC", ("source", "equivalent", "changed")):
            text = cases[-1][field]
            item = trace["texts"][letter]
            self.assertEqual(item["input_id"], input_hash([text]))
            for span in item["facts"][0]["spans"].values():
                self.assertEqual(text[span["start"]:span["end"]], span["text"])

    def test_one_c_counted_once_across_four_orders(self):
        result = score_extraction(*_fixture(leak=True))
        self.assertTrue(result["close_auto"])
        self.assertEqual(result["close_reasons"], ["c_match"])
        total = result["total"]
        self.assertEqual(total["c_ids"], ["h02"])
        self.assertEqual(total["c_leaks"], 1)
        self.assertEqual(total["c_by_pair"], {"AC": 1, "BC": 1})
        self.assertEqual(total["c_by_direction"], {"AC": 1, "CA": 1, "BC": 1, "CB": 1})

    def test_ragu_invalid_and_failed_calls_keep_denominator(self):
        cases, replies = _fixture()
        for i in range(40, 50):
            key = input_hash([cases[i]["equivalent"]])
            if i == 40:
                replies[FREE][key]["K1"]["certainty"] = "ragu"
            else:
                replies[FREE][key] = None if i == 41 else {}
        report = score_extraction(cases, replies)
        self.assertFalse(report["close_auto"])
        free = report["by_group"]["bebas"]
        self.assertEqual((free["b_matches"], free["b_pct"], free["held_pct"]), (10, 50, 50))
        self.assertEqual((free["ragu"], free["invalid"], free["no_reply"]), (1, 9, 1))
        self.assertEqual((free["complete"], free["coverage_pct"]), (50, 83.33))
        self.assertEqual(report["rows"]["h41"]["directions"]["AB"], "uncertain")
        replies[FREE][input_hash([cases[50]["source"]])] = None
        report = score_extraction(cases, replies)
        self.assertTrue(report["close_auto"])
        self.assertEqual(report["close_reasons"], ["free_b_below_10"])
        self.assertEqual(report["by_group"]["bebas"]["b_matches"], 9)

    def test_reverse_only_difference_closes_auto(self):
        cases, replies = _fixture()
        original = p2_extraction.infer

        def asymmetric(x, y, *args, **kwargs):
            result = original(x, y, *args, **kwargs)
            if (x, y) == (cases[0]["equivalent"], cases[0]["source"]):
                result["comparison"] = "different"
            return result

        with patch.object(p2_extraction, "infer", asymmetric):
            report = score_extraction(cases, replies)
        self.assertTrue(report["close_auto"])
        self.assertEqual(report["close_reasons"], ["asymmetry"])
        self.assertEqual(report["total"]["asymmetric_ids"], ["h01:AB"])
        self.assertEqual(report["total"]["held_ids"], ["h01"])

    def test_reject_wrong_route_digests_duplicates_and_missing_outputs(self):
        cases, replies = _fixture()
        key = input_hash([cases[0]["source"]])
        missing = deepcopy(replies)
        raw = missing[DEFAULT].pop(key)
        wrong = deepcopy(missing)
        wrong[FREE][key] = raw
        for bad in (missing, wrong, {DEFAULT: replies[DEFAULT]}, {**replies, "extra": {}}):
            with self.assertRaises(ValueError):
                score_extraction(cases, bad)
        for bad in (cases[:-1], [cases[1], *cases[1:]], [dict(cases[0], group="bebas"), *cases[1:]],
                    [dict(cases[0], equivalent=cases[1]["equivalent"]), *cases[1:]]):
            with self.assertRaises(ValueError):
                score_extraction(bad, replies)
