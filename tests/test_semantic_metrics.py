"""Invented verdicts only, independent of the challenge fixtures and router."""

from copy import deepcopy
from itertools import product
import json
import unittest

from tools.semantic_metrics import model_metrics


def pair(forward, reverse):
    return {"directions": {"forward": forward, "reverse": reverse}}


def case(number, group="ringan", risk="waktu"):
    return {"id": f"case-{number}", "group": group, "risk": risk,
            "equivalent": pair("supported", "supported"),
            "changed": pair("changed", "supported"), "cross": pair("supported", "changed")}


class ModelMetricsTests(unittest.TestCase):
    def test_every_verdict_combination_with_both_types_of_ground_truth(self):
        verdicts = ("supported", "changed", "invalid", "uncertain")
        for a, b in product(verdicts, repeat=2):
            with self.subTest(forward=a, reverse=b):
                row = dict(case(1), equivalent=pair(a, b), changed=pair(a, b), cross=pair(a, b))
                overall = model_metrics([row])["overall"]
                detected = "changed" in (a, b)
                supported = a == b == "supported"
                unresolved = not (detected or supported)
                for key in ("equivalent", "changed", "cross"):
                    edge = overall[key]
                    self.assertEqual(sum(edge[v] for v in verdicts), 1)
                    self.assertEqual(edge["supported"], int(supported))
                    self.assertEqual(edge["changed"], int(detected))
                    self.assertEqual(edge["invalid"], int(unresolved and "invalid" in (a, b)))
                    self.assertEqual(edge["uncertain"], int(unresolved and "invalid" not in (a, b)))
                    self.assertEqual(edge["unresolved"], int(unresolved))
                    self.assertEqual(edge["directions"]["forward"][a], 1)
                    self.assertEqual(edge["directions"]["reverse"][b], 1)
                    self.assertEqual(edge["correct"], int(supported if key == "equivalent" else detected))
                    self.assertEqual(edge["correct"] + edge["incorrect"] + edge["unresolved"], 1)

    def test_primary_success_is_paired_by_case_and_cross_is_separate(self):
        rows = [case(1), case(2, "luas"), case(3, "luas", "sitasi"), case(4, "ringan", "sitasi")]
        rows[1]["cross"] = pair("supported", "supported")
        rows[2]["equivalent"] = pair("changed", "uncertain")
        rows[3]["changed"] = pair("invalid", "uncertain")
        report = model_metrics(rows)
        overall = report["overall"]
        self.assertEqual((overall["cases"], overall["pairs"], overall["comparisons"]), (4, 12, 24))
        self.assertEqual(overall["correct_pairs"], 9)
        self.assertEqual(overall["unresolved_pairs"], 1)
        self.assertEqual(overall["both_correct"], 2)
        self.assertEqual(overall["all_three_correct"], 1)
        self.assertEqual(overall["unsafe_cases"], 1)
        self.assertEqual(overall["equivalent"]["correct_rate"], 0.75)
        self.assertEqual(overall["changed"]["correct_rate"], 0.75)
        self.assertEqual(overall["changed"]["incorrect"], 0)
        self.assertEqual(overall["changed"]["directions"]["forward"],
                         {"changed": 3, "supported": 0, "uncertain": 0, "invalid": 1})
        self.assertEqual(report["by_group"]["ringan"]["changed"]["invalid"], 1)
        self.assertEqual(report["by_group"]["luas"]["equivalent"]["incorrect"], 1)
        self.assertEqual(report["by_risk"]["waktu"], {
            "cases": 2, "both_correct": 2, "all_three_correct": 1, "unsafe_cases": 1,
            "equivalent_supported": 2, "changed_detected": 2, "cross_detected": 1,
        })
        self.assertEqual(report["by_risk"]["sitasi"]["both_correct"], 0)
        self.assertEqual(report, model_metrics(rows[::-1]))

    def test_false_support_on_both_negative_pairs_counts_one_unsafe_case(self):
        row = dict(case(1), changed=pair("supported", "supported"), cross=pair("supported", "supported"))
        overall = model_metrics([row])["overall"]
        self.assertEqual(overall["unsafe_cases"], 1)
        self.assertEqual(overall["both_correct"], 0)
        self.assertEqual(overall["changed"]["incorrect"], 1)
        self.assertEqual(overall["cross"]["incorrect"], 1)

    def test_ignores_rule_status_and_human_fields_without_mutating_input(self):
        row = case(1)
        expected = model_metrics([row])
        row["human_decision"] = "ignored"
        row["equivalent"].update(rule="reject", screen="review", evidence="ignored")
        before = deepcopy(row)
        actual = model_metrics([row])
        self.assertEqual(actual, expected)
        self.assertEqual(row, before)
        self.assertNotIn("ignored", json.dumps(actual, allow_nan=False))

    def test_incomplete_duplicate_skipped_and_unknown_inputs_fail(self):
        incomplete = case(1)
        del incomplete["cross"]
        for rows in ([], None, [None], [case(1), case(1, "luas")], [case(1, "other")],
                     [case(1, risk=" ")], [dict(case(1), id=42)], [incomplete],
                     [dict(case(1), equivalent=None)], [dict(case(1), changed={"directions": {"forward": "changed"}})],
                     [dict(case(1), cross=pair("skipped", "supported"))],
                     [dict(case(1), equivalent=pair("supported", None))]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                model_metrics(rows)
