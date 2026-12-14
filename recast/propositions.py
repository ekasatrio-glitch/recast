"""Independent, lossless proposition alignment for the development P2 gate.

Read clauses before comparing documents. Each accepted reading consumes every
argument and operator, retaining the original character and sentence offsets
for evidence checks. Unrecognised constructions have no proof.
"""
from __future__ import annotations

from collections import Counter, defaultdict
import re

from .indonesian_claims import _VOICE, units
from .indonesian_composition import Fact, Proof
from .indonesian_predicates import plain
from .indonesian_voice import _lower


_JOIN = re.compile(r";\s+|,?\s+(?:dan|serta|sedangkan|tetapi|namun)\s+", re.I)
_CITE = re.compile(r"\s+(\[\d+\])$")
_PERCENT = re.compile(r"(?<=\d)(?:\s*%|\s+persen\b)")
_VALUE = re.compile(r"\d+(?:[.,]\d+)?(?:%| poin(?: persentase)?| menit| jam| hari| minggu| bulan| tahun)")
_TREND = {"naik": "up", "meningkat": "up", "bertambah": "up",
          "turun": "down", "menurun": "down", "berkurang": "down"}
_BOUND = {"menjadi": "final", "hingga": "limit", "dari": "initial", "sebesar": "delta"}
_STAT = {"rata-rata": "mean", "rerata": "mean", "median": "median"}
_MODE = {"sudah": "telah", "telah": "telah", "belum": "belum", "tidak": "tidak",
         "akan": "akan", "sedang": "sedang", "wajib": "wajib", "harus": "wajib", "boleh": "boleh"}
_ORDER = {"meminta": "request", "diminta": "request",
          "menugaskan": "assignment", "ditugaskan": "assignment"}
_EXCHANGE = {"menyerahkan", "menerima", "mengirim", "mengirimkan"}
_FORMS = (*_VOICE, ("mengecek", "dicek", "pengecekan"), ("menata", "ditata", "penataan"))
_ACTIVE = {v for v, _, _ in _FORMS if " " not in v} - _ORDER.keys() - {"mewajibkan"}
_PASSIVE = {p: v for v, p, _ in _FORMS if v in _ACTIVE}
_NOMINAL = {v: n for v, _, n in _FORMS}
_COUNTS = Counter(_NOMINAL.values())
_EVENT = {n: v for v, n in _NOMINAL.items()
          if v in _ACTIVE and v not in _EXCHANGE and _COUNTS[n] == 1}
_ACTIONS = _ACTIVE | _PASSIVE.keys()
_VERBS = _ACTIONS | _ORDER.keys() | _TREND.keys()
_RESERVED = _VERBS | _MODE.keys() | _BOUND.keys() | set(
    "ini itu ia dia mereka tersebut melalui lewat tanpa masih sedang juga selalu pernah baru "
    "tetapi namun sedangkan baik maupun karena agar untuk bila jika maka menurut sementara "
    "berdasarkan bahkan bahwa hanya sebelum setelah sesudah lalu kemudian seharusnya "
    "sebagian beberapa setiap tiap semua seluruh masing-masing banyak sedikit "
    "satu dua tiga empat lima enam tujuh delapan sembilan sepuluh".split())


def _clauses(text):
    for sentence in units(text, split=False):
        body = sentence.text.removesuffix(".")
        start = 0
        for join in [*_JOIN.finditer(body), None]:
            end = join.start() if join else len(body)
            clause = body[start:end]
            ref = _CITE.search(clause)
            if ref:
                clause = clause[:ref.start()]
            yield (clause, sentence.sentence, sentence.start + start,
                   sentence.start + end, (ref[1],) if ref else ())
            if join:
                start = join.end()


def _owners(text):
    """Find distinctive adjacent words within locally cited clauses.

    Generic attribution phrases such as 'satu studi' do not identify a finding.
    A phrase with multiple owners cannot establish a conflict on its own.
    """
    owners = defaultdict(set)
    excluded = _RESERVED | set("di ke pada dalam adalah studi penelitian lain survei kajian".split())
    for clause, _, _, _, citation in _clauses(text):
        if not citation or "[" in clause:
            continue
        # Temporal context can be repeated in another cited clause under
        # anaphora. It does not by itself identify the cited proposition.
        clause = re.split(r"\b(?:setelah|sebelum|ketika|sesudah)\b", clause.lower())[0]
        tokens = clause.split()
        for x, y in zip(tokens, tokens[1:]):
            if x.isalpha() and y.isalpha() and excluded.isdisjoint((x, y)):
                owners[x, y].add(citation)
    return owners


def citation_conflict(a: str, b: str) -> bool:
    """Veto an unambiguous movement. Absence of a conflict is never proof."""
    if "[" not in a or "[" not in b:
        return False
    parsed = [{f.key: f.citation for f in _read(text)} for text in (a, b)]
    if parsed[0] and parsed[0].keys() == parsed[1].keys():
        return parsed[0] != parsed[1]
    left, right = _owners(a), _owners(b)
    return any(len(left[k]) == len(right[k]) == 1 and left[k] != right[k]
               for k in left.keys() & right.keys())


def _name(tokens):
    return (bool(tokens) and _RESERVED.isdisjoint(tokens)
            and all(not word.endswith("nya") and (word.isalpha() or re.fullmatch("[a-z]+-[a-z]+", word))
                    for word in tokens)
            and plain(" ".join(tokens)))


def _operator(tokens):
    if tokens and tokens[-1] in _MODE:
        return tokens[:-1], _MODE[tokens[-1]]
    return tokens, ""


def _cut(tokens, markers):
    """Split on exactly one marker. Never choose between competing roles."""
    found = [i for i, word in enumerate(tokens) if word in markers]
    if len(found) == 1:
        i = found[0]
        return tokens[:i], tokens[i], tokens[i+1:]


def _change(tokens):
    cut = _cut(tokens, _TREND)
    if not cut:
        return
    head, verb, tail = cut
    metric, op = _operator(head)
    if not _name(metric):
        return
    bound = "delta" if tail else "unspecified"
    if tail and tail[0] in _BOUND:
        bound, tail = _BOUND[tail[0]], tail[1:]
    value = " ".join(tail)
    if bound == "unspecified" or _VALUE.fullmatch(value):
        return ("trend", metric, op, _TREND[verb], bound, value)


def _level(tokens, previous):
    """Bind a statistic and value to a location, allowing one explicit antecedent."""
    if len(tokens) < 4 or not _VALUE.fullmatch(tokens[-1]):
        return
    head = tokens[:-1]
    if head[-1] in ("adalah", "sebesar"):
        head = head[:-1]
    cut = _cut(head, ("di", "pada"))
    if not cut:
        return
    subject, prep, location = cut
    context = ()
    if subject and subject[0] in _STAT:
        stat, metric = _STAT[subject[0]], subject[1:]
    elif not subject and location and len(previous) == 1 and previous[0].key[0] == "level":
        _, stat, metric, prev_prep, prev_location, _ = previous[0].key
        ref = location[-1]
        if prep != prev_prep or (ref != "nilainya" and
                (not ref.endswith("nya") or _STAT.get(ref[:-3]) != stat)):
            return
        location = (*location[:-2], location[-2].removesuffix(",")) if len(location) > 1 else ()
        if location == prev_location:
            return
        context = previous[0].anchors
    else:
        return
    if _name(metric) and _name(location):
        return ("level", stat, metric, prep, location, tokens[-1]), context


def _transfer(subject, op, verb, tail):
    # Only a positive handover can be read from its recipient's perspective.
    # Dispatch alone makes no assertion about successful delivery.
    if op not in ("", "telah"):
        return
    channel = ()
    via = _cut(tail, ("lewat", "melalui"))
    if via:
        tail, _, channel = via
        if not _name(channel):
            return
    split = _cut(tail, ("dari", "kepada"))
    if not split:
        return
    item, prep, other = split
    if not _name(item) or not _name(other) or other == subject:
        return
    if verb == "menerima" and prep == "dari":
        return ("handover", other, op, item, subject, channel)
    if verb != "menerima" and prep == "kepada":
        return ("handover" if verb == "menyerahkan" else "dispatch", subject, op, item, other, channel)


def _ordinary(subject, op, verb, patient):
    if _name(subject) and _name(patient) and subject != patient:
        return ("action", subject, op, "memeriksa" if verb == "mengecek" else verb, patient)


def _action(tokens):
    # Resolve the patient of a nominal predicate only with explicit
    # 'terhadap'. An adjacent noun might denote its agent or its possessor.
    if len(tokens) > 2 and tokens[0] in _EVENT and tokens[1] == "terhadap":
        nominal = _cut(tokens[2:], ("dilakukan",))
        if not nominal or nominal[2][:1] != ("oleh",):
            return
        patient, op = _operator(nominal[0])
        if op in ("wajib", "boleh"):
            return
        return _ordinary(nominal[2][1:], op, _EVENT[tokens[0]], patient)
    cut = _cut(tokens, _ACTIONS)
    if not cut:
        return
    head, verb, tail = cut
    subject, op = _operator(head)
    if verb in _PASSIVE:
        if op in ("wajib", "boleh"):
            return
        tail = tail[1:] if tail[:1] == ("oleh",) else tail
        agent = _cut(tail, ("kepada", "dari"))
        if agent:
            tail, prep, other = agent
            remainder = (prep, *other)
        else:
            remainder = ()
        subject, tail, verb = tail, (*subject, *remainder), _PASSIVE[verb]
    if verb in _EXCHANGE:
        if _name(subject):
            return _transfer(subject, op, verb, tail)
        return
    return _ordinary(subject, op, verb, tail)


def _directive(tokens):
    cut = _cut(tokens, _ORDER)
    if not cut:
        return
    head, order, rest = cut
    sender, op = _operator(head)
    split = _cut(rest, _ACTIVE)
    if not split:
        return
    actor, verb, obj = split
    if actor[-1:] == ("untuk",):
        actor = actor[:-1]
    if order.startswith("di"):
        if op in ("wajib", "boleh"):
            return
        sender, actor = (actor[1:] if actor[:1] == ("oleh",) else actor), sender
    if sender == actor or not _name(sender) or not _name(actor) or not _name(obj):
        return
    return ("directive", sender, op, _ORDER[order], actor, verb, obj)


def _deadline(tokens, previous):
    if (len(previous) != 1 or previous[0].key[0] != "directive"
            or tokens[-1:] not in (("ditentukan",), ("ditetapkan",))):
        return
    head, mode = _operator(tokens[:-1])
    if head[:2] == ("batas", "waktu"):
        head = head[2:]
    elif head[:1] == ("tenggat",):
        head = head[1:]
    else:
        return
    if head[-1:] == ("tersebut",):
        head = head[:-1]
    action = previous[0].key
    if head == (_NOMINAL[action[5]],) and mode:
        return ("deadline", action, mode), previous[0].anchors


def _read(text):
    if not 0 < len(text) <= 1200:
        return ()
    result = []
    for clause, sentence, start, end, citation in _clauses(text):
        if sentence > 8 or not 0 < len(clause) <= 400:
            return ()
        # A single trailing marker on a coordination may cover one clause or
        # the entire sentence. Do not infer either assignment.
        if (result and result[-1].anchors == (sentence,)
                and bool(result[-1].citation) != bool(citation)):
            return ()
        tokens = tuple(_PERCENT.sub("%", _lower(clause)).split())
        key = _change(tokens) or _directive(tokens) or _action(tokens)
        context = ()
        if not key:
            dependent = _level(tokens, result) or _deadline(tokens, result)
            if not dependent:
                return ()
            key, context = dependent
        result.append(Fact(key, (sentence,), start, end, citation, context=context))
    if len({f.key for f in result}) != len(result):
        return ()
    return tuple(result)


def align(a: str, b: str) -> Proof | None:
    if a == b:
        return
    left, right = _read(a), _read(b)
    if not left or not right or {f.identity for f in left} != {f.identity for f in right}:
        return
    if [f.identity for f in left] != [f.identity for f in right]:
        # Never reorder dependent requests, transfers, or an implied event sequence.
        if not all(f.key[0] in ("trend", "level") and f.citation for f in left):
            return
        if len({f.key[:-1] for f in left}) != len(left):
            return
    return Proof("propositions", left, right)
