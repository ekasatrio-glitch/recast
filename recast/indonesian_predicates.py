"""Independent clause readings for Indonesian P2. Only closed, complete rewrites match.

Arguments, modes and citations stay on their predicate. The unanalysed part of
a proposition must match literally. Ambiguous references need a dedicated reader.
"""
from __future__ import annotations

import re
from collections import Counter

from .indonesian_claims import _VOICE, units
from .indonesian_composition import FORMS, Fact, Proof
from .indonesian_denominators import quantities
from .indonesian_quantities import NP, WORD, TIME
from .indonesian_voice import _lower
from .evaluation import facts

_EXTRA = [
    ("menaruh", "ditaruh", "penaruhan"), ("meletakkan", "diletakkan", "peletakan"),
    ("memegang", "dipegang", "pemegangan"), ("menjalankan", "dijalankan", "pelaksanaan"),
    ("melakukan", "dilakukan", "pelaksanaan"), ("mengajukan", "diajukan", "pengajuan"),
    ("memberikan", "diberikan", "pemberian"), ("mengembangkan", "dikembangkan", "pengembangan"),
    ("menyapu", "disapu", "penyapuan"), ("merapikan", "dirapikan", "perapian"),
    ("mencari", "dicari", "pencarian"), ("membersihkan", "dibersihkan", "pembersihan"),
    ("menangani", "ditangani", "penanganan"), ("mengesahkan", "disahkan", "pengesahan"),
    ("memisahkan", "dipisahkan", "pemisahan"), ("memastikan", "dipastikan", "pemastian"),
    ("menerapkan", "diterapkan", "penerapan"), ("melaksanakan", "dilaksanakan", "pelaksanaan"),
    ("mengambil", "diambil", "pengambilan"), ("menjelaskan", "dijelaskan", "penjelasan"),
    ("menangkap", "ditangkap", "penangkapan"), ("menyertakan", "disertakan", "penyertaan"),
    ("menemukan", "ditemukan", "penemuan"), ("mengirimkan", "dikirimkan", "pengiriman"),
    ("menunjuk", "ditunjuk", "penunjukan"), ("memberi", "diberi", "pemberian"),
    ("mengunjungi", "dikunjungi", "kunjungan"), ("menyediakan", "disediakan", "penyediaan"),
    ("mencocokkan", "dicocokkan", "pencocokan"), ("menentukan", "ditentukan", "penentuan"),
    ("mengisi", "diisi", "pengisian"), ("mendiagnosis", "didiagnosis", "diagnosis"),
    ("mengelompokkan", "dikelompokkan", "pengelompokan"), ("merekrut", "direkrut", "perekrutan"),
    ("mengobati", "diobati", "pengobatan"), ("menghentikan", "dihentikan", "penghentian"),
]
_TRIPLES = sorted(set([*FORMS, *_VOICE, *_EXTRA]))
_ACTIVE = {a for a, _, _ in _TRIPLES}
_PASSIVE = {p:a for a, p, _ in _TRIPLES}
_NOMINAL = {n:a for a, _, n in _TRIPLES if len({v for v, _, t in _TRIPLES if t == n}) == 1}


def _choices(values):
    return "|".join(sorted(map(re.escape, values), key=lambda x: (-len(x), x)))


ACT, PAS, NOM = map(_choices, (_ACTIVE, _PASSIVE, _NOMINAL))
MODES = {
    "tidak":"tidak", "tak":"tidak", "belum":"belum", "tidak pernah":"tidak pernah",
    "belum pernah":"belum pernah", "sudah":"telah", "telah":"telah", "sedang":"sedang",
    "akan":"akan", "masih":"masih", "wajib":"wajib", "harus":"wajib", "boleh":"boleh",
    "tidak boleh":"dilarang", "dilarang":"dilarang", "tidak harus":"tidak wajib",
    "tidak wajib":"tidak wajib", "tidak perlu":"tidak perlu", "mungkin":"mungkin",
    "tidak dapat":"tidak dapat", "belum dapat":"belum dapat", "dapat":"dapat",
}
MODE = _choices(MODES)
_STOP = re.compile(rf"\b(?:{ACT}|{PAS}|{MODE}|oleh|dari|kepada|adalah|untuk|hanya|pun|lalu|dan|serta|atau|"
                   r"yang|di|pada|sejak|selama|setiap|ketika|jika|bukan|juga|karena|sehingga|sebelum|"
                   r"sesudah|setelah|diminta|meminta|melarang|tanpa|dengan|paling|segera|lebih|kurang)\b")
_CITE = re.compile(r" (\[\d+(?:[,–-] ?\d+)*\])$")
_WORDS = r"[A-Za-z0-9-]+(?: [A-Za-z0-9-]+){0,8}?"
_AT = rf"(?:di (?:dekat |dalam |luar )?{NP}|pada {NP}|selama {WORD} (?:jam|hari|minggu|bulan|tahun)|(?:setelah|sebelum|sejak) {NP})"
_PARTS = re.compile(r",? (?:sedangkan|tetapi|namun|dan|serta) |; ")
_COMMANDS = {"meminta":"request", "menugaskan":"assign", "membantu":"assist",
             "diminta":"request", "ditugaskan":"assign", "dibantu":"assist",
             "menerima permintaan":"request", "menerima tugas":"assign"}
_INFINITIVE = rf"(?:{ACT}|mendaftar|hadir|bergabung|pergi|datang|masuk|keluar|mengikuti|bekerja|bertemu)"
_DIRECTIVE = re.compile(rf"({_WORDS}) (meminta|membantu|menugaskan) ({_WORDS}) (?:untuk )?"
                        rf"({_INFINITIVE})(?: (.+))?")
_INVERSE = re.compile(rf"({_WORDS}) (diminta|dibantu|ditugaskan|menerima permintaan|menerima tugas)"
                      rf"(?: (?:oleh |dari )?((?!untuk ){_WORDS}))? (?:untuk )?({_INFINITIVE})(?: (.+))?")
_ACTIVE_RE = re.compile(rf"({_WORDS}) (?:({MODE}) )?({ACT}) (.+)")
_PASSIVE_RE = re.compile(rf"(.+?) (?:({MODE}) )?({PAS}) (.+)")
_NOM_RE = re.compile(rf"({NOM}) (?:terhadap )?(.+?) (?:({MODE}) )?(dilakukan|dilaksanakan|diberikan) (?:oleh )?({_WORDS})")


def plain(s):
    return bool(s and re.fullmatch(_WORDS, s) and not _STOP.search(s))


def _detached(s):
    head = re.fullmatch(rf"({_AT}), (.+)", s)
    tail = re.fullmatch(rf"(.+?) ({_AT})", s)
    if head:
        return head.group(2, 1)
    last = re.fullmatch(r"(.+) ((?:sejak|selama|setelah|sebelum) [A-Za-z-]+(?: [A-Za-z-]+){0,3})", s)
    if last and not re.search(r"\b(?:setelah|sebelum|sejak|selama)\b", last[1]):
        return last.groups()
    if tail and not re.search(r"\b(?:oleh|sebelum|setelah|untuk|kepada)\b", tail[2]):
        return tail.groups()
    return s, ""


def _directive(s):
    a, b = _DIRECTIVE.fullmatch(s), _INVERSE.fullmatch(s)
    if not (a or b):
        return
    boss, kind, agent, verb, obj = a.groups() if a else b.group(3, 2, 1, 4, 5)
    if not plain(agent) or (boss and not plain(boss)) or (boss and _lower(boss) == _lower(agent)):
        return
    if re.search(r"\b(?:oleh|lalu|kemudian|sehingga|karena|jika|tetapi|sedangkan)\b|[,;]", obj or ""):
        return
    if verb == "mendaftar" and obj:
        obj = re.sub(r"^(?:untuk|dalam) program ", "program ", obj)
    return ("directive", _COMMANDS[kind], _lower(boss) if boss else "", _lower(agent), verb, obj)


def action(s):
    """Read voice with an explicit agent. Never infer a performed event from a directive."""
    request = re.fullmatch(r"atas permintaan (.+?), (.+)", s)
    suffix = re.fullmatch(r"(.+) atas permintaan (.+)", s)
    if request and suffix:
        return
    origin = ""
    if request or suffix:
        s, origin = request.group(2, 1) if request else suffix.groups()
        if not plain(origin):
            return
    body, context = _detached(s)
    passive_place = re.fullmatch(rf"(.+? (?:{PAS})) ({_AT}) oleh ({_WORDS})", body)
    if passive_place and not context:
        body, context = f"{passive_place[1]} oleh {passive_place[3]}", passive_place[2]
    recipient = ""
    m = re.fullmatch(rf"(.+) kepada ({_WORDS})", body)
    if m and plain(m[2]):
        body, recipient = m.groups()
    a, p, n = _ACTIVE_RE.fullmatch(body), _PASSIVE_RE.fullmatch(body), _NOM_RE.fullmatch(body)
    if n:
        nominal, obj, mode, aux, actor = n.groups()
        if (aux == "diberikan") != (nominal in ("persetujuan", "izin")):
            return
        verb = _NOMINAL[nominal]
    elif a:
        actor, mode, verb, obj = a.groups()
    elif p:
        obj, mode, passive, actor = p.groups()
        actor = actor.removeprefix("oleh ")
        verb = _PASSIVE[passive]
        if mode in ("wajib", "harus", "boleh", "dilarang", "tidak boleh", "tidak harus", "tidak wajib"):
            return
    else:
        return
    if not plain(actor) or _lower(actor) == _lower(obj) or verb in ("menugaskan", "mengizinkan", "mewajibkan"):
        return
    if not (plain(obj) or re.fullmatch(rf"{NP} (?:yang di[a-z]+|tanpa {NP})", obj)):
        return
    if recipient and verb in ("memberikan", "menyerahkan") and re.search(
            r"\b(?:kertas|surat|formulir|laporan|dokumen|berkas|lembar|kartu)\b", obj):
        verb = "handover"
    return ("action", _lower(actor), MODES.get(mode, ""), verb, _lower(obj),
            _lower(recipient), context, origin)


def _surface(s):
    # Normalizations are applied within a fixed clause. No stopword deletion,
    # stemming, reordering of tokens or global conversion of units.
    s = re.sub(r"\b(?:selambat-lambatnya|paling lambat)(?: pada)? ", "paling lambat ", s)
    s = re.sub(r"\b(?:seusai|sesudah) ", "setelah ", s)
    s = re.sub(r"\bberlangsung (?:selama )?(?=" + WORD + r" (?:menit|jam|hari|minggu|bulan|tahun)\b)", "berlangsung ", s)
    s = re.sub(r"\b(?:bisa|dapat) (?=hadir|membantu|masuk|diperbaiki|mengikuti|mengakses)", "dapat ", s)
    s = re.sub(r"\b(?:sebagian|beberapa) (.+?) tidak (?:ingin|mau) bergabung\b", r"sebagian \1 tidak ingin bergabung", s)
    s = re.sub(r"\bbelum (?:memastikan|mengonfirmasi) apakah ", "belum mengonfirmasi apakah ", s)
    s = re.sub(r"\bberlatih (?:mengecek|memeriksa) ", "berlatih memeriksa ", s)
    s = re.sub(r"^(?:suasana )?(.+?) terasa (tenang|nyaman|sunyi|ramai|sepi)$", r"\1 terasa \2", s)
    s = re.sub(r"^(?:ada|terdapat) (?=\d+ )", "ada ", s)
    s = re.sub(r"\b(?:telah|sudah) ", "telah ", s)
    s = re.sub(r"\b(?:harus|wajib) ", "wajib ", s)
    s = re.sub(r"\b(?:hingga|sampai) ", "hingga ", s)
    return s


def read_clause(s):
    body = _surface(_lower(s))
    location = re.fullmatch(rf"(di (?:dekat )?{NP}) (?:terdapat|ada) (\d+ .+)", body)
    if location:
        return ("literal", "ada " + location[2], location[1])
    event = _directive(body) or action(body)
    if event:
        return event
    listing = re.fullmatch(r"(daftar [a-z-]+) mencakup (.+)", body)
    inverse = re.fullmatch(r"(.+) tercantum dalam (daftar [a-z-]+)", body)
    if listing or inverse:
        title, items = listing.groups() if listing else inverse.group(2, 1)
        return ("listed", title, _lower(items))
    hours = re.fullmatch(rf"({NP}) (?:buka|dibuka) pukul ({TIME}) dan (?:tutup|ditutup) pukul ({TIME})", body)
    if hours:
        return ("hours", *hours.groups())
    body, ctx = _detached(body)
    return ("literal", _surface(_lower(body)), ctx)


def _pieces(u):
    text = u.text.removesuffix(".")
    if (read_clause(text)[0] == "hours" or
            re.fullmatch(rf"{NP} berlatih (?:{ACT}) {NP} dan (?:{ACT}) {NP} \[\d+\]", text)):
        yield text, u.start
        return
    # An object list is one constituent. Split coordination only for
    # independent clauses or explicit separate citation markers.
    start = 0
    for m in _PARTS.finditer(text):
        if m[0].strip(", ") in ("dan", "serta"):
            if not (_CITE.search(text[start:m.start()]) or
                    (re.search(rf"\b(?:{ACT}|{PAS})\b", text[start:m.start()]) and
                     re.search(rf"\b(?:{ACT}|{PAS}|{NOM})\b", text[m.end():]))):
                continue
        yield text[start:m.start()], u.start + start
        start = m.end()
    yield text[start:], u.start + start


def clauses(sents):
    result = []
    for u in sents:
        seen = set()
        for part, start in _pieces(u):
            cite = _CITE.search(part)
            seen.add(bool(cite))
            if len(seen)>1:
                return ()
            s = part[:cite.start()] if cite else part
            if not s or "[" in s or "]" in s or re.search(r"\b(?:lalu|kemudian|sehingga|karena|setelahnya|sebelumnya)\b", s):
                return ()
            key = read_clause(s)
            context = ()
            if key[0] == "action" and key[4].endswith((" itu", " tersebut")):
                obj = key[4].rsplit(" ", 1)[0]
                prior = [f for f in result if f.key[0]=="action" and f.key[4] == obj]
                if len(prior) == 1:
                    key = (*key[:4], obj, *key[5:])
                    context = prior[0].anchors
            result.append(Fact(key, (u.sentence,), start, start + len(part),
                               (cite[1],) if cite else (), context=context))
    return tuple(result)


def _safe_order(entries):
    # Reordering free-standing propositions is safe only with distinct
    # explicit subjects/objects and no anaphora or implicit time sequence.
    if all(f.citation for f in entries):
        return True
    return all(f.key[0] == "action" for f in entries) and len({f.key[1] for f in entries}) == len(entries)


def align(a, b):
    from .indonesian_scope import READERS, shared_reference
    from .indonesian_studies import studies
    if a == b or any(len(t) > 1200 or not re.fullmatch(r"[A-Za-z0-9 .,%;:()/µ\[\]–-]+", t) for t in (a, b)):
        return
    docs = []
    for text in (a, b):
        sents = units(text, split=False)
        if not 1 <= len(sents) <= 8 or any(len(u.text) > 400 for u in sents):
            return
        docs.append((sents, [_lower(u.text.removesuffix(".")) for u in sents]))
    same = facts(a) == facts(b)
    for reader in (quantities, *READERS, studies, clauses):
        if not same and reader not in (quantities, shared_reference):
            continue
        left, right = [reader(s) if reader == clauses else reader(s, ls) for s, ls in docs]
        if not left or not right or len(left) != len(right):
            continue
        if any(len({f.key for f in side}) != len(side) for side in (left, right)):
            continue
        if Counter(f.identity for f in left) != Counter(f.identity for f in right):
            continue
        if reader in (clauses, studies) and [f.identity for f in left] != [f.identity for f in right]:
            if not all(_safe_order(side) for side in (left, right)) or re.search(
                    r"\b(?:itu|tersebut|ini|mereka|ia|kemudian|selanjutnya|sebelumnya|setelah|sebelum|\w+nya)\b", a+" "+b, re.I):
                continue
        return Proof("calculated" if reader == quantities else reader.__name__, left, right)
