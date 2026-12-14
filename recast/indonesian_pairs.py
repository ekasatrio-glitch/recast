"""Bounded Indonesian constructions used only for comparing two drafts.

Never change the source or the training target. Canonicalize a construction
only when its arguments can be recovered, retaining the arguments together.
"""

from collections import Counter
import re

from .indonesian_clauses import normalize_clauses


_CARDINAL = r"(?:\d+(?:[,.]\d+)?|satu|dua|tiga|empat|lima|enam|tujuh|delapan|sembilan|sepuluh)"
_LIMIT = _CARDINAL + r"(?:\s*(?:%|tahun|bulan|minggu|hari|jam|menit|detik|poin))?"
_OWNER = r"(?:kelompok|grup|lengan)\s+(?:[a-z]|\d+|intervensi|kontrol|plasebo|perlakuan)\b"
_COUNT = r"\d+(?:\s+dari\s+\d+)?\s+(?:peserta|subjek|responden|pasien|anggota|orang)\s+(?:di |pada )?"
_PARALLEL = re.compile(rf"\b({_COUNT})({_OWNER})\s+dan\s+({_COUNT})({_OWNER})", re.I)


def _sort_groups(match: re.Match) -> str:
    # Sort complete count/owner pairs together, never two independent lists.
    a, owner_a, b, owner_b = match.groups()
    if owner_a.casefold() > owner_b.casefold():
        return b + owner_b + " dan " + a + owner_a
    return match.group()


def _resolve_groups(text: str) -> str:
    """Resolve ordinal references only after an explicit two-group enumeration."""
    listing = re.search(
        r"\b(?:dua kelompok,\s*(?:yaitu|yakni)\s+)?(kelompok (\w+) dan kelompok (\w+))\.\s+", text, re.I
    )
    if not listing or text.lower().count("kelompok") > 4:
        return text
    first, second = listing.group(2, 3)
    if first.lower() == second.lower() or {first.lower(), second.lower()} & {"pertama", "kedua"}:
        return text
    tail = text[listing.end():]
    if "." in tail.rstrip("."):
        return text
    for ordinal, label in (("pertama", first), ("kedua", second)):
        tail = re.sub(rf"\bkelompok {ordinal}\b", f"kelompok {label}", tail, flags=re.I)
    # Resolve a recipient as the subject of "menerima", never its object.
    delivery = re.fullmatch(r"([\w -]+?) (hanya )?diberikan kepada (kelompok \w+)(\.?)", tail, re.I)
    if delivery and not re.search(r"\b(?:hanya|tidak|belum|bukan|yang)\b", delivery[1], re.I):
        subject = f"hanya {delivery[3]} yang" if delivery[2] else delivery[3]
        tail = f"{subject[:1].upper()}{subject[1:]} menerima {delivery[1]}{delivery[4]}"
    return text[:listing.start()] + listing[1] + ". " + tail


_NOMINAL_ACTIONS = {
    "wawancara": "diwawancarai", "pemeriksaan": "diperiksa",
    "pemantauan": "dipantau", "penilaian": "dinilai", "pengukuran": "diukur",
    "evaluasi": "dievaluasi", "analisis": "dianalisis",
}
_ACTIVE_ACTIONS = {
    "wawancara": "mewawancarai", "pemeriksaan": "memeriksa",
    "pemantauan": "memantau", "penilaian": "menilai", "pengukuran": "mengukur",
    "evaluasi": "mengevaluasi", "analisis": "menganalisis", "pencatatan": "mencatat",
}


def _nominal_action(match: re.Match) -> str:
    action, obj = match.groups()
    return f"{obj} {_NOMINAL_ACTIONS[action.lower()]} oleh "


def canonical(text: str) -> str:
    text = text.replace(">=", "≥").replace("<=", "≤")
    # Remove a redundant reporting frame only when it is a complete prefix,
    # before computing length ratios and assigning the scope of citations.
    text = re.sub(r"^berdasarkan hasil (?:analisis|pemeriksaan|evaluasi) yang telah dilakukan,\s*"
                  r"(?:didapatkan|diperoleh|ditemukan) bahwa ", "", text, flags=re.I)
    # "Hanya jika" is a single necessary-condition operator. Normalize
    # fronting only with two simple clauses and no nested scopes.
    condition = re.fullmatch(r"[Hh]anya jika ([\w -]+), ([\w -]+)(\.?)", text)
    if condition and not re.search(
            r"\b(?:dan|atau|jika|bila|apabila|hanya|yang|bahwa|kecuali|karena|agar|untuk|tetapi)\b",
            condition[1] + " " + condition[2], re.I):
        text = f"{condition[2]} hanya jika {condition[1]}{condition[3]}"
    text = normalize_clauses(text)
    text = re.sub(r"\bmelakukan (" + "|".join(_ACTIVE_ACTIONS) + r")\b",
                  lambda match: _ACTIVE_ACTIONS[match[1].lower()], text, flags=re.I)
    # Expose the same subject/object relation to the role checker for
    # nominal phrases and verbal clauses, retaining the named agent.
    text = re.sub(r"\b(" + "|".join(_NOMINAL_ACTIONS) + r") terhadap ([\w -]+?) dilakukan oleh ",
                  _nominal_action, text, flags=re.I)
    # Periodic measures and elapsed time are different concepts.
    text = re.sub(rf"\b(?:setiap )?({_CARDINAL} (?:jam|hari|minggu|bulan|tahun)) sekali\b",
                  r"setiap \1", text, flags=re.I)
    text = re.sub(rf"\bsecara rutin (?=setiap {_CARDINAL} (?:jam|hari|minggu|bulan|tahun)\b)", "", text, flags=re.I)
    text = re.sub(r"\bsetelah ([^,;.]+?) diperhitungkan\b", r"setelah memperhitungkan \1", text, flags=re.I)
    # For a list with one shared unit, retain the scope of that unit. Do
    # not infer it in a free list of measurements with unrelated units.
    text = re.sub(r"\bmasing-masing (?:adalah |sebesar )?(\d+) dan (\d+) (hari|jam|menit|minggu|bulan|tahun)\b",
                  r"masing-masing \1 \3 dan \2 \3", text, flags=re.I)
    text = re.sub(rf"\b({_LIMIT})\s+atau lebih\b", r"≥ \1", text, flags=re.I)
    text = re.sub(rf"\b({_LIMIT})\s+atau kurang\b", r"≤ \1", text, flags=re.I)
    text = re.sub(rf"\b(?:sekurang-kurangnya|setidaknya|sedikitnya|paling sedikit|minimal)\s+(?={_CARDINAL}\b)", "≥ ", text, flags=re.I)
    text = re.sub(r"\b(?:paling banyak|maksimal|sebanyak-banyaknya)\s+(?=\d)", "≤ ", text, flags=re.I)
    text = re.sub(r"\bberlangsung (?:selama )?(?=[≥≤])", "selama ", text, flags=re.I)
    # A negation/qualifier before a list might apply to the first item only.
    if not re.search(r"\b(?:tidak|hanya|kecuali|bukan|terutama)\b|[<>≤≥]", text, re.I):
        text = _PARALLEL.sub(_sort_groups, text)
    # Expand a proportion into its population, percentage and outcome.
    # Preserve the numerator and denominator even when their order changes.
    text = re.sub(
        r"\bproporsi (pasien|subjek|peserta|responden) yang (.+?) di antara "
        r"((?:seluruh |semua )?\1\b[^.;,]*?) (?:adalah|sebesar|mencapai) (\d+(?:[,.]\d+)?\s*%)",
        r"Dari \3, \4 \2", text, flags=re.I,
    )
    return _resolve_groups(text)


def binding_changes(a: str, b: str) -> bool:
    """Check ordered arguments that a bag of terms cannot distinguish."""
    labels = r"\b(?:obat|terapi|intervensi|regimen|sampel|spesimen|subjek)\s+([a-z]|\d+)\b"
    if re.findall(labels, a.lower()) != re.findall(labels, b.lower()):
        return True
    for pattern in (
        r"\b(?:ke|kepada)\s+((?:dokter|petugas|perawat|tenaga|unit|bagian|klinik)(?:\s+\w+)?)",
        r"\b(?:daripada|dibandingkan dengan|dibanding)\s+([\w-]+(?:\s+[\w-]+)?)",
        r"\b(tidak ada|belum ada|tidak pernah|tidak lagi|tidak hanya)\b",
        r"\b(?:tidak|belum|tanpa)\s+(satu|dua|tiga|empat|lima|enam|tujuh|delapan|sembilan|sepuluh|\d+)\b",
        r"\b(?:dari|di antara)\s+(?:seluruh|semua)\s+([^,.;%]+?)(?=,| adalah \d)",
    ):
        if Counter(re.findall(pattern, a.lower())) != Counter(re.findall(pattern, b.lower())):
            return True
    # The same words may exchange source and object in passive attribution.
    origin = r"\bdiperoleh (?:dari|melalui) ([\w -]+?)(?=,|\.|;|$)"
    if "diperoleh " in a.lower() and "diperoleh " in b.lower():
        if re.findall(origin, a.lower()) != re.findall(origin, b.lower()):
            return True
    return False


def time_heads(text: str) -> Counter:
    """Check what follows a time operator independently of clause position."""
    text = re.sub(r"\b(?:pasien|peserta|subjek)\s+menjalani\s+", "", text.lower())
    text = re.sub(r"\b(?:melakukan\s+)?penyesuaian (?:terhadap|untuk)\b", "memperhitungkan", text)
    return Counter(re.findall(r"\b(sebelum|setelah|sejak)\s+(\w+)", text.replace("sesudah ", "setelah ")))
