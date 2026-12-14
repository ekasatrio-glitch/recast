"""Strict two-way claim coverage for the new candidate. Preserve original spans."""
from __future__ import annotations

from recast.evaluation import facts
from recast.indonesian_claims import count_chain, relations, units
from recast.quantity_context import covered
from tools import p2_claims, p2_direction
from tools.pair_data import input_hash


def fingerprint():
    return input_hash(["p2-coverage-v2", p2_direction.fingerprint()])


def resolve(p, h, raw):
    # Reuse schema, verdict, ID ordering, source coverage and offset validation.
    original = p2_claims.resolve(p, h, raw)
    if original["verdict"] != "supported":
        return original
    missing = {k for k in original["missing"] if k.startswith("P")}
    sources = {f"P{i}": u.text for i, u in enumerate(units(p, split=False), 1)}
    chain = len(sources) == 2 and count_chain(p) and count_chain(h)
    for check in original["checks"]:
        key, claim = check["claim_id"], check["claim"]
        ids = {e["id"] for e in check["evidence"]}
        quoted = " ".join(e["text"] for e in check["evidence"])
        if not covered(quoted, claim):
            missing.add(key)
        if chain and key == "H2" and len(ids) < 2 and len(facts(sources["P2"])["numbers"]) < 2:
            missing.add(key)
        atom = relations(claim)
        if len(atom) == 1:
            needed = {k for k, text in sources.items() if atom[0] in relations(text)}
            if len(needed) == 1 and needed.isdisjoint(ids):
                missing.add(key)
    return dict(original, missing=sorted(missing), legacy_missing=original["missing"])


def checked(p, h, replies, *, archived=False):
    if not isinstance(replies, list) or len(replies) not in (1, 2):
        raise ValueError("Jumlah putusan tidak sesuai.")
    if archived:
        # Verify the *old* retry policy before reassessing the final unedited vote.
        p2_claims.checked(p, h, replies)
    first = resolve(p, h, replies[0])
    if len(replies) == 1:
        return first
    if not archived and (first["verdict"] != "supported" or not first["missing"]):
        raise ValueError("Pengulangan tanpa celah bukti.")
    return dict(resolve(p, h, replies[1]), initial_missing=first["missing"])


def request(p, h, complete):
    data, schema = p2_direction.contract(p, h)
    raw = complete(p2_direction.PROMPT, data, schema)
    answer = resolve(p, h, p2_direction.normalize(p, h, raw))
    if answer["verdict"] != "supported" or not answer["missing"]:
        return [raw]
    retry = dict(data, audit=p2_direction.RETRY, ids=answer["missing"])
    return [raw, complete(p2_direction.PROMPT, retry, schema)]
