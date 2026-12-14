"""Offline quality checks for the shared fictional evidence-linking panel."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import unittest

from tools import p2_extraction_v2 as ex
from tools.pair_data import load

PANEL = Path(__file__).with_name("fixtures") / "p2_cross36.jsonl"


class CrossPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = load(PANEL)

    def test_coverage_and_unique_inputs(self):
        self.assertEqual([r["id"] for r in self.rows], [f"x{i:02d}" for i in range(1, 37)])
        self.assertEqual(Counter(r["kind"] for r in self.rows),
                         {"cross": 18, "separate": 10, "ambiguous": 8})
        self.assertEqual(len({r["text"].casefold() for r in self.rows}), 36)
        for row in self.rows:
            self.assertEqual(set(row), {"id", "kind", "text", "facts"})
            units = ex._sources(row["text"])
            self.assertIn(len(units), (2, 3))
            for source in units.values():
                self.assertNotIn(source.text, ex.PROMPT)

    def test_references_pass_before_model_calls(self):
        for row in self.rows:
            with self.subTest(case=row["id"]):
                ambiguous = row["kind"] == "ambiguous"
                self.assertEqual(not row["facts"], ambiguous)
                reply = {"facts": row["facts"], "certainty": "ragu" if ambiguous else "lengkap"}
                result = ex.resolve(row["text"], reply)
                self.assertEqual(result["complete"], not ambiguous, result)
                if ambiguous:
                    self.assertEqual(result["reason"], "uncertain")
                    # Two plausible antecedents in S1, unresolved singular reference in S2.
                    units = ex._sources(row["text"])
                    self.assertRegex(units["S1"].text.lower(), r"\b(dan|dua)\b")
                    self.assertRegex(units["S2"].text.lower(), r"\b(ia|dia|itu|tersebut)\b")
                else:
                    self.assertEqual(len(result["facts"]), len(row["facts"]))
                    self.assertEqual(len({f["key"] for f in result["facts"]}), len(row["facts"]))

    def test_cross_requires_both_sources_but_excludes_distractors(self):
        kinds = Counter()
        for row in self.rows:
            if row["kind"] != "cross":
                continue
            with self.subTest(case=row["id"]):
                sources = ex._sources(row["text"])
                linked, *others = row["facts"]
                ids = linked["evidence"]
                self.assertEqual(ids, ["S1", f"S{len(sources)}"])
                kinds[tuple(ids)] += 1
                self.assertEqual([f["evidence"] for f in others],
                                 [["S2"]] if len(sources) == 3 else [])
                content = ex._terms(" ".join(linked[k] for k in ex.FIELDS))
                for selected in ids:
                    # A word unique to each referenced sentence must support the linked proposition.
                    rest = set().union(*(ex._terms(u.text) for k, u in sources.items() if k != selected))
                    self.assertTrue((content & ex._terms(sources[selected].text)) - rest)
                    bad = deepcopy(row["facts"])
                    bad[0]["evidence"].remove(selected)
                    self.assertFalse(ex.resolve(row["text"], dict(facts=bad, certainty="lengkap"))["complete"])
        self.assertEqual(kinds, {("S1", "S2"): 12, ("S1", "S3"): 6})

    def test_distinct_repetitions_are_not_duplicate_facts(self):
        changed = Counter()
        for row in self.rows:
            if row["kind"] != "separate":
                continue
            units = ex._sources(row["text"])
            self.assertEqual([f["evidence"] for f in row["facts"]], [[s] for s in units])
            a, b = row["facts"][:2]
            if (a["actor"], a["predicate"]) == (b["actor"], b["predicate"]):
                changed.update(k for k in ex.FIELDS if a[k] != b[k])
        for field in ("quantity", "scope", "partner", "status"):
            self.assertGreater(changed[field], 0)
