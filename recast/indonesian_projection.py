"""Experimental second analysis for P2. No model decisions or evaluation labels.

Build a complete set of relations independently on each side. Keep the source
sentence of every relation, even if a subject or a predicate is shared. Reject
unparsed text, duplicate facts, dangling references and ambiguous recipients.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

from .evaluation import facts
from .indonesian_claims import (_ACTOR, _BASES, _NUM, _POLAR, _VOICE,
                                _initial, units)
from .indonesian_frames import _WORD, alignment


@dataclass(frozen=True)
class Link:
    relation: tuple
    left: tuple[int, ...]
    right: tuple[int, ...]


@dataclass(frozen=True)
class Mapping:
    family: str
    links: tuple[Link, ...]
    calculated: bool = False


def _parts(text):
    return [_initial(u.text) for u in units(text, split=False)]


def _one(claims, key, index):
    if key in claims:
        return False
    claims[key] = (index,) if isinstance(index,int) else tuple(index)
    return True


# Do not infer chronology or causality from a change in sentence order.
_DEPENDENT = re.compile(
    r"\b(?:jika|sejak|sesudahnya|ketika|karena|lalu|kemudian|akibatnya|sehingga|meski|"
    r"baru|selanjutnya|itu|tersebut|mereka|ia|kembali|dahulu|sesudah|sebelum|setelah|atau)\b")
_VERBS = [*_VOICE,
          ("memetakan","dipetakan","pemetaan"), ("mengambil","diambil","pengambilan"),
          ("membawa","dibawa","pembawaan"), ("menutup","ditutup","penutupan"),
          ("membuka","dibuka","pembukaan"), ("menemukan","ditemukan","penemuan"),
          ("menggolongkan","digolongkan","penggolongan"), ("memasang","dipasang","pemasangan")]
_TERMS = {x:row[0] for row in _VERBS for x in row}
_ACT, _PASS, _NOM = ("|".join(sorted(v,key=len,reverse=True)) for v in zip(*_VERBS))
_PERSON = rf"(?:{_ACTOR}|juri|kurator|pengelola|pembaca|pengrajin|pengunjung|pendaki|panitera)"
_OBJECT = rf"{_WORD}(?: {_WORD}){{0,4}}?"
_ACTIVE = re.compile(rf"({_PERSON}) (tidak |belum |sudah |telah )?({_ACT}) ({_OBJECT})")
_PASSIVE = re.compile(rf"({_OBJECT}) (tidak |belum |sudah |telah )?({_PASS}) oleh ({_PERSON})")
_NOMINAL = re.compile(rf"({_NOM}) ({_OBJECT}) (tidak |belum |sudah |telah )?dilakukan oleh ({_PERSON})")
_QUANTIFIED = (
    (rf"tidak ada ({_PERSON}) yang ({_ACT}) ({_OBJECT})", "none", (1,2,3)),
    (rf"({_OBJECT}) tidak ({_PASS}) (?:oleh )?seorang ({_PERSON}) pun", "none", (3,2,1)),
    (rf"(?:semua|setiap|seluruh) ({_PERSON}) ({_ACT}) ({_OBJECT})", "all", (1,2,3)),
    (rf"({_OBJECT}) ({_PASS}) oleh (?:semua|setiap|seluruh) ({_PERSON})", "all", (3,2,1)),
)
_VERB_INSIDE = re.compile(rf"\b(?:{_ACT}|{_PASS}|tanpa|bukan|tetap|terbukti|sambil)\b")
_ACTION_START = re.compile(rf"^(?:{_ACT}) ")


def _action(t, shared):
    """Return a relation and an optional subject available for one more predicate."""
    for pattern, quantifier, order in _QUANTIFIED:
        if m := re.fullmatch(pattern,t):
            who,verb,obj = m.group(*order)
            if not _VERB_INSIDE.search(obj):
                return ("scope",quantifier,who,_TERMS[verb],obj), None
    target = re.search(rf" (kepada|dari) ({_PERSON})$",t)
    tail = target.groups() if target else ()
    if target:
        t = t[:target.start()]
    if shared and _ACTION_START.match(t):
        t = shared + " " + t
    if m := _ACTIVE.fullmatch(t):
        who, mode, verb, obj = m.groups()
        share = who if not mode and not tail else None
    elif m := _PASSIVE.fullmatch(t):
        who, mode, verb, obj = m.group(4,2,3,1)
        share = None
    elif m := _NOMINAL.fullmatch(t):
        who, mode, verb, obj = m.group(4,3,1,2)
        share = None
    else:
        return None, None
    if _VERB_INSIDE.search(obj):
        return None, None
    return ("action", who, mode or "", _TERMS[verb], obj, tail), share


def _trend(t):
    # A plural statement of the same change may introduce multiple cited objects.
    for verb, direction in (("menurun","down"),("meningkat","up"),("tidak berubah","stable"),
                            ("tetap sama","stable")):
        if m := re.fullmatch(rf"({_OBJECT}) (?:juga )?{verb}", t):
            return ("trend",direction,m[1])
    return None


def _finding(t):
    publication = rf"((?:laporan|survei|kajian|studi|penelitian) {_WORD})"
    if m := re.fullmatch(rf"{publication} menemukan ({_OBJECT})", t):
        return "finding", m[1], m[2]
    if m := re.fullmatch(rf"({_OBJECT}) yang ({_WORD}) merupakan temuan {publication}", t):
        return "finding", m[3], m[1]+" "+m[2]
    if m := re.fullmatch(rf"(panjang|banyak|tinggi|rendah|singkat)nya ({_OBJECT}) tercatat dalam {publication}", t):
        return "finding", m[3], m[2]+" "+m[1]
    return None


def _coordinated(text):
    claims = {}
    for i,s in enumerate(_parts(text),1):
        if _DEPENDENT.search(s):
            return None
        share = None
        # Split commas only when each resulting phrase is independently parsed.
        chunks = re.split(r"(, (?:dan |sedangkan |sementara )?|; | dan | serta )", s)
        scoped = re.match(r"^(penurunan|kenaikan) tercatat untuk ",s)
        study = re.match(r"^dua (kajian|laporan|studi) melaporkan ",s)
        if study or scoped:
            if (len(chunks) not in (3,5) or chunks[1] != " dan "
                    or (len(chunks)==5 and chunks[3] != ", sedangkan ")):
                return None
            if any(not re.search(r" \[\d+\]$",chunks[j]) for j in (0,2)):
                return None
            chunks[0] = s[(study or scoped).end():len(chunks[0])]
        for j in range(0,len(chunks),2):
            t = chunks[j]
            citation = re.search(r" (\[\d+\])$",t)
            ref = citation[1] if citation else ""
            if citation:
                t = t[:citation.start()]
            if j and chunks[j-1] not in (" dan "," serta "):
                share = None
            claim, share = _action(t,share)
            if j < 3 and scoped and ref and re.fullmatch(_OBJECT,t):
                claim = "trend", ("down" if scoped[1] == "penurunan" else "up"), t
            elif j < 3 and study and ref and re.fullmatch(rf"{_OBJECT} di {_OBJECT}",t):
                claim = "reported", study[1], t
            elif j < 3 and (study or scoped):
                return None
            elif ref and (m:=re.fullmatch(rf"(?:satu|sebuah) (kajian|laporan|studi) melaporkan ({_OBJECT} di {_OBJECT})",t)):
                claim = "reported",m[1],m[2]
            elif ref and (m:=re.fullmatch(rf"(kajian|laporan|studi) lain melaporkan ({_OBJECT} di {_OBJECT})",t)):
                if not any(k[0:2]==("reported",m[1]) for k in claims):
                    return None
                claim = "reported",m[1],m[2]
            elif not claim:
                claim = _trend(t) or _finding(t)
                if not claim and re.fullmatch(rf"(?:{_OBJECT} (?:tetap (?:buka|tutup)|ditutup|dibuka)|"
                                              rf"akses ke {_OBJECT} (?:ditutup|dibuka|tetap buka))",t):
                    claim = "status",t
                if not claim and ref and (m:=re.fullmatch(rf"({_OBJECT}) (?:dilaporkan )?(bertiup|mengalir) ({_WORD})",t)):
                    claim = ("observation",*m.groups())
            if not claim or not _one(claims, (*claim,ref),i):
                return None
    return claims


def _denominator(text):
    """Identify a repeated denominator even with a multiword group name.

    Match the whole known name first. A lazy matching group alone may parse
    'perahu layar' as 'perahu' and put the second word in the predicate.
    """
    rows = _parts(text)
    if len(rows) != 2:
        return None
    for template in _BASES:
        if not (m:=template.fullmatch(rows[0])):
            continue
        name, pop = m["name"],m["pop"]
        if name==pop or not all(re.fullmatch(_OBJECT,x) for x in (name,pop)):
            continue
        exact = re.fullmatch(rf"(?:sebanyak )?({_NUM}) dari {m['sub']} {re.escape(name)}(?: itu| tersebut)? (.+)",rows[1])
        implicit = re.fullmatch(rf"(?:dari|di antara) (?:{m['sub']} |seluruh |semua )?{re.escape(name)} "
                                rf"(?:itu|tersebut), (?:sebanyak )?({_NUM}) (.+)",rows[1])
        if match := (exact or implicit):
            n, pred = match.groups()
            if (not 0<int(n)<=int(m["sub"])<=int(m["total"])
                    or not re.fullmatch(r"[a-z]+(?: [a-z]+){0,6}",pred)
                    or re.search(r"\b(?:itu|tersebut|lainnya|hanya|dari|atau|dan)\b",pred)):
                return None
            if name=="balasan" and pop=="undangan":
                pred = _POLAR.get(pred,pred)
            return {("parent",m["total"],pop,m.groupdict().get("act"),m["sub"],name):(1,),
                    ("child",n,m["sub"],name,pred):(1,2)}


def _subset(text):
    """Resolve the root population, selected subgroup and its own outcome.

    The subgroup must have a unique lexical head. Its outcome may carry a
    mode of participation, also recorded when expressed as a separate fact.
    """
    s = _parts(text)
    lines = []
    for i,line in enumerate(s,1):
        for clause in re.split(r" dan (?=\d+ )",line):
            lines.append((i,clause))
    if not 2 <= len(lines) <= 4:
        return None
    i,first = lines.pop(0)
    facts_by_role = {}
    base = re.fullmatch(rf"(?:sebanyak )?({_NUM}) ({_OBJECT}) (dipetakan|diperiksa|dipotret|didata|diamati)",first)
    head = re.fullmatch(rf"dari ({_NUM}) ({_OBJECT})(?: yang (dipetakan|diperiksa|dipotret|didata|diamati))?, (?:sebanyak )?({_NUM}) (.+)",first)
    reverse = re.fullmatch(rf"(?:sebanyak )?({_NUM}) dari ({_NUM}) ({_OBJECT}) (lolos .+|lulus .+)",first)
    if base:
        total, noun, process = base.groups()
        j,second = lines.pop(0)
        if not (m:=re.fullmatch(rf"(?:sebanyak )?({_NUM}) di antaranya (.+)",second)):
            return None
        sub,condition = m.groups()
    elif head or reverse:
        j=i
        if head:
            total,noun,process,sub,condition = head.groups()
        else:
            sub,total,noun,condition = reverse.groups()
            process = None
    else:
        return None
    if not lines:
        return None
    if m := re.fullmatch(rf"(?:ditanami|menghasilkan) ({_OBJECT})",condition):
        short = noun+" "+m[1]
    elif m := re.fullmatch(rf"(lolos|lulus) ({_OBJECT})",condition):
        short = noun+" yang "+m[1]
    else:
        return None
    facts_by_role["cohort",noun,total,process] = (i,)
    facts_by_role["subset",noun,total,sub,condition] = tuple(sorted({i,j}))
    k,tail = lines.pop()
    name = re.escape(short)
    a = re.fullmatch(rf"dari {sub} {name} (?:itu|tersebut), ({_NUM}) (.+)",tail)
    b = re.fullmatch(rf"(?:sebanyak )?({_NUM}) dari {sub} {name} (.+)",tail)
    c = re.fullmatch(rf"({_NUM}) (?:di antara {name} (?:itu|tersebut)|di antaranya) (.+)",tail)
    if not (m:=(a or b or c)):
        return None
    n,pred = m.groups()
    if not 0<int(n)<=int(sub)<=int(total):
        return None
    if mode:=re.fullmatch(rf"(mengikuti|menjalani) ({_OBJECT}) yang dilakukan secara (daring|luring)",pred):
        facts_by_role["mode", mode[2],mode[3]] = (k,)
        pred = mode[1]+" "+mode[2]
    if lines:
        if len(lines) != 1 or (c and "di antaranya" in tail):
            return None
        l,extra = lines[0]
        m = re.fullmatch(rf"({_OBJECT}) dilakukan secara (daring|luring)",extra)
        if not m or not pred.endswith(" "+m[1]) or any(key[0]=="mode" for key in facts_by_role):
            return None
        facts_by_role["mode",m[1],m[2]] = (l,)
    if not re.fullmatch(rf"(?:memiliki|mengikuti|menjalani|menggunakan|memilih|membawa) {_OBJECT}",pred):
        return None
    facts_by_role["outcome",sub,short,n,pred] = tuple(sorted({i,j,k}))
    return facts_by_role


def _restricted_sample(text):
    """Bind a restricted sampling interval to the denominator, not to the numerator."""
    s = _parts(text)
    action = r"(tiba|berangkat|melintas|masuk)"
    interval = rf"((?:sebelum|setelah) {_OBJECT})"
    if len(s) == 3:
        a = re.fullmatch(rf"(?:sebanyak )?({_NUM}) ({_OBJECT}) {action} {interval}",s[0])
        if not a or s[2] != f"hanya {a[2]} yang {a[3]} {a[4]} yang dihitung":
            return None
        total,noun,verb,when = a.groups()
        b = re.fullmatch(rf"(?:sebanyak )?({_NUM}) dari {total} {noun} (?:itu|tersebut) (.+)",s[1])
    elif len(s) == 2:
        a = re.fullmatch(rf"(?:hitungan|penghitungan) ini terbatas pada ({_OBJECT}) yang {action} {interval}",s[0])
        if not a or not (z:=re.fullmatch(rf"jumlahnya ({_NUM}) dan (.+)",s[1])):
            return None
        total = z[1]
        noun,verb,when = a.groups()
        b = re.fullmatch(rf"({_NUM}) di antaranya (.+)",z[2])
    else:
        return None
    if not b or not 0<int(b[1])<=int(total) or not re.fullmatch(rf"(?:membawa|mengangkut|memiliki) {_OBJECT}",b[2]):
        return None
    outcome = b[2]
    if noun in {"gerobak","truk","kapal","perahu","mobil","kereta","bus"}:
        outcome = re.sub("^mengangkut ","membawa ",outcome)
    return {("restricted",noun,verb,when,total,b[1],outcome):tuple(range(1,len(s)+1))}


def _survey_delta(text):
    """A change in percentage points follows from the two percentages, never from a relative percent."""
    s = _parts(text)
    if len(s)==2:
        p = re.fullmatch(rf"pada (survei|jajak pendapat) (awal|pertama), (\d{{1,3}})% responden memilih ({_OBJECT})",s[0])
        if not p:
            return None
        study,when,x,topic = p.groups()
        tail = re.fullmatch(rf"{study} (susulan|lanjutan|kedua) mencatat (\d{{1,3}})% untuk {topic.split()[0]} yang sama",s[1])
        if not tail:
            return None
        end,y = tail.groups()
    elif len(s)==1:
        v = re.fullmatch(rf"pilihan responden atas ({_OBJECT}) (naik|turun) (\d{{1,3}}) poin persentase, "
                         rf"dari (\d{{1,3}})% pada (survei|jajak pendapat) (awal|pertama) ke (\d{{1,3}})% pada "
                         rf"\5 (susulan|lanjutan|kedua)",s[0])
        if not v:
            return None
        topic,op,d,x,study,when,y,end = v.groups()
        if not int(d) or int(y)-int(x) != (1 if op=="naik" else -1)*int(d):
            return None
    else:
        return None
    if max(int(x),int(y)) <= 100:
        return {("points",study,topic,when,x,end,y):tuple(range(1,len(s)+1))}


def _minutes(clock):
    h,m=map(int,clock.split("."))
    return h*60 + m


def _ticket_time(text):
    """Do not accept a rollover to a different date without the date itself."""
    s=_parts(text)
    clock=r"((?:[01]\d|2[0-3])\.[0-5]\d)"
    fractions={"seperempat jam":15,"setengah jam":30,"satu jam":60}
    if len(s)==2:
        start = re.fullmatch(rf"({_OBJECT}) berangkat pukul {clock}",s[0])
        if not start:
            return None
        vehicle,t = start.groups()
        sale = re.fullmatch(rf"penjualan ({_OBJECT}) berakhir (seperempat jam|setengah jam|satu jam|{_NUM} menit) "
                            rf"(sebelum|setelah) keberangkatan {vehicle}",s[1])
        if not sale:
            return None
        item,interval,relation=sale.groups()
        gap=fractions[interval] if interval in fractions else int(interval.split()[0])
        explicit=None
    elif len(s)==1:
        z = re.fullmatch(rf"({_OBJECT}) berhenti dijual pukul {clock}, (?:yakni|yaitu) ({_NUM}) menit "
                         rf"(sebelum|setelah) ({_OBJECT}) berangkat pukul {clock}",s[0])
        if not z:
            return None
        item,explicit,interval,relation,vehicle,t = z.groups()
        gap = int(interval)
    else:
        return None
    cutoff = _minutes(t) + (-gap if relation=="sebelum" else gap)
    if 0<=cutoff<1440 and (explicit is None or _minutes(explicit)==cutoff):
        return {("event",vehicle,t,item,cutoff):tuple(range(1,len(s)+1))}


def _timed_actions(text):
    """Keep before/after and already/ongoing tied to the event they modify."""
    out = {}
    for i,line in enumerate(_parts(text),1):
        period=r"(sebelum|setelah|sesudah)"
        mark=rf"({_OBJECT} (?:pertama|kedua|ketiga|keempat|terakhir))"
        states = r"(menyala|padam|terbuka|tertutup|berbunyi)"
        on = re.fullmatch(rf"({_OBJECT}) (sudah|belum) {states} saat {mark} berbunyi",line)
        start = re.fullmatch(rf"(?:ketika|saat) {mark} berbunyi, ({_OBJECT}) (sudah|belum) {states}",line)
        act = re.fullmatch(rf"({_OBJECT}) (dibuka|ditutup) {period} (?:bunyi )?{mark}",line)
        nom = re.fullmatch(rf"(pembukaan|penutupan) ({_OBJECT}) (?:baru )?terjadi {period} bunyi {mark}",line)
        if on or start:
            key = ("state",*(on.groups() if on else start.group(2,3,4,1)))
        elif act or nom:
            obj,op,rel,event = act.groups() if act else nom.group(2,1,3,4)
            key = ("time",obj,{"pembukaan":"dibuka","penutupan":"ditutup"}.get(op,op),
                   "setelah" if rel=="sesudah" else rel,event)
        else:
            return None
        if not _one(out,key,i):
            return None
    return out


def _repeated(text):
    """Separate a twice-performed observation from an independent periodic measurement."""
    items = list(enumerate(_parts(text),1))
    out, core={},[]
    for i,line in items:
        if m:=re.fullmatch(rf"({_OBJECT}) (dihitung|diukur|dicatat|diperiksa) (?:tiap|setiap) (hari|pekan|bulan|tahun)",line):
            if not _one(out,("periodic",*m.groups()),i):
                return None
        else:
            core.append((i,line))
    if len(core)==3:
        a=re.fullmatch(rf"({_PERSON}) ({_ACT}) ({_OBJECT}) dua kali",core[0][1])
        if not a:
            return None
        who,verb,obj = a.groups()
        noun = next(n for v,_,n in _VERBS if v==verb)
        b=re.fullmatch(rf"{noun} pertama berlangsung sebelum ({_OBJECT})",core[1][1])
        if not b or core[2][1] not in [f"{noun} kedua berlangsung {w} {b[1]}" for w in ("setelah","sesudah")]:
            return None
        event=b[1]
        indices=tuple(i for i,_ in core)
    elif len(core)==1:
        a=re.fullmatch(rf"({_NOM}) ({_OBJECT}) oleh ({_PERSON}) berlangsung dua kali, "
                       rf"sebelum dan (?:sesudah|setelah) ({_OBJECT})",core[0][1])
        if not a:
            return None
        noun,obj,who,event = a.groups()
        indices=(core[0][0],)
    else:
        return None
    out["twice",who,noun,obj,event,"before","after"]=indices
    return out


def _repeat_population(text):
    """All participants before an operation and only one subgroup repeating it afterwards."""
    event_forms={"pembakaran":"dibakar","pengeringan":"dikeringkan","pencucian":"dicuci",
                 "pengemasan":"dikemas","pemanasan":"dipanaskan","pendinginan":"didinginkan"}
    s = _parts(text)
    if len(s)==2:
        m=re.fullmatch(rf"(?:semua|seluruh) ({_PERSON}) ({_ACT}) ({_OBJECT}) sebelum ({_WORD})",s[0])
        if not m or m[4] not in event_forms:
            return None
        population,op,obj,event = m.groups()
        detail=re.fullmatch(rf"(?:setelah|sesudah) {event}, hanya {population} ({_WORD}) yang kembali {op}nya",s[1])
        if not detail:
            return None
        subgroup=detail[1]
        nominal=next(n for v,_,n in _VERBS if v==op)
        change=event_forms[event]
    elif len(s)==1:
        m=re.fullmatch(rf"({_NOM}) ({_OBJECT}) sebelum ({_WORD}) dilakukan (?:oleh )?(?:semua|seluruh) ({_PERSON}), "
                       rf"sedangkan (?:setelah|sesudah) \3 hanya \4 ({_WORD}) yang mengulangi \1",s[0])
        if not m or m[3] not in event_forms.values():
            return None
        nominal,obj,change,population,subgroup=m.groups()
    else:
        return None
    return {("repeat",population,nominal,obj,change,subgroup):tuple(range(1,len(s)+1))}


def _pending(text):
    s=_parts(text)
    if len(s)==2:
        ongoing=re.fullmatch(rf"({_OBJECT}) masih berlangsung",s[0])
        proposition=re.fullmatch(rf"({_OBJECT}) belum terbukti ({_OBJECT})",s[1])
        if ongoing and proposition:
            return {("unproven",ongoing[1],*proposition.groups()):(1,2)}
    if len(s)==1:
        if m:=re.fullmatch(rf"selama ({_OBJECT}) yang masih berlangsung ini, kemampuan ({_OBJECT}) "
                           rf"untuk ({_OBJECT}) belum terbukti",s[0]):
            return {("unproven", *m.groups()):(1,)}


def _delegated(text):
    """Require explicit delegator, agent, object and restricted observer action."""
    s=_parts(text)
    if len(s)!=2:
        return None
    a=re.fullmatch(rf"({_PERSON}) menugaskan ({_PERSON}) untuk ({_ACT}) ({_PERSON})",s[0])
    b=re.fullmatch(rf"atas penugasan ({_PERSON}), ({_PERSON})lah yang ({_PASS}) (?:oleh )?({_PERSON})",s[0])
    if not (a or b):
        return None
    owner,agent,task,target=a.groups() if a else b.group(1,4,3,2)
    task=_TERMS[task]
    noun=next(n for v,_,n in _VERBS if v==task)
    active=re.fullmatch(rf"({_PERSON}) hanya mencatat hasil {noun}",s[1])
    limited=re.fullmatch(rf"peran ({_PERSON}) terbatas pada pencatatan hasil(?: {noun})?",s[1])
    if not (active or limited):
        return None
    observer=(active or limited)[1]
    if len({owner,agent,target,observer})==4:
        return {("delegate",owner,agent,task,target):(1,),("only_records",observer,noun):(1,2)}


def _transport(text):
    """Trace an object with two linked transfers; an unrelated recorder stays separate."""
    s=_parts(text)
    person = r"([A-Z][a-z]{2,20})"
    if len(s)==3:
        a=re.fullmatch(rf"([a-z]{{3,20}}) menitipkan ({_WORD}) ({_OBJECT}) kepada {person}",s[0])
        if not a:
            return None
        source,head,material,via=a.groups()
        b=re.fullmatch(rf"([a-z]{{3,20}}) mencatat (warna|panjang|lebar|berat) {material}",s[1])
        c=re.fullmatch(rf"([a-z]{{3,20}}) menerima {head} (?:itu|tersebut) dari {via}",s[2])
        if not b or not c:
            return None
        recorder,measure=b.groups()
        recipient=c[1]
        path,obs=(1,3),(2,)
    elif len(s)==2:
        a=re.fullmatch(rf"({_WORD}) ({_OBJECT}) titipan {person} sampai ke {person} (?:lewat|melalui) {person}",s[0])
        b=re.fullmatch(rf"(warna|panjang|lebar|berat)nya dicatat (?:oleh )?{person}",s[1])
        if not a or not b:
            return None
        head,material,source,recipient,via=a.groups()
        measure,recorder=b.groups()
        path,obs=(1,),(1,2)
    else:
        return None
    actors=tuple(v.casefold() for v in (source,recipient,via,recorder))
    if len(set(actors))==4:
        return {("transfer",head,material,*actors[:3]):path, ("records",actors[3],measure,material):obs}


def _explicit_mapping(a,b):
    """An existing dedicated matcher binds both the error and the clear field."""
    if alignment(a,b)=="error_scope":
        return Mapping("error_scope",(Link(("inspection",),tuple(range(1,1+len(_parts(a)))),
                                         tuple(range(1,1+len(_parts(b))))),))


def match(a,b):
    if not a.strip() or not b.strip() or a.strip()==b.strip() or max(len(a),len(b))>850:
        return None
    x,y=facts(a),facts(b)
    if x["citations"]!=y["citations"] or any(n>1 for n in x["citations"].values()):
        return None
    if x==y and (known:=_explicit_mapping(a,b)):
        return known
    parsers=[_denominator,_subset,_restricted_sample,_survey_delta,_ticket_time]
    if x==y:
        parsers.extend([_coordinated,_timed_actions,_repeated,_repeat_population,_pending,_delegated,_transport])
    for f in parsers:
        left=f(a)
        if not left or len(left)>12:
            continue
        right=f(b)
        if not right or left.keys()!=right.keys():
            continue
        if any(set().union(*side.values())!=set(range(1,len(_parts(t))+1)) for side,t in ((left,a),(right,b))):
            continue
        return Mapping(f.__name__.lstrip("_"),tuple(Link(k,left[k],right[k]) for k in left),
                       f in (_survey_delta,_ticket_time))
    return None
