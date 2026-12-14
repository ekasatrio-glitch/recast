"""Offline checks of v2 panel accounting, independent of the extraction prompt."""
from copy import deepcopy
import json
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

import tools
from tools.p2_routed import DEFAULT, FREE, ROUTE
from tools.p2_v2_score import score_extraction
from tools.pair_data import input_hash


def _sample():
    cases, batches = [], {DEFAULT: {}, FREE: {}}
    for i in range(60):
        name = "Petugas " + chr(65 + i // 26) + chr(65 + i % 26)
        group = ("ringan", "luas", "bebas")[i // 20]
        case = dict(id=f"h{i+1:02d}", group=group, risk="peran",
                    source=f"{name} membawa tas.", equivalent=f"Tas dibawa oleh {name}.",
                    changed=f"{name} membawa payung.")
        cases.append(case)
        for field in ("source", "equivalent", "changed"):
            facts = [name, "payung" if field == "changed" else "tas"]
            batches[ROUTE[group]][input_hash([case[field]])] = dict(certainty="lengkap", facts=facts)
    return cases, batches


def _resolve(text, raw):
    if not raw:
        return dict(complete=False, reason="invalid_json", facts=[])
    if raw["certainty"] == "ragu":
        return dict(complete=False, reason="uncertain", facts=[])
    if not raw["facts"]:
        return dict(complete=False, reason="missing_evidence", facts=[])
    return dict(complete=True, reason="", facts=raw["facts"])


def _compare(a, b):
    if not (a["complete"] and b["complete"]):
        return "uncertain"
    return "match" if a["facts"] == b["facts"] else "different"


class V2ScoreTests(TestCase):
    def setUp(self):
        self.engine = SimpleNamespace(resolve=Mock(side_effect=_resolve), compare=Mock(side_effect=_compare),
                                      fingerprint=lambda: "test")
        override = patch.object(tools, "p2_extraction_v2", self.engine, create=True)
        override.start()
        self.addCleanup(override.stop)
        self.cases, self.batches = _sample()

    def test_resolve_once_compare_both_orders_no_release(self):
        original = deepcopy(self.batches)
        report = score_extraction(self.cases, self.batches)
        self.assertEqual(self.engine.resolve.call_count, 180)
        self.assertEqual(self.engine.compare.call_count, 360)
        self.assertEqual(self.batches, original)
        self.assertTrue(report["diagnostic_only"] and report["human_review_required"])
        self.assertFalse(report["automatic_release"] or report["confirmation"] or report["close_auto"])
        for k in ("p2_approval", "training_approval", "human_decision"):
            self.assertIsNone(report[k])
        total = report["total"]
        self.assertEqual((total["b_matches"], total["c_different"], total["c_review"]), (60, 60, 0))
        self.assertEqual((total["raw_facts"], total["valid_facts"]), (360, 360))
        self.assertEqual(report["by_model"][DEFAULT]["texts"], 120)
        self.assertEqual(report["by_model"][FREE], report["by_group"]["bebas"])
        json.dumps(report, allow_nan=False)

    def test_raw_certainty_separate_from_validity_and_denominators(self):
        for i in range(40, 50):
            key = input_hash([self.cases[i]["equivalent"]])
            self.batches[FREE][key] = (None if i == 40 else
                                       dict(certainty="ragu" if i == 41 else "lengkap", facts=[]))
        report = score_extraction(self.cases, self.batches)
        free = report["by_model"][FREE]
        self.assertEqual(free["raw_certainty"], dict(lengkap=58, ragu=1, invalid=0, no_reply=1))
        self.assertEqual(free["invalid_reasons"], dict(invalid_json=1, missing_evidence=8))
        self.assertEqual((free["complete"], free["ragu"], free["invalid"], free["no_reply"]), (50, 1, 9, 1))
        self.assertEqual((free["b_matches"], free["held"], free["held_pct"], free["c_review"]), (10, 10, 50, 10))
        self.assertEqual(report["rows"]["h43"]["texts"]["B"]["reason"], "missing_evidence")
        self.assertFalse(report["close_auto"])
        self.batches[FREE][input_hash([self.cases[50]["source"]])] = {}
        self.assertEqual(score_extraction(self.cases, self.batches)["close_reasons"], ["free_b_below_10"])

    def test_c_leak_counted_once_even_when_matched_four_times(self):
        case = self.cases[0]
        self.batches[DEFAULT][input_hash([case["changed"]])] = self.batches[DEFAULT][input_hash([case["source"]])]
        report = score_extraction(self.cases, self.batches)
        self.assertEqual(report["close_reasons"], ["c_match"])
        self.assertEqual(report["total"]["c_by_direction"], dict(AC=1, CA=1, BC=1, CB=1))
        self.assertEqual(report["total"]["c_ids"], ["h01"])
        self.assertEqual((report["total"]["c_leaks"], report["total"]["c_review"]), (1, 0))

    def test_reverse_only_match_closes_and_counts_c(self):
        votes = iter(["match", "match", "different", "match", "different", "different"])
        self.engine.compare.side_effect = lambda a, b: next(votes, _compare(a, b))
        report = score_extraction(self.cases, self.batches)
        self.assertEqual(report["close_reasons"], ["c_match", "asymmetry"])
        self.assertEqual(report["total"]["asymmetric_ids"], ["h01:AC"])
        self.assertEqual(report["total"]["c_ids"], ["h01"])

    def test_b_requires_two_matches(self):
        votes = iter(["match", "different"])
        self.engine.compare.side_effect = lambda a, b: next(votes, _compare(a, b))
        report = score_extraction(self.cases, self.batches)
        self.assertEqual(report["close_reasons"], ["asymmetry"])
        self.assertEqual(report["total"]["held_ids"], ["h01"])
        self.assertEqual(report["total"]["asymmetric_ids"], ["h01:AB"])

    def test_incomplete_evidence_never_decisive(self):
        self.batches[DEFAULT][input_hash([self.cases[0]["source"]])] = None
        for vote in ("match", "different"):
            self.engine.compare.side_effect = None
            self.engine.compare.return_value = vote
            with self.assertRaises(ValueError):
                score_extraction(self.cases, self.batches)

    def test_reject_bad_coverage_or_extra_input_before_resolving(self):
        with self.assertRaises(ValueError):
            score_extraction([dict(self.cases[0], extra=True), *self.cases[1:]], self.batches)
        k = input_hash([self.cases[0]["source"]])
        self.batches[FREE][k] = self.batches[DEFAULT].pop(k)
        with self.assertRaises(ValueError):
            score_extraction(self.cases, self.batches)
        self.engine.resolve.assert_not_called()
