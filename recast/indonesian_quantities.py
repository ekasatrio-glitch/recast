"""Exact, typed quantity and time proofs. Read a single side, never a pair."""
from __future__ import annotations

from fractions import Fraction
import re

from .indonesian_relations import _minutes

N = r"[1-9]\d{0,7}"
NP = r"[A-Za-z-]+(?: [A-Za-z-]+){0,5}?"
WORD = rf"(?:{N}|satu|dua|tiga|empat|lima|enam|tujuh|delapan|sembilan|sepuluh|sebelas|dua belas)"
NUM = r"(?:0|[1-9]\d{0,7})(?:,\d{1,6})?"
TIME = r"(?:[01]\d|2[0-3])[.:][0-5]\d"
RATIO = rf"(?:seperempat|sepertiga|setengah|separuh|tiga perempat|dua pertiga|{NUM}%)"
PARTS = {"seperempat": (1,4), "sepertiga": (1,3), "setengah": (1,2), "separuh": (1,2),
         "tiga perempat": (3,4), "dua pertiga": (2,3)}
BOUNDS = {
    "minimum": "ge", "minimal": "ge", "paling sedikit": "ge", "sedikitnya": "ge",
    "sekurang-kurangnya": "ge", "setidaknya": "ge", "tidak kurang dari": "ge",
    "maksimum": "le", "maksimal": "le", "paling banyak": "le", "paling tinggi": "le",
    "tidak lebih dari": "le", "sebanyak-banyaknya": "le",
    "lebih dari": "gt", "kurang dari": "lt",
}
LIMIT = "|".join(sorted(BOUNDS, key=len, reverse=True))
# Do not lowercase unit symbols. Conversions across units require separate proofs.
UNIT = r"(?:[a-zA-Zµ]+(?: per [a-zA-Z]+)?|%)"
CALENDAR = "senin selasa rabu kamis jumat sabtu minggu".split()


def ratio(s):
    return Fraction(s[:-1].replace(",", ".")) / 100 if s.endswith("%") else Fraction(*PARTS[s])


def minute(t):
    return int(t[:2])*60 + int(t[-2:])


def noun(s):
    return bool(re.fullmatch(NP, s) and not re.search(
        r"\b(?:dan|atau|tetapi|sedangkan|bukan|jika|saat|sebelum|sesudah|setelah|belum|"
        r"akan|pernah|tidak|hanya|boleh|yang|minimal|maksimal|setiap|masing-masing|"
        r"harus|dapat|mungkin|tanpa|tersebut|itu|ini|mereka|karena|sehingga)\b", s))


def quantity(s):
    """Every successful parse consumes all input including comparator and units."""
    m = re.fullmatch(rf"({NP}) (minimum|maksimum) ({NP}) (?:adalah |sebesar )?({NUM}) ({UNIT})", s)
    if m:
        var, op, owner, value, unit = m.groups()
        if noun(var) and noun(owner):
            return ("limit",owner,var,BOUNDS[op],value,unit)
    m = re.fullmatch(rf"({NP}) (?:memiliki|mempunyai) ({NP}) ({LIMIT}) ({NUM}) ({UNIT})", s)
    if m:
        owner, var, op, value, unit = m.groups()
        if noun(var) and noun(owner):
            return ("limit",owner,var,BOUNDS[op],value,unit)
    m = re.fullmatch(rf"({NP}) (?:sebesar |adalah )?({LIMIT}) ({NUM}) ({UNIT})", s)
    if m and noun(m[1]):
        return ("bound",m[1],BOUNDS[m[2]],m[3],m[4])
    m = re.fullmatch(rf"(?:setiap|tiap) ({NP}) (?:berisi|memuat) ({WORD}) ({NP})", s)
    if m and noun(m[1]) and noun(m[3]):
        return ("rate",m[1],_minutes(m[2]),m[3])
    m = re.fullmatch(rf"({NP}) (?:ditutup|harus ditutup) (?:paling lambat|selambat-lambatnya) (?:pada )?({N} [A-Za-z]+)",s)
    z = re.fullmatch(rf"(?:batas terakhir|tenggat) penutupan ({NP}) (?:adalah |pada )?({N} [A-Za-z]+)",s)
    if (m or z) and noun((m or z)[1]):
        return ("deadline","close",*(m or z).groups())


def relative_clock(lines):
    """Time offsets must be reversible and refer to the same events on the same day."""
    if len(lines) == 2:
        a = re.fullmatch(rf"({NP}) (?:berakhir|selesai) (?:pada )?pukul ({TIME})",lines[0])
        b = re.fullmatch(rf"({NP}) dimulai ({WORD}) (menit|jam) (?:kemudian|setelahnya)",lines[1])
        if not a or not b:
            return
        first, start = a.groups()
        second, count, unit = b.groups()
        delta = _minutes(count)*(60 if unit=="jam" else 1)
        end = minute(start) + delta
    elif len(lines) == 1:
        z = re.fullmatch(rf"(?:setelah|sesudah) ({NP}) (?:berakhir|selesai) (?:pada )?pukul ({TIME}), "
                         rf"({NP}) dimulai (?:pada )?pukul ({TIME})",lines[0])
        if not z:
            return
        first,start,second,t = z.groups()
        end = minute(t)
        delta = end-minute(start)
    else:
        return
    if 0 < delta and end < 1440 and noun(first) and noun(second) and first != second:
        return ("clock",first,minute(start),second,end), f"{minute(start)} + {delta} = {end} menit"


def access(lines):
    """Bind each permission to its holder. A deadline alone does not grant access."""
    if len(lines) not in (2,3):
        return
    permit = r"(?:boleh|diizinkan)"
    if len(lines)==3:
        a = re.fullmatch(rf"({NP}) dibuka pukul ({TIME})",lines[0])
        b = re.fullmatch(rf"({NP}) {permit} masuk (?:sejak|mulai) ({WORD}) (jam|menit) sebelum pembukaan", lines[1])
        c = re.fullmatch(rf"({NP}) baru {permit} masuk saat ({NP}) dibuka", lines[2])
        if not (a and b and c) or c[2] != a[1]:
            return
        place,t = a.groups()
        early, count, unit = b.groups()
        late = c[1]
        begin = minute(t) - _minutes(count)*(60 if unit=="jam" else 1)
    else:
        a = re.fullmatch(rf"({NP}) {permit} masuk (?:sejak|mulai) pukul ({TIME})",lines[0])
        b = re.fullmatch(rf"({NP}) baru {permit} masuk pukul ({TIME}), ketika ({NP}) dibuka",lines[1])
        if not a or not b:
            return
        early, begin = a[1], minute(a[2])
        late,t,place = b.groups()
    if early != late and all(map(noun,(place,early,late))) and 0<=begin<minute(t):
        return ("access",place,minute(t),early,begin,late), f"{minute(t)} - {minute(t)-begin} = {begin} menit"


def schedule(lines):
    """A day name must satisfy both the explicit interval and its day of week."""
    days = "(?i:"+"|".join(CALENDAR)+")"
    if len(lines)==3:
        m = re.fullmatch(rf"({NP}) selesai (?:hari |pada )?({days})", lines[0])
        if not m:
            return
        kind,day=m.groups()
        day=day.lower()
        first = re.fullmatch(rf"sebelum {kind} berakhir, ({NP}) mengisi ({NP}) pertama",lines[1])
        if not first:
            return
        actor,item = first.groups()
        second = re.fullmatch(rf"{item} lanjutan diisi ({WORD}) hari (?:setelah|sesudah) {kind} selesai",lines[2])
        if not second:
            return
        offset = _minutes(second[1])
    elif len(lines)==2:
        m = re.fullmatch(rf"({NP}) pertama diisi (?:oleh )?({NP}) sebelum ({NP}) berakhir pada ({days})",lines[0])
        if not m:
            return
        item,actor,kind,day=m.groups()
        day=day.lower()
        z = re.fullmatch(rf"pengisian {item} berikutnya berlangsung pada ({days}), ({WORD}) hari "
                         rf"(?:setelah|sesudah) {kind} berakhir",lines[1])
        if not z:
            return
        offset = _minutes(z[2])
        if CALENDAR[(CALENDAR.index(day)+offset)%7] != z[1].lower():
            return
    else:
        return
    if all(map(noun,(kind,item,actor))) and offset>0:
        return ("schedule",kind,day,actor,item,"before",offset),f"{day} + {offset} hari = {CALENDAR[(CALENDAR.index(day)+offset)%7]}"


def nested_rate(lines):
    """Submitted, received and incomplete are three distinct populations."""
    if len(lines)==3:
        a = re.fullmatch(rf"(?:sebanyak )?({N}) ({NP}) (dikirimkan|dikirim|dibagikan)",lines[0])
        b = re.fullmatch(rf"({NP}) menerima ({N}) ({NP})",lines[1])
        if not a or not b:
            return
        total,unit,action = a.groups()
        actor,received,sub = b.groups()
        c = re.fullmatch(rf"dari {sub} (?:itu|tersebut), ({N}) (tidak lengkap|lengkap|rusak|tidak valid|valid)",lines[2])
        if not c:
            return
        count,status = c.groups()
    elif len(lines)==2:
        a = re.fullmatch(rf"({RATIO}) dari ({N}) ({NP}) yang (dikirimkan|dikirim|dibagikan) (?:mendapat|memperoleh) ({NP})",lines[0])
        if not a:
            return
        prop,total,unit,action,sub = a.groups()
        b = re.fullmatch(rf"dari ({N}) {sub} yang diterima (?:oleh )?({NP}), ({RATIO}) atau ({N}) {sub} "
                         r"(tidak lengkap|lengkap|rusak|tidak valid|valid)",lines[1])
        if not b:
            return
        received,actor,part,count,status=b.groups()
        if ratio(prop)*int(total)!=int(received) or ratio(part)*int(received)!=int(count):
            return
    else:
        return
    if all(map(noun,(unit,actor,sub))) and int(count)<=int(received)<=int(total):
        return (("nested",unit,action,total,actor,sub,received,status,count),
                f"{received}/{total} = {Fraction(int(received),int(total))}, "
                f"{count}/{received} = {Fraction(int(count),int(received))}")


def share(lines):
    """Resolve exactly one stated base and one result, optionally retaining the count."""
    if len(lines)==2:
        m = re.fullmatch(rf"(?:sebanyak )?({N}) ({NP}) (diperiksa|diteliti|diukur|disurvei|diamati|diwawancarai|didata|dinilai)",lines[0])
        if not m:
            return
        total, group, obs = m.groups()
        z = re.fullmatch(rf"(?:sebanyak )?({WORD}|{RATIO}) di antaranya (.+)",lines[1])
    elif len(lines)==1:
        z = re.fullmatch(rf"(?:di antara|dari) ({N}) ({NP}) yang (diperiksa|diteliti|diukur|disurvei|diamati|diwawancarai|didata|dinilai), "
                         rf"(?:sebanyak )?({WORD}|{RATIO})(?: atau ({N})(?: \2)?)? (.+)",lines[0])
        if not z:
            return
        total,group,obs,part,explicit,outcome = z.groups()
        z = (None,part,outcome)
    else:
        return
    if (not z or not noun(group) or not re.fullmatch(
            r"(?:tidak |belum )?(?:(?:ber|me|di|ter|lulus|lolos)[a-z-]*(?: [a-z-]+){0,4}|"
            r"rusak|valid|lengkap|utuh|aktif|hadir|positif|negatif|hilang|layak|cacat|kosong)",z[2])
            or re.search(r"\b(?:dan|atau|tetapi|namun|karena|jika|di antaranya|kecuali)\b",z[2])):
        return
    n = ratio(z[1])*int(total) if re.fullmatch(RATIO,z[1]) else Fraction(_minutes(z[1]))
    if n.denominator != 1 or not (0<n<=int(total)) or (len(lines)==1 and explicit and int(explicit)!=n):
        return
    return ("share",total,group,obs,int(n),z[2]),f"{int(n)}/{total} = {n/int(total)}"


def per_container(lines):
    if len(lines)==2:
        r=quantity(lines[0])
        if not r or r[0]!="rate":
            return
        _,bag,count,item=r
        z=re.fullmatch(rf"({WORD}) {bag} dibawa ke ({NP})",lines[1])
        if not z:
            return
        n,dest=z.groups()
    elif len(lines)==1:
        z=re.fullmatch(rf"ke ({NP}) dibawa ({WORD}) ({NP}) dengan isi ({WORD}) ({NP}) per \3", lines[0])
        if not z:
            return
        dest,n,bag,c,item=z.groups()
        count=_minutes(c)
    else:
        return
    if all(map(noun,(dest,bag,item))):
        return ("per_container",bag,count,item,_minutes(n),dest),f"{count} per {bag}, {_minutes(n)} {bag}"


READERS = (relative_clock,access,schedule,nested_rate,share,per_container)
