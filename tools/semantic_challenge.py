"""Offline P2 protocol tests on synthetic triplets. No router or human decisions."""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from recast.evaluation import sentences
from recast.medical import _engine
from recast.pipeline import ENGINE_FINGERPRINT
from tools.pair_data import index_rows, input_hash, load
from tools.pilot_semantics import DIRECTIONS, prompt_hash, screen

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
SETS = ("development", "confirmation", "confirmation2", "confirmation3", "transfer", "broad")
EDGES = {"equivalent": ("source", "equivalent"), "changed": ("source", "changed"),
         "cross": ("equivalent", "changed")}


def examples(name):
    if name not in SETS:
        raise ValueError("Set fiktif tidak dikenal.")
    cases = load(FIXTURES / f"p2_{name}.jsonl")
    fields = {"id", "group", "risk", "source", "equivalent", "changed"}
    if not index_rows(cases) or any(
            set(c) != fields or any(not isinstance(v, str) or not v.strip() for v in c.values())
            or c["group"] not in ("ringan", "luas") for c in cases):
        raise ValueError("Periksa format contoh fiktif.")
    n = 6 if name in ("development", "transfer") else 20
    expected = {"luas": 16} if name == "broad" else {"ringan": n, "luas": n}
    if Counter(c["group"] for c in cases) != expected:
        raise ValueError("Jumlah kasus per kelompok tidak sesuai.")
    texts = [" ".join(c[key].casefold().split()) for c in cases for key in ("source", "equivalent", "changed")]
    if len(set(texts)) != len(texts):
        raise ValueError("Teks berulang dalam set fiktif.")
    return cases


def stub(verdict):
    """A constant answer tests the gate, never predicts a gold label."""
    if verdict not in ("uncertain", "supported"):
        raise ValueError("Penilai tiruan tidak dikenal.")

    def judge(premise, hypothesis):
        item = {"verdict": verdict, "evidence": premise, "explanation": "Respons tiruan tetap untuk uji protokol."}
        targets = sentences(hypothesis)
        return item if len(targets) == 1 else {"checks": [dict(item, sentence=t) for t in targets]}
    return judge


def trial(case, judge):
    return {"id": case["id"], "group": case["group"],
            **{key: screen(case[a], case[b], judge) for key, (a, b) in EDGES.items()}}


def _edge(rows, key):
    checks = [row[key] for row in rows]
    return {
        "pairs": len(rows),
        "rules": {d: dict(Counter(c[field] for c in checks))
                  for d, field in zip(DIRECTIONS, ("rule", "reverse_rule"))},
        "judge": {d: dict(Counter(c["directions"][d] for c in checks)) for d in DIRECTIONS},
        "both_supported": sum(set(c["directions"].values()) == {"supported"} for c in checks),
        "screen": dict(Counter(c["screen"] for c in checks)),
        "rule_accept_rate": sum(c["rule"] == "accept" for c in checks) / len(rows),
        "review_or_supported": sum(c["screen"] in ("review", "supported") for c in checks),
    }


def _summary(rows):
    # Each changed text is paired with both valid texts, in both directions.
    errors = [sum(row[key][field] == "accept" for key in ("changed", "cross")
                  for field in ("rule", "reverse_rule")) for row in rows]
    return {"cases": len(rows), "unsafe_rule_cases": sum(n > 0 for n in errors),
            "unsafe_rule_directions": sum(errors), "changed_comparisons": 4 * len(rows),
            "unsafe_screen_cases": sum(any(row[k]["screen"] == "accept" for k in ("changed", "cross"))
                                       for row in rows),
            "changed_supported_for_review": sum(any(row[k]["screen"] == "supported" for k in ("changed", "cross"))
                                                for row in rows),
            **{key: _edge(rows, key) for key in EDGES}}


def report(rows):
    return {"human_decisions": None, "overall": _summary(rows),
            "by_group": {g: _summary([r for r in rows if r["group"] == g])
                         for g in sorted({row["group"] for row in rows})}}


def simulate(name, verdict):
    cases = examples(name)
    judge = stub(verdict)
    rows = [trial(case, judge) for case in cases]
    return {"set": name, "inputs": input_hash(cases), "engine": _engine(ENGINE_FINGERPRINT),
            "prompt_hash": prompt_hash(), "judge": "stub_" + verdict, "simulation": True,
            "rows": rows, **report(rows)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--set", choices=SETS, default="development")
    parser.add_argument("--stub", choices=["uncertain", "supported"], default="uncertain")
    parser.add_argument("--save", type=Path, help="Simpan laporan lengkap di berkas baru.")
    args = parser.parse_args()
    result = simulate(args.set, args.stub)
    if args.save:
        with args.save.open("x", encoding="utf-8") as out:
            json.dump(result, out, ensure_ascii=False, indent=2)
            out.write("\n")
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}, indent=2))


if __name__ == "__main__":
    main()
