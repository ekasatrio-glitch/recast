"""Align bounded Indonesian clauses for comparison without editing either text.

Only explicit arguments are moved. A reordered quantity must travel with its
owner and unit, a reference with its claim, and a comparison with its direction.
If the construction does not match, the regular checks see the original text.
"""

import re


_PERSON = r"(?:pasien|responden|peserta|subjek|orang|neonatus|bayi|anak|remaja)"
_GROUP = r"(?:kelompok|grup|lengan) (?:\w+)"
_MEASURE = r"(?:rerata|median|rata-rata|proporsi|persentase|jumlah|prevalensi|insidensi)"
_UNIT = r"(?:hari|jam|menit|minggu|bulan|tahun|poin)"
_ATTRIBUTE = r"(?:sensitivitas|spesifisitas|akurasi|presisi|validitas|reliabilitas)"
_INV = {"rendah": "tinggi", "tinggi": "rendah", "besar": "kecil", "kecil": "besar"}
_EVENT = r"(?:pemeriksaan|pengamatan|pencatatan|pendataan|pengukuran|analisis|evaluasi)"
_NUM = r"(?:\d+|satu|dua|tiga|empat|lima|enam|tujuh|delapan|sembilan|sepuluh)"


def _cohort(text: str) -> str:
    # Join an enrollment statement to a partitive only when the repeated
    # population is the same head or the same fully specified noun phrase.
    enrollment = re.match(
        rf"^(?:dalam (?:penelitian|studi) ini, )?(?:sebanyak )?(\d+) (({_PERSON})(?: [\w-]+){{0,4}}) "
        r"diikutsertakan(?: dalam (?:penelitian|studi) ini)?\. Dari (?:seluruh |semua )?"
        r"(?:\2|\3) yang diikutsertakan dalam (?:penelitian|studi) ini, (?:sebanyak )?(?=\d+ )",
        text, re.I,
    )
    if enrollment:
        text = f"Dari {enrollment[1]} {enrollment[2]} yang diteliti, " + text[enrollment.end():]
    text = re.sub(r"\bdari total (?=\d+\b)", "dari ", text, flags=re.I)
    text = re.sub(r"\byang diikutsertakan dalam (?:penelitian|studi) ini(?=,)", "yang diteliti", text, flags=re.I)

    # Resolve "di antaranya" only for the immediately preceding, explicitly
    # identified subset, with no competing subject or coordinated predicate.
    text = re.sub(
        rf"\b(?:dari|di antara) (\d+ {_PERSON}), (?:sebanyak )?(\d+) "
        r"((?:melaporkan|mengalami|menjalani|menerima) [\w -]+)\. Dari (\w+) yang \3, (\d+) ",
        lambda m: f"Dari {m[1]}, {m[2]} {m[3]}. Sebanyak {m[5]} di antaranya "
        if m[1].split()[-1].lower() == m[4].lower() and not re.search(r"\b(dan|atau)\b", m[3], re.I)
        else m[0], text, flags=re.I,
    )
    text = re.sub(
        rf"\b({_PERSON}) ([\w -]+?), (?:sebanyak )?(\d+(?: \([\d,.]+%\))?) "
        r"mengalami ([\w -]+)\. Pada \1 yang mengalami \4 tersebut, ",
        r"\1 \2, \3 mengalami \4. Pada \1 dengan \4, ", text, flags=re.I,
    )
    return text


def _parallel_results(text: str) -> str:
    # Share a predicate only if both outcomes were identical. Neither count
    # can be separated from its denominator or population description.
    text = re.sub(
        rf"\bdari (\d+ {_PERSON} [\w -]+), (\d+) melaporkan ([\w -]+)\. "
        rf"Dari (\d+ {_PERSON} [\w -]+), (\d+) melaporkan \3(?=[.?!]|$)",
        r"\3 dilaporkan oleh \2 dari \1 dan \5 dari \4", text, flags=re.I,
    )
    # Compress the second repetition only for complementary populations
    # with the same measure, attribute and unit, in "dengan, tanpa" order.
    return re.sub(
        rf"\b({_MEASURE} [\w -]+?) pada ({_PERSON}) dengan ([\w -]+?) adalah "
        rf"(\d+) ({_UNIT}), sedangkan pada \2 tanpa \3 \1 adalah (\d+) \5\b",
        r"Pada \2 dengan dan tanpa \3, \1 masing-masing \4 \5 dan \6 \5", text, flags=re.I,
    )


def _comparisons(text: str) -> str:
    # Expand a fronted comparator without reversing the direction.
    text = re.sub(
        rf"\bdibandingkan dengan ({_GROUP}), ({_GROUP}) memiliki "
        rf"({_MEASURE} [\w -]+?) yang lebih (tinggi|rendah|besar|kecil|panjang|pendek)\b",
        r"\3 pada \2 lebih \4 daripada \1", text, flags=re.I,
    )
    text = re.sub(
        rf"\b({_MEASURE} [\w -]+?) pada ({_GROUP}) lebih "
        rf"(tinggi|rendah|besar|kecil|panjang|pendek) daripada \1 pada ({_GROUP})\b",
        r"\1 pada \2 lebih \3 daripada \4", text, flags=re.I,
    )
    # A comparison of two assays can be stated in either direction. Reverse
    # the comparator only when the metric and both named assays are explicit.
    relation = re.fullmatch(
        rf"(?:dalam|untuk) (me[\w -]+), ([\w -]+) memiliki ({_ATTRIBUTE}) (?:yang )?"
        r"lebih (tinggi|rendah|besar|kecil) daripada ([\w -]+)\.?", text, re.I,
    )
    if relation and not re.search(r"\b(?:tidak|belum|hanya|mungkin|tanpa|diduga)\b", text, re.I):
        purpose, left, metric, direction, right = relation.groups()
        text = f"{metric} {right} lebih {_INV[direction.lower()]} daripada {metric} {left} untuk {purpose}."
    # Subtracting B from A expresses A minus B. Keep both operands ordered.
    text = re.sub(
        r"\buntuk menghitung ([\w -]+), ([\w -]+) dikurangkan dari ([\w -]+)(?=[.!?]|$)",
        r"\1 dihitung sebagai \3 dikurangi \2", text, flags=re.I,
    )
    return text


def _study_topics(text: str) -> str:
    """Keep topic, relation and citation together when the topic is fronted."""
    if len(re.findall(r"\[\d+\]", text)) != 2:
        return text
    # A second, differently cited study can be introduced as "another".
    text = re.sub(
        r"^((?:satu|sebuah) (?:studi|penelitian) [^.;]+?\[\d+\]), sedangkan (studi|penelitian) lain ",
        r"\1, sedangkan \2 kedua ", text, flags=re.I,
    )
    comparison = r"(sejalan dengan|konsisten dengan|berbeda dari|bertentangan dengan)"
    source = r"((?:temuan|hasil) (?:penelitian|studi|kajian) \[\d+\])"
    text = re.sub(
        rf"\b(hasil (?:penelitian|studi|kajian) ini) {comparison} {source} (?:tentang|mengenai) ([\w -]+), "
        rf"(?:tetapi|sedangkan) {comparison} {source} (?:tentang|mengenai) ([\w -]+)(?=[.!?]|$)",
        r"Untuk \4, \1 \2 \3. Untuk \7, hasilnya \5 \6", text, flags=re.I,
    )
    return re.sub(r"\bsejalan dengan (?=(?:temuan|hasil) )", "konsisten dengan ", text, flags=re.I)


def _time_order(text: str) -> str:
    """Align successive actions with one subject. Do not infer another actor."""
    text = re.sub(
        r"^((?:tim|peneliti|petugas|dokter|perawat|kami)(?: penelitian)?) "
        r"(me[\w-]+ [\w -]+), (?:lalu|kemudian) (me[\w-]+ )",
        r"Setelah \2, \1 \3", text, flags=re.I,
    )
    # When all members at selected sites are counted, the distributive
    # modifier can be implicit. Keep it in partial or sampled populations.
    selected = re.match(r"^Setelah memilih ([\w-]+) (?:secara )?acak, ", text, re.I)
    if selected:
        text = re.sub(
            rf"\b((?:seluruh|semua) [\w -]+ di )(?:tiap|setiap) ({re.escape(selected[1])} terpilih)\b",
            r"\1\2", text, flags=re.I,
        )
    # An editing operation and a subsequent transfer of the edited document.
    # Resolve only a single, explicitly mentioned carrier in the first clause.
    carrier = r"(?:berkas|dokumen|formulir|laporan|naskah)"
    if len(re.findall(rf"\b{carrier}\b", text, re.I)) == 1:
        text = re.sub(
            rf"\b((?:menghapus|menghilangkan|menyunting) [\w -]+ dari ({carrier})) "
            r"(sebelum|setelah) (mengirim|menyerah|menerus|membagi)kannya (?=kepada )",
            lambda m: f"{m[1]} tersebut {m[3]} {m[4]}{'kan' if m[4].lower() != 'mengirim' else ''} {m[2]} ",
            text, flags=re.I,
        )
    return text


def _contrasts(text: str) -> str:
    """Keep contrasting assertions separate when punctuation changes."""
    text = re.sub(r"^(?:walaupun|meskipun) ([^,;.]+), ", r"\1. Namun, ", text, flags=re.I)
    text = re.sub(r"\banalisis hanya mencakup ((?:hasil|data|catatan|informasi) [\w -]+)(?=[.!?]|$)",
                  r"hanya \1 yang dianalisis", text, flags=re.I)
    # Elide "only" exclusively for an explicit binary contrast where the
    # other component is asserted to be unchanged.
    contrast = re.fullmatch(
        rf"pada ({_GROUP}), (penurunan|peningkatan) hanya terjadi pada ([\w -]+?) "
        r"(\w+), sedangkan \3 (\w+) tidak berubah\.?", text, re.I,
    )
    if contrast and {contrast[4].lower(), contrast[5].lower()} in ({"sistolik", "diastolik"}, {"kanan", "kiri"}):
        group, effect, measure, first, second = contrast.groups()
        verb = "menurun" if effect.lower() == "penurunan" else "meningkat"
        text = f"{measure} {first} {group} {verb}, sedangkan {measure} {second}nya tetap."
    # Self-report and observation are independent sources. Preserve the
    # subject and scope of each, including any local negation.
    text = re.sub(
        rf"^(?:dalam|saat) wawancara, ({_PERSON}) (?:menyatakan|melaporkan) bahwa mereka ",
        r"Saat diwawancarai, \1 mengaku ", text, flags=re.I,
    )
    if text.lower().startswith("saat diwawancarai, "):
        text = re.sub(r", tetapi (?:hasil )?(observasi|pengamatan|pemeriksaan) ", r". Hasil \1 ", text, flags=re.I)
    # Align the cause of a blocked action. A count stays with the exact
    # object that could not be processed, never with the following event.
    text = re.sub(
        rf"^(?:sebanyak )?({_NUM} [\w -]+?) tidak dapat (di\w+) karena ([\w -]+)(?=\.|$)",
        _obstacle, text, flags=re.I,
    )
    if re.search(rf"\bmenghalangi {_EVENT}\b", text, re.I):
        text = re.sub(rf", sedangkan (?=({_NUM}) )", ". ", text, flags=re.I)
        text = re.sub(r"\blainnya\b", "lain", text, flags=re.I)
        # Sentence segmentation requires a capital letter after a period.
        text = re.sub(r"\. (\w)", lambda m: ". " + m[1].upper(), text)
    return text


def _obstacle(m: re.Match) -> str:
    nominal = {"dianalisis": "analisis", "diperiksa": "pemeriksaan", "diamati": "pengamatan",
               "dicatat": "pencatatan", "diukur": "pengukuran", "dievaluasi": "evaluasi"}
    if m[2].lower() not in nominal:
        return m[0]
    return f"{m[3]} menghalangi {nominal[m[2].lower()]} {m[1]}"


def _data_sources(text: str) -> str:
    """Represent separate source attributions in a stable order, as whole pairs."""
    parts = re.split(r", (?:sedangkan|sementara) ", text.rstrip("."), flags=re.I)
    if len(parts) != 2:
        return text
    sources = []
    for part in parts:
        match = re.fullmatch(
            r"(?:informasi|data) (?:mengenai |tentang )?([\w -]+?) "
            r"(?:diperoleh (?:dari|melalui)|berasal dari) ([\w -]+)", part, re.I,
        )
        if match:
            topic, source = match.groups()
        else:
            reverse = re.fullmatch(r"([\w -]+) menjadi sumber (?:data|informasi) ([\w -]+)", part, re.I)
            if not reverse:
                return text
            source, topic = reverse.groups()
        sources.append(f"Data {topic} diperoleh dari {source}.")
    return " ".join(sorted(sources, key=str.casefold))


def normalize_clauses(text: str) -> str:
    """Normalize locally recoverable structures, retaining ambiguous passages."""
    text = _cohort(text)
    text = _parallel_results(text)
    text = _comparisons(text)
    text = _study_topics(text)
    text = _data_sources(text)
    text = _time_order(text)
    text = _contrasts(text)
    text = re.sub(
        r"\bdalam (penelitian|studi) ini, ([\w -]+?) digolongkan sebagai ([\w -]+)(?=[.!?]|$)",
        r"\1 ini mendefinisikan \3 sebagai \2", text, flags=re.I,
    )
    text = re.sub(
        r"\b((?:waktu|durasi|lama) [\w -]+?) menjadi lebih (?:singkat|pendek)\b",
        r"\1 berkurang", text, flags=re.I,
    )
    return text
