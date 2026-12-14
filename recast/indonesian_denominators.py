"""Exact event counts, denominators and scope. Each reader consumes one whole paragraph."""
from __future__ import annotations

import re

from .indonesian_composition import Fact, FORMS
from .indonesian_quantities import NP, WORD, noun
from .indonesian_relations import _minutes
from .indonesian_voice import _lower

_VOICE = {p: a for a, p, _ in FORMS}
_VERBS = set(_VOICE.values())
_PERIOD = rf"selama {WORD} (?:menit|jam|hari|pekan|minggu|bulan|tahun)"
_NUM = re.compile(rf"\b{WORD}\b")
_BANNED = re.compile(r"\b(?:juga|oleh|hanya|dengan|akan|sudah|telah|semua|dari|sisanya|lainnya|terakhir|"
                     r"tersisa|sebelum|setelah|selama|seluruh|masih|baru|tanpa|saja|di|kepada|pada)\b")


def _plain(*values):
    return all(noun(v) and not _BANNED.search(v) and not _NUM.search(v)
               and not any(t in _VERBS or t in _VOICE for t in v.split()) for v in values)


def _record(sents, index, key, calc, context=()):
    u = sents[index - 1]
    return Fact(key, (index,), u.start, u.end, calculation=calc, context=context)


def _containers(lines, sents):
    """A count of containers and an explicit amount for EACH container."""
    if len(lines) == 2:
        m = re.fullmatch(rf"({NP}) ([a-z]+) ({WORD}) ({NP})(?: ({_PERIOD}))?", lines[0])
        n = re.fullmatch(rf"(?:setiap|tiap) ({NP}) (?:memuat|berisi) ({WORD}) (.+)", lines[1])
        if not m or not n or n[1] != m[4] or m[2] not in _VERBS:
            return
        actor, verb, total, item, duration = m.groups()
        amount, what = n.group(2, 3)
    elif len(lines) == 1:
        m = re.fullmatch(rf"(?:({_PERIOD}), )?(?:sebanyak )?({WORD}) ({NP}) "
                         r"(?:yang masing-masing (?:memuat|berisi)|(?:berisi|memuat) masing-masing) "
                         rf"({WORD}) (.+?) (di[a-z]+) (?:oleh )?({NP})", lines[0])
        if not m or m[6] not in _VOICE:
            return
        duration, total, item, amount, what, passive, actor = m.groups()
        verb = _VOICE[passive]
    else:
        return
    if not _plain(actor, item) or not re.fullmatch(r"[A-Za-z-]+(?: [A-Za-z-]+){0,8}", what):
        return
    if any(t in _VOICE or t in _VERBS for t in what.split()):
        return
    count, per = _minutes(total), _minutes(amount)
    parent = ("containers", actor, verb, count, item, duration)
    return (_record(sents, 1, parent, f"{count} {item}"),
            _record(sents, len(lines), ("each", parent, per, what), f"{per} per {item}",
                    (1,) if len(lines) == 2 else ()))


def _partition(lines, sents):
    """Require exactly two different classes and a consistent, explicit total."""
    if len(lines) == 2:
        m = re.fullmatch(rf"({NP}) ([a-z]+) ({WORD}) ({NP})( di {NP})?", lines[0])
        if not m or m[2] not in _VERBS:
            return
        actor, verb, n, item, place = m.groups()
        tail = lines[1]
    elif len(lines) == 1:
        m = re.fullmatch(rf"dari ({WORD}) ({NP}) yang (di[a-z]+) (?:oleh )?({NP})( di {NP})?, (.+)", lines[0])
        if not m or m[3] not in _VOICE:
            return
        n, item, passive, actor, place, tail = m.groups()
        verb = _VOICE[passive]
    else:
        return
    if not _plain(actor, item) or (place and not _plain(place[4:])):
        return
    total = _minutes(n)
    parent = ("partition", actor, verb, total, item, place)
    result = [_record(sents, 1, parent, f"total {total} {item}")]
    parts = tail.split(" dan ")
    if len(parts) != 2:
        return
    counts, labels = [], set()
    for i, clause in enumerate(parts):
        qualifier = r"(?: lainnya| sisanya)?" if i else r"(?: di antaranya)?"
        part = re.fullmatch(rf"({WORD})(?: {re.escape(item)})?{qualifier} "
                            rf"(?:(adalah|merupakan|berisi|memuat) )?({NP})", clause)
        if not part or not _plain(part[3]) or part[3] in labels:
            return
        # A bare class label needs a syntactic link to the earlier total.
        if not part[2] and not re.search(r"\b(?:di antaranya|lainnya|sisanya)\b", clause):
            return
        labels.add(part[3])
        counts.append(_minutes(part[1]))
        kind = "contents" if part[2] in ("berisi", "memuat") else "class"
        result.append(_record(sents, len(lines), (kind, parent, part[3], counts[-1]),
                              f"{counts[-1]}/{total} {part[3]}", (1,) if len(lines) == 2 else ()))
    if sum(counts) == total and result[1].key[0] == result[2].key[0]:
        return tuple(result)


def _responses(lines, sents):
    """Two potentially overlapping outcomes. No inference of disjointness."""
    if len(lines) != 2:
        return
    feedback = rf"({WORD}) ({NP}) (?:memberi|memberikan) masukan (?:tentang|mengenai) ({NP})"
    main = re.fullmatch(rf"(?:sebanyak )?{feedback}", lines[0])
    if main:
        count, unit, topic = main.groups()
        m = re.fullmatch(rf"(?:sebanyak )?({WORD}) {unit} mengeluhkan ({NP}) dan "
                         rf"({WORD}) {unit} mengeluhkan ({NP})", lines[1])
        if not m:
            return
        x, a, y, b = m.groups()
        first = 2
    else:
        m = re.fullmatch(rf"keluhan (?:tentang|mengenai) ({NP}) disampaikan (?:oleh )?({WORD}) dari "
                         rf"({WORD}) ({NP}) yang (?:memberi|memberikan) masukan (?:tentang|mengenai) ({NP})", lines[0])
        n = re.fullmatch(rf"di antara ({WORD}) ({NP}) (?:itu|tersebut), ({WORD}) mengeluhkan ({NP})", lines[1])
        if not m or not n or _minutes(n[1]) != _minutes(m[3]) or n[2] != m[4]:
            return
        a, x, count, unit, topic = m.groups()
        y, b = n.group(3, 4)
        first = 1
    total, u, v = map(_minutes, (count, x, y))
    if not _plain(unit, topic, a, b) or a == b or max(u, v) > total:
        return
    parent = ("feedback", total, unit, topic)
    return (_record(sents, 1, parent, f"{total} {unit}"),
            _record(sents, first, ("complaint", parent, a, u), f"{u}/{total} {a}", (1,) if first == 2 else ()),
            _record(sents, 2, ("complaint", parent, b, v), f"{v}/{total} {b}", (1,)))


def _nested(lines, sents):
    # The denominator of the time-limited outcome is the intermediate group.
    if len(lines) == 3:
        m = re.fullmatch(rf"ada ({WORD}) pelari yang mengikuti lomba", lines[0])
        n = re.fullmatch(rf"({WORD}) pelari (?:mencapai garis akhir|finis)", lines[1])
        k = re.fullmatch(rf"({WORD}) dari ({WORD}) pelari (?:itu|tersebut) finis dalam ({WORD}) (menit|jam|detik)", lines[2])
        if not m or not n or not k or _minutes(n[1]) != _minutes(k[2]):
            return
        x, duration, unit = k.group(1, 3, 4)
        total, finished = m[1], n[1]
    elif len(lines) == 2:
        m = re.fullmatch(rf"dari ({WORD}) peserta lomba lari, ({WORD}) (?:berhasil )?finis", lines[0])
        k = re.fullmatch(rf"di antara yang finis, ({WORD}) (?:finis|menuntaskan lomba) dalam ({WORD}) (menit|jam|detik)", lines[1])
        if not m or not k:
            return
        total, finished = m.groups()
        x, duration, unit = k.groups()
    else:
        return
    t, f, q, d = map(_minutes, (total, finished, x, duration))
    if q <= f <= t:
        parent = ("entrants", "lari", t)
        subgroup = ("finishers", parent, f)
        return (_record(sents, 1, parent, f"total {t}"),
                _record(sents, len(lines) - 1, subgroup, f"{f}/{t}", (1,) if len(lines) == 3 else ()),
                _record(sents, len(lines), ("within", subgroup, q, d, unit), f"{q}/{f} dalam {d} {unit}",
                        (len(lines) - 1,)))


def _visits(lines, sents):
    day = r"(Senin|Selasa|Rabu|Kamis|Jumat|Sabtu|Minggu)"
    if len(lines) == 2:
        m = re.fullmatch(rf"({NP}) melakukan ({WORD}) kunjungan ke ({NP}), semuanya pada hari {day}", lines[0])
        n = re.fullmatch(rf"dalam ({WORD}) kunjungan (?:itu|tersebut) ia (?:juga )?(.+)", lines[1])
        if not m or not n:
            return
        person, count, place, when = m.groups()
        subset, action = n.groups()
    elif len(lines) == 1:
        m = re.fullmatch(rf"dari ({WORD}) kali ({NP}) datang ke ({NP}) pada hari {day}, "
                         rf"({WORD}) kali ia (?:juga )?(.+)", lines[0])
        if not m:
            return
        count, person, place, when, subset, action = m.groups()
    else:
        return
    total, x = _minutes(count), _minutes(subset)
    if x <= total and _plain(person, place) and action.split()[0] in _VERBS:
        parent = ("visits", _lower(person), place, when, total)
        return (_record(sents, 1, parent, f"{total} kunjungan"),
                _record(sents, len(lines), ("during_visits", parent, x, action),
                        f"{x}/{total} kunjungan", (1,) if len(lines) == 2 else ()))


def quantities(sents, lines):
    if any("[" in s or len(s) > 360 for s in lines) or not any(_NUM.search(s) for s in lines):
        return ()
    for parse in (_partition, _containers, _responses, _nested, _visits):
        result = parse(lines, sents)
        if result:
            return result
    return ()
