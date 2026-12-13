"""Answer-key evaluation: does Recast move AI-paraphrased text back toward the author's own writing?

The test uses paragraphs the author wrote before AI tools (the answer key). Each one is
paraphrased by an AI, Recast rewrites the AI version, and the result is compared with the
original. Everything here is standard-library Python and runs without a GPU.
"""

from __future__ import annotations

from collections import Counter
import math
import re
import statistics

# Common Indonesian function words. Their relative frequencies are a classic, topic-independent
# fingerprint of an author's style (the idea behind Burrows' Delta).
FUNCTION_WORDS_ID = """
yang dan di ke dari ini itu dengan untuk pada dalam tidak adalah akan juga oleh karena sebagai atau
dapat bahwa ada telah sudah lebih secara serta tersebut namun tetapi tapi maka jika bila apabila saat
ketika setelah sebelum antara hingga sampai agar supaya sehingga bagi terhadap tentang seperti pun
saja hanya masih belum bukan sangat paling banyak beberapa setiap semua kami kita saya ia mereka
merupakan yaitu yakni sedangkan walaupun meskipun selain demikian begitu lalu kemudian sementara
bisa harus perlu mungkin pula para sebuah suatu
""".split()

WORD = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*", re.UNICODE)
SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[\"'“(\[]?[A-Z0-9])")
NUMBER = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)*(?:\s?%)?")
CITATION = re.compile(r"\[\s*\d+(?:\s*[,–-]\s*\d+)*\s*\]|\([A-Z][^()]{0,80}?,?\s(?:19|20)\d{2}[a-z]?\)")


def words(text: str) -> list[str]:
    return [w.lower() for w in WORD.findall(text)]


def sentences(text: str) -> list[str]:
    flat = re.sub(r"\s+", " ", text).strip()
    return [s for s in SENTENCE_END.split(flat) if s.strip()] if flat else []


def style_features(texts: list[str]) -> dict:
    """Simple, explainable style measurements over one or more paragraphs."""
    all_words = [w for text in texts for w in words(text)]
    lengths = [len(words(s)) for text in texts for s in sentences(text)]
    lengths = [n for n in lengths if n]
    total = max(len(all_words), 1)
    counts = Counter(all_words)
    return {
        "words": len(all_words),
        "sentences": len(lengths),
        "sentence_length_mean": round(statistics.fmean(lengths), 2) if lengths else 0.0,
        "sentence_length_sd": round(statistics.pstdev(lengths), 2) if len(lengths) > 1 else 0.0,
        "word_length_mean": round(statistics.fmean(len(w) for w in all_words), 2) if all_words else 0.0,
        "commas_per_sentence": round(sum(t.count(",") for t in texts) / max(len(lengths), 1), 2),
        "passive_di_per_100_words": round(100 * sum(1 for w in all_words if w.startswith("di") and len(w) > 4 and w not in {"dimana", "diri", "dirinya", "dia", "dinas", "dini", "dinding"}) / total, 2),
        "function_words": {w: counts[w] / total for w in FUNCTION_WORDS_ID if counts[w]},
    }


def cosine(a: dict, b: dict) -> float:
    keys = set(a) | set(b)
    dot = sum(a.get(k, 0) * b.get(k, 0) for k in keys)
    norm = math.sqrt(sum(v * v for v in a.values())) * math.sqrt(sum(v * v for v in b.values()))
    return dot / norm if norm else 0.0


def char_ngrams(text: str, n: int = 3) -> Counter:
    flat = " " + re.sub(r"\s+", " ", text.lower()).strip() + " "
    return Counter(flat[i:i + n] for i in range(len(flat) - n + 1))


def chrf(candidate: str, reference: str, max_n: int = 6, beta: float = 2.0) -> float:
    """Character n-gram F-score (chrF, Popović 2015), 0–100. Higher means closer wording."""
    precisions, recalls = [], []
    for n in range(1, max_n + 1):
        cand, ref = char_ngrams(candidate, n), char_ngrams(reference, n)
        overlap = sum((cand & ref).values())
        if sum(cand.values()) and sum(ref.values()):
            precisions.append(overlap / sum(cand.values()))
            recalls.append(overlap / sum(ref.values()))
    if not precisions:
        return 0.0
    p, r = statistics.fmean(precisions), statistics.fmean(recalls)
    if p + r == 0:
        return 0.0
    return round(100 * (1 + beta ** 2) * p * r / (beta ** 2 * p + r), 2)


def facts(text: str) -> dict:
    """Numbers and citation markers, normalised so 1.5 and 1,5 or 10 % and 10% compare equal."""
    citations = Counter(re.sub(r"\s", "", c) for c in CITATION.findall(text))
    numbers = Counter(re.sub(r"\s", "", n).replace(",", ".") for n in NUMBER.findall(CITATION.sub(" ", text)))
    return {"numbers": numbers, "citations": citations}


def missing_facts(reference: str, candidate: str) -> dict:
    ref, cand = facts(reference), facts(candidate)
    return {kind: sorted((ref[kind] - cand[kind]).elements()) for kind in ref}


def phrase_count(text: str, phrases: list[str]) -> int:
    total = 0
    for phrase in phrases:
        pattern = r"(?<!\w)" + r"\s+".join(re.escape(part) for part in phrase.split()) + r"(?!\w)"
        total += len(re.findall(pattern, text, re.I))
    return total


def style_distance(features: dict, target: dict) -> float:
    """One number for 'how far is this style from the author's': 0 is identical, larger is further."""
    parts = [
        abs(features["sentence_length_mean"] - target["sentence_length_mean"]) / max(target["sentence_length_mean"], 1),
        abs(features["sentence_length_sd"] - target["sentence_length_sd"]) / max(target["sentence_length_sd"], 1),
        abs(features["word_length_mean"] - target["word_length_mean"]) / max(target["word_length_mean"], 1),
        abs(features["commas_per_sentence"] - target["commas_per_sentence"]) / max(target["commas_per_sentence"], 1),
        1 - cosine(features["function_words"], target["function_words"]),
    ]
    return round(statistics.fmean(parts), 4)


def score(rows: list[dict], phrases: list[str] | None = None) -> dict:
    """Compare AI versions and Recast outputs with the author's originals.

    Each row needs 'original', 'ai' and 'recast'. Returns overall numbers and per-paragraph detail.
    closer_to_author measures style only. A style gain is eligible for human assessment
    only if both the test input and the rewrite pass all three content comparisons.
    """
    from .pair_checks import assess_pair  # The checker uses this module's text metrics.

    phrases = phrases or []
    if not rows:
        raise ValueError("No paragraphs to score.")
    for index, row in enumerate(rows):
        for key in ("original", "ai", "recast"):
            if not isinstance(row.get(key), str) or not row[key].strip():
                raise ValueError(f"Paragraph {index + 1} has no '{key}' text.")
    original = style_features([r["original"] for r in rows])
    ai = style_features([r["ai"] for r in rows])
    recast = style_features([r["recast"] for r in rows])
    paragraphs = []
    for row in rows:
        # Matching the original exactly is valid for scoring. This grants no training approval.
        checks = {
            "ai_vs_original": assess_pair(row["original"], row["ai"], approved_copy=True),
            "recast_vs_ai": assess_pair(row["ai"], row["recast"], approved_copy=True),
            "recast_vs_original": assess_pair(row["original"], row["recast"], approved_copy=True),
        }
        paragraphs.append({
            "id": row.get("id"),
            "chrf_ai": checks["ai_vs_original"].chrf,
            "chrf_recast": checks["recast_vs_original"].chrf,
            "content_checks": {
                name: {"status": check.status, "reason": check.reason}
                for name, check in checks.items()
            },
            "content_eligible": all(check.status == "accept" for check in checks.values()),
            "missing_vs_ai": missing_facts(row["ai"], row["recast"]),
            "missing_vs_original": missing_facts(row["original"], row["recast"]),
            "added_vs_ai": missing_facts(row["recast"], row["ai"]),
            "added_vs_original": missing_facts(row["recast"], row["original"]),
            "ai_phrases_ai": phrase_count(row["ai"], phrases),
            "ai_phrases_recast": phrase_count(row["recast"], phrases),
        })

    def strip(features):
        return {k: v for k, v in features.items() if k != "function_words"}

    summary = {
        "paragraphs": len(rows),
        "style_distance_ai": style_distance(ai, original),
        "style_distance_recast": style_distance(recast, original),
        "function_word_similarity_ai": round(cosine(ai["function_words"], original["function_words"]), 4),
        "function_word_similarity_recast": round(cosine(recast["function_words"], original["function_words"]), 4),
        "chrf_ai_mean": round(statistics.fmean(p["chrf_ai"] for p in paragraphs), 2),
        "chrf_recast_mean": round(statistics.fmean(p["chrf_recast"] for p in paragraphs), 2),
        "ai_phrases_ai": sum(p["ai_phrases_ai"] for p in paragraphs),
        "ai_phrases_recast": sum(p["ai_phrases_recast"] for p in paragraphs),
        "paragraphs_losing_facts_vs_ai": sum(1 for p in paragraphs if any(p["missing_vs_ai"].values())),
        "paragraphs_adding_facts_vs_ai": sum(1 for p in paragraphs if any(p["added_vs_ai"].values())),
        "paragraphs_flagged": sum(not p["content_eligible"] for p in paragraphs),
        "features": {"original": strip(original), "ai": strip(ai), "recast": strip(recast)},
    }
    summary["closer_to_author"] = summary["style_distance_recast"] < summary["style_distance_ai"]
    summary["content_eligible"] = summary["paragraphs_flagged"] == 0
    summary["eligible_style_gain"] = summary["content_eligible"] and summary["closer_to_author"]
    return {"summary": summary, "paragraphs": paragraphs}


def split_paragraphs(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text.replace("\f", "\n\n")) if p.strip()]
