"""Lossless comparisons of supported Indonesian clause constructions for P2.

No model, IDs or dataset labels here. Unknown structures have no proof. Keep
the original wording and offsets for the independent evidence verifier.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import re

from .evaluation import SENTENCE_END, facts
from .indonesian_bindings import ACTOR, conflict
from .indonesian_frames import alignment


@dataclass(frozen=True)
class Unit:
    text: str
    sentence: int
    start: int
    end: int


_BOUNDARY = re.compile(r";\s+|,? (?:sedangkan|sementara itu|sementara|namun|tetapi) ", re.I)
_MODES = r"(?:(?:tidak|belum|sudah|telah|akan|dapat|harus|wajib|hanya|mungkin|selalu|pernah) ){0,2}"
_TIME = r"(?:pada (?:hari |bulan |tahun |pekan )?[\w-]+|(?:sebelum|sesudah|setelah|selama|saat) [a-z-]+(?: [a-z-]+){0,2})"
_ACTOR = (rf"(?:(?:seorang|para|semua|setiap|seluruh|hanya) )?(?:{ACTOR}|kepala [a-z]+|"
          r"pengunjung|tim [a-z]+|staf [a-z]+|petugas [a-z]+|ahli [a-z]+|ketua|bendahara|sekretaris|panitia|penyelia|"
          r"pemandu|pelatih|penguji|arsiparis|pengamat|teknisi|pustakawan|instruktur|kurir|awak|pengawas|peserta [a-z]+|[A-Z][a-z]{2,18})")
_VOICE = (
    ("memeriksa", "diperiksa", "pemeriksaan"), ("menganalisis", "dianalisis", "analisis"),
    ("mengukur", "diukur", "pengukuran"), ("menghitung", "dihitung", "penghitungan"),
    ("mewawancarai", "diwawancarai", "wawancara"), ("mengevaluasi", "dievaluasi", "evaluasi"),
    ("mencatat", "dicatat", "pencatatan"), ("menilai", "dinilai", "penilaian"),
    ("menyusun", "disusun", "penyusunan"), ("menulis", "ditulis", "penulisan"),
    ("mengumpulkan", "dikumpulkan", "pengumpulan"), ("mengamati", "diamati", "pengamatan"),
    ("menelaah", "ditelaah", "penelaahan"), ("menggunakan", "digunakan", "penggunaan"),
    ("mengisi", "diisi", "pengisian"), ("meninjau", "ditinjau", "peninjauan"),
    ("menyimpan", "disimpan", "penyimpanan"), ("memilih", "dipilih", "pemilihan"),
    ("melaporkan", "dilaporkan", "pelaporan"), ("menyerahkan", "diserahkan", "penyerahan"),
    ("mengirim", "dikirim", "pengiriman"), ("menerima", "diterima", "penerimaan"),
    ("mendokumentasikan", "didokumentasikan", "pendokumentasian"),
    ("mengawasi", "diawasi", "pengawasan"), ("menjelaskan", "dijelaskan", "penjelasan"),
    ("mengelola", "dikelola", "pengelolaan"), ("menguji", "diuji", "pengujian"),
    ("menyalin", "disalin", "penyalinan"), ("menandatangani", "ditandatangani", "penandatanganan"),
    ("memverifikasi", "diverifikasi", "verifikasi"), ("memantau", "dipantau", "pemantauan"),
    ("membaca", "dibaca", "pembacaan"), ("membagikan", "dibagikan", "pembagian"),
    ("menentukan", "ditentukan", "penentuan"), ("mengelompokkan", "dikelompokkan", "pengelompokan"),
    ("menimbang", "ditimbang", "penimbangan"), ("melatih", "dilatih", "pelatihan"),
    ("mewajibkan", "diwajibkan", "pewajiban"), ("memindahkan", "dipindahkan", "pemindahan"),
    ("mendata", "didata", "pendataan"), ("mengarsipkan", "diarsipkan", "pengarsipan"),
    ("memotret", "dipotret", "pemotretan"), ("mendaftarkan", "didaftarkan", "pendaftaran"),
    ("mengajar", "diajar", "pengajaran"), ("meneliti", "diteliti", "penelitian"),
    ("mengetik", "diketik", "pengetikan"), ("mengirimkan", "dikirimkan", "pengiriman"),
    ("merangkum", "dirangkum", "perangkuman"), ("membandingkan", "dibandingkan", "perbandingan"),
    ("mengundang", "diundang", "undangan"), ("menjadwalkan", "dijadwalkan", "penjadwalan"),
    ("menunda", "ditunda", "penundaan"), ("mengolah", "diolah", "pengolahan"),
    ("menugaskan", "ditugaskan", "penugasan"), ("memvalidasi", "divalidasi", "validasi"),
    ("mengoreksi", "dikoreksi", "pengoreksian"), ("memperbaiki", "diperbaiki", "perbaikan"),
    ("menguji ulang", "diuji ulang", "pengujian ulang"),
)
_ACTIVE, _PASSIVE, _NOMINAL = ("|".join(sorted(v, key=len, reverse=True)) for v in zip(*_VOICE))
_ACTION = {form: row[0] for row in _VOICE for form in row}
_NP = r"[\w%-]+(?: [\w%-]+){0,8}?"
_VERBAL = re.compile(rf"\b(?:{_ACTIVE}|{_PASSIVE}|berlangsung|berjumlah|tercatat|terdapat|mencapai|"
                     r"adalah|merupakan|memiliki|dilakukan|terjadi|meningkat|menurun|ditemukan|"
                     r"naik|turun|menjadi|diperoleh|menghasilkan|mengalami|digunakan|dilaksanakan)\b")
_LINK = re.compile(r"\b(?:ia|dia|mereka|tersebut|itu|ini|keduanya|kemudian|berikutnya|akhirnya|"
                   r"sebelumnya|sehingga|karena|akibatnya|dulu|lalu|selanjutnya|setelahnya|"
                   r"jika|kalau|bila|apabila|meski|kecuali|tanpa|sebaliknya|sisanya|lainnya|[a-z]+nya)\b")
_RESTRICT = re.compile(r"\b(?:dan|serta|atau|yang|ketika|oleh|bukan|hanya|tidak|belum|mungkin|"
                       r"harus|wajib|pasti|akan|dapat|semua|seluruh|selalu|terutama|diduga|dari|"
                       r"kurang|lebih|sebelum|setelah|sesudah|setiap|sebagian|masing-masing)\b")


def units(text: str, *, split=True) -> list[Unit]:
    """Split relations, never split decimal numbers, citations or lists of nouns."""
    out = []
    start = 0
    ends = [m for m in SENTENCE_END.finditer(text)
            if not (text[m.end():].startswith("[") and re.search(r"\b(?:dkk|et al)\.$", text[:m.start()], re.I))]
    for i, boundary in enumerate([*ends, None], 1):
        end = boundary.start() if boundary else len(text)
        sentence = text[start:end]
        cuts = list(_BOUNDARY.finditer(sentence)) if split else []
        if split:
            for m in re.finditer(r",? (?:dan|serta) ", sentence):
                if _VERBAL.search(sentence[:m.start()]) and _VERBAL.search(sentence[m.end():]):
                    cuts.append(m)
        a = start
        for cut in [*sorted(cuts, key=lambda m: m.start()), None]:
            b = start + cut.start() if cut else end
            l = a + len(text[a:b]) - len(text[a:b].lstrip())
            r = b - len(text[a:b]) + len(text[a:b].rstrip())
            if l < r:
                out.append(Unit(text[l:r], i, l, r))
            if cut:
                a = start + cut.end()
        start = boundary.end() if boundary else end
    return out


def _initial(t):
    # Only ordinary sentence-initial words lose their capital. Never lowercase
    # an acronym or a unit of measure.
    return re.sub(r"^[A-Z](?=[a-z])", lambda m: m[0].lower(), t.strip().removesuffix("."))


def _time(t):
    prefix = re.fullmatch(rf"({_TIME}), (.+)", t)
    suffix = re.fullmatch(rf"(.+?) ({_TIME})", t)
    if prefix or suffix:
        period, t = prefix.groups() if prefix else suffix.group(2, 1)
        return period.replace("sesudah ", "setelah "), t
    return "", t


_ACTIONS = (
    re.compile(rf"(?P<who>{_ACTOR}) (?P<mode>{_MODES})(?P<v>{_ACTIVE}) (?P<what>{_NP})"),
    re.compile(rf"(?P<what>{_NP}) (?P<mode>{_MODES})(?P<v>{_PASSIVE}) oleh (?P<who>{_ACTOR})"),
    re.compile(rf"(?P<v>{_NOMINAL}) (?P<what>{_NP}) (?P<mode>{_MODES})(?:dilakukan|dilaksanakan) oleh (?P<who>{_ACTOR})"),
)


def _parse(text):
    """Parse a complete relation. Bind its citation, scope, value and complements locally."""
    t = _initial(" ".join(text.split()))
    cite = re.search(r" (\[\d+\])$", t)
    if cite:
        t = t[:cite.start()]
    time, t = _time(t)
    context = (cite[1] if cite else "", time)
    if _LINK.search(re.sub(r"\b(?:meningkat|menurun|berkurang|bertambah)nya\b", "", t)):
        return None
    complement = re.fullmatch(rf"(.+) (kepada|dari) ({_ACTOR})", t)
    if complement:
        t = complement[1]
    tail = complement.group(2, 3) if complement else ()
    for matcher in _ACTIONS:
        m = matcher.fullmatch(t)
        if not m or _RESTRICT.search(m["what"]) or _VERBAL.search(m["what"]):
            continue
        mode = m["mode"].replace("sudah ", "telah ")
        action = _ACTION[m["v"]].replace("mengirimkan", "mengirim")
        return ("action", context, m["who"], mode, action, m["what"], tail)
    if tail:
        return None
    symmetry = re.fullmatch(rf"({_NP}) (berkaitan|berhubungan|berkorelasi) dengan ({_NP})", t)
    if symmetry and not _RESTRICT.search(t) and " dengan " not in symmetry[3] and not _VERBAL.search(t):
        return ("association", context, symmetry[2], tuple(sorted(symmetry.group(1, 3))))
    # Retain the order of the two groups even when the first one moves.
    compare = re.fullmatch(rf"({_NP}) lebih (\w+) (ditemukan |terjadi )?pada ({_NP}) daripada (?:pada )?({_NP})", t)
    front = re.fullmatch(rf"pada ({_NP}), ({_NP}) lebih (\w+) (ditemukan |terjadi )daripada (?:pada )?({_NP})", t)
    if compare or front:
        metric, op, verb, x, y = compare.groups() if compare else front.group(2, 3, 4, 1, 5)
        if not _RESTRICT.search(" ".join([metric, x, y])) and op in ("tinggi", "rendah", "sering", "jarang"):
            return ("comparison", context, metric, op, verb, x, y)
    quant = re.fullmatch(rf"({_NP}) (?:adalah |sebesar |berjumlah |mencapai |sebanyak |tercatat )?(\d+(?:[.,]\d+)?%?)(?: ({_NP}))?", t)
    if quant and not _RESTRICT.search(t):
        return ("amount", context, *quant.groups())
    # Exact, self-contained pieces allow independent clauses to be regrouped.
    if re.match(rf"(?:{_ACTIVE}|{_PASSIVE}) ", t):
        return None
    if not _RESTRICT.search(t) and _VERBAL.search(t) and re.fullmatch(r"[\w %\-]+", t):
        return ("literal", context, t)
    return None


def relations(text):
    if len(text) > 1000 or re.search(r"\b(?:lalu|kemudian|namun|tetapi|sehingga|akibatnya|setelah itu)\b", text, re.I):
        return ()
    parts = units(text)
    if not 1 <= len(parts) <= 8:
        return ()
    parsed = tuple(_parse(p.text) for p in parts)
    if not all(parsed) or len(set(parsed)) != len(parsed):
        return ()
    # Do not extend a fronted time adjunct to a newly conjoined clause.
    if len(parts) > 1 and any(p[1][1] for p in parsed):
        if len({u.sentence for u in parts}) < len(parts):
            return ()
    return parsed


# Two linked counts, e.g. 15 refusals within 60 replies to 80 invitations.
# An implicit denominator can only name the single, explicitly quantified
# subset. A second cohort, another unit, or a changed denominator fails.
_NUM = r"[1-9][0-9]{0,6}"
_WORD = r"[a-z]{2,24}"
_GROUP = rf"{_WORD}(?: {_WORD}){{0,2}}?"
_POLAR = {
    "berisi penolakan": "menolak", "menyatakan tidak bersedia hadir": "menolak",
    "berisi persetujuan": "menerima", "menyatakan bersedia hadir": "menerima",
}
_BASES = (
    re.compile(rf"dari (?P<total>{_NUM}) (?P<pop>{_GROUP}) yang (?P<act>dikirim|dibagikan|diperiksa|diterima), "
               rf"(?P<sub>{_NUM}) (?:mendapat|memperoleh) (?P<name>{_GROUP})"),
    re.compile(rf"(?:terkumpul|diperoleh|diterima) (?P<sub>{_NUM}) (?P<name>{_GROUP}) "
               rf"(?:atas|dari) (?P<total>{_NUM}) (?P<pop>{_GROUP}) yang (?P<act>dikirim|dibagikan|diperiksa|diterima)"),
    re.compile(rf"dari (?P<total>{_NUM}) (?P<pop>{_GROUP}), (?P<sub>{_NUM}) (?:merupakan |adalah )?(?P<name>{_GROUP})"),
    re.compile(rf"(?:terdapat|ada|tercatat) (?P<sub>{_NUM}) (?P<name>{_GROUP}) (?:di antara|dari) (?P<total>{_NUM}) (?P<pop>{_GROUP})"),
)
_PART = (
    re.compile(rf"(?:sebanyak )?(?P<part>{_NUM}) dari (?P<n>{_NUM}) (?P<name>{_GROUP})(?: tersebut| itu)? (?P<pred>{_WORD}(?: {_WORD}){{0,6}})"),
    re.compile(rf"(?:dari|di antara) (?:(?P<n>{_NUM}) |(?:seluruh |semua )?)(?P<name>{_GROUP}) (?:itu|tersebut), "
               rf"(?:sebanyak )?(?P<part>{_NUM}) (?P<pred>{_WORD}(?: {_WORD}){{0,6}})"),
)


def count_chain(text):
    parts = re.split(r"\. |; |, (?:dan|sedangkan) ", " ".join(text.split()).removesuffix("."))
    if len(parts) != 2 or len(text) > 420:
        return None
    first, second = map(_initial, parts)
    for template in _BASES:
        head = template.fullmatch(first)
        if not head or head["name"] == head["pop"] or _RESTRICT.search(head["name"] + " " + head["pop"]):
            continue
        for detail in _PART:
            tail = detail.fullmatch(second)
            if (not tail or tail["name"] != head["name"] or tail["n"] not in (None, head["sub"])
                    or not 0 < int(tail["part"]) <= int(head["sub"]) <= int(head["total"])):
                continue
            outcome = tail["pred"]
            if head["name"] == "balasan" and head["pop"] == "undangan":
                outcome = _POLAR.get(outcome, outcome)
            return (head["total"], head["pop"], head.groupdict().get("act"),
                    head["sub"], head["name"], tail["part"], outcome)
    return None


def proof(a, b, forward, reverse):
    """Return a reason for a safe, *possible* pass. Two model votes remain mandatory."""
    reasons = {forward.reason, reverse.reason}
    if "copy_requires_approval" in reasons or "incomplete" in (forward.status, reverse.status):
        return None
    if len(a) > 2000 or len(b) > 2000 or a.strip() == b.strip():
        return None
    if a.count("[") == b.count("[") == 0 and (chain := count_chain(a)) and chain == count_chain(b):
        return "linked_denominator"
    if "reject" in (forward.status, reverse.status):
        return None
    if conflict(a, b):
        return None
    if forward.status == reverse.status == "accept":
        return "base"
    if facts(a) != facts(b):
        return None
    if specialized := structured_pair(a, b):
        return specialized
    if reasons <= {"terms_changed", "claim_changed", "sentence_binding", "checks_passed"}:
        if match := alignment(a, b):
            return match
    first, second = expanded(a), expanded(b)
    if first and Counter(first) == Counter(second):
        return "bound_clauses"
    if reasons <= {"terms_changed", "claim_changed", "sentence_binding", "argument_binding",
                   "clause_binding", "checks_passed", "citation_binding", "claim_order"} and _independent(a, b):
        return "independent_units"
    return None


def _independent(a, b):
    """Require one unambiguous, mutually checked partner per independent clause.

    Reject implicit subjects, changing clause-level scope, sequencing and
    omitted attributions. No recursion into the semantic model.
    """
    from .pair_checks import assess_pair
    p, q = units(a), units(b)
    if not 2 <= len(p) == len(q) <= 6:
        return False
    if (_LINK.search((a + " " + b).casefold()) or re.search(
            r"\b(?:sebelum|sesudah|setelah|juga|ketika|hanya|sejak|selama|jika|namun|tetapi|masing-masing|"
            r"terakhir|kembali|selanjutnya|awal|akhir|dulu|baru|sambil|pada|saat|menurut)\b", a+b, re.I)):
        return False
    left, right = [[_initial(u.text) for u in side] for side in (p, q)]
    for clause in left + right:
        v = _VERBAL.search(clause)
        if not v or v.start() == 0 or v.end() == len(clause) or len(clause.split()) < 3:
            return False
    def same(x, y):
        if x == y:
            return True
        return (facts(x) == facts(y) and not conflict(x, y)
                and assess_pair(x, y).status == assess_pair(y, x).status == "accept")
    matches = [[i for i, y in enumerate(right) if same(x, y)] for x in left]
    return all(len(ids) == 1 for ids in matches) and len({ids[0] for ids in matches}) == len(left)


def _paired_reports(t):
    """Recover a repeated object only when the other clause names it explicitly."""
    parts = units(t)
    if len(parts) != 2:
        return None
    sources, values = {}, set()
    origin = r"((?:survei|studi|laporan|penelitian|kajian) (?:pertama|kedua|awal|lanjutan|terakhir))"
    for unit in parts:
        body = _initial(unit.text)
        ref = re.search(r" (\[[0-9]+\])$", body)
        if not ref:
            return None
        body = body[:ref.start()]
        explicit = re.fullmatch(rf"{origin} (?:mengaitkan|menghubungkan) ({_GROUP}) dengan ({_GROUP})", body)
        implied = re.fullmatch(rf"{origin} (?:mengaitkannya|menghubungkannya) dengan ({_GROUP})", body)
        passive = re.fullmatch(rf"({_GROUP}) (?:dikaitkan|dihubungkan) dengan ({_GROUP}) dalam {origin}", body)
        if explicit:
            owner, shared, topic = explicit.groups()
        elif passive:
            topic, shared, owner = passive.groups()
        elif implied and sources:
            owner, topic = implied.groups()
            shared = next(iter(values))
        else:
            return None
        if owner in sources or _RESTRICT.search(topic + " " + shared):
            return None
        sources[owner] = (shared, topic, ref[1])
        values.add(shared)
    return sources if len(values) == 1 and len({x[2] for x in sources.values()}) == 2 else None


def _sequence(t):
    """Named binding of adviser, decision-maker, action, messenger and recipient."""
    a = re.fullmatch(rf"atas (?:usul|saran) ({_ACTOR}), ({_ACTOR}) (menunda|membatalkan|memindahkan) ({_GROUP})\. "
                     rf"({_ACTOR}) (?:lalu|kemudian) (?:memberi tahu|memberitahu) ({_GROUP})", t)
    b = re.fullmatch(rf"setelah ({_ACTOR}) memutuskan (penundaan|pembatalan|pemindahan) ({_GROUP}) sesuai "
                     rf"(?:usul|saran) ({_ACTOR}), ({_GROUP}) menerima pemberitahuan dari ({_ACTOR})", t)
    if a:
        return a.groups()
    if b:
        op = {"penundaan": "menunda", "pembatalan": "membatalkan", "pemindahan": "memindahkan"}
        return b[4], b[1], op[b[2]], b[3], b[6], b[5]
    return None


def _endpoints(t):
    using = re.fullmatch(rf"({_WORD}) ini menggunakan ({_GROUP}) sebagai (luaran|hasil) (primer|sekunder) "
                         rf"dan ({_GROUP}) sebagai \3 (primer|sekunder)", t)
    named = re.fullmatch(rf"dalam ({_WORD}) ini, ({_GROUP}) (?:adalah|merupakan) (luaran|hasil) (primer|sekunder) "
                         rf"dan ({_GROUP}) (?:adalah|merupakan) \3 (primer|sekunder)", t)
    m = using or named
    if m and m[4] != m[6] and m[2] != m[5]:
        return m[1], m[3], {m[4]: m[2], m[6]: m[5]}


def _denials(t):
    active = re.fullmatch(rf"({_ACTOR}) tidak menyangkal pernah mengalami ({_GROUP})\. ia hanya menyangkal pernah mengalami ({_GROUP})", t)
    nominal = re.fullmatch(rf"riwayat ({_GROUP}) merupakan satu-satunya hal yang disangkal ({_ACTOR})\. "
                           rf"riwayat ({_GROUP}) tidak ia sangkal", t)
    if active or nominal:
        return active.groups() if active else nominal.group(2, 3, 1)


def _percentage(t):
    a = re.fullmatch(rf"proporsi ({_GROUP}) (turun|naik) dari ({_NUM})% menjadi ({_NUM})%\. "
                     rf"selisihnya ({_NUM}) poin persentase", t)
    b = re.fullmatch(rf"pada awalnya ({_NUM})% ({_GROUP})\. (penurunan|kenaikan) sebesar ({_NUM}) poin persentase "
                     rf"membuat proporsi itu menjadi ({_NUM})%", t)
    if a or b:
        topic, delta, x, y, d = a.groups() if a else (b[2], "turun" if b[3] == "penurunan" else "naik", b[1], b[5], b[4])
        if max(int(x), int(y)) <= 100 and int(y) - int(x) == int(d) * (1 if delta == "naik" else -1):
            return topic, delta, x, y, d


def _distribution(t):
    a = re.fullmatch(rf"(semua|seluruh) ({_GROUP}) yang menjalani ({_GROUP}) menerima salinan hasilnya", t)
    b = re.fullmatch(rf"salinan hasil diberikan kepada (semua|seluruh) ({_GROUP}) yang menjalani ({_GROUP})", t)
    if a or b:
        return (a or b).group(2, 3)


def _comparison(t):
    """Inverse comparisons plus an explicit, unchanged numeric difference."""
    a = re.fullmatch(rf"(median|rerata) ({_NP}) bagi ({_GROUP}) lebih (tinggi|rendah) "
                     rf"(Rp[0-9.]+|[0-9]+ {_WORD}) daripada bagi ({_GROUP})", t)
    b = re.fullmatch(rf"dengan memakai (median|rerata) (biaya(?: [a-z]+){{1,5}}) (warga [a-z]+) sebagai pembanding, "
                     rf"\1 biaya yang ditanggung ({_GROUP}) lebih (tinggi|rendah) (Rp[0-9.]+)", t)
    if a or b:
        stat, measure, left, op, value, right = a.groups() if a else b.group(1, 2, 4, 5, 6, 3)
        high, low = (left, right) if op == "tinggi" else (right, left)
        return stat, measure, high, low, value


def _normalize(t):
    return ". ".join(_initial(" ".join(unit.text.split())) for unit in units(t, split=False))


def structured_pair(a, b):
    x, y = _normalize(a), _normalize(b)
    if not x or not y or max(len(x), len(y)) > 620:
        return None
    for name, parser in (("report_source", _paired_reports), ("decision_chain", _sequence),
                         ("outcome_roles", _endpoints), ("denial_history", _denials),
                         ("percentage_points", _percentage), ("universal_receipt", _distribution),
                         ("comparison_difference", _comparison), ("return_roles", _loan),
                         ("exchange", _exchange), ("repeated_activity", _participation),
                         ("pending_evidence", _pending), ("possible_cause", _explanation),
                         ("hypothesis", _hypothesis), ("inclusion_threshold", _threshold),
                         ("method_binding", _methods), ("analysis_scope", _analyses),
                         ("counting_unit", _observation), ("location_rule", _restriction),
                         ("source_attribution", _attribution)):
        first = parser(a if parser is _paired_reports else x)
        if first and first == parser(b if parser is _paired_reports else y):
            return name
    return None


def expanded(text):
    """Resolve the sole missing actor of a coordinated active predicate."""
    if direct := relations(text):
        return direct
    parts = units(text)
    if not 2 <= len(parts) <= 6:
        return ()
    result, subject = [], None
    for i, u in enumerate(parts):
        item = _parse(u.text)
        if i and (not item or item[0] == "literal") and subject and u.sentence == parts[i-1].sentence:
            connector = text[parts[i-1].end:u.start]
            if connector in (" dan ", " serta ") and re.match(rf"(?:{_ACTIVE}) ", u.text):
                item = _parse(subject + " " + u.text)
        if not item or item[0] != "action" or any(item[1]) or item[3] or item[6]:
            return ()
        subject = item[2] if _ACTIONS[0].fullmatch(_initial(u.text)) else None
        result.append(item)
    return tuple(result) if len(set(result)) == len(result) else ()


def _loan(t):
    person = r"([a-z]{3,20})"
    loan = re.fullmatch(rf"{person} meminjamkan (dua {_GROUP}) kepada {person}\. \3 mengembalikan keduanya melalui {person}", t.lower())
    back = re.fullmatch(rf"{person} menjadi perantara ketika {person} mengembalikan (dua {_GROUP}) yang dipinjamnya dari {person}", t.lower())
    if loan or back:
        owner, product, borrower, agent = loan.groups() if loan else back.group(4, 3, 2, 1)
        if len({owner, borrower, agent}) == 3:
            return owner, product, borrower, agent


def _exchange(t):
    # The anaphor always refers to the named receiver, not the giver.
    a = re.fullmatch(rf"((?:petugas|staf) {_WORD}) menerima ({_GROUP}) dari ({_ACTOR})\. "
                     rf"(?:sesudah|setelah) itu, \1 memberikan ({_GROUP}) kepada \3", t)
    b = re.fullmatch(rf"(?:sesudah|setelah) menyerahkan ({_GROUP}) kepada ((petugas|staf) {_WORD}), "
                     rf"({_ACTOR}) (?:mendapat|menerima) ({_GROUP}) dari \3 tersebut", t)
    if a or b:
        receiver, item, sender, receipt = a.groups() if a else b.group(2, 1, 4, 5)
        if receiver.split()[0] != sender.split()[0]:
            return receiver, item, sender, receipt


def _participation(t):
    a = re.fullmatch(rf"sebelum ({_GROUP}) dimulai, (?:seluruh|semua) peserta mengisi ({_GROUP})\. "
                     rf"hanya peserta ({_GROUP}) yang mengisinya lagi (?:sesudah|setelah) \1", t)
    b = re.fullmatch(rf"pengisian ({_GROUP}) sebelum ({_GROUP}) diikuti (?:semua|seluruh) peserta, "
                     rf"(?:tetapi|sedangkan) pengisian ulang (?:setelah|sesudah) \2 terbatas pada (?:peserta )?({_GROUP})", t)
    if a or b:
        return a.groups() if a else b.group(2, 1, 3)


def _pending(t):
    a = re.fullmatch(rf"belum ada bukti bahwa ({_GROUP}) (mengurangi|meningkatkan|menurunkan|memperbaiki) ({_GROUP})\. "
                     rf"({_GROUP}) masih berlangsung", t)
    b = re.fullmatch(rf"selama ({_GROUP}) yang masih berjalan ini, efek ({_GROUP}) dalam "
                     rf"(mengurangi|meningkatkan|menurunkan|memperbaiki) ({_GROUP}) belum terbukti", t)
    if a or b:
        return a.groups() if a else b.group(2, 3, 4, 1)


def _explanation(t):
    a = re.fullmatch(rf"({_ACTOR}) menganggap variasi ({_GROUP}) sebagai salah satu kemungkinan penjelasan "
                     rf"atas perbedaan ({_NP})", t)
    b = re.fullmatch(rf"menurut ({_ACTOR}), ({_NP}) yang berbeda-beda mungkin disebabkan antara lain "
                     rf"oleh ({_GROUP}) yang tidak sama", t)
    if a or b:
        return a.groups() if a else b.group(1, 3, 2)


def _hypothesis(t):
    a = re.fullmatch(rf"model yang diusulkan menempatkan ({_GROUP}) sebagai penyebab berkurangnya "
                     rf"(waktu {_GROUP})\. hubungan ini masih berupa hipotesis", t)
    b = re.fullmatch(rf"dalam model usulan, lebih singkatnya (waktu {_GROUP}) diduga merupakan akibat dari ({_GROUP})", t)
    if a or b:
        return a.groups() if a else b.group(2, 1)


def _threshold(t):
    a = re.fullmatch(rf"({_ACTOR}) dianggap menyelesaikan ({_GROUP}) bila menghadiri (?:sedikitnya|minimal) "
                     rf"({_NUM}) dari ({_NUM}) ({_WORD})\. kehadiran di bawah batas itu dikategorikan sebagai tidak selesai", t)
    b = re.fullmatch(rf"dalam ({_GROUP}) yang terdiri atas ({_NUM}) ({_WORD}) itu, batas minimal kehadiran "
                     rf"agar ({_ACTOR}) dianggap menyelesaikan \1 adalah ({_NUM}) \3", t)
    if a or b:
        parts = a.groups() if a else b.group(4, 1, 5, 2, 3)
        if int(parts[2]) <= int(parts[3]):
            return parts


def _methods(t):
    a = re.fullmatch(rf"({_ACTOR}) memperoleh informasi mengenai ({_GROUP}) melalui ({_GROUP})\. "
                     rf"untuk mengetahui ({_GROUP}), \1 melakukan wawancara dengan ({_GROUP})", t)
    b = re.fullmatch(rf"untuk menelusuri ({_GROUP}), ({_ACTOR}) merujuk pada ({_GROUP}), "
                     rf"sedangkan untuk mengetahui ({_GROUP}), \2 mewawancarai ({_GROUP})", t)
    if a or b:
        return a.groups() if a else b.group(2, 1, 3, 4, 5)


def _analyses(t):
    a = re.fullmatch(rf"dalam analisis (utama|tambahan), ({_ACTOR}) menggabungkan data dari semua ({_GROUP})\. "
                     rf"pada analisis (utama|tambahan), \2 memisahkan data menurut \3", t)
    b = re.fullmatch(rf"data tiap (({_WORD})(?: {_WORD})?) dianalisis secara terpisah oleh ({_ACTOR}) dalam "
                     rf"analisis (utama|tambahan), sedangkan untuk analisis (utama|tambahan) data seluruh (?:\1|\2) disatukan", t)
    if a or b:
        parts = a.groups() if a else b.group(5, 3, 1, 4)
        if parts[0] != parts[3]:
            return parts


def _observation(t):
    a = re.fullmatch(rf"setiap (({_WORD})(?: {_WORD}){{0,2}}) dihitung sebagai satu pengamatan\. ({_ACTOR}) "
                     rf"yang datang beberapa kali dapat menyumbangkan lebih dari satu pengamatan", t)
    b = re.fullmatch(rf"unit pengamatan adalah (({_WORD})(?: {_WORD}){{0,2}}) sehingga beberapa \2 oleh "
                     rf"({_ACTOR}) yang sama tetap dihitung secara terpisah", t)
    if a or b:
        m = a or b
        if m[2] in ("kunjungan", "kedatangan"):
            return m[1], m[3]


def _restriction(t):
    a = re.fullmatch(rf"({_ACTOR}) tidak melarang ({_ACTOR}) memotret ({_WORD})\. "
                     rf"larangan memotret hanya berlaku di dalam ({_GROUP})", t)
    b = re.fullmatch(rf"hanya di dalam ({_GROUP}) ({_ACTOR}) dilarang mengambil foto, sedangkan di ({_WORD}) "
                     rf"({_ACTOR}) tidak melarangnya", t)
    if a or b:
        return a.groups() if a else b.group(4, 2, 3, 1)


def _attribution(t):
    ref = r"(\[\d+\])"
    a = re.fullmatch(rf"laporan pertama mencatat bahwa ({_NP}) (?:sulit|sukar) dibaca {ref}\. "
                     rf"laporan berikutnya menyoroti (?:minimnya|terbatasnya) ({_GROUP}) {ref}", t)
    b = re.fullmatch(rf"kendala yang disoroti mencakup ({_NP}) yang (?:sukar|sulit) dibaca dalam laporan pertama {ref} "
                     rf"dan (?:terbatasnya|minimnya) ({_GROUP}) dalam laporan berikutnya {ref}", t)
    if a or b:
        return (a or b).groups()
