"""Development P2 arbiter. Readers propose proofs, only this module decides."""
from __future__ import annotations

import re

from recast import (attachments, indonesian_assertions, indonesian_composition,
                    indonesian_predicates, indonesian_projection, indonesian_relations,
                    indonesian_voice, propositions, quantity_context)
from recast.indonesian_bindings import conflict
from recast.indonesian_claims import proof as clause_proof
from recast.pair_checks import assess_pair
from tools import p2_direction, p2_validated
from tools.p2_composed import _assignment_to_action, _verify
from tools.p2_projection import verify_links
from tools.p2_relations import _spans
from tools.p2_routed import ROUTE, _supports

_FUNCTION = re.compile(r"\b(?:digunakan|berfungsi|dimaksudkan|dirancang) untuk\b", re.I)
_RECEIVE = re.compile(r"\b(?:menerima|diterima)\b", re.I)
_SEND = re.compile(r"\b(?:mengirim(?:kan)?|dikirim(?:kan)?)\b", re.I)
_DIRECT = (propositions.align, quantity_context.cohort)
_READERS = (indonesian_composition.align, indonesian_predicates.align, indonesian_assertions.align_assertions)


def _veto(a, b):
    if _assignment_to_action(a, b) or _assignment_to_action(b, a):
        return "execution_unconfirmed"
    if bool(_FUNCTION.search(a)) != bool(_FUNCTION.search(b)):
        return "function_vs_event"
    if any(_SEND.search(x) and not _RECEIVE.search(x) and _RECEIVE.search(y) and not _SEND.search(y)
           for x, y in ((a, b), (b, a))):
        return "delivery_unconfirmed"
    if propositions.citation_conflict(a, b):
        return "citation_owner"
    return attachments.conflict(a, b) or conflict(a, b) or conflict(b, a)


def _bound(mapping, a, b, answers, verify):
    extra = []
    for direction, p, h in (("forward", a, b), ("reverse", b, a)):
        spans = verify(mapping, direction, p, h, answers[direction])
        if spans is None:
            return None
        extra.extend(spans)
    return extra


def _matching_text(a, b, answers):
    # Require identical normalized text and the corresponding original sentences.
    x, y = quantity_context.forms(a, b)
    if x != y:
        return
    if all(any(e["id"] == f'P{c["sentence"]}' for e in c["evidence"])
           for answer in answers.values() for c in answer["checks"]):
        return "notation"


def _reason(a, b, left, right, answers):
    """Return a proof name, verifiable trace and extra local spans, or a hold."""
    reason = _veto(a, b)
    if reason:
        return False, reason, None, []
    rejects = {v.reason for v in (left, right) if v.status == "reject"}
    numbers = {"numbers_changed", "quantity_changed"}
    if not rejects - numbers:
        if literal := _matching_text(a, b, answers):
            return True, literal, None, []
        for reader in _DIRECT:
            proof = reader(a, b)
            if proof:
                extra = _bound(proof, a, b, answers, _verify)
                return extra is not None, proof.family if extra is not None else "unbound_evidence", proof.trace(), extra or []

    voice = indonesian_voice.compare(a, b)
    if voice and voice["match"] and not rejects:
        bound = _supports(voice, answers)
        return bound, voice["reason"] if bound else "unbound_evidence", voice, []
    if not voice:
        kind = clause_proof(a, b, left, right)
        if kind:
            return True, kind, None, []
        mapping = indonesian_projection.match(a, b)
        if mapping and not rejects - {"numbers_changed"} and (not rejects or mapping.calculated
                or mapping.family in {"denominator", "subset", "restricted_sample"}):
            if all(verify_links(mapping, ans, d) is None for d, ans in answers.items()):
                return True, mapping.family, None, []
        mapping = indonesian_relations.align(a, b)
        if mapping and (not rejects or (rejects == {"numbers_changed"}
                                        and mapping.family in indonesian_relations.NUMERIC)):
            extra = _bound(mapping, a, b, answers, _spans)
            if extra is not None:
                return True, mapping.family, mapping.trace(), extra
    for reader in _READERS:
        proof = reader(a, b)
        if not proof:
            continue
        allowed = {"calculated": numbers, "shared_reference": {"citations_changed"}}.get(proof.family, set())
        # A typed proof must include the citation owner and the complete value
        # relation. A partial voice parse alone cannot overrule that proof.
        if reader == indonesian_composition.align:
            allowed = allowed | {"quantity_changed"}
        if rejects - allowed or proof.family == "channel":
            continue
        if voice and voice["reason"] == "citation_inventory" and proof.family != "shared_reference":
            continue
        if voice and voice["reason"] == "citation_owner" and not all(f.citation for f in proof.left):
            continue
        extra = _bound(proof, a, b, answers, _verify)
        if extra is not None:
            return True, proof.family, proof.trace(), extra
    if "numbers_changed" in rejects and quantity_context.inventory(a) == quantity_context.inventory(b):
        return False, "unresolved_binding", None, []
    return False, (voice or {}).get("reason") or min(rejects, default="rules"), None, []


def screen(a, b, judge, *, archived=False):
    """One decision for both orders, with no labels, archives or model calls inside readers."""
    if any(not isinstance(t, str) or not t.strip() or len(t) > 1200 for t in (a, b)):
        raise ValueError("Diperlukan dua teks sepanjang 1–1.200 karakter.")
    left, right = assess_pair(a, b), assess_pair(b, a)
    answers = {}
    for d, p, h in (("forward", a, b), ("reverse", b, a)):
        try:
            answers[d] = p2_validated.checked(p, h, judge(p, h), archived=archived)
        except (KeyError, TypeError, ValueError):
            answers[d] = dict(verdict="invalid", missing=[], checks=[])
    votes = {v["verdict"] for v in answers.values()}
    model = next(v for v in ("changed", "invalid", "uncertain", "supported") if v in votes)
    gate = dict(rule=left.status, reason=left.reason, reverse_rule=right.status, reverse_reason=right.reason)
    row = dict(model=model, answers=answers, gate=gate, accept=False, status="review", extra=[], proof=None)
    if any(v.status == "incomplete" or v.reason == "copy_requires_approval" for v in (left, right)):
        return dict(row, basis="incomplete_or_copy")
    if model != "supported":
        return dict(row, basis="model_" + model, status="reject" if model == "changed" else "review")
    if any(v["missing"] or not v["checks"] for v in answers.values()):
        return dict(row, basis="incomplete_claim_evidence")
    accepted, basis, proof, extra = _reason(a, b, left, right, answers)
    status = "accept" if accepted else "reject" if basis.startswith("citation_") else "review"
    return dict(row, accept=accepted, status=status, basis=basis, proof=proof, extra=extra)


def infer(a, b, complete_for, *, style="ringan"):
    if style not in ROUTE:
        raise ValueError("Pilih ringan, luas atau bebas.")
    alias = ROUTE[style]
    complete = complete_for(alias)
    def judge(p, h):
        return p2_direction.converted(p, h, p2_validated.request(p, h, complete))
    return dict(screen(a, b, judge), model_alias=alias, style=style, prompt=p2_validated.fingerprint())
