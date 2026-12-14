"""Offline diagnostic replay of one independent extraction per fictional H text."""
from __future__ import annotations

from collections import Counter

from tools import p2_extraction
from tools.p2_routed import DEFAULT, FREE, ROUTE
from tools.pair_data import input_hash


_FIELDS = {"A": "source", "B": "equivalent", "C": "changed"}
_EDGES = ("AB", "BA", "AC", "CA", "BC", "CB")
_GROUPS = ("ringan", "luas", "bebas")


def _validate(cases, raw):
    if not isinstance(cases, list) or len(cases) != 60 or not all(isinstance(r, dict) for r in cases):
        raise ValueError("Diperlukan 60 kasus H.")
    expected = {DEFAULT: set(), FREE: set()}
    for i, case in enumerate(sorted(cases, key=lambda c: str(c.get("id")))):
        group = _GROUPS[i // 20]
        if case.get("id") != f"h{i+1:02d}" or case.get("group") != group:
            raise ValueError("ID atau kelompok H tidak cocok.")
        for field in _FIELDS.values():
            text = case.get(field)
            p2_extraction.contract(text)
            expected[ROUTE[group]].add(input_hash([text]))
    if (len(expected[DEFAULT]) != 120 or len(expected[FREE]) != 60
            or expected[DEFAULT] & expected[FREE]):
        raise ValueError("Perlu 180 teks unik dengan rute yang benar.")
    if (not isinstance(raw, dict) or raw.keys() != expected.keys()
            or any(not isinstance(raw[k], dict) or raw[k].keys() != ids for k, ids in expected.items())):
        raise ValueError("Sidik teks atau rute hasil tidak cocok. Tandai keluaran gagal dengan None.")


def _replay(case, raw):
    group = case["group"]
    alias = ROUTE[group]
    texts = {s: case[k] for s, k in _FIELDS.items()}
    keys = {s: input_hash([text]) for s, text in texts.items()}
    trace, votes = {}, {}

    def complete_for(model):
        if model != alias:
            raise ValueError("Rute ekstraksi berubah.")

        def lookup(prompt, data, schema):
            key = input_hash([data["text"]])
            if prompt != p2_extraction.PROMPT or key not in keys.values():
                raise ValueError("Masukan ekstraksi berubah.")
            calls.append(key)
            return raw[key]

        return lookup

    for pair in _EDGES:
        x, y = pair
        calls = []
        result = p2_extraction.infer(texts[x], texts[y], complete_for, style=group)
        if (calls != [keys[x], keys[y]] or result["model_alias"] != alias
                or result["accept"] is not False or result["status"] != "review"
                or result["comparison"] not in {"match", "different", "uncertain"}
                or len(result["extractions"]) != 2):
            raise ValueError("Kontrak diagnostik ekstraksi berubah.")
        votes[pair] = result["comparison"]
        for s, extraction in zip(pair, result["extractions"]):
            item = dict(extraction, input_id=keys[s], no_reply=raw[keys[s]] is None)
            if trace.setdefault(s, item) != item:
                raise ValueError("Ekstraksi teks berubah menurut pasangan atau urutan.")

    asymmetric = [pair for pair in ("AB", "AC", "BC") if votes[pair] != votes[pair[::-1]]]
    leaks = [pair for pair in _EDGES[2:] if votes[pair] == "match"]
    return dict(group=group, risk=case.get("risk"), model_alias=alias, texts=trace, directions=votes,
                b_match=votes["AB"] == votes["BA"] == "match", c_directions=leaks, asymmetric=asymmetric)


def _summary(rows):
    n = len(rows)
    texts = [t for row in rows.values() for t in row["texts"].values()]
    complete = sum(t["complete"] for t in texts)
    errors = Counter(t["reason"] for t in texts if not t["complete"])
    if (len(texts) != 3*n or complete + errors["uncertain"] + errors["invalid_extraction"] != len(texts)):
        raise ValueError("Hitungan ekstraksi tidak konsisten.")
    held = sorted(k for k, r in rows.items() if not r["b_match"])
    leaks = sorted(k for k, r in rows.items() if r["c_directions"])
    asymmetric = [f"{k}:{pair}" for k, r in rows.items() for pair in r["asymmetric"]]
    directions = Counter(pair for r in rows.values() for pair in r["c_directions"])
    return dict(n=n, texts=len(texts), complete=complete, coverage_pct=round(100*complete/len(texts), 2),
                ragu=errors["uncertain"], invalid=errors["invalid_extraction"],
                no_reply=sum(t["no_reply"] for t in texts), directions=6*n,
                b_matches=n-len(held), b_pct=round(100*(n-len(held))/n, 2),
                held=len(held), held_pct=round(100*len(held)/n, 2), held_ids=held,
                c_leaks=len(leaks), c_ids=leaks, c_by_direction={p: directions[p] for p in _EDGES[2:]},
                c_by_pair={p: sum(bool({p, p[::-1]}.intersection(r["c_directions"])) for r in rows.values())
                           for p in ("AC", "BC")},
                asymmetric=len(asymmetric), asymmetric_ids=sorted(asymmetric))


def score_extraction(cases, raw_by_alias):
    """Replay 180 responses in 360 comparisons. Never issue a P2 acceptance."""
    _validate(cases, raw_by_alias)
    rows = {r["id"]: _replay(r, raw_by_alias[ROUTE[r["group"]]]) for r in cases}
    total = _summary(rows)
    groups = {g: _summary({k: r for k, r in rows.items() if r["group"] == g}) for g in _GROUPS}
    reasons = []
    if groups["bebas"]["b_matches"] < 10:
        reasons.append("free_b_below_10")
    if total["c_leaks"]:
        reasons.append("c_match")
    if total["asymmetric"]:
        reasons.append("asymmetry")
    return dict(diagnostic_only=True, confirmation=False, p2_approval=None, prompt=p2_extraction.fingerprint(),
                cases_sha256=input_hash(cases), total=total, by_group=groups, rows=rows,
                close_auto=bool(reasons), close_reasons=reasons)
