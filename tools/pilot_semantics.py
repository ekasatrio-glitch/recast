"""A second, evidence-based screening result for the pilot, separate from approval.

Run each direction in a fresh request with no reference to the opposite verdict.
A positive screen can identify a valid candidate for two-person review, but it
cannot release a paragraph, change an export or bypass a hard rejection.
"""

from __future__ import annotations

from collections import Counter
import json
import re

from recast.contracts import array_schema, object_schema, validate
from recast.evaluation import facts, sentences, words
from recast.indonesian_frames import alignment
from recast.llm import Cancelled, ModelError, ModelMismatch, RouterError
from recast.pair_checks import assess_pair
from tools.pair_data import input_hash, jsonl, load, read_report
from tools.pair_export import publish
from tools import p2_evidence

# Legacy excerpts are still accepted for archived responses and offline stubs.
SCHEMA = object_schema({
    "verdict": {"type": "string", "enum": ["supported", "changed", "uncertain"]},
    "evidence": {"type": "string", "maxLength": 2000},
    "explanation": {"type": "string", "maxLength": 1000},
})


MULTI_SCHEMA = object_schema({"checks": array_schema(object_schema({
    **SCHEMA["properties"], "sentence": {"type": "string", "maxLength": 2000},
}), 20)})
DIRECTIONS = ("forward", "reverse")
# A second opinion may help review a disputed binding but cannot clear it.
PROTECTED = {"negation_binding", "value_binding", "citation_binding", "measurement_binding", "comparison_changed",
             "population_binding", "time_binding", "group_binding", "route_binding",
             "identifier_changed", "role_binding", "modifier_binding", "relation_binding",
             "claim_changed", "claim_order", "ambiguous_actor", "argument_binding"}
_CUES = re.compile(
    r"\b(?:tidak|tak|belum|bukan|tanpa|hanya|mungkin|pasti|dapat|diduga|sebelum|setelah|"
    r"menyebabkan|disebabkan|akibat|karena|(?:kelompok|lengan|kohort|grup) [\w-]+)\b"
)


def _hold(source, candidate, rule, reverse):
    if PROTECTED.intersection((rule.reason, reverse.reason)):
        return "protected_binding"
    if rule.status != reverse.status:
        return "asymmetric_rules"
    if rule.status == "accept":
        return None
    # A lexical mismatch may mask a second change, e.g. switched owners
    # despite an unchanged sequence of measurements. Keep the votes visible.
    def cues(text):
        return Counter(_CUES.findall(text.casefold().replace("sesudah", "setelah")))
    if cues(source) != cues(candidate):
        return "scope_or_group"
    if any(sum(counts.values()) > 1 for t in (source, candidate) for counts in facts(t).values()):
        return "multiple_anchors"
    return None


def prompt_hash():
    return p2_evidence.fingerprint()


def model_judge(model, seed=42):
    """One fresh request per direction, no shared messages or case metadata."""
    def judge(premise, hypothesis):
        data, schema, _ = p2_evidence.contract(premise, hypothesis)
        return model.complete(p2_evidence.INSTRUCTIONS, data, schema, "equivalence",
                              temperature=0, max_tokens=2048 if len(data["hypothesis"]) > 1 else 1024,
                              seed=seed)
    return judge


def _check(premise, hypothesis, response):
    if isinstance(response, dict) and "H1" in response:
        return p2_evidence.resolve(premise, hypothesis, response)
    targets = sentences(hypothesis)
    multiple = len(targets) > 1
    validate(response, MULTI_SCHEMA if multiple else SCHEMA)
    checks = response["checks"] if multiple else [response]
    if multiple and [c["sentence"] for c in checks] != targets:
        raise ValueError("Kalimat hipotesis tidak lengkap atau tertukar.")
    for item in checks:
        quote = item["evidence"]
        if (len(words(quote)) < 2 or not item["explanation"].strip() or quote not in premise
                or not re.search(r"(?<!\w)" + re.escape(quote.strip()) + r"(?!\w)", premise)):
            raise ValueError("Bukti atau alasan tidak sah.")
    verdicts = {c["verdict"] for c in checks}
    verdict = next(v for v in ("changed", "uncertain", "supported") if v in verdicts)
    return {"verdict": verdict, "checks": checks} if multiple else dict(response)


def screen(source, candidate, judge, *, assess=assess_pair):
    """Keep rules, each independent verdict and the combined review signal separate."""
    rule, reverse = assess(source, candidate), assess(candidate, source)
    record = {"rule": rule.status, "reason": rule.reason, "reverse_rule": reverse.status,
              "reverse_reason": reverse.reason, "screen": rule.status, "checks": [],
              "directions": dict.fromkeys(DIRECTIONS, "skipped")}
    if rule.status not in ("accept", "review") or rule.reason == "copy_requires_approval":
        return record
    record["screen"] = "review"
    if reverse.status not in ("accept", "review") or reverse.reason == "copy_requires_approval":
        return record
    for direction, (premise, hypothesis) in zip(DIRECTIONS, ((source, candidate), (candidate, source))):
        try:
            result = _check(premise, hypothesis, judge(premise, hypothesis))
        except (Cancelled, RouterError, ModelMismatch):
            raise
        except (ValueError, KeyError, TypeError, ModelError):
            record["directions"][direction] = "invalid"
            continue
        record["directions"][direction] = result["verdict"]
        record["checks"].append({"direction": direction, **result})
    record["hold"] = _hold(source, candidate, rule, reverse)
    supported = set(record["directions"].values()) == {"supported"}
    # Only resolve lexical/claim inventories and fully parsed sentence merges.
    # Retain both original decisions so the new route can be audited separately.
    reasons = {rule.reason, reverse.reason}
    if (supported and rule.status == reverse.status == "review"
            and reasons <= {"terms_changed", "claim_changed", "sentence_binding"}):
        proof = alignment(source, candidate)
        if proof and ("sentence_binding" not in reasons or proof == "independent_actions"):
            record["alignment"] = proof
            # These constructions merge claims or restate one whole sentence.
            # Every hypothesis needs the entire corresponding premise, including
            # each clause of the merged text. Free excerpts cannot unlock this.
            complete = all(
                vote.get("checks") and all(item.get("evidence_id") and
                                           item["evidence"] == premise.strip() for item in vote["checks"])
                for vote, premise in zip(record["checks"], (source, candidate)))
            record["hold"] = None if complete else "incomplete_alignment_evidence"
    if any(p2_evidence.missing_anchor(v) for v in record["checks"]):
        record["hold"] = record["hold"] or "missing_evidence_anchor"
    if supported and not record["hold"]:
        passed = rule.status == reverse.status == "accept" or "alignment" in record
        record["screen"] = "accept" if passed else "supported"
    return record


def audit(directory, *, model, claims=False):
    """Score only a prepared train/dev pilot. Never model-process unverified legacy test labels."""
    plan = read_report(directory / "pilot-report.json")
    pairs = load(directory / "pilot-pairs.jsonl")
    if (plan["provisional"] is not False or not plan["manifest_hash"]
            or Counter(p["split"] for p in pairs) != {"train": 40, "dev": 10}
            or input_hash(pairs) != plan["pairs_hash"]):
        raise ValueError("Audit model hanya untuk pilot train/dev terverifikasi.")
    identity = model.medical_identity()
    if not identity.get("weights_sha256"):
        raise ValueError("Identitas bobot lokal untuk audit belum lengkap.")

    check_pair, judge, fingerprint = screen, model_judge(model), prompt_hash()
    if claims:
        from tools import p2_claims
        check_pair, fingerprint = p2_claims.screen, p2_claims.fingerprint()
        def complete(prompt, data, schema):
            return model.complete(prompt, data, schema, "equivalence", temperature=0, max_tokens=1536, seed=42)
        def judge(p, h):
            return p2_claims.request(p, h, complete)
    rows = []
    for p in pairs:
        row = check_pair(p["original"], p["draft"], judge)
        rows.append({"id": p["id"], "pair_hash": p["pair_hash"], **row})
    report = {"model": identity, "pairs_hash": plan["pairs_hash"], "checks_hash": input_hash(rows),
              "prompt_hash": fingerprint, "seed": 42, "rules": dict(Counter(r["rule"] for r in rows)),
              "directions": {d: dict(Counter(r["directions"][d] for r in rows)) for d in DIRECTIONS},
              "checks": dict(Counter(r["screen"] for r in rows))}
    publish(directory, {"pilot-semantic-private.jsonl": jsonl(rows),
                        "pilot-semantic.json": json.dumps(report, ensure_ascii=False, indent=2) + "\n"})
    return report
