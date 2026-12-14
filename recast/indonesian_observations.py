"""Bounded parses for Indonesian statements of measurements and counts.

Each parse must consume the entire passage. Compare mappings *after* assigning
the values to their arguments. A duplicate key (two values with no explicit
distinguishing context) or an unparsed clause makes the parse unavailable.
"""

from __future__ import annotations

from decimal import Decimal
import re

from .evaluation import sentences


_NUMBER = r"[+−-]?\d+(?:[.,]\d+)?"
_UNIT = (r"(?:%|°[CF]|mmHg|bpm|[kmcduμn]?(?:g|L|l|m|mol|Pa|IU)(?:/[a-zA-Zμ0-9²³]+)*|"
         r"tahun|bulan|minggu|hari|jam|menit|detik|poin|kali)")
_VALUE = rf"{_NUMBER}(?:–{_NUMBER})?(?: ?{_UNIT})?"
_LABEL = r"[a-zA-Z0-9]+(?:-[a-zA-Z0-9]+)*"
_GROUP = rf"(?:kelompok|grup|lengan|kohort) {_LABEL}"
_SITE = rf"(?:klinik|rumah sakit|puskesmas|unit|bangsal|poliklinik|pusat) {_LABEL}"
_SOURCE = rf"(?:survei|studi|penelitian|registri|laporan) {_LABEL}(?: {_LABEL})?"
_OWNER = rf"(?:{_GROUP}|{_SITE})"
_MONTH = r"(?:januari|februari|maret|april|mei|juni|juli|agustus|september|oktober|november|desember)"
_TIME = (rf"(?:(?:awal|akhir) (?:studi|penelitian|program|pemantauan|pengamatan|terapi)|"
         rf"(?:hari|minggu|pekan|bulan|tahun|kunjungan|pemeriksaan|fase) "
         rf"(?:ke-\d+|pertama|kedua|ketiga|awal|akhir|terakhir|\d+)|bulan {_MONTH}|{_MONTH})")
_FRAME = rf"(?:(?:pada|di) {_OWNER}|dalam {_SOURCE}|pada {_TIME}|selama bulan {_MONTH})"
_HEAD = (r"(?:rerata|median|jumlah|proporsi|persentase|prevalensi|insidensi|frekuensi|"
         r"durasi|lama|skor|nilai|kadar|angka|sensitivitas|spesifisitas|tekanan|suhu)")
_PERSON = r"(?:peserta|pasien|subjek|responden|orang)"
_WORD = r"[a-zA-Z]+(?:-[a-zA-Z]+)*"
_WORDS = rf"{_WORD}(?: {_WORD}){{0,8}}?"
_BOUNDARY = r"(?:\. |; |,? (?:sedangkan|dan|serta) )"
_UNSAFE = re.compile(
    r"\b(?:jika|bila|agar|karena|sehingga|hanya|kecuali|atau|belum|bukan|tidak|tanpa|diduga|mungkin|"
    r"sekitar|paling|lebih|kurang|daripada|dibanding\w*|ketika|sebelum|setelah|sejak|kemudian|"
    r"tetapi|namun|bersama|masih|lain|lainnya|tersebut|itu|ini|mereka|masing-masing|"
    r"naik|turun|menurun|meningkat|tetap|selanjutnya|berikutnya|selebihnya|sisanya|dapat|"
    r"diperkirakan|kira-kira|hampir|sekadar|barangkali|setidaknya|minimal|maksimal)\b|[<>≤≥=~≈±!?]", re.I,
)


def _relative_clause(text):
    text = re.sub(r"\b(?:sebagian besar|mayoritas)(?: dari)? ", "mayoritas ", text.lower())
    text = re.sub(r"^(?:sebanyak|sejumlah) ", "", text)
    head, marker, tail = text.partition(" yang ")
    if not marker:
        return None
    return head, re.findall(r"[\w-]+", tail)


_PERCENT_POOL = re.compile(
    r"\b(\d+(?:[.,]\d+)?)\s*% (?:dari |di antara )?(?:(?:semua|seluruh|total) )?"
    r"([a-z-]+(?: [a-z-]+){0,3}?) (?:yang (?:mengalami |memiliki )?|dengan )([\w-]+)", re.I,
)
_FRONT_POOL = re.compile(
    r"\b(?:di antara|dari|pada) (?:(?:semua|seluruh|total) )?"
    r"([a-z-]+(?: [a-z-]+){0,3}?) (?:yang (?:mengalami |memiliki )?|dengan )([\w-]+)"
    r"[^,;.]{0,100}, (?:sebanyak )?(\d+(?:[.,]\d+)?)\s*%", re.I,
)
_COUNTED_HEAD = re.compile(
    r"\b(\d+) (?:orang )?(pasien|peserta|responden|subjek|warga|pria|wanita|perempuan|laki-laki|"
    r"bayi|anak|keluarga|ibu|ayah|siswa|pekerja|guru|perawat|dokter|petugas|klinik|rumah sakit|"
    r"kejadian|episode|kunjungan|keluhan|kasus|laporan|tindakan|sampel|pemeriksaan|pengukuran|"
    r"panggilan|rekaman|formulir|observasi|berkas|catatan|resep|dokumen|studi)\b", re.I,
)


def _percent_pools(text):
    # Compare the first defining property, not just a shared head such as
    # "perawat". The event outside this relative clause is the outcome.
    pools = _PERCENT_POOL.findall(text)
    pools.extend((n, pool, attr) for pool, attr, n in _FRONT_POOL.findall(text))
    return sorted((n.replace(",", "."), pool, attr) for n, pool, attr in pools)


def _counted_heads(text):
    result = {}
    for n, noun in _COUNTED_HEAD.findall(text):
        result.setdefault(n, set()).add(noun)
    return result


def population_reversed(a: str, b: str) -> bool:
    """Guard the denominator of a statement such as 'most X who Y do Z'.

    The population may be any occupation or cohort. Inspect the whole
    relative clause, including two predicates that share their first verb,
    even when the same paragraph contains other statements.
    """
    for first, second in zip(sentences(a), sentences(b)):
        if first == second:
            continue
        first, second = first.lower(), second.lower()
        if "%" in first and "%" in second and _percent_pools(first) != _percent_pools(second):
            return True
        if re.search(r"\d", first):
            x, y = _counted_heads(first), _counted_heads(second)
            if any(x[n].isdisjoint(y[n]) for n in x.keys() & y.keys()):
                return True
        left, right = _relative_clause(first), _relative_clause(second)
        if not left or not right or left[0] != right[0]:
            continue
        x, y = left[1], right[1]
        for i, (old, new) in enumerate(zip(x, y)):
            if old != new:
                if old in y[i + 1:] and new in x[i + 1:]:
                    return True
                break
    return False


def _mapping(rows):
    result = {}
    for row in rows:
        if row is None:
            return None
        key, value = row
        if key in result:
            return None
        result[key] = value
    return result or None


def _parallel(text):
    """A unit may distribute over values only in an explicit ordered list."""
    pair = re.fullmatch(
        rf"({_HEAD} {_WORDS}) (?:di |pada )?({_OWNER}) dan (?:di |pada )?({_OWNER}) "
        rf"masing-masing (?:adalah |sebesar )?({_NUMBER})(?: ({_UNIT}))? dan ({_NUMBER}) ({_UNIT})", text, re.I,
    )
    if pair:
        metric, first, second, x, unit, y, last_unit = pair.groups()
        return f"{metric} pada {first} {x} {unit or last_unit} dan {metric} pada {second} {y} {last_unit}"
    return text


def _measurement(part):
    """Return metric, owner, occasion, value and local citation, in that order."""
    cite = re.search(r" (\[\d+\])$", part)
    if cite:
        part = part[:cite.start()]
    citation = cite[1] if cite else ""
    part = re.sub(rf"^({_GROUP}) memiliki (?={_HEAD}\b)", r"pada \1, ", part, flags=re.I)
    occasion = owner = ""
    # Extract complete adjuncts only at a clause edge. A time embedded in
    # a measure (e.g. a six-minute test) is not a measurement occasion.
    front = re.match(rf"^({_FRAME}),? ", part, re.I)
    if front:
        frame, part = front[1], part[front.end():]
        if re.fullmatch(rf"(?:pada {_TIME}|selama bulan {_MONTH})", frame, re.I):
            occasion = frame.split(" ", 1)[1]
        else:
            owner = frame.split(" ", 1)[1]
    end = re.search(rf" (?:pada|di) ({_TIME}|{_OWNER})$", part, re.I)
    if end:
        if re.fullmatch(_TIME, end[1], re.I):
            if occasion:
                return None
            occasion = end[1]
        else:
            if owner:
                return None
            owner = end[1]
        part = part[:end.start()]

    # Keep the reporter distinct from a location merely mentioned in a
    # metric. In active counts the counted object follows the number.
    active = re.fullmatch(rf"({_SOURCE}) melaporkan (.+)", part, re.I)
    count = re.fullmatch(rf"({_OWNER}) mencatat (\d+) ({_WORDS})", part, re.I)
    duration = re.fullmatch(rf"({_WORDS}) dengan ({_LABEL}) berlangsung selama ({_VALUE})", part, re.I)
    if active or count or duration:
        if owner:
            return None
        if count:
            owner, value, obj = count.groups()
            part = f"jumlah {obj} yang tercatat {value}"
        elif duration:
            event, owner, value = duration.groups()
            owner = "untuk " + owner
            part = f"durasi {event} {value}"
        else:
            owner, part = active.groups()
            owner = "dilaporkan dalam " + owner
    elif target := re.search(rf" (untuk {_LABEL})$", part, re.I):
        if owner:
            return None
        owner, part = target[1], part[:target.start()]

    quantity = re.fullmatch(rf"(?:(.+?) )?({_VALUE})", part)
    if not quantity:
        return None
    prefix, value = quantity[1] or "", quantity[2]
    if prefix.endswith(" berkisar"):
        if "–" not in value:
            return None
        prefix = prefix.removesuffix(" berkisar")
    prefix = re.sub(r"(?:^| )(?:adalah|sebesar|mencapai)$", "", prefix)
    location = re.search(rf"(?:^| )(?:(?:pada |di )?({_OWNER})|(yang dilaporkan )?dalam ({_SOURCE}))$", prefix, re.I)
    if location:
        if owner:
            return None
        owner = location[1] or ("dilaporkan dalam " if location[2] else "") + location[3]
        prefix = prefix[:location.start()]
    if prefix and not re.fullmatch(rf"{_HEAD}(?:nya| {_WORDS})?", prefix, re.I):
        return None
    if re.search(r"\b(?:di|pada|untuk|dalam|kelompok|grup|lengan|kohort|dan|serta|dari|menjadi)\b", prefix, re.I):
        return None
    return prefix, owner, occasion, value, citation


def _levels(text):
    text = _parallel(text)
    if _UNSAFE.search(text):
        return None
    text = re.sub(rf"\bantara ({_NUMBER}) dan ({_NUMBER})\b", r"\1–\2", text)
    text = re.sub(r"(?<=\d) *[-–—] *(?=\d)", "–", text)
    parts = re.split(f"({_BOUNDARY})", text)
    shared_time = re.match(rf"^(?:pada {_TIME}|selama bulan {_MONTH}), ", text, re.I)
    previous = None
    rows = []
    for index in range(0, len(parts), 2):
        current = _measurement(parts[index])
        if not current:
            return None
        metric, owner, when, value, citation = current
        coordinated = index and parts[index - 1] not in {". ", "; "}
        if previous:
            old_metric, old_owner, old_time, _, old_citation = previous
            if bool(citation) != bool(old_citation):
                return None
            # A possessive statistic must point back to that statistic,
            # and a bare value can only continue a coordination.
            anaphor = metric == old_metric.split()[0] + "nya"
            if anaphor or (not metric and coordinated):
                metric = old_metric
                if not owner and when and old_time and when != old_time:
                    owner = old_owner
                elif coordinated and old_owner.startswith("dilaporkan dalam ") and re.fullmatch(_SOURCE, owner):
                    owner = "dilaporkan dalam " + owner
            if not when and old_time and coordinated and shared_time and index == 2:
                when = old_time
            if bool(owner) != bool(old_owner) or bool(when) != bool(old_time):
                return None
        if not metric or metric.split()[0].endswith("nya") or not (owner or when):
            return None
        if owner.startswith("untuk ") and not metric.startswith("durasi "):
            return None
        rows.append(((metric, owner, when), (value, citation)))
        previous = metric, owner, when, value, citation
    return _mapping(rows)


def _event(part):
    count = rf"(\d+)(?: dari (\d+))? ({_PERSON}|formulir|berkas|catatan|laporan)"
    active = re.fullmatch(
        rf"(?:sebanyak )?{count}( tersebut)? (tidak |masih )?"
        rf"(melaporkan|mengalami|mencantumkan|menjalani|mengikuti) ({_WORDS})", part,
    )
    if active:
        n, total, people, link, negation, verb, event = active.groups()
    else:
        passive = re.fullmatch(
            rf"({_WORDS}) (?:(tidak |masih )?(dilaporkan oleh|dialami oleh|tercantum pada|"
            rf"dijalani oleh|diikuti oleh) |oleh ){count}( yang sama)?",
            part,
        )
        if not passive:
            return None
        event, negation, action, n, total, people, link = passive.groups()
        verb = {"dilaporkan oleh": "melaporkan", "dialami oleh": "mengalami",
                "dijalani oleh": "menjalani", "diikuti oleh": "mengikuti", "tercantum pada": "mencantumkan"}.get(action)
    symptom = rf"keluhan berupa (?:mual|nyeri|batuk|demam|pusing|sesak|ruam)(?: {_WORD})*"
    if verb == "melaporkan" and re.fullmatch(symptom, event):
        event = event.removeprefix("keluhan berupa ")
    return event, verb, negation, people, total, n, link


def _events(text):
    """Keep each event's count and denominator, including same-cohort links."""
    window = rf"dalam (?:kurun waktu )?(\d+ (?:jam|hari|minggu|bulan) (?:setelah|sebelum) {_WORDS})"
    front = re.fullmatch(rf"{window}, (.+)", text)
    end = re.fullmatch(rf"(.+) {window}", text)
    if front or end:
        when, body = front.groups() if front else end.group(2, 1)
        event = _event(body)
        if event and not event[-1] and not re.search(_BOUNDARY, body + " " + when):
            return when, event
        return None
    frame = re.match(rf"^pada ({_TIME}(?: setelah {_LABEL})?), ", text, re.I)
    if frame:
        text = text[frame.end():]
        if ". " in text or "; " in text:
            return None
    if _UNSAFE.search(re.sub(r"\b(?:tidak|tersebut|masih) ", "", text)):
        return None
    rows = []
    previous = None
    parts = re.split(_BOUNDARY, text)
    if len(parts) > 2:
        return None
    for part in parts:
        parsed = _event(part)
        if not parsed:
            return None
        event, verb, negation, people, total, n, link = parsed
        if re.search(r"\b(?:tidak|tersebut|masih|oleh|dari)\b", event):
            return None
        if link and not (previous and total and previous[3:5] == (people, total)):
            return None
        if not verb:
            if not previous or previous[2] or " oleh " not in parts[0] or ". " in text or "; " in text:
                return None
            verb = previous[1]
        rows.append(((people, event), (verb, negation, n, total)))
        previous = parsed
    results = _mapping(rows)
    return (frame[1] if frame else "", bool(link), results) if results else None


def _cohort(text):
    """Recover a shared denominator from 'dari N' or an explicit 'ke-N'."""
    opening = re.fullmatch(rf"dari (\d+) ({_PERSON}) yang ({_WORDS}), (.+)", text)
    closing = re.fullmatch(rf"(.+)\. ke-(\d+) ({_PERSON}) tersebut ({_WORDS})", text)
    if opening:
        n, population, condition, body = opening.groups()
    elif closing:
        body, n, population, condition = closing.groups()
        if not re.match(rf"^(?:sebanyak )?\d+ {population} ", body):
            return None
    else:
        return None
    if _UNSAFE.search(body + " " + condition):
        return None
    rows = []
    for part in re.split(r",? (?:dan|sedangkan|serta) ", body):
        action = re.fullmatch(rf"(?:sebanyak )?(\d+) (?:{population} )?((?:me|di|ber)[a-z]+ {_WORDS})", part)
        if not action:
            return None
        rows.append((action[2], action[1]))
    if len(rows) != 2 or len(n) > 9 or any(len(row[1]) > 9 for row in rows):
        return None
    if sum(int(row[1]) for row in rows) != int(n):
        return None
    results = _mapping(rows)
    return (n, population, condition, results) if results else None


def _count_table(text):
    """Read two group profiles by row or by column.

    For the transposed version the first column must state the complete
    group order and the second must explicitly refer to both groups.
    """
    stem = rf"kelompok(?: dengan {_WORDS})?"
    category = r"(?:perempuan|laki-laki|pria|wanita|anak|remaja|dewasa|lansia|bayi)"
    if _UNSAFE.search(text.replace("kedua kelompok tersebut", "").replace("masing-masing", "")):
        return None
    parts = re.split(r"\. |, sedangkan ", text)
    if len(parts) != 2:
        return None
    counts = []
    groups = ()
    for index, part in enumerate(parts):
        row = re.fullmatch(
            rf"(?:({stem} {_LABEL}) terdiri atas|pada ({stem} {_LABEL}),? terdapat) "
            rf"(\d+) (?:orang )?({category}) dan (\d+) (?:orang )?({category})", part,
        )
        column = re.fullmatch(
            rf"jumlah ({category}) pada (.+?) (?:masing-masing|berturut-turut) (?:adalah )?"
            rf"(\d+)(?: orang)? dan (\d+) orang", part,
        )
        if row and not groups:
            group = row[1] or row[2]
            counts.extend([((group, row[4]), row[3]), ((group, row[6]), row[5])])
        elif column:
            if not index:
                order = re.fullmatch(rf"({stem}) ({_LABEL}) dan ({_LABEL})", column[2])
                if not order:
                    return None
                groups = (f"{order[1]} {order[2]}", f"{order[1]} {order[3]}")
            elif not groups or column[2] != "kedua kelompok tersebut":
                return None
            counts.extend([((groups[0], column[1]), column[3]), ((groups[1], column[1]), column[4])])
        else:
            return None
    if len({key[0] for key, _ in counts}) != 2 or len({key[1] for key, _ in counts}) != 2:
        return None
    return _mapping(counts)


def _age_assignment(part):
    """An age cut point belongs to a particular side *and* form."""
    form = rf"(?:formulir|kuesioner|angket|lembar) {_LABEL}"
    active = re.fullmatch(rf"(.+) mengisi ({form})", part)
    passive = re.fullmatch(rf"({form}) diisi oleh (.+)", part)
    if active:
        population, form = active.groups()
    elif passive:
        form, population = passive.groups()
    else:
        return None
    age = re.fullmatch(rf"({_PERSON}) (?:yang )?(.+)", population)
    if not age:
        return None
    limit = r"(\d+ (?:tahun|bulan|minggu|hari))"
    for relation, phrase in (
        ("<", rf"(?:berusia kurang dari|lebih muda dari) {limit}"),
        (">", rf"(?:berusia lebih dari|lebih tua dari) {limit}"),
        ("≥", rf"berusia (?:minimal|setidaknya|sekurang-kurangnya) {limit}"),
        ("≥", rf"berusia {limit} atau lebih"),
        ("≤", rf"berusia (?:maksimal|paling tinggi) {limit}"),
        ("≤", rf"berusia {limit} atau kurang"),
    ):
        if value := re.fullmatch(phrase, age[2]):
            return (age[1], relation, value[1]), form
    return None


def _schedule(part):
    """Distinguish a recurring interval from a pair of separate visits."""
    actor = r"(?:peneliti|petugas|perawat|dokter|bidan|tim peneliti)"
    interval = r"\d+ (?:menit|jam|hari|minggu|bulan|tahun)"
    time = rf"(?:setiap {interval}|pada {_TIME}|saat {_WORDS} dan {interval} kemudian)"
    initial = re.fullmatch(rf"({time}),? (.+)", part)
    trailing = re.fullmatch(rf"(.+?) ({time})", part)
    if initial:
        when, action = initial.groups()
    elif trailing:
        action, when = trailing.groups()
    else:
        return None
    if _UNSAFE.search(action + " " + when.removesuffix(" kemudian")) or re.search(r"\b(?:dan|atau|serta)\b", action):
        return None
    for active, passive, noun in (
        ("mengukur", "diukur", "pengukuran"), ("menilai", "dinilai", "penilaian"),
        ("mencatat", "dicatat", "pencatatan"), ("memeriksa", "diperiksa", "pemeriksaan"),
    ):
        if match := re.fullmatch(rf"({actor}) {active} ({_WORDS})", action):
            return (match[1], active, match[2]), when
        forms = rf"(?:({_WORDS}) {passive} oleh ({actor})|{noun} ({_WORDS}) oleh ({actor}) dilakukan)"
        if match := re.fullmatch(forms, action):
            return (match[2] or match[4], active, match[1] or match[3]), when
    return None


def _model_estimates(text):
    """A single outcome, one unadjusted estimate and one named adjustment."""
    metric = r"(?:rasio odds|rasio risiko|risiko relatif|rasio prevalensi|rasio hazard)"
    adjustment = rf"(?:sebelum penyesuaian|tanpa penyesuaian|setelah penyesuaian terhadap {_WORDS})"
    title = re.match(rf"^untuk ({_WORDS}), ", text)
    topic = title[1] if title else ""
    parts = re.split(r"\. |, sedangkan ", text[title.end():] if title else text)
    if len(parts) != 2:
        return None
    rows = []
    for index, part in enumerate(parts):
        result = re.fullmatch(rf"(.+?) (adalah|sebesar|menjadi) ({_NUMBER})", part)
        if not result:
            return None
        before = re.fullmatch(rf"({adjustment}), ({metric})(?: untuk ({_WORDS}))?", result[1])
        after = re.fullmatch(rf"({metric})(?: untuk ({_WORDS}))? ({adjustment})", result[1])
        if before:
            context, measure, outcome = before.groups()
        elif after:
            measure, outcome, context = after.groups()
        else:
            return None
        if index == 0:
            topic = topic or outcome
            statistic = measure
        if not topic or _UNSAFE.search(topic) or (outcome and topic != outcome) or statistic != measure:
            return None
        adjusted = context.startswith("setelah ")
        if result[2] == "menjadi" and (not adjusted or index == 0):
            return None
        rows.append((adjusted, (context if adjusted else "", result[3])))
    estimates = _mapping(rows)
    return (topic, statistic, estimates) if estimates else None


def _summary(text):
    """Keep the center and spread of one distribution together."""
    text = re.sub(r"(?<=\d)[-—](?=\d)", "–", text)
    text = re.sub(rf"^((?:di|pada) {_OWNER}), (.+)$", r"\2 \1", text)
    owner = re.search(rf" (?:pada|di) ({_OWNER})$", text)
    if owner:
        text = text[:owner.start()]
    statistic = r"(?:median|rerata|rentang interkuartil|rentang|simpangan baku|varians)"
    paired = re.fullmatch(
        rf"({statistic}) ({_WORDS}) (?:adalah |sebesar |mencapai )?({_VALUE})"
        rf"(?: dengan | \()({statistic}) ({_VALUE})(\)?)", text,
    )
    if not paired or (" (" in text) != bool(paired[6]) or _UNSAFE.search(text):
        return None
    first, metric, value, second, other, _ = paired.groups()
    if (first in {"median", "rerata"}) == (second in {"median", "rerata"}):
        return None
    return metric, owner[1] if owner else "", {first: value, second: other}


def _restricted_summary(text):
    """Attach a sole selection criterion to the statistic it restricts.

    Keep the data source and the full selected population as two separate
    keys. Either may otherwise be confused with the metric or its owner.
    """
    source = rf"((?:data|catatan|rekam medis|laporan|register|registri|hasil survei) {_WORDS})"
    subset = rf"((?:{_PERSON}|sampel|berkas|resep|kunjungan|kasus|laporan|spesimen) yang {_WORDS})"
    explicit = re.fullmatch(
        rf"(?:berdasarkan|menurut) {source}, (.+)\. perhitungan hanya mencakup {subset}", text,
    )
    front = re.fullmatch(rf"(?:untuk|pada) {subset} saja, {source} menunjukkan bahwa (.+)", text)
    if explicit:
        origin, claim, population = explicit.groups()
    elif front:
        population, origin, claim = front.groups()
    else:
        return None
    if (_UNSAFE.search(origin + " " + population)
            or re.search(r"\b(?:dan|serta|yang .* yang)\b", population)):
        return None
    summary = _summary(claim)
    if summary:
        return origin, population, summary
    return None


_PERCENT = r"\d{1,3}(?:\.\d{1,6})?"


def _estimated_rate(text):
    """Bind a rate, its certainty and any confidence interval to one cohort."""
    study = r"(survei|studi|penelitian)"
    cohort = rf"(\d+ {_WORDS})"
    metric = rf"((?:prevalensi|proporsi|persentase|insidensi) {_WORDS})"
    estimate = rf"({_PERCENT})%"
    interval = rf"interval kepercayaan {estimate} (?:sebesar )?({_PERCENT})[–-]{estimate}"
    expanded = re.fullmatch(
        rf"{study} (?:mencakup|melibatkan) {cohort}\. {metric} pada kelompok (?:ini|tersebut) "
        rf"(diperkirakan )?(?:adalah |sebesar )?{estimate}(?: dengan {interval})?", text,
    )
    compact = re.fullmatch(
        rf"(perkiraan )?{metric} berdasarkan {study} terhadap {cohort} "
        rf"(?:adalah|sebesar) {estimate}(?: \({interval}\))?", text,
    )
    if expanded:
        origin, population, name, uncertain, value, confidence, low, high = expanded.groups()
    elif compact:
        uncertain, name, origin, population, value, confidence, low, high = compact.groups()
    else:
        return None
    if (_UNSAFE.search(population + " " + name)
            or re.search(r"\b(?:dan|serta|yang|berdasarkan|kelompok)\b", population + " " + name)
            or Decimal(value) > 100):
        return None
    if confidence and not (0 < Decimal(confidence) < 100
                           and 0 <= Decimal(low) <= Decimal(value) <= Decimal(high) <= 100):
        return None
    return origin, population, name, bool(uncertain), value, confidence, low, high


def _site_rates(text):
    """Compare two independently located percentages with a stated source.

    An explicit higher/lower conclusion may replace enumeration only if
    both percentages are still given, and both support that ordering.
    """
    source = rf"((?:sensus|survei|laporan|registri|data|catatan)(?: {_WORDS})?(?: \d{{4}})?)"
    initial = re.fullmatch(rf"(?:menurut|berdasarkan) {source}, (.+)", text)
    final = re.fullmatch(rf"(.+)\. (?:angka|data) tersebut berasal dari {source}", text)
    if initial:
        origin, claim = initial.groups()
    elif final:
        claim, origin = final.groups()
    else:
        origin, claim = "", text
    site = rf"(di (?:[Dd]esa|[Kk]ota|[Kk]linik|[Pp]uskesmas|[Uu]nit|[Rr]umah [Ss]akit) {_LABEL}|pada {_GROUP})"
    level = rf"({_PERCENT})%"
    category = rf"({_POPULATION_NOUN})"
    description = re.fullmatch(
        rf"{site}, {level} {category} ({_WORDS}), sedangkan {site} proporsinya {level}", claim,
    )
    comparison = re.fullmatch(
        rf"proporsi {category} yang ({_WORDS}) lebih (tinggi|rendah) {site} \({level}\) "
        rf"(?:daripada|dibandingkan dengan) {site} \({level}\)", claim,
    )
    if description:
        first, x, pool, predicate, second, y = description.groups()
    elif comparison:
        pool, predicate, direction, first, x, second, y = comparison.groups()
        if (direction == "tinggi") != (Decimal(x) > Decimal(y)):
            return None
    else:
        return None
    if (first == second or Decimal(x) == Decimal(y) or max(Decimal(x), Decimal(y)) > 100
            or _UNSAFE.search(predicate) or re.search(r"\b(?:yang|dan|serta|di|pada)\b", predicate)):
        return None
    return origin, pool, predicate, {first: x, second: y}


def _reviewed_records(text):
    """Keep an attributed record review separate from the finding it contains."""
    actor = (r"((?:[A-Za-z][a-z-]+(?: dan [A-Z][a-z-]+)? \((?:19|20)\d{2}[a-z]?\))"
             r"|peneliti|tim(?: peneliti)?|kami|petugas)")
    records = rf"(\d{{1,9}}) (rekam medis|berkas|laporan|dokumen)( {_WORDS})?"
    content = rf"((?:kadar|nilai|skor|hasil|tanggal|jenis|status|riwayat|diagnosis) {_WORDS})"
    expanded = re.fullmatch(
        rf"{actor} menelaah {records}\. {content} (tidak )?tercantum dalam (\d{{1,9}}) \3 tersebut", text,
    )
    compact = re.fullmatch(
        rf"dari {records} yang ditelaah (?:oleh )?{actor}, (\d{{1,9}}) (tidak )?memuat "
        rf"(?:hasil pemeriksaan (?=kadar ))?{content}", text,
    )
    if expanded:
        reviewer, total, document, topic, item, negative, n = expanded.groups()
    elif compact:
        total, document, topic, reviewer, n, negative, item = compact.groups()
    else:
        return None
    context = (topic or "") + " " + item
    if (int(n) > int(total) or not int(total) or _UNSAFE.search(context)
            or re.search(r"\b(?:yang|dan|serta|oleh|dalam|untuk)\b", context)):
        return None
    return reviewer[:1].lower() + reviewer[1:], total, document, topic, item, negative, n


def _duration(text):
    event = r"(?:wawancara|konsultasi|operasi|pemeriksaan|pengukuran|penilaian|prosedur|terapi|sesi)"
    quantity = rf"({_NUMBER})(?:–| (?:hingga|sampai|dan) )({_NUMBER}) (detik|menit|jam|hari)"
    text = re.sub(r"(?<=\d)[-—](?=\d)", "–", text)
    text = re.sub(r"^waktu yang (?:dibutuhkan|diperlukan) untuk menyelesaikan ", "durasi ", text)
    text = re.sub(rf"^({event}(?: {_WORDS})?) berlangsung selama ", r"durasi \1 ", text)
    result = re.fullmatch(rf"durasi ({event}(?: {_WORDS})??) (?:berkisar )?(?:antara )?{quantity}", text)
    if result and not _UNSAFE.search(text) and (" dan " not in text or " antara " in text):
        return result.groups()
    return None


_DIRECTION = {
    "bertambah": "naik", "meningkat": "naik", "naik": "naik", "peningkatan": "naik", "kenaikan": "naik",
    "berkurang": "turun", "menurun": "turun", "turun": "turun", "penurunan": "turun",
}


def _percentage_points(text):
    """Require both dated percentages and the same exact absolute change.

    Never infer a missing value, convert a relative percentage, or treat a
    discrepancy as rounding. The two explicit directions must agree.
    """
    when = rf"((?i:{_MONTH})(?: \d{{4}})?|{_TIME})"
    metric = rf"((?:proporsi|prevalensi|persentase|cakupan|insidensi) {_WORDS})"
    trend = r"(naik|turun|meningkat|menurun|berkurang|bertambah)"
    level = rf"({_PERCENT})%"
    difference = rf"(?:sebesar )?({_PERCENT}) poin persentase"
    separate = re.fullmatch(
        rf"{metric} {trend} dari {level} pada {when} menjadi {level} pada {when}\. "
        rf"(kenaikan|peningkatan|penurunan) (?:ini|tersebut) {difference}", text,
    )
    joint = re.fullmatch(
        rf"antara {when} dan {when}, {metric} {trend} {difference}, dari {level} menjadi {level}", text,
    )
    if separate:
        name, verb, start, first, end, last, noun, delta = separate.groups()
        if _DIRECTION[verb] != _DIRECTION[noun]:
            return None
    elif joint:
        first, last, name, verb, delta, start, end = joint.groups()
    else:
        return None
    if first == last or _UNSAFE.search(name) or re.search(r"\b(?:dan|serta|antara)\b", name):
        return None
    change = Decimal(end) - Decimal(start)
    expected = Decimal(delta) if _DIRECTION[verb] == "naik" else -Decimal(delta)
    if change and change == expected and max(Decimal(start), Decimal(end)) <= 100:
        return name, (first, start), (last, end), _DIRECTION[verb], delta
    return None


def _transition(text):
    """Assign both endpoints to their time anchors, not to text position."""
    metric = rf"({_HEAD} {_WORDS})"
    verb = r"(naik|turun|meningkat|menurun|berkurang|bertambah)"
    initial = rf"((?:sebelum|pada awal) {_WORDS})"
    final = rf"((?:pada akhir|setelah|pada) {_WORDS})"
    forward = re.fullmatch(
        rf"pada ({_GROUP}), {metric} {verb} dari ({_VALUE}) {initial} menjadi ({_VALUE}) {final}", text,
    )
    reverse = re.fullmatch(
        rf"{final}, {metric} ({_GROUP}) (?:sudah |telah )?{verb} menjadi ({_VALUE}) dari (?:nilai awal )?({_VALUE}) {initial}",
        text,
    )
    if forward:
        owner, name, change, x, start, y, end = forward.groups()
    elif reverse:
        end, name, owner, change, y, x, start = reverse.groups()
    else:
        return None
    if not _UNSAFE.search(name):
        return owner, name, _DIRECTION[change], (start, x), (end, y)
    return None


def _paired_transitions(text):
    """Compare two trajectories reported by group or by time.

    A shared direction must be explicit in both forms. Assign the baseline
    and endpoint separately by group, never by their order of appearance.
    """
    frame = r"(penelitian|studi|program|pengamatan|pemantauan)"
    change = r"(naik|turun|meningkat|menurun|berkurang|bertambah)"
    amount = rf"({_VALUE})"
    owner = rf"({_GROUP})"
    measure = rf"(rerata|median) ({_WORDS})"
    trajectory = rf"dari {amount} menjadi {amount} pada {owner}"
    rows = re.fullmatch(
        rf"dari awal hingga akhir {frame}, {measure} {change} {trajectory} dan {trajectory}", text,
    )
    if rows:
        period, statistic, metric, direction, a, b, first, c, d, second = rows.groups()
        initial = _mapping(((first, a), (second, c)))
        final = _mapping(((first, b), (second, d)))
    else:
        columns = re.fullmatch(
            rf"pada awal {frame}, {measure} {owner} (?:adalah )?{amount} dan {owner} (?:adalah )?{amount}\. "
            rf"pada akhir \1, \2 tersebut {change} menjadi {amount} pada {owner} dan {amount} pada {owner}", text,
        )
        if not columns:
            return None
        period, statistic, metric, first, a, second, c, direction, b, x, d, y = columns.groups()
        initial = _mapping(((first, a), (second, c)))
        final = _mapping(((x, b), (y, d)))
    if (not initial or not final or initial.keys() != final.keys() or _UNSAFE.search(metric)
            or re.search(r"\b(?:yang|pada|dari|untuk|dan|kelompok|grup|kohort|lengan)\b", metric)):
        return None
    return period, statistic, metric, _DIRECTION[direction], initial, final


def _changes(text):
    """Absolute changes from a named baseline are not final levels.

    A shared fronted baseline applies only to a coordinated series. In
    separate sentences each change must state the same reference again.
    """
    baseline = r"(?:nilai|pengukuran|pemeriksaan|skor) (?:awal|pertama)"
    frame = re.match(rf"^(?:dibandingkan dengan|dibanding) ({baseline}), ", text)
    if frame:
        text = text[frame.end():]
        if ". " in text or "; " in text:
            return None
    # A timed test may itself contain a number. Keep it inside the full
    # metric string, separate from each change in the outcome.
    measure = rf"{_HEAD} {_WORDS}(?: \d+ (?:detik|menit|jam))?"
    amount = rf"\d+(?:\.\d+)? (?:{_UNIT}|poin persentase)"
    verb = r"(?:bertambah|meningkat|naik|berkurang|menurun|turun)"
    reference = frame[1] if frame else ""
    metric = direction = ""
    rows = []
    for part in re.split(_BOUNDARY, text):
        if frame:
            match = re.fullmatch(rf"(?:({measure}) ({verb}) )?(?:sebesar )?({amount}) pada ({_GROUP})", part)
            if not match:
                return None
            name, change, value, owner = match.groups()
        elif match := re.fullmatch(
                rf"pada ({_GROUP}), ({measure}) ({verb}) (?:sebesar )?({amount}) dari ({baseline})", part):
            owner, name, change, value, ref = match.groups()
        elif match := re.fullmatch(
                rf"(peningkatan|kenaikan|penurunan) dari ({baseline}) pada ({_GROUP}) sebesar ({amount})", part):
            change, ref, owner, value = match.groups()
            name = None
        else:
            return None
        if not frame:
            reference = reference or ref
            if reference != ref:
                return None
        if name:
            if metric and metric != name:
                return None
            metric = name
        if change:
            direction = _DIRECTION[change]
        if not metric or not direction or _UNSAFE.search(metric):
            return None
        if re.search(r"\b(?:menjadi|kelompok|pada|dari)\b", metric):
            return None
        rows.append((owner, (direction, value)))
    results = _mapping(rows)
    return (metric, reference, results) if results else None


_POPULATION_NOUN = (r"(?:pasien|peserta|subjek|responden|anak|bayi|remaja|lansia|perempuan|pria|wanita|"
                    r"laki-laki|ibu|ayah|keluarga|siswa|mahasiswa|murid|pekerja|guru|dokter|perawat|"
                    r"petugas|relawan|berkas|laporan|kunjungan|sampel|kasus)")


def _partitive(text):
    """Bind 'M orang' to an explicit human denominator, never to an event.

    Compact fractions have no comma separating the two predicates. Only
    accept a short, delimited population qualifier in that construction.
    """
    people = (r"(?:pasien|peserta|subjek|responden|pria|perempuan|laki-laki|"
              r"anak|remaja|lansia|balita|ibu|siswa|mahasiswa|pekerja|guru|perawat|dokter)")
    cohort = (rf"(\d{{1,9}}) ({people})"
              r"(?: (perempuan|laki-laki|dewasa|yang di[a-z]+|yang menjalani [a-z-]+|peserta survei))?")
    finding = (r"(?:(?:masih|pernah|tidak|belum|telah) )?"
               r"(?:me[a-z]+|di[a-z]+|ber[a-z]+|bekerja|hadir|absen)(?: [\w-]+){0,12}")
    quantity = r"(\d{1,9})(?: (orang|anak))?"
    front = re.fullmatch(rf"(?:dari|di antara) {cohort}, (?:sebanyak )?{quantity} ({finding})", text)
    compact = re.fullmatch(rf"(?:sebanyak )?{quantity} dari {cohort} ({finding})", text)
    if front:
        total, pool, condition, n, unit, predicate = front.groups()
    elif compact:
        n, unit, total, pool, condition, predicate = compact.groups()
    else:
        return None
    if (int(n) > int(total) or not int(total) or (unit == "anak" and pool not in {"balita", "anak"})
            or re.search(r"\b(?:yang|atau|dan|serta|tetapi|hanya|kecuali|jika|karena|sehingga|dari)\b", predicate)):
        return None
    if condition == "peserta survei":
        condition = "yang disurvei"
    predicate = re.sub(r"^berprofesi sebagai ", "bekerja sebagai ", predicate)
    predicate = re.sub(r"^mendapat rujukan untuk ", "dirujuk untuk ", predicate)
    predicate = re.sub(r"^(mengikuti|menghadiri) seluruh sesi\b", r"\1 semua sesi", predicate)
    return total, pool, condition, n, unit == "anak", predicate


def _by_group(text):
    """Read two fractions with the same outcome, expanded or coordinated.

    Anaphoric 'di antaranya' must immediately follow the group size.
    Keep numerator, denominator, population and outcome on the same row.
    """
    count = r"(\d{1,9})"
    event = rf"((?:mengalami|melaporkan|mengikuti|menjalani|mengundurkan|menyelesaikan) {_WORDS})"
    row = rf"{count} dari {count} ({_PERSON}) ({_GROUP})"
    joined = re.fullmatch(rf"(?:sebanyak )?{row} dan {row} {event}", text)
    if joined:
        rows = [joined.group(1, 2, 3, 4), joined.group(5, 6, 7, 8)]
        outcome = joined[9]
    else:
        expanded = re.fullmatch(
            rf"({_GROUP}) terdiri atas {count} ({_PERSON})\. {count} di antaranya {event}\. "
            rf"(?:dalam|pada) ({_GROUP}), {count} dari {count} ({_PERSON}) \5", text,
        )
        if not expanded:
            return None
        rows = [expanded.group(4, 2, 3, 1), expanded.group(7, 8, 9, 6)]
        outcome = expanded[5]
    if (_UNSAFE.search(outcome) or re.search(r"\b(?:yang|dan|serta|pada|dalam|di|untuk)\b", outcome)
            or rows[0][2] != rows[1][2] or any(not int(d) or int(n) > int(d) for n, d, _, _ in rows)):
        return None
    return _mapping((group, (n, d, population, outcome)) for n, d, population, group in rows)


def _share(text):
    """Match a percentage with its whole denominator and its subgroup."""
    age = r"(kelompok usia \d+[–-]\d+ (?:tahun|bulan))"
    share = rf"(\d+(?:\.\d+)?% dari (?:seluruh|semua) {_PERSON} yang {_WORDS})"
    active = re.fullmatch(rf"{age} mencakup {share}", text)
    reverse = re.fullmatch(rf"(?:sebanyak )?{share} berada dalam {age}", text)
    if active or reverse:
        return active.groups() if active else reverse.group(2, 1)
    people = rf"({_PERSON} (?:dengan|tanpa) {_WORDS})"
    visits = rf"(\d+(?:\.\d+)?% dari (?:seluruh|semua) kunjungan ke {_WORDS})"
    active = re.fullmatch(rf"{people} menyumbang {visits}", text)
    reverse = re.fullmatch(rf"(?:sebanyak )?{visits} dilakukan oleh {people}", text)
    if active or reverse:
        return active.groups() if active else reverse.group(2, 1)
    return None


def _frequency(text):
    """Match an explicit count or proportion to a predicative sentence.

    Keep every qualifier after the relative marker, including negation.
    Do not infer the population from a possessive or implicit antecedent.
    """
    claim = r"((?:(?:tidak|belum|masih|telah) )?(?:[a-z]{3,})(?: [\w-]+){0,14})"
    framed = re.fullmatch(
        rf"(jumlah|proporsi|persentase) ({_POPULATION_NOUN}) yang {claim} "
        rf"(?:adalah|sebesar|tercatat sebanyak|tercatat sebesar) (\d+(?:\.\d+)?%?)(?: \2| orang)?", text,
    )
    if framed:
        metric, pool, predicate, n = framed.groups()
        if metric == "jumlah" and not n.isdigit():
            return None
        if metric != "jumlah" and (not n.endswith("%") or not text.endswith("%")):
            return None
        if text.endswith(" orang") and pool in {"berkas", "laporan", "kunjungan", "sampel", "kasus"}:
            return None
    else:
        direct = re.fullmatch(rf"(?:sebanyak |sejumlah )?(\d+(?:\.\d+)?%?) ({_POPULATION_NOUN}) {claim}", text)
        if not direct:
            return None
        n, pool, predicate = direct.groups()
    if re.search(r"\b(?:yang|dan|atau|jika|hanya|kecuali|sehingga|tetapi|karena|mungkin|diduga)\b", predicate):
        return None
    return n, pool, predicate


def _plain(text):
    text = re.sub(r"(?<=\d),(?=\d)", ".", text.removesuffix("."))
    text = re.sub(r"(?<=\d) %", "%", text)
    text = re.sub(r"(^|\. )([A-Z])(?=[a-z])", lambda m: m[1] + m[2].lower(), text)
    return re.sub(r"\brata-rata\b", "rerata", text)


def observations_match(a: str, b: str) -> bool:
    """Prove a match only when both passages have the same complete parse."""
    if any(len(s) > 1000 or not re.search(r"\d", s) for s in (a, b)):
        return False
    first, second = _plain(a), _plain(b)
    for parse in (_frequency, _partitive, _by_group, _share, _levels, _events, _cohort, _count_table,
                  _summary, _restricted_summary, _estimated_rate, _percentage_points, _site_rates, _reviewed_records,
                  _duration, _model_estimates, _changes, _transition, _paired_transitions):
        left = parse(first)
        if left is not None and left == parse(second):
            return True
    for parse in (_age_assignment, _schedule):
        left = _mapping(map(parse, re.split(r"\. |, sedangkan ", first)))
        if left is not None and left == _mapping(map(parse, re.split(r"\. |, sedangkan ", second))):
            return True
    return False
