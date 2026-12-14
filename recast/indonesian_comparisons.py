"""Compare explicit Indonesian order relations without relaxing their direction.

A comparison is represented by its scale, difference, and two complete operands.
A metric can be shared by both operands only when it is unambiguous. Keep
restrictions, measurements and modifiers in their original operand.
"""

from __future__ import annotations

import re


_SCALE = {
    "tinggi": ("tinggi", False), "rendah": ("tinggi", True),
    "besar": ("besar", False), "kecil": ("besar", True),
    "panjang": ("panjang", False), "pendek": ("panjang", True),
    "lama": ("lama", False), "singkat": ("lama", True),
    "banyak": ("banyak", False), "sedikit": ("banyak", True),
    "cepat": ("cepat", False), "lambat": ("cepat", True),
    "jauh": ("jauh", False), "dekat": ("jauh", True),
    "sering": ("sering", False), "jarang": ("sering", True),
    "berat": ("berat", False), "ringan": ("berat", True),
}
_REL = re.compile(r"\blebih (" + "|".join(_SCALE) + r")\b")
_GAP = r"\d+(?:[.,]\d+)? ?(?:%|[a-zμ°]+(?:/[a-zμ]+)?|poin persentase)"
_MEASURE = (r"(?:rerata|median|persentase|proporsi|frekuensi|durasi|panjang|cakupan|prevalensi|risiko|"
            r"insidensi|angka|kadar|skor|jumlah|nilai|waktu|lama|tingkat|penurunan|peningkatan)\b")
_OWNER = (r"(?:kelompok|grup|lengan|kohort|peserta|pasien|subjek|responden|anak|ibu|bayi|laki-laki|"
          r"perempuan|pria|wanita|lansia|dewasa|perawat|dokter|hari|fase|kunjungan|bulan|tahun|minggu|"
          r"periode|tahap|unit|pusat|rumah sakit|klinik|puskesmas|bangsal|lokasi|wilayah|saat)\b")
_OWNER_START = re.compile(rf"^(?:(?:di|pada|bagi|untuk) )?{_OWNER}")
_OWNER_MID = re.compile(rf" (?=(?:(?:di|pada|bagi|untuk) )?{_OWNER})")
_UNSAFE = re.compile(
    r"\b(?:tak|tidak|belum|bukan|kecuali|hanya|mungkin|diduga|dapat|bisa|pasti|diperkirakan|"
    r"cenderung|hampir|setidaknya|sedikitnya|paling|sekitar|kurang|jika|apabila|bila|"
    r"karena|meskipun|dan|atau|namun|sedangkan|tetapi|serta|kemudian|sehingga|masing-masing)\b"
    r"|[;:!?…<>≤≥=±~≈()\[\]]|(?<!\d)[.]|[.](?!\d)"
)
_EVENT = r"(?:analisis|pemeriksaan|audit|pengamatan|evaluasi|pengukuran|penilaian|survei)"
_CONTEXT = (
    rf"(?:(?:pada|dalam) (?:{_EVENT}|kunjungan|hari|tahun|bulan|minggu|pekan|usia|awal|akhir|uji|fase|"
    r"periode|tahap)|di (?:rumah sakit|klinik|bangsal|laboratorium|poliklinik|puskesmas|ruang|pusat)|"
    r"selama (?:pengamatan|penelitian|pemantauan|\d+ (?:hari|bulan|minggu|tahun))|"
    r"(?:\d+|satu|dua|tiga) (?:hari|bulan|minggu|tahun) (?:sebelum|setelah))\b"
)


def _clean(text):
    text = text.removesuffix(".").lower()
    text = re.sub(r"\bdibanding(?:kan)?(?: dengan)?\b", "daripada", text)
    text = re.sub(rf"^(?:hasil )?({_EVENT}(?: [\w-]+){{0,5}}) menunjukkan bahwa ", r"pada \1, ", text)
    text = re.sub(rf"^dalam ({_EVENT}\b[^,]*), ", r"pada \1, ", text)
    text = re.sub(r"\brata-rata\b", "rerata", text)
    text = re.sub(r"\b(?:berada )?di bawah (?=(?:rerata|median|nilai|skor)\b)", "lebih rendah daripada ", text)
    text = re.sub(r"\b(?:berada )?di atas (?=(?:rerata|median|nilai|skor)\b)", "lebih tinggi daripada ", text)
    # For numeric metrics only. Exclude other predicates such as "melampaui batas".
    if re.search(rf"\b{_MEASURE}", text):
        text = re.sub(r"\bmelebihi\b", "lebih tinggi daripada", text)
    front = re.fullmatch(r"daripada ([^,]+), (.+)", text)
    if front and "daripada" not in front[2]:
        text = f"{front[2]} daripada {front[1]}"
    return text


def _remove_context(a, b):
    """Factor out an explicit, shared scene or time from both sentences.

    Never infer a context on the other side, or remove one of the compared
    locations/times. Do not extract an adjunct inside a relative clause.
    """
    prefix = re.match(rf"^({_CONTEXT}[^,]{{0,52}}), (.+)$", a)
    if not prefix:
        return a, b
    phrase, rest = prefix.groups()
    if re.search(r"\b(?:yang|dengan|kelompok|pasien|peserta|subjek|lengan)\b", phrase.replace("yang sama", "")):
        return a, b
    if re.match(r"pada tahun \d{4}$", phrase):
        phrase = "(?:pada )?" + re.escape(phrase[5:])
    elif phrase.startswith("selama ") and " setelah " in phrase:
        phrase = "(?:selama|dalam) " + re.escape(phrase[7:])
    else:
        phrase = re.escape(phrase)
    pattern = re.compile(rf"(?<!\S){phrase}(?![\w-]),?")
    found = list(pattern.finditer(b))
    if len(found) != 1 or pattern.search(rest):
        return a, b
    m = found[0]
    head, tail = b[:m.start()].strip(), b[m.end():].strip()
    if head and (head.endswith(("daripada", "dengan", "untuk", "bagi"))
                 or (" yang " in head and not tail.startswith("lebih "))):
        return a, b
    # A named site or time on only one operand may restrict that operand.
    # A final "yang sama" explicitly covers both.
    if "daripada" in head and not (m[0].endswith("yang sama") or m[0].startswith(("selama ", "pada audit "))):
        return a, b
    return rest, " ".join((head + " " + tail).split())


def _owner(text):
    return re.sub(r"^(?:pada|untuk|bagi|di) (?=" + _OWNER + ")", "", text)


def _operands(left, after, right, axis):
    """Generate explicit ordered readings. Never drop a repeated *different* metric."""
    if not after:
        yield left, right
    # "X lebih sering dilaporkan oleh A daripada B" can compare reports
    # about X and B, or the reporters A and B. Require two explicit
    # human groups with a shared head, and a nonhuman finding.
    reporter = re.fullmatch(
        r"dilaporkan oleh ((pasien|peserta|responden|pekerja|petugas|dokter|perawat|ibu|siswa) [\w -]+)", after,
    )
    if axis == "sering" and reporter and re.match(r"^(?:keluhan|gejala|nyeri|gangguan|kejadian|riwayat) ", left):
        if right.startswith(reporter[2] + " ") and not re.search(r"\b(?:yang|oleh|melaporkan)\b", right):
            yield f"{reporter[1]} melaporkan {left}", f"{right} melaporkan {left}"
        return
    reported = re.fullmatch(r"(tercantum dalam|ditemukan pada) (.+)", after)
    if reported:
        voice = {"tercantum dalam": "memuat", "ditemukan pada": "menunjukkan"}[reported[1]]
        other = right.removeprefix(reported[1].split()[1] + " ")
        yield f"{reported[2]} {voice} {left}", f"{other} {voice} {left}"
        return
    if after and not _OWNER_START.match(after):
        # Frequency of an action with two named subjects.
        if re.match(r"^(?:me|di)\w+ ", after):
            yield f"{left} {after}", f"{right} {after}"
        return
    if not re.match(_MEASURE, left) and not left.endswith((" rerata", " rata-rata")):
        return
    if after:
        splits = [(left, after)]
    else:
        splits = [(left[:m.start()], left[m.end():]) for m in _OWNER_MID.finditer(left)]
    for metric, first in splits:
        if not metric or metric.endswith((" di", " pada", " bagi", " untuk", " yang", " dengan")):
            continue
        second = right.removeprefix(metric + " ")
        summary = metric.split()[0]
        if (summary in {"rerata", "median", "cakupan"}
                and re.match(rf"^{summary} (?:di |pada )?(?:kelompok|grup|lengan|puskesmas|klinik|bangsal)\b", second)):
            second = second.removeprefix(summary + " ")
        if _OWNER_START.match(second):
            yield f"{metric} {_owner(first)}", f"{metric} {_owner(second)}"


def _relations(text):
    if text.count("daripada") != 1 or re.search(r"(?<!\d),|,(?!\d)", text):
        return set()
    left, sep, right = text.partition(" daripada ")
    if not sep or not right or "lebih " in right:
        return set()
    matches = list(_REL.finditer(left))
    if len(matches) != 1:
        return set()
    relation = matches[0]
    axis, invert = _SCALE[relation[1]]
    before = left[:relation.start()].strip()
    after = left[relation.end():].strip()
    # A stated difference can occur immediately on either side of the adjective.
    pre = re.search(rf" (?:sebesar )?({_GAP})$", before)
    post = re.match(rf"^(?:sebesar )?({_GAP})(?: |$)", after)
    if pre and post:
        return set()
    gap = ""
    if pre and re.search(r"\b(?:usia|umur|kehamilan|berusia|berumur)$", before[:pre.start()]):
        pre = None
    if pre:
        # Never mistake age, day numbers, counts of people etc. for a difference.
        if re.search(r"\b(?:selama|setelah|sebelum|hari|bulan|tahun|dari|pada)$",
                     before[:pre.start()]):
            return set()
        before, gap = before[:pre.start()], pre[1]
    elif post:
        after, gap = after[post.end():], post[1]
    if gap.endswith("%"):
        # Unlike an absolute difference, a relative difference is divided
        # by the comparator. 20% higher is not 20% lower in reverse.
        axis, invert = relation[1], False
    if gap and not re.fullmatch(r"\d+(?:[.,]\d+)? ?(?:%|poin|tahun|bulan|minggu|hari|jam|menit|detik|"
                                r"mmhg|kg|g|cm|m|meter|mm|bpm|(?:mg|g|mmol)/(?:dl|l))", gap):
        return set()
    if not before or "lebih " in before or "lebih " in after:
        return set()
    return {(axis, gap, b if invert else a, a if invert else b)
            for a, b in _operands(before, after, right, axis) if a != b}


def equivalent_comparison(first, second):
    """Called only after the main comparison has preserved quantities and citations."""
    if len(first) > 720 or len(second) > 720:
        return False
    a, b = _clean(first), _clean(second)
    # A shared age restriction applies to the entire comparison. Separate
    # it before looking for modifiers of the comparison itself.
    cohort = re.compile(
        r"^(?:di antara|pada) ((?:peserta|pasien|subjek|responden|anak) berusia) "
        r"(kurang dari|di bawah|lebih dari|di atas) (\d+ (?:tahun|bulan)), (.+)$"
    )
    x, y = cohort.fullmatch(a), cohort.fullmatch(b)
    if x and y:
        def restriction(m):
            return m[1], m[2] in {"di bawah", "kurang dari"}, m[3]
        if restriction(x) != restriction(y):
            return False
        a, b = x[4], y[4]
    if _UNSAFE.search(a) or _UNSAFE.search(b) or not ("daripada" in a and "daripada" in b):
        return False
    a, b = _remove_context(a, b)
    b, a = _remove_context(b, a)
    return bool(_relations(a) & _relations(b))
