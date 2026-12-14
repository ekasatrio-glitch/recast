"""Protocol tests, including a judge that endorses every meaning change."""

import unittest
from unittest.mock import Mock

from recast.llm import Cancelled, ModelError, ModelMismatch, RouterError
from recast.pair_checks import PairDecision
from tools.pilot_semantics import model_judge, screen
from tools.semantic_challenge import examples, simulate, stub

YES = stub("supported")
A = "Perawat memeriksa jadwal kontrol."
B = "Jadwal kontrol diperiksa oleh perawat."
C = "Petugas memeriksa jadwal. Dokter menilai hasil."


class SemanticChallengeTests(unittest.TestCase):
    def test_model_sees_only_two_ordered_texts_in_fresh_requests(self):
        client = Mock()
        client.complete.return_value = {"H1": {"evidence_id": "P1", "explanation": "Jadwal sama.", "verdict": "supported"}}
        result = screen(A, B, model_judge(client, seed=77))
        self.assertEqual(result["screen"], "accept")
        first, second = client.complete.call_args_list
        self.assertEqual(first.args[1], {"premise": {"P1": A}, "hypothesis": {"H1": B}})
        self.assertEqual(second.args[1], {"premise": {"P1": B}, "hypothesis": {"H1": A}})
        self.assertIsNot(first.args[1], second.args[1])
        self.assertEqual(first.args[0], second.args[0])
        self.assertEqual(first.kwargs, second.kwargs)
        self.assertEqual(first.kwargs["seed"], 77)

    def test_partial_or_invalid_first_direction_does_not_hide_second(self):
        for broken in ({"checks": []}, YES(A, B), ModelError("limit"),
                       {"checks": YES(A, C)["checks"][:1]},
                       {"checks": YES(A, C)["checks"][::-1]},
                       {"checks": [dict(c, evidence="awat memeriksa") for c in YES(A, C)["checks"]]}):
            judge = Mock(side_effect=[broken, YES(C, A)])
            result = screen(A, C, judge)
            self.assertEqual(result["directions"], {"forward": "invalid", "reverse": "supported"})
            self.assertEqual(result["screen"], "review")
            self.assertEqual(result["checks"][0]["direction"], "reverse")
        for error in (RouterError, ModelMismatch, Cancelled):
            with self.assertRaises(error):
                screen(A, B, Mock(side_effect=error("failure")))

    def test_multi_sentence_coverage_and_one_way_loss(self):
        verdict = YES(A, C)
        verdict["checks"][-1]["verdict"] = "changed"
        result = screen(A, C, Mock(side_effect=[verdict, YES(C, A)]))
        self.assertEqual(result["directions"], {"forward": "changed", "reverse": "supported"})
        self.assertEqual(result["screen"], "review")
        self.assertEqual(len(result["checks"][0]["checks"]), 2)

    def test_reverse_rejection_and_conflicting_bindings_cannot_be_overruled(self):
        for status, reason in (("reject", "quantity_changed"), ("incomplete", "truncated_text"),
                               ("review", "copy_requires_approval"), ("review", "citation_binding")):
            rules = Mock(side_effect=[PairDecision("accept", "checks_passed", 99), PairDecision(status, reason, 99)])
            judge = Mock(side_effect=YES)
            result = screen(A, B, judge, assess=rules)
            self.assertEqual(result["screen"], "review")
            self.assertEqual(judge.call_count, 2 if reason == "citation_binding" else 0)

    def test_optimistic_stub_can_be_wrong_but_cannot_approve(self):
        result = simulate("development", "supported")
        self.assertTrue(result["simulation"])
        self.assertIsNone(result["human_decisions"])
        self.assertEqual(result["overall"]["changed_comparisons"], 48)
        self.assertEqual(result["overall"]["unsafe_rule_cases"], 0)
        self.assertEqual(result["overall"]["unsafe_screen_cases"], 0)
        self.assertEqual(result["overall"]["changed"]["judge"]["forward"]["skipped"], 3)
        self.assertEqual(set(result["by_group"]), {"ringan", "luas"})
        for case in result["rows"]:
            if case["id"] in {"d01", "d03", "d06", "d07", "d08", "d10", "d11"}:
                self.assertEqual(case["changed"]["screen"], "review", case["id"])
        self.assertGreater(result["overall"]["equivalent"]["screen"]["supported"], 0)
        self.assertEqual(simulate("development", "uncertain")["overall"]["equivalent"]["screen"], {"review": 12})
        with self.assertRaises(ValueError):
            examples("/tmp/foreign.jsonl")

    def test_three_distinct_challenges_hold_changes_in_all_four_comparisons(self):
        for name in ("confirmation", "confirmation2", "confirmation3"):
            with self.subTest(name=name):
                result = simulate(name, "supported")
                total = result["overall"]
                self.assertEqual(total["cases"], 40)
                self.assertEqual(total["changed_comparisons"], 160)
                self.assertEqual(total["unsafe_rule_directions"], 0)
                self.assertEqual(total["unsafe_screen_cases"], 0)
                for group in result["by_group"].values():
                    self.assertEqual(group["cases"], 20)
                    for edge in ("equivalent", "changed", "cross"):
                        for direction in ("forward", "reverse"):
                            self.assertEqual(sum(group[edge]["judge"][direction].values()), 20)
