"""Conservative, offline screening of Indonesian drafts against their source.

A pass means no checked discrepancy was found. Unexplained lexical changes
go to review: token comparisons cannot establish semantic equivalence.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from itertools import chain
import re
from typing import Literal
import unicodedata

from .evaluation import CITATION, chrf, facts, sentences, words
from .indonesian_alignment import align_phrasing
from .indonesian_bindings import conflict
from .indonesian_comparisons import equivalent_comparison
from .indonesian_counts import count_forms
from .indonesian_editorial import editorial_match
from .indonesian_observations import observations_match, population_reversed
from .indonesian_pairs import binding_changes, canonical, time_heads
from .indonesian_reports import dependency_match, reports_match
from .indonesian_units import independent_units


@dataclass(frozen=True)
class PairDecision:
    status: Literal["accept", "reject", "review", "incomplete"]
    reason: str
    chrf: float


# Keep signs and comparators attached to their values. Units are case sensitive.
_QUANTITY = re.compile(
    r"(?:(?P<op><=|>=|[<>≤≥=±~≈])\s*|(?<!\w))(?P<sign>[-+−])?\s*"
    r"(?P<number>\d+(?:[.,]\d+)*)(?:\s*(?P<unit>"
    r"%|°[CF]|(?:[kmcduμn]?(?:g|L|l|m|mol|Pa|IU)|mmHg|bpm|unit|jam|menit|detik|hari|minggu|bulan|tahun)"
    r"(?:\s*/\s*[a-zA-Zμ0-9²³]+)*\b))?"
)
_RANGE = re.compile(r"(?<=\d)\s*[-–—]\s*(?=\d)")
# A compact fraction presents the numerator first, unlike "Dari N ..., M ...".
_FRACTION = re.compile(r"\b(\d+)\s+dari\s+(\d+)\b", re.I)
_IDENTIFIER = re.compile(r"\b(?:[A-Z]{2,}\w*|[A-Za-z]+\d+\w*|\d+[A-Za-z]+)\b")
_GROUP = re.compile(r"\b(?:kelompok|grup|lengan|kohort|pasien)\s+([a-z]|\d+|kontrol|intervensi|perlakuan|plasebo)\b", re.I)

# Function words and reporting verbs may vary with Indonesian voice and word
# order. Keep negation, uncertainty, quantities and time out of this list.
_GRAMMAR = set("""
adalah merupakan yakni yaitu sebagai bahwa yang dengan di pada dalam antara
untuk bagi oleh berdasarkan sebanyak sejumlah sebesar dan serta sedangkan sekaligus adanya
tercatat terdapat terjadi ditemukan diperoleh menghasilkan didapatkan didapat
dilakukan mengalami dialami dimasukkan mencakup diikutsertakan disertakan ditetapkan menetapkan menyertakan dicakup
""".split())
_VARIANTS = {
    token: forms[0] for forms in map(str.split, (
        "turun menurun penurunan berkurang", "naik meningkat peningkatan bertambah meningkatnya kenaikan",
        "rawat perawatan", "lama durasi",
        "setelah sesudah",
        "dicatat mencatat pencatatan", "memenuhi dipenuhi", "menilai dinilai penilaian",
        "menjelaskan dijelaskan", "memperhitungkan kovariat",
        "melaporkan dilaporkan pelaporan", "memeriksa diperiksa pemeriksaan",
        "mengevaluasi dievaluasi evaluasi", "mengamati diamati pengamatan",
        "membandingkan dibandingkan perbandingan", "dianalisis menganalisis",
        "memuat dimuat", "menerapkan diterapkan", "dilaksanakan melaksanakan pelaksanaan", "diberikan memberikan pemberian",
        "menjalani dijalani", "ini tersebut", "rerata rata-rata",
        "menafsirkan ditafsirkan penafsiran",
        "melibatkan dilibatkan", "membahas dibahas",
        "memengaruhi mempengaruhi dipengaruhi", "memperoleh diperoleh",
        "menghitung dihitung penghitungan", "mewawancarai diwawancarai",
        "mengidentifikasi diidentifikasi identifikasi", "mengelompokkan dikelompokkan pengelompokan",
        "menentukan ditentukan penentuan", "menetapkan ditetapkan penetapan",
        "mengumpulkan dikumpulkan pengumpulan", "mengambil diambil pengambilan",
        "memilih dipilih pemilihan", "menggunakan digunakan penggunaan",
        "menemukan ditemukan", "mendeteksi dideteksi", "menyelesaikan diselesaikan",
        "menyebabkan disebabkan", "mengikuti diikuti", "mencakup dicakup",
        "diukur mengukur pengukuran", "berbeda selisih perbedaan",
        "setiap tiap masing-masing", "semua seluruh", "ketika saat sewaktu",
        "hubungan berhubungan berkaitan keterkaitan", "bermakna signifikan",
        "merujuk dirujuk", "mengecualikan dikecualikan", "wajib harus", "usia berusia",
        "membaik perbaikan", "meninjau ditinjau", "melakukan dilakukan",
        "pemantauan dipantau diawasi memantau mengawasi", "tetap masih",
        "studi penelitian", "periode masa", "tindak-lanjut tindaklanjut",
    )) for token in forms
}
_CRITICAL = set("""
tidak tanpa bukan belum kecuali hanya setiap sebagian semua seluruh sedikitnya
sebelum setelah mungkin dapat pasti diduga terbukti menyebabkan menentukan berakibat hubungan
turun naik lebih kurang tinggi rendah positif negatif median rerata
retrospektif prospektif sistolik diastolik primer sekunder atau
""".split())


def _quantities(text: str) -> list[tuple]:
    plain = _RANGE.sub("–", CITATION.sub(" ", text))
    plain = _FRACTION.sub(r"dari \2 \1", plain)
    return [
        ({"<=": "≤", ">=": "≥"}.get(op, op), sign.replace("−", "-"),
         value.replace(",", "."), re.sub(r"\s+", "", unit))
        for op, sign, value, unit in _QUANTITY.findall(plain)
    ]


# Only normalize multiword expressions in the grammatical context that
# licenses them. In particular "kembali" can denote a return, not a repeat.
_EXPRESSIONS = [
    (r"tanpa dibantu(?: oleh)?", "tanpa bantuan"),
    (r"tanpa didampingi(?: oleh)?", "tanpa pendampingan"),
    (r"(tinggi|rendah)nya (?=(?:tingkat|angka|nilai|kadar|risiko|skor|proporsi)\b)", r"\1 "),
    (r"(informasi|data) (?:mengenai|tentang)", r"\1"),
    (r"diperoleh (?:oleh )?(?=(?:peneliti|tim|petugas) dari\b)", "memperoleh "),
    (r"(klinik|puskesmas|rumah sakit|sekolah) di (?:wilayah|daerah) (perkotaan|perdesaan|pedesaan)", r"\1 \2"),
    (r"(?:dalam|selama) (\d+ (?:jam|hari|minggu|bulan|tahun) terakhir)", r"selama \1"),
    (r"(?:dalam|saat|ketika|pada) (wawancara|observasi|pemeriksaan) (?=ini|tersebut)", r"saat \1 "),
    (r"dalam (wawancara|observasi|pemeriksaan)(?=,)", r"saat \1"),
    (r"(?:ada|terdapat) kemungkinan(?: bahwa)?(?! besar| kecil)", "mungkin"),
    (r"sebelumnya|terdahulu", "terdahulu"),
    (r"(?:sesuai dengan|mengikuti) (metode|prosedur)", r"\1"),
    (r"metode yang dijelaskan dalam", "metode"),
    (r"pemeriksaan (?=ultrasonografi|radiografi|ekokardiografi|tomografi)", ""),
    (r"tampak|memperlihatkan|memerlihatkan", "tampak"),
    (r"(luaran|variabel|parameter) (utama|primer|sekunder) yang dinilai", r"\1 \2"),
    (r"di bawah (?=\d)", "kurang dari "),
    (r"di atas (?=\d)", "lebih dari "),
    (r"pada dasarnya", ""),
    (r"(?:dari|di antara) total (?=\d)", "dari "),
    (r"yang diikutsertakan dalam (?:penelitian|studi) ini", "yang diteliti"),
    (r"tidak (?:menyertakan|memasukkan|mengikutsertakan)", "mengecualikan"),
    (r"tidak (?:disertakan|dimasukkan|diikutsertakan)", "dikecualikan"),
    (r"tidak (?:semua|seluruh)|ada yang tidak", "tidaksemua"),
    (r"(?:melakukan )?penyesuaian (?:terhadap|untuk)", "memperhitungkan"),
    (r"terhitung sejak|dimulai sejak", "sejak"),
    (r"(?:berlangsung|dilakukan) selama", "selama"),
    (r"mencapai (?=\d)", ""),
    (r"berpartisipasi dalam", "dilibatkan"),
    (r"mengisyaratkan kemungkinan|kemungkinan adanya", "mungkin"),
    (r"(?:dapat|bisa) disimpulkan bahwa", "dapat disimpulkan"),
    (r"hasil analisis menunjukkan", "analisis menunjukkan"),
    (r"memiliki kemampuan|dapat melakukan", "mampu"),
    (r"agar dapat (?=mengikuti|menjalani)", "untuk "),
    (r"dihitung sebagai", "sebagai"),
    (r"dalam hal|dalam kaitannya dengan|berkenaan dengan|sehubungan dengan", ""),
    (r"(?:di|dari) antaranya|dari (?:jumlah|kelompok) (?:ini|tersebut)", "antaranya"),
    (r"berasal dari", "dari"),
    (r"memiliki (?=(?:rerata|median|rata-rata|rentang|nilai|skor)\b)", ""),
    (r"menjalani (?=(?:evaluasi|pemeriksaan|penilaian|pengukuran)\b)", ""),
    (r"(diukur|dinilai|diperiksa|dievaluasi|dilakukan|dicatat) kembali", r"\1 diulang"),
    (r"antara kelompok", "antarkelompok"),
    (r"(?:sebuah|satu) (studi|penelitian)", r"\1 pertama"),
    (r"pada saat|pada waktu", "saat"),
    (r"tindak lanjut", "tindaklanjut"),
    (r"perlu dicatat bahwa|perlu diketahui bahwa", ""),
    (r"masuk dalam (?=analisis\b)", ""),
    (r"analisis (?=tidak menunjukkan)", ""),
    (r"peneliti (?=mencatat|mengukur|menilai)", ""),
]
_EXPRESSIONS = [(re.compile(r"\b(?:" + expr + r")\b"), repl) for expr, repl in _EXPRESSIONS]


def _terms(text: str) -> list[str]:
    """Reduce surface variation; unfamiliar substitutions still require review."""
    plain = CITATION.sub(" ", text).lower()
    plain = re.sub(r"\bmungkin dapat\b", "mungkin", plain)
    for pattern, replacement in _EXPRESSIONS:
        plain = pattern.sub(replacement, plain)
    if re.search(r"\b(?:selisih|berbeda|perbedaan)\b", plain):
        plain = re.sub(r"\bkedua kelompok\b", "antarkelompok", plain)
    plain = " ".join(plain.split())
    counted = re.match(r"dari \d+ (pasien|peserta|responden|subjek)\b[^.;]*?,\s*(?:sebanyak )?\d+ \1\b", plain)
    plain = re.sub(r"\b(?:dari|ke|menjadi|menunjukkan|di antara)\b", "", plain)
    terms = [_VARIANTS.get(w, w) for w in words(plain) if w not in _GRAMMAR]
    if "pemantauan" in terms and "sejak" in terms:
        # A repeated subject can be elided in the temporal complement.
        for noun in ("pasien", "peserta", "subjek"):
            if terms.count(noun) == 2:
                terms.remove(noun)
    # In "Dari N pasien ..., M pasien ..." a counted noun may be
    # repeated after the second value or left implicit.
    if counted and terms.count(counted[1]) == 2:
        terms.pop(len(terms) - 1 - terms[::-1].index(counted[1]))
    # Repeated reporting predicates may be shared across parallel claims.
    for verb in ("menilai", "dicatat", "diukur"):
        if terms.count(verb) > 1:
            terms = [w for w in terms if w != verb] + [verb]
    return terms


def _sentences(text: str) -> list[str]:
    # In "Sari dkk. [4]" the final period abbreviates the authorship marker.
    return sentences(re.sub(r"\b(dkk|et al)\.(?=\s*\[)", r"\1", text, flags=re.I))


def _citation_claims(text: str) -> list[tuple]:
    """Compare the supported text as well as the order of citation markers."""
    claims = []
    for index, sentence in enumerate(_sentences(text)):
        start = 0
        for marker in CITATION.finditer(sentence):
            claim = sentence[start:marker.start()]
            # A citation after a named author can introduce or follow the
            # attributed statement. The full statement is compared by _scope.
            author = re.search(r"\bmenurut\s+[^,;]+$", claim, flags=re.I)
            if author:
                claim = author.group()
            # The subject, time or negation before "melaporkan" is part of
            # the cited claim. A later sentence can repeat precisely the same
            # predicate. Reordering requires a separate whole-claim match.
            claims.append((index, re.sub(r"\s", "", marker.group()),
                           sorted(_terms(claim)), _quantities(claim)))
            start = marker.end()
    return claims


def _study_claims(text: str) -> str:
    """Align independently attributed study reports before checking each claim."""
    if not CITATION.search(text):
        return text
    claims = {}
    for sentence in _sentences(text):
        for part in re.split(r",?\s+(?:sedangkan|sementara)\s+", sentence, flags=re.I):
            markers = CITATION.findall(part)
            if len(markers) != 1 or markers[0] in claims:
                return text
            marker = markers[0]
            study = r"(?:studi|penelitian)\s+" + re.escape(marker)
            claim, count = re.subn("^" + study + r"\s+melaporkan\s+(?:bahwa\s+)?", "", part, flags=re.I)
            if not count:
                claim, count = re.subn(r"\s+dilaporkan dalam " + study + r"\.?$", "", part, flags=re.I)
            if not count or not claim.strip():
                return text
            claims[marker] = claim.rstrip(".")
    # Keep the marker after its own statement. All ordinary role, quantity
    # and scope checks still run, including the comparison for each citation.
    return " ".join(f"Studi melaporkan {claims[key]} {key}." for key in sorted(claims))


def _scope(text: str) -> list[tuple]:
    return [(sorted(_terms(s)), _quantities(s)) for s in _sentences(text)]


_CLAUSE = re.compile(r"(?:\b(?:dan|atau|serta|tetapi|sedangkan|namun|sementara|karena|sehingga|jika)\b|;|,(?!\d))", re.I)


def _rotation(a: list[str], b: list[str]) -> bool:
    """Moving one intact initial adjunct to the end preserves cyclic order."""
    return len(a) == len(b) and bool(a) and f" {' '.join(b)} " in f" {' '.join(a + a)} "


def _changed_scope(ref: str, draft: str) -> bool:
    # A negation moving into the next clause, or two outcomes trading
    # places, can change the result without changing a single term or value.
    # A comma followed by a conjunction marks one boundary.
    left = [part for part in _CLAUSE.split(ref) if part.strip()]
    right = [part for part in _CLAUSE.split(draft) if part.strip()]
    if len(left) != len(right) or len(left) < 2:
        return False
    if _rotation(_terms(ref), _terms(draft)) and (
            left[0].lower().startswith(("setelah ", "sebelum ", "pada ", "selama ", "bagi "))
            or right[0].lower().startswith(("setelah ", "sebelum ", "pada ", "selama ", "bagi "))):
        return False
    # A conjunction within a noun phrase ("hubungan antara X dan Y")
    # does not create a second assertion.
    if (any(re.search(r"\bhubungan antara\b", t, re.I) and len(_CLAUSE.findall(t)) == 1 for t in (ref, draft))
            and not any(w in {"tidak", "belum", "tanpa", "bukan"} for w in _terms(ref))
            and not _quantities(ref)):
        return False
    for a, b in zip(left, right):
        old, new = Counter(_terms(a)), Counter(_terms(b))
        removed, added = old - new, new - old
        if (removed and added) or (_CRITICAL & (removed.keys() | added.keys())):
            return True
    return False


def _roles(text: str) -> dict:
    """Approximate actor and object for unambiguous, single-occurrence verbs."""
    tokens = words(text)
    repeated = {word for word, n in Counter(tokens).items() if n > 1}
    roles = {}
    for i, word in enumerate(tokens):
        if word in _GRAMMAR or word in {"diduga", "median"} or not word.startswith(("me", "di")):
            continue
        verb = _VARIANTS.get(word, word)
        left = set(tokens[:i]) - _GRAMMAR - _CRITICAL - repeated - {"turut"}
        right = set(tokens[i + 1:]) - _GRAMMAR - _CRITICAL - repeated - {"turut"}
        participants = (right, left) if word.startswith("di") else (left, right)
        roles[verb] = None if verb in roles else participants
    return roles


def _changed_roles(ref: str, draft: str) -> bool:
    # Canonicalisation turns "melakukan pemeriksaan" into "memeriksa".
    # The term comparison also recognises a nominal passive expression,
    # but the same person cannot switch from examiner to examinee.
    actions = {"pemeriksaan": "memeriksa", "pengukuran": "mengukur",
               "penilaian": "menilai", "evaluasi": "mengevaluasi"}
    for a, b in ((ref, draft), (draft, ref)):
        for subject, noun in re.findall(
                r"(?:^|[.,;] )([\w -]+?) menjalani (pemeriksaan|pengukuran|penilaian|evaluasi)\b", a.lower()):
            if re.search(rf"(?:^|[.,;] ){re.escape(subject)} {actions[noun]}\b", b.lower()):
                return True
    left, right = _roles(ref), _roles(draft)
    for verb in left.keys() & right.keys():
        if left[verb] and right[verb]:
            actor, patient = left[verb]
            new_actor, new_patient = right[verb]
            if actor & new_patient and patient & new_actor:
                return True
    return False


def _modifier_moved(a, b):
    """A modifier moving across the same predicate can change the assertion.

    Do not infer the scope of an exclusion from the presence of its tokens.
    Keep this check local to a sentence with the same, unrepeated verb.
    """
    for first, second in zip(_sentences(a), _sentences(b)):
        # "Tidak semua ..." and "ada yang tidak ..." are quantifiers.
        # Moving that whole quantifier is checked by the claim and scope rules.
        left, right = (words(re.sub(r"\b(?:tidak (?:semua|seluruh)|ada yang tidak)\b", "tidaksemua", s,
                                    flags=re.I)) for s in (first, second))
        if not ({"hanya", "belum", "tidak", "tanpa", "bukan"} & set(left) & set(right)):
            continue
        i, j = Counter(left), Counter(right)
        for operator in ("hanya", "belum", "tidak", "tanpa", "bukan"):
            if i[operator] != 1 or j[operator] != 1:
                continue
            for verb in i.keys() & j.keys():
                if (i[verb] == j[verb] == 1 and verb.startswith(("meng", "meny", "mem", "men", "di"))
                        and len(verb) >= 6 and verb not in {"menurut", "dengan", "diabetes", "diagnosis"}
                        and (left.index(operator) < left.index(verb)) != (right.index(operator) < right.index(verb))):
                    return True
            if operator == "hanya":
                # "Hanya tim yang ..." restricts the subject. "Tim hanya ..."
                # can restrict the predicate even without crossing the verb.
                li, ri = left.index(operator), right.index(operator)
                if li + 1 < len(left) and ri + 1 < len(right):
                    x, y = left[li + 1], right[ri + 1]
                    if x != y and (x in right[:ri] or y in left[:li]):
                        return True
                    # Both versions may start with "Hanya X yang ...".
                    # Voice reversal cannot shift this restriction from
                    # what was reported to the person reporting it.
                    if (x != y and x in right[ri + 1:] and y in left[li + 1:]
                            and "yang" in left[li + 2:] and "yang" in right[ri + 2:]):
                        return True
    return False


_CHANGE = re.compile(
    r"\b(?:naik|meningkat|bertambah|turun|menurun|berkurang|berubah|meningkatkan|menurunkan|"
    r"kenaikan|peningkatan|penurunan|perubahan|pengurangan)"
    r" (?:secara \w+ )?(?:(menjadi|hingga|sampai|ke|dari|sebesar) )?([+−-]?\d+(?:[.,]\d+)?)", re.I,
)
_DELAY = re.compile(
    r"\b(\d+(?:[.,]\d+)?) (detik|menit|jam|hari|minggu|bulan|tahun) (sebelum|setelah|sesudah)\b", re.I,
)
_OBSERVED_FROM = re.compile(r"\b(dari|menjadi|ke) ([+−-]?\d+(?:[.,]\d+)? ?%)", re.I)
_POPULATION = re.compile(
    r"\b(?:pasien|penderita|peserta|subjek|responden|anak) ([\w-]+) (dengan|tanpa) ([\w-]+)\b", re.I,
)


def _measurement_roles(text):
    # A difference ("turun 5") is not a final level ("turun menjadi 5").
    roles = []
    for marker, number in _CHANGE.findall(text):
        kind = {"": "delta", "sebesar": "delta", "dari": "baseline"}.get(marker.lower(), "endpoint")
        roles.append((kind, number.replace(",", ".")))
    return Counter(roles)


def _moved_measurement(a, b):
    def delay(text):
        return Counter((n.replace(",", "."), unit, direction.replace("sesudah", "setelah"))
                       for n, unit, direction in _DELAY.findall(text.lower()))

    def endpoints(text):
        return Counter(("menjadi" if role == "ke" else role, value.replace(",", ".").replace(" ", ""))
                       for role, value in _OBSERVED_FROM.findall(text.lower()))

    # "2 hari setelah pengobatan" is a delay. "setelah pengobatan 2 hari"
    # may instead describe how long treatment lasted.
    if delay(a) != delay(b) or endpoints(a) != endpoints(b):
        return True
    left, right = _measurement_roles(a), _measurement_roles(b)
    return bool(left and right and left != right)


_ROUTE = re.compile(
    r"\b(dari|ke) ((?:bangsal|ruang|ruangan|rumah sakit|klinik|puskesmas|pusat|unit|fasilitas|"
    r"kelompok|lengan|grup|lokasi|gedung|laboratorium|tempat) [\w-]+|IGD|ICU|NICU|PICU)\b", re.I,
)


def _route_changed(a, b):
    routes = [Counter(_ROUTE.findall(text.lower())) for text in (a, b)]
    # A change in clause order is fine when origin and destination travel
    # with their own prepositions. Avoid matching unrelated partitives.
    return (routes[0] != routes[1] and any({"ke", "dari"} <= {p for p, _ in r} for r in routes))


_RELATION = re.compile(r"\b(dari|ke|kepada|oleh|pada|di|dengan|dan|untuk|bagi)\b", re.I)
_RELATION_KIND = {"kepada": "ke", "di": "pada", "bagi": "untuk"}


def _changed_relations(ref, draft):
    # Even a single grammatical substitution can turn an examiner into
    # the person being examined, or an origin into a destination. Compare
    # the slots only for otherwise identical predicates and arguments.
    for a, b in zip(_sentences(ref), _sentences(draft)):
        if a == b:
            continue
        def parse(sentence):
            parts = _RELATION.split(sentence.lower())
            terms = [re.findall(r"[\w-]+", piece) for piece in parts[::2]]
            links = [_RELATION_KIND.get(s, s) for s in parts[1::2]]
            return terms, links

        x, u = parse(a)
        y, v = parse(b)
        if x == y and u != v:
            return True
        if u == v and "dengan" in u and x != y:
            # "Pasien dengan X diperiksa" vs "Pasien diperiksa dengan X".
            if Counter(chain.from_iterable(x)) == Counter(chain.from_iterable(y)):
                for i, link in enumerate(u):
                    if link != "dengan":
                        continue
                    if any(longer[:len(shorter)] == shorter and len(longer) > len(shorter)
                           and any(w.startswith(("di", "me")) for w in longer[len(shorter):])
                           for shorter, longer in ((x[i], y[i]), (y[i], x[i]))):
                        return True
    return False


# Compare the order of measurements, comparisons and conclusions within
# their own categories. Whole adjuncts may legitimately change position.
_ORDERED = (
    {"median", "rerata", "sistolik", "diastolik", "primer", "sekunder"},
    {"turun", "naik", "tinggi", "rendah", "lebih", "kurang", "positif", "negatif"},
    {"tidak", "bukan", "tanpa", "mungkin", "dapat", "pasti", "diduga", "terbukti"},
)


def assess_pair(original: str, ai: str, *, approved_copy: bool = False) -> PairDecision:
    if any(not isinstance(t, str) or not t.strip() for t in (original, ai)):
        return PairDecision("incomplete", "missing_text", 0.0)
    similarity = chrf(ai, original)

    def decision(status, reason):
        return PairDecision(status, reason, similarity)

    ref, draft = (unicodedata.normalize("NFC", " ".join(t.split())).replace("µ", "μ")
                  for t in (original, ai))
    if any(t.endswith(("...", "…")) or "\ufffd" in t for t in (ref, draft)):
        return decision("incomplete", "truncated_text")
    if ref == draft:
        if approved_copy is True:
            return decision("accept", "approved_copy")
        return decision("review", "copy_requires_approval")

    result = _assess_forms(ref, draft, decision)
    if result.status == "accept" or result.reason in _VETO:
        return result
    # Try exact notation equivalence only after the unmodified text. Running
    # the full filter again keeps quantities, owners and citations bound.
    if result.status == "review" or result.reason == "numbers_changed":
        a, b = count_forms(ref, draft)
        if (a, b) != (ref, draft) and facts(a) == facts(b):
            if _assess_forms(a, b, decision).status == "accept":
                return decision("accept", "count_notation")
    return result


_VETO = {"negation_binding", "comparison_changed", "role_binding", "modifier_binding", "measurement_binding",
         "ambiguous_actor", "route_binding", "population_binding", "relation_binding"}


_FRAME = re.compile(r"^(?:dalam hal ini, |perlu (?:dicatat|dikemukakan|diketahui) bahwa )", re.I)
_CITED_CLAIM = re.compile(rf"([\w %–-]+(?:, [\w %–-]+)?) ({CITATION.pattern})\.?")


def _same_reference(a, b):
    """Expose one claim to the ordered parsers with its attribution fixed.

    Never remove internal citations, cross a sentence boundary, or infer
    the scope of a trailing citation on coordinated claims.
    """
    left, right = _CITED_CLAIM.fullmatch(a), _CITED_CLAIM.fullmatch(b)
    if (left and right and left[2] == right[2] and
            not re.search(r"\b(?:dan|atau|serta|sedangkan|tetapi|namun|sehingga|karena|bahwa)\b",
                          left[1] + " " + right[1], re.I)):
        return left[1], right[1]
    return a, b


def _framed_copy(text, other):
    """Only accept a discourse opener when the entire body is unchanged."""
    frame = _FRAME.match(text)
    if not frame:
        return False
    body = text[frame.end():]
    return body == other or (body[:1].isalpha() and body[1:2].islower()
                             and body[:1].upper() + body[1:] == other)


def _assess_forms(ref, draft, decision, *, paragraph=True):
    result = _screen(ref, draft, decision)
    if result.status != "review" or result.reason in _VETO:
        return result
    if _framed_copy(ref, draft) or _framed_copy(draft, ref):
        return decision("accept", "introductory_phrase")
    if paragraph:
        # A valid edit in one sentence cannot justify a different edit in
        # another. Require the very same sentence boundaries and pair each
        # source with its own candidate, including local facts and citations.
        left, right = _sentences(ref), _sentences(draft)
        if (1 < len(left) == len(right) <= 12
                and all(a == b or (a[-1] == b[-1] and
                        _assess_forms(a, b, decision, paragraph=False).status == "accept")
                        for a, b in zip(left, right))):
            return decision("accept", "sentences_aligned")
    if result.reason in {"terms_changed", "claim_changed", "clause_binding", "citation_binding",
                         "sentence_binding", "argument_binding"}:
        # Permit an alternative parse, never an override of hard discrepancies.
        aligned = align_phrasing(ref, draft)
        if aligned != (ref, draft):
            alternative = _screen(*aligned, decision)
            if alternative.status == "accept":
                return alternative
    # Compare each anchored unit with the original checks without recursion.
    def unchanged(a, b):
        return a == b or _screen(a, b, decision).status == "accept"

    if independent_units(ref, draft, unchanged):
        return decision("accept", "independent_observations")
    if Counter(_IDENTIFIER.findall(ref)) != Counter(_IDENTIFIER.findall(draft)):
        return result
    claim_a, claim_b = _same_reference(ref, draft)
    if equivalent_comparison(claim_a, claim_b):
        return decision("accept", "comparison_aligned")
    if observations_match(claim_a, claim_b):
        return decision("accept", "observations_aligned")
    if editorial_match(claim_a, claim_b, unchanged):
        return decision("accept", "editorial_alignment")
    if reports_match(ref, draft, unchanged):
        return decision("accept", "reports_aligned")
    if dependency_match(ref, draft, unchanged):
        return decision("accept", "dependency_aligned")
    return result


_PIVOT = re.compile(r"\b(?:daripada|dibanding(?:kan)?(?: dengan)?|versus)\b", re.I)
_AMBIGUOUS = re.compile(
    r"\b(penilaian|pemeriksaan|pengamatan|wawancara) (dokter|perawat|petugas|peneliti|tim|pemeriksa)"
    r" (?:dilakukan|dilaksanakan)\b", re.I,
)


def _reversed_comparison(ref, draft):
    """Look beyond common prefixes such as 'rerata skor peserta ...'.

    Moving a site or time adjunct across the comparator is harmless by
    itself. Exchanging distinct content in both directions needs review.
    """
    first, second = _PIVOT.split(ref), _PIVOT.split(draft)
    if len(first) != len(second) or len(first) < 2:
        return False
    # Although a single correlation is symmetric, "korelasi A dengan B
    # ... daripada korelasinya dengan C" reuses A in the second comparison.
    # A and B cannot trade places even if all three names are preserved.
    if re.search(r"\b(?:korelasi|hubungan|asosiasi)nya dengan\b", ref + " " + draft, re.I):
        anchor = r"\b(?:korelasi|hubungan|asosiasi) ([\w -]+?) dengan\b"
        if re.findall(anchor, ref.lower()) != re.findall(anchor, draft.lower()):
            return True
    # This runs only after the complete token multisets agree. At any pivot,
    # a surplus on the left must therefore be a deficit on the right.
    delta = Counter()
    for original, rewritten in zip(first[:-1], second[:-1]):
        delta.update(_terms(original))
        delta.subtract(_terms(rewritten))
        if any(n > 0 for n in delta.values()) and any(n < 0 for n in delta.values()):
            return True
    return False


def _exchanged_terms(ref, draft):
    """Detect exchanged arguments even when they recur in the paragraph.

    An unchanged predicate, connector or shared noun can separate two
    distinct slots. Count the local occurrences on each side. A prefix
    moving intact to the end, on its own, isn't evidence of an exchange.
    """
    for a, b in zip(_sentences(ref), _sentences(draft)):
        left, right = words(a), words(b)
        if left == right:
            continue
        # A swap within an otherwise unchanged phrase may have no verb
        # pivot at all, e.g. "kadar X tinggi dengan kadar Y normal".
        if len(left) == len(right):
            diff = [(x, y) for x, y in zip(left, right) if x != y]
            if len(diff) == 2 and diff[0] == diff[1][::-1]:
                return True
        # Moving a leading adjunct can add or remove a comma. Compare the
        # arguments on each side of a shared boundary even in that case.
        for pivot in set(left) & set(right):
            if not (pivot in {"dari", "dengan", "terhadap", "kepada", "ke", "tanpa", "dibandingkan",
                              "tetapi", "namun", "sedangkan", "dan", "serta", "sebagai", "hingga", "sampai"}
                    or (len(pivot) > 5 and pivot.startswith(("mem", "men", "meng", "di")))):
                continue
            if pivot in {"diduga", "diperkirakan", "diketahui", "dianggap"}:
                continue
            if left.count(pivot) != 1 or right.count(pivot) != 1:
                continue
            i, j = left.index(pivot), right.index(pivot)
            before = Counter(left[:i])
            before.subtract(right[:j])
            after = Counter(left[i+1:])
            after.subtract(right[j+1:])
            # Ignore function words, which often move in editorial changes.
            if (any(before[w] > 0 > after[w] for w in before.keys() - _GRAMMAR)
                    and any(before[w] < 0 < after[w] for w in before.keys() - _GRAMMAR)):
                return True
    return False


def _screen(ref, draft, decision):
    ref, draft = _study_claims(canonical(ref)), _study_claims(canonical(draft))
    left, right = facts(ref), facts(draft)
    if left["citations"] != right["citations"]:
        return decision("reject", "citations_changed")
    if left["numbers"] != right["numbers"]:
        return decision("reject", "numbers_changed")
    if population_reversed(ref, draft):
        return decision("review", "population_binding")
    q1, q2 = _quantities(ref), _quantities(draft)
    if Counter(q1) != Counter(q2):
        return decision("reject", "quantity_changed")
    binding = conflict(ref, draft)
    if binding:
        return decision("review", binding)
    if q1 != q2 or len(_RANGE.findall(ref)) != len(_RANGE.findall(draft)):
        return decision("review", "value_binding")
    if re.findall(r"[<>≤≥]", ref) != re.findall(r"[<>≤≥]", draft):
        return decision("review", "comparison_changed")
    if _IDENTIFIER.findall(ref) != _IDENTIFIER.findall(draft):
        return decision("review", "identifier_changed")
    if _route_changed(ref, draft):
        return decision("review", "route_binding")
    if _changed_relations(ref, draft):
        return decision("review", "relation_binding")
    if q1 and _moved_measurement(ref, draft):
        return decision("review", "measurement_binding")
    populations = _POPULATION.findall(draft.lower())
    if any(x != y and (y, marker, x) in populations and (x, marker, y) not in populations
           for x, marker, y in _POPULATION.findall(ref.lower())):
        return decision("review", "population_binding")
    if _citation_claims(ref) != _citation_claims(draft):
        return decision("review", "citation_binding")

    first, second = _terms(ref), _terms(draft)
    if Counter(w for w in first if w in _CRITICAL) != Counter(w for w in second if w in _CRITICAL):
        return decision("review", "claim_changed")
    if Counter(first) != Counter(second):
        return decision("review", "terms_changed")
    for family in _ORDERED:
        if [w for w in first if w in family] != [w for w in second if w in family]:
            return decision("review", "claim_order")
    if binding_changes(ref, draft) or _reversed_comparison(ref, draft) or _exchanged_terms(ref, draft):
        return decision("review", "argument_binding")
    if time_heads(ref) != time_heads(draft):
        return decision("review", "time_binding")
    if _scope(ref) != _scope(draft):
        return decision("review", "sentence_binding")
    if _GROUP.findall(ref.lower()) != _GROUP.findall(draft.lower()):
        return decision("review", "group_binding")
    if first != second and _changed_scope(ref, draft):
        return decision("review", "clause_binding")
    if first != second and _modifier_moved(ref, draft):
        return decision("review", "modifier_binding")
    if _changed_roles(ref, draft):
        return decision("review", "role_binding")
    if _AMBIGUOUS.findall(ref.lower()) != _AMBIGUOUS.findall(draft.lower()):
        return decision("review", "ambiguous_actor")
    ratio = len(words(draft)) / max(1, len(words(ref)))
    if not 0.6 <= ratio <= 1.8:
        return decision("review", "length_changed")
    return decision("accept", "checks_passed")
