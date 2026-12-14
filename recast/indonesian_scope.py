"""Readers for cross-sentence modifiers. None may drop an unmatched clause."""
from __future__ import annotations

import re

from .indonesian_predicates import ACT, PAS, NOM, _NOMINAL, _PASSIVE, action, plain, read_clause
from .indonesian_composition import Fact
from .indonesian_quantities import NP, WORD
from .indonesian_voice import _lower

REF = r"(\[\d+\])"
NAME = r"[A-Za-z-]+(?: [A-Za-z-]+){0,3}?"
DUR = rf"{WORD} (?:menit|jam|hari|minggu|bulan|tahun)"
DAY = r"(?:Senin|Selasa|Rabu|Kamis|Jumat|Sabtu|Minggu)"


def fact(u, key, cite="", *, context=(), offset=0, stop=None):
    return Fact(key, (u.sentence,), u.start + offset, u.end if stop is None else u.start + stop,
                (cite,) if cite else (), context=context)


def shared_reference(sents, ls):
    """A single marker may cover two *methods of the same predicate*."""
    if len(ls) == 2:
        first = re.fullmatch(rf"({NAME}) ({ACT}) ({NAME}) melalui ({NP}) {REF}", ls[0])
        second = re.fullmatch(rf"({NAME}) juga menggunakan ({NP}) untuk ({ACT}) ({NAME}) {REF}", ls[1])
        if not first or not second or first.group(1, 2, 3, 5) != second.group(1, 3, 4, 5):
            return
        actor, verb, obj, method, cite = first.groups()
        tool = second[2]
    elif len(ls) == 1:
        merged = re.fullmatch(rf"({NAME}) ({PAS}) oleh ({NAME}) melalui ({NP}) dan dengan bantuan ({NP}) {REF}", ls[0])
        if not merged:
            return
        obj, passive, actor, method, tool, cite = merged.groups()
        verb = _PASSIVE[passive]
    else:
        return
    if all(map(plain, (actor, obj, method, tool))) and method != tool:
        base = ("method", _lower(actor), verb, _lower(obj))
        return (fact(sents[0], (*base, "via", method), cite),
                fact(sents[-1], (*base, "using", tool), cite))


def sequence(sents, ls):
    """A dated event can serve as the explicit antecedent of 'setelah'."""
    if len(ls) == 2:
        a = re.fullmatch(rf"({NP}) ({PAS}) pada ({NAME}) {REF}", ls[0])
        b = re.fullmatch(rf"setelah ({NOM}), (.+) {REF}", ls[1])
        if not a or not b or _PASSIVE[a[2]] != _NOMINAL[b[1]]:
            return
        topic, verb, when, ref = a.groups()
        outcome, ref2 = b.group(2, 3)
    elif len(ls) == 1:
        m = re.fullmatch(rf"(.+) {REF} setelah ({NP}) ({PAS}) pada ({NAME}) {REF}", ls[0])
        if not m:
            return
        outcome, ref2, topic, verb, when, ref = m.groups()
    else:
        return
    if "[" in outcome or not plain(topic) or not plain(when):
        return
    first = ("dated", _lower(topic), verb, when)
    return (fact(sents[0], first, ref),
            fact(sents[-1], ("after", first, outcome), ref2, context=(1,) if len(ls) == 2 else ()))


def instruction(sents, ls):
    if len(ls) == 2:
        m = re.fullmatch(rf"({NAME}) mempelajari ({NOM}) ({NP}) di ({NAME}) {REF}", ls[0])
        n = re.fullmatch(rf"mereka juga belajar ({ACT}) ({NP}) di ({NAME}) {REF}", ls[1])
        if not m or not n or m[4] != n[3]:
            return
        actor, nominal, x, place, cite = m.groups()
        verb, verb2, y, cite2 = _NOMINAL[nominal], n[1], n[2], n[4]
    elif len(ls) == 1:
        m = re.fullmatch(rf"di ({NAME}), ({NAME}) belajar ({ACT}) ({NP}) {REF} dan ({ACT}) ({NP}) {REF}", ls[0])
        if not m:
            return
        place, actor, verb, x, cite, verb2, y, cite2 = m.groups()
    else:
        return
    if all(map(plain, (place, actor, x, y))):
        return (fact(sents[0], ("learn", actor, verb, x, place), cite),
                fact(sents[-1], ("learn", actor, verb2, y, place), cite2))


def reported(sents, ls):
    if len(ls) == 2:
        a = re.fullmatch(rf"laporan menyebut ({NP}) (hilang|rusak|hilang kontak) {REF}", ls[0])
        b = re.fullmatch(rf"({NAME}) kemudian ({ACT}) ({NP}) {REF}", ls[1])
        if not a or not b:
            return
        x, condition, ref = a.groups()
        actor, verb, y, ref2 = b.groups()
    elif len(ls) == 1:
        m = re.fullmatch(rf"setelah ({NP}) dilaporkan (hilang|rusak|hilang kontak) {REF}, "
                         rf"({NP}) ({PAS}) oleh ({NAME}) {REF}", ls[0])
        if not m:
            return
        x, condition, ref, y, passive, actor, ref2 = m.groups()
        verb = _PASSIVE[passive]
    else:
        return
    if all(map(plain, (x, y, actor))):
        event = ("reported", x, condition)
        return (fact(sents[0], event, ref), fact(sents[-1], ("after", event, actor, verb, y), ref2))


def _finding(s):
    # Retain who holds an opinion or reports a measurement.
    a = re.fullmatch(rf"((?:sebagian |beberapa )?{NAME}) menilai (.+)", s)
    b = re.fullmatch(rf"menurut ((?:sebagian |beberapa )?{NAME}), (.+)", s)
    if a or b:
        return ("opinion", *(a or b).groups())
    a = re.fullmatch(rf"({NAME}) merasa (.+) (?:saat|ketika) ({NP}) (?:tetap )?menyala (?:hingga|sampai) (.+)", s)
    if a:
        return ("perception", *a.groups())
    a = re.fullmatch(rf"({NAME}) (?:justru )?(melaporkan|mencatat) (.+)", s)
    b = re.fullmatch(rf"(.+) menurut (laporan|catatan) ({NAME})", s)
    if not (a or b):
        return
    reporter, source, claim = a.groups() if a else b.group(3, 2, 1)
    attribution = {"melaporkan":"laporan", "mencatat":"catatan"}.get(source, source)
    claim = re.sub(r"^(penurunan|peningkatan) (.+)$", lambda m: m[2]+(" turun" if m[1]=="penurunan" else " naik"), claim)
    claim = re.sub(r" (?:yang makin|bertambah) (panjang|pendek|lama|singkat)$", r" bertambah \1", claim)
    return ("report", _lower(reporter), attribution, claim)


def findings(sents, ls):
    out = []
    for u, line in zip(sents, ls):
        start = 0
        for cut in [*re.finditer(r", (?:sementara|sedangkan) ", line), None]:
            end = cut.start() if cut else len(line)
            m = re.fullmatch(rf"([^\[\]]+) {REF}", line[start:end])
            if not m or not (key := _finding(m[1])):
                return
            out.append(fact(u, key, m[2], offset=start, stop=end))
            if cut:
                start = cut.end()
    return tuple(out)


def _study_event(s):
    a = re.fullmatch(rf"({NP}) (dibuka|ditutup|direnovasi|dipindahkan|diterapkan|ditata ulang|diluncurkan|diperluas)", s)
    b = re.fullmatch(rf"(pembukaan|penutupan|renovasi|pemindahan|penerapan|penataan ulang|peluncuran|perluasan) ({NP})", s)
    if a:
        return {"dibuka":"pembukaan", "ditutup":"penutupan", "direnovasi":"renovasi",
                "dipindahkan":"pemindahan", "diterapkan":"penerapan", "ditata ulang":"penataan ulang",
                "diluncurkan":"peluncuran", "diperluas":"perluasan"}[a[2]], a[1]
    if b:
        return b.groups()


def causality(sents, ls):
    """An observation and an explicit negative causal test. Never imply proof."""
    if len(ls) != 2:
        return
    front = re.fullmatch(r"(?:setelah|seusai|sesudah) (.+), (.+)", ls[0])
    back = re.fullmatch(r"(.+) (?:setelah|seusai|sesudah) (.+)", ls[0])
    if not (front or back):
        return
    event, observation = front.groups() if front else back.group(2, 1)
    change = re.fullmatch(rf"({NP}) (menurun|turun|berkurang|meningkat|naik|bertambah)", observation)
    relation = _study_event(event)
    if not change or not relation or not plain(change[1]):
        return
    metric = change[1]
    up = change[2] in ("meningkat", "bertambah", "naik")
    trend = "(?:peningkatan|kenaikan|pertambahan)" if up else "(?:penurunan|pengurangan)"
    ref = rf"{relation[0]} (?:itu|tersebut|{re.escape(relation[1])})"
    outcome = rf"{trend} (?:itu|tersebut|{re.escape(metric)})"
    active = re.fullmatch(rf"({NAME}) (tidak|belum) menguji apakah {ref} menyebabkan {outcome}", ls[1])
    passive = re.fullmatch(rf"hubungan sebab akibat antara {ref} dan {outcome} (tidak|belum) diuji oleh ({NAME})", ls[1])
    if not (active or passive):
        return
    actor, neg = active.groups() if active else passive.group(2, 1)
    if plain(actor):
        observed = ("after", relation, metric, "up" if up else "down")
        return (fact(sents[0], observed),
                fact(sents[1], ("test_cause", actor, neg, relation, observed), context=(1,)))


def hypothesis(sents, ls):
    if len(ls) == 2:
        m = re.fullmatch(rf"({NAME}) meneliti ({NP})", ls[0])
        n = re.fullmatch(r"mereka tidak menguji hipotesis bahwa (.+)", ls[1])
        if not m or not n:
            return
        actor, topic = m.groups()
        claim = n[1]
    elif len(ls) == 1:
        m = re.fullmatch(rf"penelitian (?:tentang|mengenai) ({NP}) dilakukan (?:oleh )?({NAME}) "
                         r"tanpa menguji hipotesis bahwa (.+)", ls[0])
        if not m:
            return
        topic, actor, claim = m.groups()
    else:
        return
    a = re.fullmatch(rf"({NP}) menyebabkan ({NP})", claim)
    b = re.fullmatch(rf"({NP}) disebabkan oleh ({NP})", claim)
    if not (a or b):
        return
    cause, effect = a.groups() if a else b.group(2, 1)
    if plain(actor) and plain(topic) and plain(cause) and effect in (topic, topic.split()[0]+" itu", topic.split()[0]+" tersebut"):
        return (fact(sents[0], ("research", actor, topic)),
                fact(sents[-1], ("hypothesis_not_tested", actor, cause, topic), context=(1,) if len(ls) == 2 else ()))


READERS = (shared_reference, sequence, instruction, reported, findings, causality, hypothesis)


def handoff(sents, ls):
    """A relative clause about the same object, with explicit recipient and reviewer."""
    if len(ls) == 2:
        a = re.fullmatch(rf"({NAME}) ({ACT}) ({NP}) kepada ({NAME})", ls[0])
        b = re.fullmatch(rf"({NAME}) ({ACT}) ({NP}) (?:itu|tersebut)( dengan {NAME})?", ls[1])
        if not a or not b or a[3] != b[3]:
            return
        giver, transfer, obj, recipient = a.groups()
        reviewer, task, _, manner = b.groups()
    elif len(ls) == 1:
        m = re.fullmatch(rf"({NP}) yang ({PAS}) (?:oleh )?({NAME}) kepada ({NAME}) "
                         rf"({PAS})( dengan {NAME})? oleh ({NAME})", ls[0])
        if not m:
            return
        obj, verb1, giver, recipient, verb2, manner, reviewer = m.groups()
        transfer, task = _PASSIVE[verb1], _PASSIVE[verb2]
    else:
        return
    if all(map(plain, (giver, obj, recipient, reviewer))):
        thing = _lower(obj)
        return (fact(sents[0], ("transfer", _lower(giver), transfer, thing, _lower(recipient))),
                fact(sents[-1], ("act", _lower(reviewer), task, thing, manner), context=(1,) if len(ls)==2 else ()))


def two_tasks(sents, ls):
    """One activity and two explicitly attributed tasks. Handle shared context once."""
    if not 1 <= len(ls) <= 3:
        return
    offset = 0
    parent = None
    if len(ls) == 1:
        front = re.fullmatch(rf"(?:saat ({ACT})|dalam ({NOM})) ({NP}), (.+)", ls[0])
        group = re.fullmatch(rf"(dalam|selama {DUR}) ({NOM}) ({NP}) oleh ({NAME}), (.+)", ls[0])
        if group:
            time, op, obj, who, text = group.groups()
            header = action(f"{who} {_NOMINAL[op]} {obj}" + ("" if time=="dalam" else " "+time))
            if not header:
                return
            offset = group.start(5)
            parent = fact(sents[0], header, stop=offset-2)
        elif front and plain(front[3]):
            text = front[4]
            offset = front.start(4)
            parent = fact(sents[0], ("during", front[1] or _NOMINAL[front[2]], front[3]), stop=offset-2)
        else:
            return
    else:
        header = action(ls[0])
        if not header:
            return
        parent = fact(sents[0], header)
        text = ls[1]
    if len(ls) == 3:
        tasks = [(sents[1], ls[1], 0), (sents[2], ls[2], 0)]
    else:
        if text.count(" dan ") != 1:
            return
        x, y = text.split(" dan ")
        tasks = [(sents[-1], x, offset), (sents[-1], y, offset+len(x)+5)]
    result = [parent]
    for u, part, pos in tasks:
        m = re.fullmatch(rf"([^\[\]]+?)(?: {REF})?", part)
        if not m or not (key := action(m[1])):
            return
        result.append(fact(u, key, m[2], offset=pos, stop=pos+len(part),
                           context=(1,) if len(ls)>1 else ()))
    if result[1].key[1] != result[2].key[1]:
        return tuple(result)


def concurrent(sents, ls):
    if len(ls) != 2:
        return
    parts = re.fullmatch(r"(.+) (?:saat|sementara|ketika) (.+)", ls[0])
    rest = re.fullmatch(r"(?:mereka|keduanya) (bekerja sama .+)", ls[1])
    if not parts or not rest:
        return
    x, y = [action(t) for t in parts.groups()]
    if not x or not y or x[1] == y[1]:
        return
    return (fact(sents[0], ("simultaneous", x)), fact(sents[0], ("simultaneous", y)),
            fact(sents[1], ("together", tuple(sorted([x[1], y[1]])), rest[1]), context=(1,)))


def uncertainty(sents, ls):
    if len(ls) == 2:
        approved, attitude = ls
    elif len(ls) == 1:
        a = re.fullmatch(r"(?:meski|meskipun|walaupun) (.+), (.+)", ls[0])
        b = re.fullmatch(r"(.+) (?:meski|meskipun|walaupun) (.+)", ls[0])
        if not (a or b):
            return
        approved, attitude = a.groups() if a else b.group(2, 1)
    else:
        return
    key = action(approved)
    # Both forms explicitly assert approval. Keep doubt and its owner separate.
    if (key and key[2] in ("", "telah") and key[3] == "menyetujui"
            and re.fullmatch(rf"{NAME} (?:belum yakin|masih ragu|tidak yakin|sudah yakin) .+", attitude)):
        return (fact(sents[0], ("approved", key[1], *key[3:])),
                fact(sents[-1], ("attitude", attitude)))


def prohibition(sents, ls):
    if len(ls) == 2:
        m = re.fullmatch(rf"({NAME}) melarang ({NAME}) ({ACT}) ({NP})", ls[0])
        n = re.fullmatch(r"ia (tidak menjamin .+)", ls[1])
        if not m or not n:
            return
        who, agent, verb, obj = m.groups()
        guarantee = n[1]
    elif len(ls) == 1:
        m = re.fullmatch(rf"({NAME}) tidak diizinkan ({ACT}) ({NP}) oleh ({NAME}) yang juga (tidak menjamin .+)", ls[0])
        if not m:
            return
        agent, verb, obj, who, guarantee = m.groups()
    else:
        return
    if all(map(plain, (who, agent, obj))) and who != agent:
        return (fact(sents[0], ("forbid", who, agent, verb, obj)),
                fact(sents[-1], ("disclaimer", who, read_clause(guarantee))))


def recurrence(sents, ls):
    if len(ls) == 2:
        a = re.fullmatch(rf"selama ({DUR}), ({NAME}) ((?:{ACT}) {NP}) (setiap [a-z]+)", ls[0])
        b = re.fullmatch(rf"ia juga ((?:{ACT}) {NP}) (setiap [a-z]+) selama periode itu", ls[1])
        if not a or not b or a[4] != b[2]:
            return
        span, who, first, interval = a.groups()
        second = b[1]
    elif len(ls) == 1:
        m = re.fullmatch(rf"({NAME}) (setiap [a-z]+) ((?:{ACT}) {NP}) dan ((?:{ACT}) {NP}) selama ({DUR})", ls[0])
        if not m:
            return
        who, interval, first, second, span = m.groups()
    else:
        return
    if plain(who):
        return (fact(sents[0], ("repeat", span, interval, _lower(who), first)),
                fact(sents[-1], ("repeat", span, interval, _lower(who), second)))


def onset(sents, ls):
    if len(ls) == 2:
        a = re.fullmatch(rf"({NAME}) mulai (merenovasi|membangun|meneliti|memeriksa|menata|mengamati) ({NP}) "
                         rf"((?:sebelum|setelah) {NP})", ls[0])
        b = re.fullmatch(rf"({NP}) berlangsung (?:selama )?({DUR})", ls[1])
        if not a or not b:
            return
        who, verb, what, relative = a.groups()
        nominal = dict(merenovasi="renovasi", membangun="pembangunan", meneliti="penelitian",
                       memeriksa="pemeriksaan", menata="penataan", mengamati="pengamatan")[verb]
        if nominal != b[1]:
            return
        duration = b[2]
    elif len(ls) == 1:
        m = re.fullmatch(rf"([a-z]+) ({NP}) yang dimulai (?:oleh )?({NAME}) ((?:sebelum|setelah) {NP}) "
                         rf"berlangsung (?:selama )?({DUR})", ls[0])
        if not m:
            return
        nominal, what, who, relative, duration = m.groups()
    else:
        return
    if all(map(plain, (who, what))):
        return (fact(sents[0], ("onset", who, nominal, what, relative)),
                fact(sents[-1], ("duration", nominal, what, duration)))


def prerequisite(sents, ls):
    if len(ls) == 2:
        a = re.fullmatch(rf"({NAME}) ((?:{ACT}) {NP}) (sebelum|sesudah|setelah) ({NP})", ls[0])
        b = re.fullmatch(r"([a-z]+) ([a-z]+) (?:itu|tersebut), mereka memastikan (.+)", ls[1])
        if not a or not b or b[1] != a[3] or b[2] != a[4].split()[0]:
            return
        who, first, when, event = a.groups()
        second = b[3]
        stop, start = None, 0
    elif len(ls) == 1:
        m = re.fullmatch(rf"(sebelum|sesudah|setelah) ({NP}), ({NAME}) ((?:{ACT}) {NP}) dan memastikan (.+)", ls[0])
        if not m:
            return
        when, event, who, first, second = m.groups()
        stop, start = m.end(4), m.start(5)
    else:
        return
    checked = action(second)
    if plain(who) and plain(event) and checked:
        return (fact(sents[0], ("relative", when, event, who, first), stop=stop),
                fact(sents[-1], ("verify", when, event, who, checked), offset=start))


def deadline(sents, ls):
    if len(ls) != 2:
        return
    m = re.fullmatch(rf"({NAME}) meminta calon anggota (klub [a-z]+) mendaftar paling lambat ({DAY})", ls[0])
    n = re.fullmatch(rf"klub bertemu setiap ({DAY}) selama ({DUR})", ls[1])
    if m and n:
        who, club, limit = m.groups()
        weekday, span = n.groups()
        x, y = sents
    else:
        a = re.fullmatch(rf"selama ({DUR}),? (klub [a-z]+) bertemu setiap ({DAY})", ls[0])
        b = re.fullmatch(rf"calon anggota diminta (?:oleh )?({NAME}) untuk mendaftar (?:paling lambat|selambat-lambatnya) ({DAY})", ls[1])
        if not a or not b:
            return
        span, club, weekday = a.groups()
        who, limit = b.groups()
        y, x = sents
    return (fact(x, ("request", who, club, "registration", "inclusive", limit)),
            fact(y, ("meet", club, weekday, span)))


READERS += (handoff, two_tasks, concurrent, uncertainty, prohibition, recurrence, onset, prerequisite, deadline)


def assigned_tasks(sents, ls):
    """Requested goal, two actual sub-tasks and a separate inspection."""
    if len(ls) == 3:
        req = re.fullmatch(rf"({NAME}) meminta ({NAME}) (?:untuk )?({ACT}) ({NP})", ls[0])
        if not req:
            return
        boss, who, purpose, site = req.groups()
        body = ls[1]
    elif len(ls) == 2:
        req = re.fullmatch(rf"atas permintaan ({NAME}) untuk ({ACT}) ({NP}), (.+) di sana", ls[0])
        if not req:
            return
        boss, purpose, site, body = req.groups()
        who = None
    else:
        return
    pair = re.fullmatch(rf"({NAME}) ((?:{ACT}) {NP}) dan ((?:{ACT}) {NP})", body)
    check = action(ls[-1])
    if not pair or not check or (who and _lower(who) != _lower(pair[1])):
        return
    actor = _lower(pair[1])
    if not (all(map(plain, (boss, actor, site))) and len({_lower(boss), actor, check[1]})==3
            and check[3] in ("memeriksa","meninjau","mengecek") and check[4] in (site,site+" itu",site+" tersebut")
            and not check[2] and not any(check[5:])):
        return
    return (fact(sents[0], ("request_goal", _lower(boss), actor, purpose, site)),
            fact(sents[-2], ("performed", actor, pair[2], pair[3])),
            fact(sents[-1], ("inspection", check[1], check[3], site)))


def unknown_time(sents, ls):
    if len(ls) == 3:
        m = re.fullmatch(rf"({NAME}) terlambat", ls[0])
        n = re.fullmatch(rf"({NAME}) tidak tahu kapan ({NAME}) akan tiba", ls[1])
        p = re.fullmatch(r"sebagian (.+) dan sebagian (.+)", ls[2])
        if not m or not n or not p or n[2] != m[1].split()[0]:
            return
        vehicle, group, x, y = m[1], n[1], p[1], p[2]
        cut = None
    elif len(ls) == 1:
        m = re.fullmatch(rf"tanpa mengetahui waktu kedatangan ({NAME}) yang terlambat, sebagian ({NAME}) "
                         r"(menunggu .+), sementara yang lain (.+)", ls[0])
        if not m:
            return
        vehicle, group, x, y = m.groups()
        cut = m.end(3)
    else:
        return
    y = y.replace("berjalan kaki menuju ", "berjalan kaki ke ")
    if (plain(vehicle) and plain(group) and re.fullmatch(rf"menunggu di {NAME}", x)
            and re.fullmatch(rf"berjalan kaki ke {NAME}", y)):
        return (fact(sents[0], ("delayed", vehicle), stop=cut),
                fact(sents[len(ls)//2], ("unknown_arrival", group, vehicle), stop=cut),
                fact(sents[-1], ("some", group, x), stop=cut),
                fact(sents[-1], ("others", group, y), offset=cut or 0))


def unknown_reason(sents, ls):
    if len(ls) == 3:
        event = re.fullmatch(rf"({NP}) (rusak|hilang|terlambat|tertunda)", ls[0])
        unaware = re.fullmatch(rf"({NAME}) tidak (?:tahu|mengetahui) penyebabnya", ls[1])
        if not event or not unaware:
            return
        obj, outcome, actor = event[1], event[2], unaware[1]
    elif len(ls) == 2:
        m = re.fullmatch(rf"({NAME}) tidak (?:tahu|mengetahui) (?:alasan|penyebab) "
                         rf"(rusak|hilang|terlambat|tertunda)nya ({NP})", ls[0])
        if not m:
            return
        actor, outcome, obj = m.groups()
    else:
        return
    other = re.fullmatch(rf"({NAME}) (?:pun )?tidak (?:dapat|bisa) (?:masuk ke|memasuki) ({NP})", ls[-1])
    if other and all(map(plain, (actor, obj, *other.groups()))):
        return (fact(sents[0], ("state", obj, outcome)),
                fact(sents[-2], ("unknown_reason", actor, obj, outcome)),
                fact(sents[-1], ("unable_to_enter", *other.groups())))


def timetable(sents, ls):
    part = "(pagi|siang|sore|malam)"
    if len(ls) == 3:
        m = re.fullmatch(rf"({NP}) berlangsung (?:selama )?({WORD} hari)", ls[0])
        a, b = (re.fullmatch(rf"setiap {part} diadakan ({NP})", line) for line in ls[1:])
        if not m or not a or not b:
            return
        title, duration = m.groups()
        x, first, y, second = *a.groups(), *b.groups()
    elif len(ls) == 1:
        m = re.fullmatch(rf"selama ({WORD} hari) ({NP}), {part} hari diisi dengan ({NP}) dan "
                         rf"{part} hari (?:diisi )?dengan ({NP})", ls[0])
        if not m:
            return
        duration, title, x, first, y, second = m.groups()
    else:
        return
    if x != y and all(map(plain, (title, first, second))):
        return (fact(sents[0], ("duration", title, duration)),
                fact(sents[len(ls)//2], ("each", title, x, first)),
                fact(sents[-1], ("each", title, y, second)))


def ordinal(sents, ls):
    if len(ls) != 2:
        return
    visits = rf"((?:minggu|bulan|tahun) ini {NAME} {WORD} kali ke ({NAME}) untuk (?:{ACT}) {NP})"
    m = re.fullmatch(visits, ls[0])
    n = re.fullmatch(r"(setelah|sebelum|seusai) kunjungan (pertama|kedua|ketiga), (.+)", ls[1])
    if m and n:
        base, place = m.groups()
        when, which, follow = n.groups()
        x, y = sents
    else:
        m = re.fullmatch(visits, ls[1])
        n = re.fullmatch(rf"(.+) (setelah|sebelum|seusai) kunjungan (pertama|kedua|ketiga) ke ({NAME})", ls[0])
        if not m or not n or m[2] != n[4]:
            return
        base, place = m.groups()
        follow, when, which = n.group(1, 2, 3)
        y, x = sents
    follow = re.sub(r" bertemu seorang (?=teman |rekan |kolega )", " bertemu ", _lower(follow))
    return (fact(x, ("visits", base)),
            fact(y, ("relative", "after" if when != "sebelum" else "before", which, place, follow),
                 context=(x.sentence,)))


def ordered(sents, ls):
    actions = rf"((?:{ACT}) {NP}) lalu ((?:{ACT}) {NP})"
    limit = rf"((?:{ACT}) {NP}) (?:paling lambat|selambat-lambatnya) (.+)"
    if len(ls) == 2:
        m = re.fullmatch(rf"({NAME}) {actions}", ls[0])
        n = re.fullmatch(rf"ia {limit}", ls[1])
        if not m or not n:
            return
        who, x, y = m.groups()
        z, end = n.groups()
    elif len(ls) == 1:
        m = re.fullmatch(rf"(?:setelah|sesudah) {actions}, ({NAME}) {limit}", ls[0])
        if not m:
            return
        x, y, who, z, end = m.groups()
    else:
        return
    end = re.sub(r"^saat (giliran kerja|masa kerja|jam kerja)nya berakhir$", r"pada akhir \1", end)
    if plain(who):
        return (fact(sents[0], ("ordered", who, x, y)),
                fact(sents[-1], ("inclusive", who, z, end, "after", y)))


def phase(sents, ls):
    window = rf"({DUR} (?:pertama|terakhir))"
    task = rf"((?:{ACT}) {NP})"
    freq = "(setiap (?:pagi|siang|sore|malam|hari|minggu|bulan))"
    if len(ls) == 2:
        m = re.fullmatch(rf"({NAME}) berlangsung (?:selama )?({DUR})", ls[0])
        n = re.fullmatch(rf"selama {window}, ({NAME}) {task} {freq} dan {task} {freq}", ls[1])
        if not m or not n:
            return
        title, span = m.groups()
        period, who, x, fx, y, fy = n.groups()
        u = sents[1]
        start, split, resume = 0, n.end(4), n.start(5)
        head = None
    elif len(ls) == 1:
        m = re.fullmatch(rf"dalam {window} dari ({NAME}) ({DUR}), ({NAME}) {freq} {task} dan {freq} {task}", ls[0])
        if not m:
            return
        period, title, span, who, fx, x, fy, y = m.groups()
        u = sents[0]
        start, split, resume = m.start(4), m.end(6), m.start(7)
        head = start - 2
    else:
        return
    if not plain(who) or not plain(title):
        return
    def key(t, f):
        t = re.sub(r"^meninjau (?=catatan |laporan |dokumen )", "menelaah ", t)
        return ("phase_task", title, period, who, f, t)
    return (fact(sents[0], ("duration", title, span), stop=head),
            fact(u, key(x, fx), offset=start, stop=split),
            fact(u, key(y, fy), offset=resume))


def trend_counts(sents, ls):
    people = "(peminjam|pengembali|pengunjung|pembaca|pembeli)"
    verbs = {"meminjam":"peminjam", "mengembalikan":"pengembali", "mengunjungi":"pengunjung",
             "membaca":"pembaca", "membeli":"pembeli"}
    if len(ls) == 2:
        m = re.fullmatch(rf"pada hari ({DAY}), jumlah {people} ({NP}) di ({NP}) (meningkat|menurun) {REF}", ls[0])
        n = re.fullmatch(rf"jumlah {people} ({NP}) pada hari itu (meningkat|menurun) {REF}", ls[1])
        if not m or not n or m[3] != n[2]:
            return
        day, who, item, place, x, c1 = m.groups()
        other, _, y, c2 = n.groups()
    elif len(ls) == 1:
        part = rf"lebih (banyak|sedikit) orang ({'|'.join(verbs)}) ({NP}) {REF}"
        m = re.fullmatch(rf"{part} dan {part} di ({NP}) pada hari ({DAY})", ls[0])
        if not m or m[3]!=m[7]:
            return
        who, other, item, c1, c2, place, day = verbs[m[2]], verbs[m[6]], m[3], m[4], m[8], m[9], m[10]
        x, y = ["meningkat" if t=="banyak" else "menurun" for t in m.group(1,5)]
    else:
        return
    if plain(item) and plain(place) and who != other:
        return (fact(sents[0], ("trend", who, item, day, place, x), c1),
                fact(sents[-1], ("trend", other, item, day, place, y), c2))


READERS += (assigned_tasks, unknown_time, unknown_reason, timetable, ordinal, ordered, phase, trend_counts)
