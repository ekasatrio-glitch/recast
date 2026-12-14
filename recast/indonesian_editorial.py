"""Conservative alternate readings for Indonesian publication copyedits.

Only compare these forms after checking the original quantities, identifiers
and citations. Require agreement of *ordered* text, even for function words
that the ordinary term comparison ignores. Never edit the actual drafts.
"""

from __future__ import annotations

from collections.abc import Callable
import re

from .indonesian_alignment import _active_forms


# Event nouns have distinct valencies. E.g. an interview can take "dengan";
# a measurement "dengan X" can instead identify the instrument.
_EVENTS = {
    "pembacaan": ("membaca", "dibaca"),
    "pengumpulan": ("mengumpulkan", "dikumpulkan"),
    "pengambilan": ("mengambil", "diambil"),
    "pemeriksaan": ("memeriksa", "diperiksa"),
    "pengukuran": ("mengukur", "diukur"),
    "penilaian": ("menilai", "dinilai"),
    "pencatatan": ("mencatat", "dicatat"),
    "pengisian": ("mengisi", "diisi"),
    "pemilihan": ("memilih", "dipilih"),
    "pemantauan": ("memantau", "dipantau"),
    "peninjauan": ("meninjau", "ditinjau"),
    "perekrutan": ("merekrut", "direkrut"),
    "penyimpanan": ("menyimpan", "disimpan"),
    "pengiriman": ("mengirim", "dikirim"),
    "wawancara": ("mewawancarai", "diwawancarai"),
    "analisis": ("menganalisis", "dianalisis"),
    "evaluasi": ("mengevaluasi", "dievaluasi"),
    "imputasi": ("mengimputasi", "diimputasi"),
    "verifikasi": ("memverifikasi", "diverifikasi"),
}
_EVENT = "(?:" + "|".join(_EVENTS) + ")"
_STUDY = r"(?:penelitian|studi|kajian|survei|audit|tinjauan|analisis)"
_DOCUMENT = r"(?:laporan|naskah|artikel|catatan|formulir|rekam medis|berkas|dokumen|ringkasan|publikasi)"
_COUNT = r"(?:\d+(?: dari \d+)?|satu|dua|tiga|empat|lima|enam|tujuh|delapan|sembilan|sepuluh)"
_MODAL = r"(?:tidak |belum |sudah |telah |masih |dapat |harus |mungkin |tidak dapat |belum dapat )?"
_PERSON = r"(?:pasien|peserta|subjek|responden|anak|orang dewasa|remaja)"
_INSTRUMENT = (r"(?:kuesioner|angket|instrumen|[Ss]kala|[Ii]ndeks|alat ukur|formulir|"
               r"termometer|tonometer|spirometer|tensimeter|oksimeter|stetoskop)")
_MONTH = r"(?:Januari|Februari|Maret|April|Mei|Juni|Juli|Agustus|September|Oktober|November|Desember)"
_YEAR = r"(?:19|20)\d{2}"
_PERIOD = rf"(?:{_MONTH}[-–]{_MONTH} {_YEAR}|{_YEAR}[-–]{_YEAR})"
_SCOPE = re.compile(
    r"\b(?:atau|dan|tetapi|sedangkan|tidak|tak|belum|tanpa|bukan|kecuali|hanya|mungkin|diduga|"
    r"seharusnya|dapat|harus|wajib|selalu|jarang|sering|kadang|pernah|masih|akan|sebagian)\b"
)
_QUANTIFIED = re.compile(rf"\b(?:semua|setiap|tiap|masing-masing|mayoritas|kedua|{_COUNT})\b")


def _lower_initial(text):
    # Don't case-fold symbols, labels or acronyms.
    return re.sub(r"^[A-Z](?=[a-z])", lambda m: m[0].lower(), text)


# Normalize a complete expression in its licensing context, not its component
# words in isolation. In particular, "melalui" need not mean "using", and
# "memasukkan" need not denote study inclusion.
_EDITS = (
    (r"seluruh", "semua"),
    (r"sudah (?=di[a-z]+)", "telah "),
    (r"sesudah", "setelah"),
    (r"ketika", "saat"),
    (rf"(pada|selama|sejak|hingga) bulan (?={_MONTH}\b)", r"\1 "),
    (r"(lebih (?:tinggi|rendah|besar|kecil|lama|singkat|sering|jarang) (?:pada|di) [\w-]+(?: [\w-]+){0,3}) "
     r"jika dibandingkan dengan ", r"\1 daripada "),
    (rf"(hanya (?:dilakukan|dilaksanakan|tersedia) di {_COUNT} "
     r"(?:lokasi|pusat|sekolah|klinik|puskesmas|rumah sakit|desa|wilayah)) saja$", r"\1"),
    (rf"({_PERSON}) (tidak |belum )?diwajibkan (?=(?:me[a-z]+|ber[a-z]+|hadir)\b)", r"\1 \2wajib "),
    (r"berkisar antara (\d+(?:[.,]\d+)? [A-Za-z°μ/]+) dan (\d+(?:[.,]\d+)? [A-Za-z°μ/]+)",
     r"berkisar dari \1 hingga \2"),
    (r"(?:setiap|tiap) (?:pekan|minggu)", "setiap minggu"),
    (r"(?:setiap|tiap) (hari|bulan|tahun|jam|menit)", r"setiap \1"),
    (rf"({_COUNT}) kali (?:seminggu|sepekan|per minggu|per pekan)", r"\1 kali per minggu"),
    (rf"({_COUNT}) kali (?:sehari|per hari)", r"\1 kali per hari"),
    (rf"^((?:pengamatan|pengukuran|pemeriksaan|pemantauan)(?: [\w-]+){{0,6}}) berlangsung "
     rf"(?={_COUNT} kali per (?:hari|minggu)\b)", r"\1 dilakukan "),
    (rf"^(?:ada|terdapat) ({_COUNT} {_PERSON}) yang (?=(?:tidak |belum |masih )?(?:hadir|kembali|me[a-z]+|di[a-z]+)\b)", r"\1 "),
    (r"pasca-?(tindakan|operasi|pembedahan|persalinan|intervensi|terapi|perawatan|imunisasi|pelatihan|evaluasi)",
     r"setelah \1"),
    (rf"(pada|selama|sejak|hingga) tahun (?={_YEAR}\b)", r"\1 "),
    (rf"pada (?={_PERIOD}\b)", "selama "),
    (rf"saat ({_PERSON}) sedang (beristirahat|berjalan|tidur|duduk|berdiri|berbaring)", r"saat \1 \2"),
    (r"(menilai|mengukur|memeriksa|meninjau|membaca|menguji|mengevaluasi) kembali", r"\1 ulang"),
    (rf"({_EVENT}|uji(?: [\w-]+)?) dilaksanakan", r"\1 dilakukan"),
    (r"(diselesaikan|diatasi) (melalui|dengan) diskusi bersama$", r"\1 \2 diskusi"),
    (r"^berdasarkan (laporan|catatan|rekam medis|registri) (?=[\w -]+, )", r"menurut \1 "),
    (r"^(status [\w -]+) dikonfirmasi melalui (?=(?:catatan|rekam medis|dokumen|buku|register|kartu)\b)",
     lambda m: m[0] if _SCOPE.search(m[1]) else f"{m[1]} diverifikasi melalui "),
    (r"sepanjang (masa|periode)", r"selama \1"),
    (r"dalam (?:kurun |jangka )?waktu (?=(?:kurang dari |lebih dari )?" + _COUNT + r" (?:detik|menit|jam|hari|minggu|bulan|tahun))", "dalam "),
    (rf"sebagian besar(?: dari)? (?={_PERSON}\b)", "mayoritas "),
    (r"menolak untuk (?=(?:me\w+|berpartisipasi|hadir)\b)", "menolak "),
    (r"berusia di atas (?=\d+ tahun)", "berusia lebih dari "),
    (r"berusia di bawah (?=\d+ tahun)", "berusia kurang dari "),
    (r"(tidak|belum) memiliki akses (?:terhadap|ke)", r"\1 dapat mengakses"),
    (r"(sebelum|setelah) dilakukan (penyesuaian|pengukuran|pemeriksaan|evaluasi)", r"\1 \2"),
    (r"^adanya (keterbatasan|kekurangan|kendala|gangguan|keterlambatan)", r"\1"),
    (r"(operasi|pembedahan|cedera) pada (?=(?:mata|lutut|bahu|kaki|tangan|lengan|telinga) (?:kanan|kiri)\b)", r"\1 "),
    (r"yang paling rendah", "terendah"),
    (r"yang paling (tinggi|besar|kecil|lama|singkat|awal|akhir)", r"ter\1"),
    (r"menyebabkan penundaan (?=\w+)", "menunda "),
    (r"berperan dalam (peningkatan|penurunan) (?=\w+)",
     lambda m: "turut " + ("meningkatkan " if m[1] == "peningkatan" else "menurunkan ")),
    (r"(sebelum|setelah|saat) sesi (wawancara|konseling|pemeriksaan) (dimulai|berakhir)", r"\1 \2 \3"),
    (r"saat (penelitian|studi|pemantauan|pengamatan|wawancara) berakhir", r"pada akhir \1"),
    (r"persetujuan secara (tertulis|lisan)", r"persetujuan \1"),
    (rf"melalui (?={_INSTRUMENT}\b)", "dengan menggunakan "),
    (rf"(dinilai|diukur|dievaluasi|dicatat|diperiksa|dipantau) (?:dengan|menggunakan) (?={_INSTRUMENT}\b)",
     r"\1 dengan menggunakan "),
    (rf"(menilai|mengukur|mengevaluasi) ([\w -]+?) dengan (?=(?:[Ii]ndeks|[Ss]kala) [A-Z])",
     r"\1 \2 menggunakan "),
    (r"(frekuensi|durasi|intensitas|keluhan|riwayat|mengalami|mengeluhkan) sakit kepala", r"\1 nyeri kepala"),
    (r"menjalani rawat inap", "dirawat inap"),
    (r"nyeri di bagian (atas|bawah|kanan|kiri) (perut|dada|punggung|kepala)", r"nyeri \2 bagian \1"),
    (r"tidak (?:berubah|mengalami perubahan)(?=$|[.,]| (?:selama|setelah|sebelum|saat|pada|sejak) )", "tetap sama"),
    (r"(?:adalah|merupakan) (salah satu )?(sumber|faktor|penyebab) potensial", r"berpotensi menjadi \1\2"),
    (r"(bukti [\w -]{0,50}belum) memadai untuk memastikan apakah", r"\1 cukup untuk menentukan apakah"),
    (r"memuat uraian (?:mengenai|tentang)", "menguraikan"),
    (rf"mengkaji (?=(?:{_COUNT} )?{_DOCUMENT}\b)", "menelaah "),
    (rf"hanya memasukkan (?={_DOCUMENT} [\w -]+ yang telah di\w+)", "hanya menyertakan "),
    (r"ikut menentukan (?=(?:luaran|variabel|indikator) (?:utama|primer|sekunder))", "ikut memilih "),
    (r"melakukan wawancara dengan", "mewawancarai"),
    (r"(?:terlibat dalam|ikut serta dalam) (pengumpulan|pengolahan|pencatatan) data",
     lambda m: "ikut " + ("mengolah" if m[1] == "pengolahan" else _EVENTS[m[1]][0]) + " data"),
    (r"adalah merupakan (?=[a-z])", "merupakan "),
    (r"(?:terlibat dalam|ikut serta dalam) (penetapan|pemilihan) (?=(?:luaran|variabel|indikator) (?:utama|primer|sekunder))",
     "ikut memilih "),
    (r"agar supaya", "agar"),
    (r"seperti misalnya", "seperti"),
    (r"berdasarkan pada (?=[a-z])", "berdasarkan "),
    (r"nilai (median|rerata) (?=[a-z])", r"\1 "),
    (r"(median|rerata) ([\w -]+?) (?:adalah|tercatat sebesar|tercatat) (?=\d)", r"\1 \2 "),
    (r"tidak (?:ada|terdapat) perbedaan (?:yang )?(?:bermakna|signifikan) antara kedua kelompok",
     "kedua kelompok tidak berbeda secara bermakna"),
    (r"tidak berbeda (?:secara )?signifikan", "tidak berbeda secara bermakna"),
    (r"(melakukan|menyelesaikan) (" + _EVENT + r")(?: terhadap)?(?= (?!selama|pada|dalam|dengan)\w+)",
     lambda m: ("selesai " if m[1] == "menyelesaikan" else "") + _EVENTS[m[2]][0]),
)
_COMPILED = [(re.compile(r"\b(?:" + expr + r")\b"), repl) for expr, repl in _EDITS]


def _report(text):
    """Keep the evidence source, including a citation on a single conclusion."""
    source = rf"(?:{_STUDY}|pengamatan|observasi|pemeriksaan|evaluasi)(?: (?:ini|tersebut|awal|akhir))?"
    text = re.sub(
        rf"^(?:dari|berdasarkan) (?:hasil )?({source}),? (?:dapat dilihat|diketahui|ditemukan) bahwa ",
        r"\1 menunjukkan bahwa ", text,
    )
    text = re.sub(rf"^hasil ({source}) (?:menunjukkan|memperlihatkan) bahwa ", r"\1 menunjukkan bahwa ", text)
    text = re.sub(r"^(?:hasil )?(analisis (?:korelasi|regresi|bivariat|multivariat)) "
                  r"(?:menunjukkan|memperlihatkan) (?:adanya )?(?=(?:hubungan|asosiasi|korelasi)\b)",
                  r"\1 menunjukkan ", text)
    text = re.sub(rf"^menurut ((?:laporan|artikel|{_STUDY})(?: [\w-]+){{0,3}} \[\d+\]), (?=[\w -]+$)",
                  r"\1 menyebutkan bahwa ", text)
    cited = re.fullmatch(r"menurut kesimpulan ([\w -]+) (\[\d+(?:, ?\d+)*\]), ([\w -]+)", text)
    if cited:
        return f"{cited[1]} menyimpulkan bahwa {cited[3]} {cited[2]}"
    # Both references to the person or team must agree. Keep the entire
    # unresolved hypothesis including modality and explicit testing status.
    hypothesis = re.fullmatch(
        r"menurut (peneliti|penulis|tim(?: peneliti)?), ([\w -]+)\. "
        r"(?i:\1) ((?:belum|telah|tidak) (?:menguji|memeriksa)) (dugaan|hipotesis) (?:itu|tersebut)", text,
    )
    if hypothesis:
        return f"{hypothesis[1]} {hypothesis[3]} {hypothesis[4]} mereka bahwa {hypothesis[2]}"
    return text


def _association(text):
    """Keep the restricted population and adjustment on their original findings."""
    # Compare two correlations that share one variable. Keep the common
    # variable separate from both comparands and preserve the direction.
    strength = re.fullmatch(
        r"korelasi ([\w -]+?) dengan ([\w -]+?) lebih (kuat|lemah) daripada korelasinya dengan ([\w -]+)", text,
    )
    if strength and not _SCOPE.search(text) and text.count(" dengan ") == 2:
        return f"{strength[1]} berkorelasi lebih {strength[3]} dengan {strength[2]} daripada dengan {strength[4]}"
    # Lack of a significant difference is distinct from absence of a
    # difference. Require both negative and significance markers.
    comparison = re.fullmatch(
        r"tidak (?:terdapat|ada) perbedaan (?:yang )?(?:bermakna|signifikan) (?:dalam|pada) "
        r"([\w -]+) antara kedua (kelompok|sekolah|klinik|lokasi|pusat|rumah sakit)", text,
    )
    if comparison and not _SCOPE.search(comparison[1]):
        return f"{comparison[1]} tidak berbeda secara bermakna antara kedua {comparison[2]}"
    pair = re.fullmatch(
        r"hanya pada ((?:kelompok|pasien|peserta|subjek) [\w -]+?) (ditemukan|terlihat|teramati) "
        r"((hubungan|asosiasi|korelasi) antara [\w -]+ dan [\w -]+)\. "
        r"(?i:\4) (?:ini|tersebut) (?:tetap|masih) ((?:terlihat|teramati|ditemukan) setelah [\w -]+)", text,
    )
    if pair:
        return f"{pair[3]} {pair[2]} hanya pada {pair[1]} dan masih {pair[5]}"
    # Only resolve a repeated noun in an association/causality contrast
    # if the entire first argument is repeated and there is one antecedent.
    subject = r"(peneliti|tim peneliti|penulis|kami)"
    active = re.fullmatch(
        subject + r" (?:menemukan|mendapati) hubungan antara ([\w -]+) dan ([\w -]+), "
        r"(?:tetapi|namun) tidak menyimpulkan bahwa \2 menyebabkan \3", text,
    )
    split = re.fullmatch(
        subject + r" (?:menemukan|mendapati) bahwa ([\w -]+) (?:berkaitan|berhubungan) dengan ([\w -]+)\. "
        r"(?:Mereka|mereka|(?i:\1)) tidak menyimpulkan bahwa \2 (?:merupakan penyebab|menyebabkan) ([\w -]+)", text,
    )
    if split:
        head = split[3].split()[0]
        if split[4] != split[3] and (split[4] != f"{head} tersebut" or head in split[2].split()):
            return text
        if split[1] == "kami" and ". mereka " in text.lower():
            return text
    match = active or split
    if not match or _SCOPE.search(match[2] + " " + match[3]):
        return text
    return (f"{match[1]} menemukan hubungan antara {match[2]} dan {match[3]}, "
            f"tetapi tidak menyimpulkan bahwa {match[2]} menyebabkan {match[3]}")


def _conditions(text):
    """Recover a condition on a population or two independent exclusions."""
    # "Only those aged ..." is a necessary condition, never a promise
    # that everybody meeting the threshold actually participated.
    restricted = re.fullmatch(
        rf"hanya ({_PERSON}|siswa|mahasiswa|pekerja|ibu|lansia) (?:yang )?"
        r"(berusia (?:kurang dari|lebih dari|minimal|maksimal) \d+ (?:bulan|tahun)) "
        rf"yang diikutsertakan dalam ({_STUDY}(?: ini| tersebut)?)", text,
    )
    if restricted:
        return f"{restricted[3]} hanya mengikutsertakan {restricted[1]} {restricted[2]}"
    # Keep the negation on the whole population. Reject an embedded
    # relative clause, where deleting "yang" could change the denominator.
    none = re.fullmatch(
        rf"tidak ada satu pun dari (\d+ (?:{_PERSON}|sampel|spesimen|berkas|dokumen|sekolah|klinik)"
        r"(?: [\w-]+){0,3}) yang ((?:me[a-z]+|di[a-z]+|hadir)(?: [\w-]+){0,7})", text,
    )
    if none and text.count(" yang ") == 1 and not _SCOPE.search(none[1] + " " + none[2]):
        return f"tidak satu pun dari {none[1]} {none[2]}"
    # In a per-person selection rule, keep the quantified condition and
    # require an explicit reference to the same kind of record.
    rule = re.fullmatch(
        rf"jika seorang (pasien|peserta|responden|subjek) (memiliki lebih dari {_COUNT} ({_DOCUMENT})), "
        r"((?:kami|peneliti|tim) hanya (?:menggunakan|memilih|mengambil) \3 [\w -]+)", text,
    )
    if rule:
        return f"{rule[4]} untuk {rule[1]} yang {rule[2]}"
    text = re.sub(
        rf"^jika ([\w -]+), ({_DOCUMENT} [\w -]+) kami keluarkan dari (?:penelitian|studi)$",
        r"kami mengecualikan \2 jika \1", text,
    )
    exclusion = re.fullmatch(
        rf"((?:kami|peneliti|tim) mengecualikan {_DOCUMENT} [\w -]+ jika )([\w -]+) atau ([\w -]+)", text,
    )
    if exclusion and all(re.fullmatch(r"[\w-]+(?: [\w-]+){0,3} tidak (?:lengkap|ada|tercantum|tersedia|jelas)", part)
                         and not _SCOPE.search(part.split(" tidak ")[0]) for part in exclusion.group(2, 3)):
        return exclusion[1] + " atau ".join(sorted(exclusion.group(2, 3)))
    return text


def _subtraction(text):
    """Align 'subtract X from Y' with 'Y minus X' for one named difference."""
    frame = (r"(?:(?:pada|untuk) (?:tiap|setiap) ([\w-]+(?: [\w-]+){0,2}), )?"
             r"(peneliti|kami|tim|petugas) menghitung selisih ([\w-]+(?: [\w-]+){0,3}) dengan ")
    # Each operand repeats the same quantity and has its own explicit
    # owner. A further preposition may instead introduce the data source.
    owner = r"([\w-]+(?: [\w-]+){0,3})"
    action = re.fullmatch(rf"{frame}mengurangkan \3 {owner} dari \3 {owner}", text)
    formula = re.fullmatch(rf"{frame}rumus \3 {owner} dikurangi \3 {owner}", text)
    if not (action or formula) or _SCOPE.search(text) or text.count(" dari ") != int(bool(action)):
        return text
    unit, agent, measure, x, y = (action or formula).groups()
    if action:
        x, y = y, x
    prefix = f"untuk setiap {unit}, " if unit else ""
    return f"{prefix}{agent} menghitung selisih {measure} dengan rumus {measure} {x} dikurangi {measure} {y}"


def _frames(text):
    """Reconstruct a predication with two delimited arguments."""
    inventory = re.fullmatch(
        r"dalam ((?:kuesioner|formulir|angket|daftar|instrumen)(?: ini| tersebut)?) terdapat "
        r"(\d+ (?:butir|pertanyaan|kolom|pernyataan|item) [\w -]+)", text,
    )
    if inventory and not re.search(r"\b(?:yang|atau|tetapi|hanya|jika|bila)\b", inventory[2]):
        return f"{inventory[1]} berisi {inventory[2]}"
    basis = re.fullmatch(r"([\w -]+) (?:menjadi|merupakan) dasar penentuan ([\w -]+)", text)
    if basis and not _SCOPE.search(text) and not re.search(r"\b(?:yang|oleh|untuk|berdasarkan)\b", text):
        return f"{basis[2]} ditentukan berdasarkan {basis[1]}"
    inclusion = re.fullmatch(
        rf"(\d+ (?:{_PERSON}|keluarga|rumah tangga|sekolah|klinik|berkas|sampel)(?: [\w-]+){{0,8}}) "
        rf"tercakup dalam ({_STUDY} (?:ini|tersebut))", text,
    )
    if inclusion and not _SCOPE.search(text):
        return f"{inclusion[2]} mencakup {inclusion[1].replace(' dengan akses ke ', ' yang memiliki akses ke ')}"
    complaint = re.fullmatch(
        rf"keluhan ((?:nyeri|sakit|pusing|batuk|sesak|lelah|mual|demam)\b[\w -]*) dilaporkan oleh "
        rf"(\d+ (?:{_PERSON}|ibu|lansia|pekerja))", text,
    )
    if complaint and not _SCOPE.search(text) and not re.search(r"\b(?:yang|oleh|dari)\b", complaint[1]):
        return f"{complaint[2]} mengeluhkan {complaint[1]}"
    text = re.sub(rf"^tujuan ({_STUDY}(?: [\w-]+){{0,3}}) adalah (?:untuk )?(?=me\w+)", r"\1 bertujuan ", text)
    text = re.sub(rf"^({_STUDY}(?: [\w-]+){{0,3}} bertujuan) untuk (?=me\w+)", r"\1 ", text)
    # The recipient of consent and the person giving it are not interchangeable.
    # Permit the converse only with an explicit source and no other argument.
    consent = re.fullmatch(
        rf"(persetujuan(?: tertulis| lisan)?) diperoleh dari ((?:orang tua|wali|keluarga|komite|{_PERSON})"
        r"(?: [\w-]+){0,5}?)((?: (?:sebelum|setelah|saat) [\w -]+)?)", text,
    )
    if consent and not _SCOPE.search(consent[2]) and not re.search(r"\b(?:oleh|untuk|kepada)\b", consent[2]):
        return f"{consent[2]} memberikan {consent[1]}{consent[3]}"
    # A study can be the subject of inclusion or its stated destination.
    # Keep the negative and do not supply an unmentioned researcher.
    enrollment = re.fullmatch(
        rf"((?:{_COUNT} )?{_PERSON}(?: (?:dengan|yang menjalani|yang mengikuti) [\w -]+?)?) "
        r"(tidak |belum )?diikutsertakan dalam (studi|penelitian)(?: ini)?", text,
    )
    if enrollment and not _SCOPE.search(enrollment[1]) and not (enrollment[2] and _QUANTIFIED.search(enrollment[1])):
        return f"{enrollment[3]} ini {enrollment[2] or ''}mengikutsertakan {enrollment[1]}"
    # Keep the selected statistic, population, and time interval together.
    selection = re.fullmatch(
        rf"untuk setiap ({_PERSON}), (nilai|skor|kadar) yang digunakan dalam (analisis|perhitungan|evaluasi) "
        r"(?:adalah|ialah) (\2 [\w -]+ ter(?:tinggi|endah|besar|kecil|awal|akhir))( selama [\w -]+)?", text,
    )
    if selection and not _SCOPE.search(selection[4]):
        return f"{selection[3]} menggunakan {selection[4]} setiap {selection[1]}{selection[5] or ''}"
    # Negative property nouns (ke-tidak-...-an) can be predicates too.
    quality = re.fullmatch(
        r"ketidak(lengkap|sesuai|tersedia|seragam|konsisten)an ((?:data|informasi|catatan)(?: [\w -]+)?) (?:merupakan|adalah) "
        rf"(salah satu (?:keterbatasan|kelemahan|kendala) {_STUDY}(?: ini| tersebut)?)", text,
    )
    if quality and not _SCOPE.search(quality[2]):
        subject = re.sub(r"^(data|informasi|catatan) (?:mengenai|tentang) ", r"\1 ", quality[2])
        return f"{quality[3]} ialah {subject} yang tidak {quality[1]}"
    # A variable being investigated is distinct from a variable found to
    # change. Accept only an explicit designation in the named study.
    designation = re.fullmatch(
        rf"((?:variabel|luaran|parameter|indikator) (?:utama|primer|sekunder)) (?:yang diteliti )?"
        rf"(dalam {_STUDY} (?:ini|tersebut)) (?:adalah|merupakan) ([\w -]+)", text,
    )
    if designation:
        return f"{designation[3]} merupakan {designation[1]} {designation[2]}"
    access = re.fullmatch(r"akses (?:ke|terhadap) ([\w -]+) dibatasi (?:hanya )?(?:untuk|bagi|pada) ([\w -]+)", text)
    if access and not _SCOPE.search(access[1] + " " + access[2]):
        return f"hanya {access[2]} yang diizinkan mengakses {access[1]}"
    source = re.fullmatch(r"([\w -]+) (?:menjadi|merupakan|adalah) sumber (data|informasi) ([\w -]+)", text)
    if source and not _SCOPE.search(text):
        return f"{source[2]} {source[3]} diperoleh dari {source[1]}"
    text = re.sub(r"^(data|informasi) (?:mengenai|tentang) (?=[\w -]+ diperoleh dari )", r"\1 ", text)
    # Keep the negation on the document/content relation, with the complete
    # document count or partitive. Never move it out of the content itself.
    container = rf"(?:(?:{_COUNT}|semua|setiap|mayoritas) )?{_DOCUMENT}(?: [\w-]+){{0,3}}"
    listed = re.fullmatch(
        rf"([\w -]+?) ({_MODAL})(?:tercantum|dicantumkan|dimuat) (?:di|dalam|pada) ({container})", text,
    )
    if listed and not _SCOPE.search(listed[1] + " " + listed[3]):
        if listed[2] and (_QUANTIFIED.search(listed[1]) or re.match(r"(?:semua|setiap|mayoritas) ", listed[3])):
            return text
        return f"{listed[3]} {listed[2]}mencantumkan {listed[1]}"
    table = re.fullmatch(
        rf"([\w -]+?) ({_MODAL})disajikan (?:di|dalam|pada) ((?:[Tt]abel|[Gg]ambar|[Ll]ampiran) \w+)", text,
    )
    if table and not _SCOPE.search(table[1]):
        return f"{_lower_initial(table[3])} {table[2]}menyajikan {table[1]}"
    return text


def _nominal(text):
    interval = re.fullmatch(
        r"(pemantauan|pengukuran|pencatatan|penilaian|pemeriksaan) "
        r"((?:perubahan|skor|kadar|suhu|tekanan|berat|tinggi|nilai|durasi|frekuensi) [\w -]+) "
        r"berlangsung ((?:hingga|sampai|sejak|selama) [\w -]+)", text,
    )
    if interval and not _SCOPE.search(text) and not re.search(r"\b(?:yang|oleh|untuk)\b", interval[2]):
        return f"{interval[2]} {_EVENTS[interval[1]][1]} {interval[3]}"
    nominal = re.fullmatch(
        rf"(?:proses )?({_EVENT}) (?:terhadap )?([\w -]+?) ({_MODAL})dilakukan( [\w -]+)?", text,
    )
    if nominal and not _SCOPE.search(nominal[2]) and not re.search(r"\b(?:oleh|dengan|untuk|yang)\b", nominal[2]):
        # "Penilaian dokter" can also mean the doctor's own assessment.
        # Without an explicit object marker or actor the role is unclear.
        if " terhadap " not in text and not (nominal[4] or "").startswith(" oleh "):
            if re.search(r"\b(?:peneliti|perawat|dokter|peserta|pasien|penulis|penilai|petugas)\b", nominal[2]):
                return text
        return f"{nominal[2]} {nominal[3]}{_EVENTS[nominal[1]][1]}{nominal[4] or ''}"
    return text


def _methods(text):
    """Align an instrument with its purpose, retaining both as one clause."""
    actor = r"(?:kami|peneliti|tim(?: peneliti)?|petugas|dokter|perawat)"
    tool = r"(?:koefisien|indeks|uji|instrumen|skala|metode|kuesioner|alat)(?: [\w-]+){1,4}"
    task = r"(?:menilai|mengukur|menghitung|menguji|memeriksa|menentukan|mengevaluasi) [\w -]+?"
    shared = re.fullmatch(
        rf"({actor}) ({task}) dengan ({tool}) dan ({task}) dengan ({tool})", text,
    )
    if shared:
        agent, first, tool_a, second, tool_b = shared.groups()
        pairs = [(agent, first, tool_a), (agent, second, tool_b)]
    else:
        parts = text.split(". ")
        if len(parts) != 2:
            return text
        pairs = []
        for part in map(_lower_initial, parts):
            initial = re.fullmatch(rf"untuk ({task}), ({actor}) menggunakan ({tool})", part)
            final = re.fullmatch(rf"({actor}) menggunakan ({tool}) untuk ({task})", part)
            if initial:
                pairs.append(initial.group(2, 1, 3))
            elif final:
                pairs.append(final.group(1, 3, 2))
            else:
                return text
    if any(_SCOPE.search(action + " " + tool) or " dengan " in action for _, action, tool in pairs):
        return text
    return ". ".join(f"{a} {b} dengan {c}" for a, b, c in sorted(pairs))


def _timing(text):
    """Move a shared period only when both facts are explicitly in it."""
    # A simple time clause can be written as a nominal event boundary.
    # Preserve both the operator and which end of the event it identifies.
    text = re.sub(
        r"\b(sebelum|setelah|saat) ([\w-]+(?: [\w-]+){0,3}) (dimulai|berakhir)(?=,|$)",
        lambda m: m[0] if _SCOPE.search(m[2]) else
        f"{m[1]} {'dimulainya' if m[3] == 'dimulai' else 'akhir'} {m[2]}", text,
    )
    # Two adjacent, fully specified adjuncts of a single storage verb can
    # exchange positions. Keep both signed measurements verbatim.
    text = re.sub(r"^([\w -]+ (?:menyimpan|disimpan)\b[\w -]*?) (selama \d+ (?:menit|jam|hari|minggu|bulan)) "
                  r"(pada suhu [−+-]?\d+(?:[.,]\d+)? ?°[CF])$",
                  lambda m: m[0] if _SCOPE.search(m[1]) else f"{m[1]} {m[3]} {m[2]}", text)
    period = r"(?:masa|periode) (?:pemantauan|tindak lanjut|pengamatan|observasi|penelitian)"
    shared = re.fullmatch(rf"selama ({period}), ([\w -]+), tetapi ([\w -]+)", text)
    split = re.fullmatch(
        rf"([\w -]+) selama ({period})\. Dalam (?:masa|periode) (?:itu|tersebut), ([\w -]+)", text,
    )
    if shared or split:
        interval, a, b = shared.groups() if shared else split.group(2, 3, 1)
        dependent = r"\b(?:itu|ini|tersebut|ia|dia|mereka|juga|lain|dan|atau|sebelum|setelah|kemudian|sejak|\w+nya)\b"
        # A contrast without any explicit negative, or with a pronoun,
        # need not represent two self-contained observations.
        if a.startswith("tidak ada ") and not re.search(dependent, a + " " + b):
            return f"selama {interval}, {a}, tetapi {b}"
    # Ordinals can anchor a repeated procedure when each has its own
    # explicit time. Use the patient of admission to interpret "pulang".
    parts = re.split(r"\. |, sedangkan ", text)
    if len(parts) != 2:
        return text
    events = {}
    for part in parts:
        event = re.fullmatch(
            r"([\w-]+) (pertama|kedua) (di[a-z]+) ((?:saat|pada|sebelum|setelah|"
            r"(?:\w+ (?:menit|jam|hari|minggu|bulan) (?:sebelum|setelah))) [\w -]+)",
            _nominal(_lower_initial(part)),
        )
        if not event or _SCOPE.search(part):
            return text
        events[event[2]] = event.group(1, 3, 4)
    if len(events) != 2 or events["pertama"][:2] != events["kedua"][:2]:
        return text
    item, verb, start = events["pertama"]
    end = events["kedua"][2]
    admission = re.fullmatch(r"saat (pasien|peserta|subjek) masuk rumah sakit", start)
    if admission:
        end = re.sub(rf"({admission[1]} pulang) dari rumah sakit$", r"\1", end)
    return f"{item} pertama {verb} {start}. {item} kedua {verb} {end}"


def _voice(text, opposite):
    """Use the other clause to establish the exact extent of the agent."""
    passive = re.fullmatch(
        rf"([\w -]+?) ({_MODAL})(di[a-z]{{3,}}|diberi (?:kode|label|nomor)) ((?:secara [\w-]+ )?)oleh "
        rf"(\d+% {_PERSON}(?: [\w -]+)?|[\w -]+)", text,
    )
    if not passive:
        # The agent can immediately follow a di-verb without "oleh".
        # Require an overt role in this position and the same complete
        # actor in the active clause. Never infer a missing actor.
        passive = re.fullmatch(
            rf"([\w -]+?) ({_MODAL})(di[a-z]{{3,}}) ()((?:tim peneliti|tenaga medis|peneliti|"
            r"pasien|perawat|peserta|dokter|ibu|ayah|keluarga|petugas|penilai|responden|bidan|penulis|kami)\b[\w -]*)", text,
        )
    if not passive:
        return text
    obj, modal, verb, manner, tail = passive.groups()
    tail = re.sub(r"^(?:satu (?:orang )?|seorang )((?:dokter|perawat|bidan|petugas|penilai|peneliti) yang sama)\b",
                  r"\1", tail)
    if verb == "dilaporkan":
        obj = re.sub(r"^keluhan berupa (?=[\w-]+$)", "", obj)
    if _SCOPE.search(obj) or re.search(r"\b(?:yang|oleh)\b", obj):
        return text
    if verb.startswith("diberi "):
        verbs = ["memberi " + verb.split()[1] + " pada"]
        # An omitted subject of storage can only be the labelled item.
        item = re.fullmatch(r"(?:setiap |semua )?(sampel|spesimen|berkas|dokumen|formulir)", obj)
        if item:
            tail = re.sub(r" (sebelum|setelah) (disimpan|dikirim|diarsipkan|dianalisis)$",
                          rf" \1 {item[1]} tersebut \2", tail)
    else:
        verbs = _active_forms(verb[2:])
    for active in verbs:
        agent, sep, _ = opposite.partition(f" {modal}{active} ")
        if not sep or _SCOPE.search(agent) or not (tail == agent or tail.startswith(agent + " ")):
            continue
        # "Tidak membaca semua ..." may still entail reading some. Avoid
        # moving a quantifier across a negation or modal.
        counted_report = modal == "masih " and verb == "dilaporkan" and re.fullmatch(rf"{_COUNT} {_PERSON}", agent)
        if modal and (_QUANTIFIED.search(obj) or (_QUANTIFIED.search(agent) and not counted_report)):
            continue
        adjunct = tail[len(agent):]
        if adjunct and not re.match(
            r" (?:di|pada|kepada|ke|dari|saat|sebelum|setelah|dalam|selama|secara|untuk|dengan) "
            r"| setiap (?:hari|minggu|bulan|tahun|jam|menit)$", adjunct,
        ):
            continue
        aligned = f"{agent}{sep}{obj} {manner}".rstrip() + adjunct
        if aligned == opposite:
            return aligned
    return text


def _findings(text):
    """Expose a stated score or restore a shared predicate in a counted finding."""
    population = rf"{_COUNT} (?:{_PERSON}|ibu|bayi|siswa|pekerja)"
    score = re.fullmatch(
        rf"(skor \d+(?:[.,]\d+)?(?: atau (?:lebih|kurang))?) (?:ditemukan|tercatat) pada ({population})", text,
    )
    if score:
        return f"{score[2]} memperoleh {score[1]}"
    # Only identify finding verbs in an explicit "found in N observations"
    # frame. The event and its denominator must remain adjacent.
    unit = rf"(?:{_PERSON}|sampel|spesimen|kasus|rekaman|berkas|catatan|pemeriksaan)"
    text = re.sub(rf"\b(?:dijumpai|teridentifikasi) pada (?={_COUNT} {unit}\b)", "ditemukan pada ", text)
    pair = re.fullmatch(
        rf"([\w -]+) ditemukan pada ({_COUNT} ({unit}))(?:, sedangkan| dan) "
        rf"([\w -]+?) (?:ditemukan )?pada ({_COUNT} \3)", text,
    )
    if pair and not _SCOPE.search(pair[1] + " " + pair[4]):
        return f"{pair[1]} ditemukan pada {pair[2]} dan {pair[4]} ditemukan pada {pair[5]}"
    # A second count may omit its noun if both treatments have the same
    # construction. A different noun or predicate cannot be elided here.
    parallel = re.fullmatch(
        rf"((?:[\w -]+, )?{_COUNT} ({unit}) (?:ditangani|dirawat|diperiksa|diukur) dengan "
        rf"([a-z-]+(?: [a-z-]+){{0,2}}) dan {_COUNT}) dengan ([a-z-]+(?: [a-z-]+){{0,2}})", text,
    )
    if parallel and not _SCOPE.search(parallel[3] + " " + parallel[4]):
        return f"{parallel[1]} {parallel[2]} dengan {parallel[4]}"
    return text


def _normalize(text):
    text = _lower_initial(text.removesuffix("."))
    for pattern, replacement in _COMPILED:
        text = pattern.sub(replacement, text)
    if re.search(r"\b(?:pasien|nyeri|anestesi|bedah|luka)\b", text):
        text = re.sub(r"\b(sebelum|setelah|saat) operasi(?=,|$)", r"\1 pembedahan", text)
    text = _report(text)
    text = _association(text)
    text = _conditions(text)
    text = _methods(text)
    text = _timing(text)
    text = _findings(text)
    text = _subtraction(text)
    text = re.sub(r"(^|, )sebanyak (?=\d)", r"\1", text)
    text = re.sub(r"(^|, )terdapat (" + _COUNT + r" [\w -]+) yang belum lengkap$", r"\1\2 belum lengkap", text)
    text = re.sub(r"\bmasih belum lengkap\b", "belum lengkap", text)
    # Move one complete time, place or study adjunct only within a single
    # uncoordinated assertion. Don't move it across embedded predicates.
    front = re.fullmatch(
        r"((?:saat|selama|sebelum|setelah|pada|di|dalam) [\w -]+), ((?:\d+% )?[\w °-]+)", text,
    )
    if front:
        main = _lower_initial(front[2])
        # In an association predicate the conjunction connects its two
        # arguments. It does not introduce a separate unadjusted claim.
        association = re.fullmatch(r"(?:hubungan|asosiasi|korelasi) antara [\w -]+ dan [\w -]+ "
                                   r"(?:tetap |masih |tidak )?(?:bermakna|signifikan)(?: secara statistik)?", main)
        # A nominal complement such as "kesempatan untuk ..." can occur
        # in a dated observation without introducing a second assertion.
        scope = re.sub(r"\b(?:kesempatan|waktu|kebutuhan) untuk ", "", main) if re.fullmatch(
            rf"pada {_MONTH} {_YEAR}", front[1],
        ) else main
        if ((association and main.count(" dan ") == 1 and "penyesuaian " in front[1])
                or not re.search(r"\b(?:atau|dan|bahwa|tetapi|jika|karena|agar|untuk|hanya|yang)\b", scope)):
            text = main + " " + front[1]
    # Preserve an attached citation verbatim when expanding a single
    # nominalized event. Never move it across a sentence boundary.
    cited = re.fullmatch(r"([\w -]+)( \[\d+(?:, ?\d+)*\])", text)
    return _nominal(_frames(cited[1])) + cited[2] if cited else _nominal(_frames(text))


def _sequence(text):
    """Split an explicit succession, never a merely coordinated action."""
    stages = re.split(r", (?:lalu|kemudian) |\. (?:Lalu|Kemudian),? ", text)
    if len(stages) != 2:
        succession = re.fullmatch(r"([\w -]+)\. ([\w-]+(?: [\w-]+){0,3}) kemudian (me[a-z]+ [\w -]+)", text)
        if not succession:
            return ()
        stages = [succession[1], f"{succession[2]} {succession[3]}"]
    first, second = map(_lower_initial, stages)
    # "Their" may refer to a pair of evaluators only if the first stage
    # names exactly two, the object is singular or distributive, and the
    # second step mentions the output of that very same action.
    pair = re.fullmatch(
        r"dua (dokter|peneliti|penelaah|pemeriksa|perawat|petugas|penilai) "
        r"(me[a-z]+) (?:setiap|satu) [\w-]+(?: secara [\w-]+)?", first,
    )
    if pair:
        for noun, (verb, _) in _EVENTS.items():
            if pair[2] == verb:
                second = re.sub(rf"\bhasil {noun} kedua {pair[1]} tersebut$", f"hasil {noun} keduanya", second)
    return first, second


def _aligned(a, b, check):
    if a != b:
        a, b = _voice(a, b), _voice(b, a)
    return bool(a) and a == b and check(a, b)


def editorial_match(a: str, b: str, check: Callable[[str, str], bool]) -> bool:
    """Compare bounded alternate forms with the caller's nonrecursive check."""
    if a == b or max(len(a), len(b)) > 1000:
        return False
    left, right = _normalize(a), _normalize(b)
    if _aligned(left, right, check):
        return True
    stages_a, stages_b = _sequence(left), _sequence(right)
    return bool(stages_a and stages_b) and all(
        _aligned(x, y, check) for x, y in zip(stages_a, stages_b)
    )
