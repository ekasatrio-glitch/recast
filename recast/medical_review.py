"""Document-level checks for explicit terms and local discourse in Indonesian prose.

These are review signals, not a resolver of clinical concepts or implied referents.
A new error belongs to the changed block that should be restored.
"""

from __future__ import annotations

import re


def _finding(block, kind, severity, message, related=None, term=""):
    def excerpt(text):
        start = max(0, text.casefold().find(term.casefold()) - 80)
        return text[start:start + 300]

    result = {
        "block_id": block["id"], "type": kind, "severity": severity,
        "explanation": f"{block['id']} — {message}",
        "source_excerpt": excerpt(block["source"]), "output_excerpt": excerpt(block["output"]),
    }
    if related and related["id"] != block["id"]:
        result["related_block_id"] = related["id"]
    return result


def _abbr(value):
    return re.fullmatch(r"[A-Za-z][A-Za-z0-9-]{1,15}", value) and sum(c.isupper() for c in value) >= 2


def _norm(value):
    return " ".join(value.casefold().split())


def _definitions(text):
    """Read parenthesized definitions in either order. Never expand a bare acronym."""
    text = text.replace("*", "").replace("_", "")
    for match in re.finditer(r"\(([^()\n]{2,120})\)", text):
        inside = match[1].strip()
        prefix = re.split(r"[,.:;!?()\n]", text[max(0, match.start() - 200):match.start()])[-1]
        tokens = prefix.split()
        if not tokens:
            continue
        if _abbr(inside):
            # Prefer a suffix whose initials match. Translated terms may use
            # a different acronym, so also accept an explicitly delimited phrase.
            phrase = re.split(r"\b(?:dengan|pada|untuk|berupa|adalah|yaitu|atau|dan|mengalami|"
                              r"mencakup|disebut|menderita|menilai|mengukur)\b", prefix, flags=re.I)[-1]
            initials = "".join(t[0] for t in tokens[-len(inside):])
            if initials.casefold() == inside.casefold():
                phrase = " ".join(tokens[-len(inside):])
            short, full = inside, phrase.strip()
        elif _abbr(tokens[-1]):
            short, full = tokens[-1], inside
        else:
            continue
        if re.fullmatch(r"[^\W\d_][\w-]*(?:\s+[^\W\d_][\w-]*){1,9}", full):
            yield short, _norm(full)


def _review_terms(block, known, glossary):
    before = set(_definitions(block["source"]))
    after = set(_definitions(block["output"]))
    for short, full in sorted(before):
        previous, first = known.setdefault(short, (full, block))
        if previous != full:
            yield _finding(block, "abbreviation_conflict", "warning",
                           f"Definisi {short} berbeda dari definisi di {first['id']}. Konfirmasikan kepada penulis.",
                           first, short)
    changed_definitions = {key for key, _ in before ^ after}
    for short in sorted(changed_definitions):
        yield _finding(block, "abbreviation_conflict", "error",
                       f"Definisi {short} ditambahkan, diubah, atau dihapus saat penulisan ulang.",
                       known.get(short, (None, None))[1], short)

    # A later paragraph can drop a defined abbreviation without redefining it.
    # Permit its explicit long form, but never infer an equivalent from medicine.
    source, output = (set(re.findall(r"\b[A-Za-z][A-Za-z0-9-]*\b", block[field]))
                      for field in ("source", "output"))
    for short in sorted(((source ^ output) & known.keys()) - changed_definitions):
        full, first = known[short]
        other = block["output"] if short in source else block["source"]
        if not re.search(r"(?<!\w)" + re.escape(full) + r"(?!\w)", _norm(other)):
            yield _finding(block, "abbreviation_conflict", "error",
                           f"Pemakaian {short} berubah tanpa padanan yang dinyatakan di {first['id']}.",
                           first, short)
    for short, full, pattern in glossary:
        if any(key == short and definition != full for key, definition in before | after):
            changed = any(key == short and definition != full for key, definition in after - before)
            yield _finding(block, "glossary_conflict", "error" if changed else "warning",
                           f"Definisi {short} tidak sesuai dengan glosarium. Periksa padanannya.", term=short)
        elif bool(pattern.search(block["source"])) != bool(pattern.search(block["output"])):
            yield _finding(block, "glossary_conflict", "error",
                           f"Istilah glosarium “{short}” atau padanannya hilang atau muncul tanpa acuan.", term=short)


# Match explicit group names and the scope of the reported population.
_LABEL = (r"(?:[a-z]|[0-9]+|[ivx]+|pertama|kedua|lain(?:nya)?|kontrol|perlakuan|intervensi|"
          r"pembanding|plasebo|kasus|terapi|eksperimen)")
_GROUP = re.compile(rf"\bkelompok\s+({_LABEL})\b(?:\s+(?:dan|atau|serta)\s+({_LABEL})\b)?", re.I)
_ALL = re.compile(r"\b(?:seluruh|semua|keseluruhan)\s+(?:pasien|peserta|subjek|sampel|populasi|responden)\b", re.I)
_MULTIPLE = re.compile(r"\b(?:dua|kedua|tiga|beberapa|[2-9]|\d{2,})\s+kelompok\b", re.I)
_PEOPLE = re.compile(r"\b(?:pasien|peserta|responden|subjek|neonatus|anak|kelompok|kohort|sampel)\b", re.I)
_REFERENCE = re.compile(r"\b(?:(?:kelompok|pasien|peserta|subjek|responden|populasi)\s+(?:ini|itu|tersebut|yang sama)"
                        r"|mereka|di antaranya)\b", re.I)
_PRIOR_CLAIM = re.compile(r"^\s*(?:temuan|hasil|hal)\s+(?:ini|tersebut)\b", re.I)

_CONNECTORS = {
    "akibat": r"oleh (?:karena|sebab) itu|akibatnya|karenanya|sehingga",
    "simpulan": r"dengan demikian|jadi",
    "pertentangan": r"namun|tetapi|akan tetapi|meskipun demikian|meski demikian|walaupun demikian",
    "kebalikan": r"sebaliknya",
    "urutan": r"selanjutnya|kemudian|setelah itu|sesudah itu",
    "sebelumnya": r"sebelumnya|sebelum itu",
    "tambahan": r"selain itu|di samping itu",
}
_TRANSITION = re.compile(r"^\s*(?:" + "|".join(f"(?P<{k}>{v})" for k, v in _CONNECTORS.items()) + r")\b", re.I)


def _focus(text):
    labels = {label.casefold() for match in _GROUP.finditer(text) for label in match.groups() if label}
    if _ALL.search(text):
        labels.add("seluruh")
    return labels


def _reference(text, previous):
    match = _REFERENCE.search(text)
    if not match:
        if not previous and _PRIOR_CLAIM.search(text):
            return "tanpa acuan", set()
        return None, set()
    prefix = text[:match.start()]
    context = prefix if _PEOPLE.search(prefix) else previous
    labels = _focus(context)
    if len(labels) > 1 or _MULTIPLE.search(context):
        return "ambigu", labels
    if not labels and not _PEOPLE.search(context):
        return "tanpa acuan", labels
    return "jelas", labels


def _review_flow(block, previous):
    src, out = block["source"], block["output"]
    old, new = _TRANSITION.match(src), _TRANSITION.match(out)
    before, after = old and old.lastgroup, new and new.lastgroup
    if before != after:
        severity = "warning" if {before, after} == {"tambahan", None} else "error"
        yield _finding(block, "transition", severity,
                       f"Penghubung antarparagraf berubah dari {before or 'tanpa penanda'} "
                       f"menjadi {after or 'tanpa penanda'}. Periksa hubungan logisnya.", previous)

    context = previous["source"] if previous else ""
    initial, original_groups = _reference(src, context)
    final, _ = _reference(out, previous["output"] if previous else "")
    local, output_groups = _reference(out, context)
    if initial in ("ambigu", "tanpa acuan"):
        yield _finding(block, "group_reference", "warning",
                       f"Rujukan dalam draf {initial}. Konfirmasikan acuan yang dimaksud penulis.", previous)
    if final in ("ambigu", "tanpa acuan") and initial != final:
        # If the preceding paragraph lost the antecedent, restoring this
        # unchanged paragraph would do nothing. Flag the responsible block.
        if previous and local != final:
            yield _finding(previous, "group_reference", "error",
                           f"Perubahan di sini membuat rujukan di {block['id']} {final}.", block)
        else:
            yield _finding(block, "group_reference", "error",
                           f"Penulisan ulang menghasilkan rujukan {final}. Periksa konteksnya.", previous)

    a, b = _focus(src), _focus(out)
    if initial == "jelas":
        a |= original_groups
    if local == "jelas":
        b |= output_groups
    if src != out and a != b:
        yield _finding(block, "group_focus", "error",
                       "Fokus kelompok atau cakupan populasi berubah. Cocokkan kembali dengan draf.", previous)


def review_document(paragraphs: list[dict], glossary: dict[str, str]) -> list[dict]:
    """Review unmasked editable blocks in order, without changing either text."""
    terms = []
    for term, value in glossary.items():
        if _abbr(value) and not _abbr(term):
            term, value = value, term
        variants = [r"\s+".join(map(re.escape, item.split())) for item in (term, value)]
        pattern = re.compile(r"(?<!\w)(?:" + "|".join(variants) + r")(?!\w)", re.I)
        terms.append((term, _norm(value), pattern))

    findings, known = [], {}
    previous = None
    for block in paragraphs:
        if previous and previous["section"] != block["section"]:
            previous = None
        findings.extend(_review_terms(block, known, terms))
        findings.extend(_review_flow(block, previous))
        previous = block
    return findings
