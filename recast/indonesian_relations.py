"""Experimental, sentence-indexed facts for Indonesian P2 after the routed trial.

Each reader analyses exactly one side and consumes the entire text. Equality
requires unique, identical keys and full sentence coverage. The model must
still support both directions. A failed parse is never permission to pass.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass
import re

from .evaluation import CITATION, facts
from .indonesian_projection import _parts
from .indonesian_voice import _FORMS, _clause, _phrase, marker, references


@dataclass(frozen=True)
class Claim:
    key: tuple
    anchors: tuple[int, ...]
    context: tuple[int, ...] = ()

    @property
    def sentences(self):
        return set(self.anchors) | set(self.context)


@dataclass(frozen=True)
class Match:
    family: str
    left: tuple[Claim, ...]
    right: tuple[Claim, ...]

    def trace(self):
        return asdict(self)


# Extend the lexicon only with explicit counterpart forms. Blind deletion
# of Indonesian prefixes confuses examples such as mengukur and mengukur ulang.
_ACTIONS = [*_FORMS,
    ("menolak","ditolak","penolakan"), ("menyewa","disewa","penyewaan"),
    ("menyalakan","dinyalakan","penyalaan"), ("mematikan","dimatikan","pematian"),
    ("menerangi","diterangi","penerangan"), ("menandai ulang","ditandai ulang","penandaan ulang"),
    ("menyetujui","disetujui","persetujuan"), ("menghentikan","dihentikan","penghentian"),
    ("meminjam","dipinjam","peminjaman"), ("menjaga","dijaga","penjagaan"),
    ("mengecek ulang","dicek ulang","pengecekan ulang"), ("menyaring","disaring","penyaringan"),
    ("menghargai","dihargai","penghargaan"), ("menjual","dijual","penjualan"),
    ("mengumumkan","diumumkan","pengumuman"), ("menerima kembali","diterima kembali","penerimaan kembali"),
    ("mewarnai ulang","diwarnai ulang","pewarnaan ulang"), ("meminjamkan","dipinjamkan","peminjaman kepada"),
    ("mengembalikan","dikembalikan","pengembalian"), ("memelihara","dipelihara","pemeliharaan"),
    ("menukarkan","ditukarkan","penukaran"), ("merakit","dirakit","perakitan"),
    ("menjilid","dijilid","penjilidan"), ("menjemur","dijemur","penjemuran"),
    ("membilas","dibilas","pembilasan"), ("membeli","dibeli","pembelian"),
    ("mengantar","diantar","pengantaran"), ("mengubah","diubah","pengubahan"),
    ("menghapus","dihapus","penghapusan"), ("menambahkan","ditambahkan","penambahan"),
    ("menyisipkan","disisipkan","penyisipan"), ("mengizinkan","diizinkan","pemberian izin"),
    ("menunjukkan","ditunjukkan","penunjukan bukti"), ("menerangkan","diterangkan","pemberian keterangan"),
]
_BASE = {word:a for a,b,noun in _ACTIONS for word in (a,b)}
_NOMINAL = {word:noun for word,_,noun in _ACTIONS}
_ACT, _PAS, _NOM = ("|".join(map(re.escape,sorted(set(v),key=lambda s:(-len(s),s))))
                    for v in zip(*_ACTIONS))
_N = r"[A-Za-z-]+(?: [A-Za-z-]+){0,4}?"
_NUM = r"[1-9][0-9]{0,7}"
_MODAL = r"((?:(?:tidak pernah|belum pernah|tidak dapat|tidak|belum|dapat|akan|harus|wajib|telah|sudah|pernah) )?)"
_NOT_NOUN = re.compile(rf"\b(?:{_ACT}|{_PAS}|tak|pun|seorang|tetapi|satu pun|tetap|lalu|kemudian|"
                       r"telah|sudah|setelahnya|dilarang|tiap|semula|semata|bisa|seharusnya|ketika|lainnya)\b")


def _noun(*values):
    return all(re.fullmatch(_N,v) and _phrase(v) and not _NOT_NOUN.search(v) for v in values)


def _refs(text):
    match = CITATION.search(text)
    if match:
        if match.end() != len(text):
            return None,None
        return text[:match.start()].rstrip(),(marker(match[0]),)
    return text,()


def _finding(line):
    work = rf"((?:studi|laporan|kajian|survei|penelitian|analisis|pengamatan|audit|tinjauan) {_N})"
    direct = re.fullmatch(rf"{work} (menemukan|melaporkan) ({_N})",line)
    stated = re.fullmatch(rf"({_N}) (merupakan temuan|adalah temuan|terungkap dalam|dilaporkan dalam) {work}",line)
    if not (direct or stated):
        return None
    owner,verb,obj = direct.groups() if direct else stated.group(3,2,1)
    if _noun(owner,obj):
        return ("study",owner,"report" if verb in ("melaporkan","dilaporkan dalam") else "finding",obj)


def _action(line,previous):
    """Bind scope to the agent. Resolve pronouns only in an adjacent quantified clause."""
    obj = who = action = mode = None
    scope = ""
    negative = re.fullmatch(rf"(?:tidak ada ({_N}) yang|(?:tidak|tak) (?:satu|seorang) pun ({_N})) ({_ACT}) ({_N})",line)
    passive_none = re.fullmatch(rf"({_N}) tidak ({_PAS}) (?:oleh )?seorang ({_N}) pun",line)
    pronoun = re.fullmatch(rf"(?:tidak|tak) (?:satu|seorang) pun dari mereka ({_ACT}) ({_N})",line)
    all_active = re.fullmatch(rf"(?:setiap|seluruh|semua) ({_N}) ({_ACT}) ({_N})",line)
    all_passive = re.fullmatch(rf"({_N}) ({_PAS}) (?:oleh )?(?:setiap|seluruh|semua) ({_N})",line)
    if negative or passive_none or pronoun:
        if pronoun:
            if not previous or previous[0]!="event" or previous[1]!="all":
                return None
            who,action,obj = previous[2],pronoun[1],pronoun[2]
        elif negative:
            who,action,obj = negative[1] or negative[2],negative[3],negative[4]
        else:
            who,action,obj = passive_none.group(3,2,1)
        scope="none"
    elif all_active or all_passive:
        who,action,obj = all_active.groups() if all_active else all_passive.group(3,2,1)
        scope="all"
    else:
        if fragment:=_clause(line,1):
            event = fragment.event
            return ("event","",event.actor,event.predicate,event.patient,event.modality,event.recipient,event.context)
        prefix = re.fullmatch(rf"((?:pada|sebelum|setelah|sesudah|di) {_N}), (.+)",line)
        suffix = re.fullmatch(rf"(.+?) ((?:pada|sebelum|setelah|sesudah|di) {_N})",line)
        context=()
        if prefix or suffix:
            detail,line = prefix.groups() if prefix else suffix.group(2,1)
            if not _noun(detail.split(" ",1)[1]):
                return None
            context=(detail.replace("sesudah ","setelah "),)
        active = re.fullmatch(rf"({_N}) {_MODAL}({_ACT}) ({_N})",line)
        passive = re.fullmatch(rf"({_N}) {_MODAL}({_PAS}) (?:oleh )?({_N})",line)
        if not (active or passive):
            return None
        who,mode,action,obj = active.groups() if active else passive.group(4,2,3,1)
    if _noun(who,obj) and who!=obj:
        return ("event",scope,who,_BASE[action],obj,(mode or "").strip().replace("sudah","telah"),
                (),() if scope else context)


def _events(lines):
    out=[]
    for i,line in enumerate(lines,1):
        parts = re.split(r", (?:sedangkan|tetapi|sementara) |; | dan | serta ",line)
        previous=None
        cited=None
        for part in parts:
            clause,ref = _refs(part)
            if not clause or (cited is not None and cited!=bool(ref)):
                return
            cited=bool(ref)
            key = (_finding(clause) if ref else None) or _action(clause,previous)
            if not key:
                return
            out.append(Claim((*key,ref),(i,)))
            previous=key
    return out


def _cohorts(lines):
    """Base population, selection, and optional nested result with a named setting."""
    observe = ("diperiksa|diteliti|dipetakan|diamati|diukur|didata|dihitung|dinilai|"
               "dianalisis|ditimbang|disurvei|dipotret|dipantau|diwawancarai|disortir")
    seq = [(i,c) for i,line in enumerate(lines,1) for c in re.split(r" dan (?=[1-9]\d* )",line)]
    if not 1<=len(seq)<=4:
        return
    i,start=seq.pop(0)
    base = re.fullmatch(rf"(?:(?:sebanyak|ada) )?({_NUM}) ({_N}) ({observe})",start)
    front = re.fullmatch(rf"dari ({_NUM}) ({_N})(?: yang ({observe}))?, (?:sebanyak )?({_NUM}) (.+)",start)
    inline = re.fullmatch(rf"(?:sebanyak )?({_NUM}) dari ({_NUM}) ({_N}) ((?:lolos|lulus) {_N})",start)
    j=i
    if base and seq:
        total,pop,observation=base.groups()
        j,part=seq.pop(0)
        m=re.fullmatch(rf"(?:(?:sebanyak|ada) )?({_NUM}) di antaranya (.+)",part)
        if not m:
            return
        n,condition=m.groups()
    elif front:
        total,pop,observation,n,condition=front.groups()
    elif inline:
        n,total,pop,condition=inline.groups()
        observation=None
    else:
        return
    if (not _noun(pop) or int(total)<int(n) or not re.fullmatch(r"(?:tidak |belum )?(?:ber|me|ter|di|lolos|lulus)[a-z-]*(?: [a-z-]+){0,5}",condition)
            or re.search(r"\b(?:lainnya|tersebut|itu|setelah|saat|dan|atau|dari|sebanyak|yang)\b",condition)):
        return
    base_key=("population",total,pop,observation)
    subset_key=("selection",base_key,n,condition)
    out=[Claim(base_key,(i,)),Claim(subset_key,(j,),() if i==j else (i,))]
    if not seq:
        return out
    labels={pop+" yang "+condition}
    if m:=re.fullmatch(rf"(lulus|lolos) ({_N})",condition):
        labels.add(pop+" yang "+m[1])
    elif m:=re.fullmatch(rf"(?:ditanami|menghasilkan|memuat|berisi) ({_N})",condition):
        labels.add(pop+" "+m[1])
        # A species qualifier may be restated without its generic classifier.
        for head in ("ikan","tanaman","pohon","bunga","buah","burung","sayur"):
            if m[1].startswith(head+" "):
                labels.add(pop+" "+m[1][len(head)+1:])
    else:
        return
    label="(?:"+"|".join(map(re.escape,sorted(labels)))+")"
    k,tail=seq.pop()
    named = re.fullmatch(rf"dari {n} {label} (?:itu|tersebut), (?:sebanyak )?({_NUM}) (.+)",tail)
    repeated = re.fullmatch(rf"(?:sebanyak )?({_NUM}) dari {n} {label}(?: itu| tersebut)? (.+)",tail)
    implied = re.fullmatch(rf"({_NUM}) (?:di antara {label} (?:itu|tersebut)|di antaranya) (.+)",tail)
    child = named or repeated or implied
    if not child or (implied and seq) or int(child[1])>int(n):
        return
    hits,statement=child.groups()
    where=rf"(diselenggarakan|diadakan|dilakukan|digelar|berlangsung) (di {_N}|secara daring|secara luring)"
    predicate=rf"(mengikuti|menjalani|masuk|menghadiri|memilih|membawa|menggunakan|memiliki|menerima|menyelesaikan) ({_N})"
    m=re.fullmatch(rf"{predicate}(?: yang {where})?",statement)
    if not m or not _noun(m[2]):
        return
    op,item,action,setting=m.groups()
    at=k
    if seq:
        at,detail=seq.pop()
        if action or seq or not (z:=re.fullmatch(rf"{re.escape(item)} {where}",detail)):
            return
        action,setting=z.groups()
    if setting:
        out.append(Claim(("setting",item,action,setting),(at,)))
    out.append(Claim(("outcome",subset_key,hits,op,item),(k,),tuple(sorted({i,j}-{k}))))
    return out


def _bound_window(lines):
    """The selection rule, population size and contents all remain explicit."""
    when=rf"(sebelum|setelah|sesudah) ({_N})"
    event=rf"({_N}) yang (tiba|masuk|berangkat|melintas) {when}"
    actions={"diperiksa":"pemeriksaan","dihitung":"penghitungan","dicatat":"pencatatan",
             "didata":"pendataan","ditimbang":"penimbangan","dianalisis":"analisis"}
    if len(lines)==3:
        restriction=re.fullmatch(rf"hanya {event} yang ({'|'.join(actions)})",lines[0])
        count=re.fullmatch(rf"(?:ada|sebanyak) ({_NUM}) {event}",lines[1])
        if not restriction or not count or restriction.groups()[:4]!=count.groups()[1:]:
            return
        item,verb,order,stop,act=restriction.groups()
        op=actions[act]
        total=count[1]
        data=re.fullmatch(rf"(?:sebanyak )?({_NUM}) dari {total} {item} (?:itu|tersebut) (memuat|berisi) ({_N})",lines[2])
        if not data:
            return
        n,obj=data.group(1,3)
        idx=2
    elif len(lines)==2:
        restriction=re.fullmatch(rf"({'|'.join(actions.values())}) terbatas pada ({_NUM}) {event}",lines[0])
        data=re.fullmatch(rf"({_N}) terdapat dalam ({_NUM}) di antaranya",lines[1])
        if not restriction or not data:
            return
        op,total,item,verb,order,stop=restriction.groups()
        obj,n=data.groups()
        idx=1
    else:
        return
    if int(n)>int(total) or not _noun(item,obj,stop):
        return
    for nominal,verbal in (("penutupan","tutup"),("pembukaan","buka")):
        if stop.startswith(nominal+" "):
            stop=stop[len(nominal)+1:]+" "+verbal
    window=("window",item,verb,"setelah" if order=="sesudah" else order,stop,op)
    return [Claim(window,(1,)),Claim(("total",window,total),(idx,)),
            Claim(("contains",window,total,n,obj),(idx+1,),tuple(range(1,idx+1)))]


def _points(lines):
    study=r"(survei|jajak pendapat|pengukuran)"
    first=r"(awal|pertama)"
    last=r"(kedua|lanjutan|susulan|akhir)"
    pct=r"([1-9]?\d|100)%"
    if len(lines)==2:
        m=re.fullmatch(rf"pada {study} {first}, {pct} ({_N}) (memilih|menggunakan|menyetujui) ({_N})",lines[0])
        if not m:
            return
        method,x,before,who,action,obj=m.groups()
        z=re.fullmatch(rf"{method} {last} mencatat {pct} untuk ({_N}) yang sama",lines[1])
        if not z or z[3] not in (obj,obj.split()[0],_NOMINAL[action],{"memilih":"pilihan","menggunakan":"penggunaan","menyetujui":"persetujuan"}[action]):
            return
        y,after=z.group(1,2)
    elif len(lines)==1:
        m=re.fullmatch(rf"(?:proporsi|persentase) ({_N}) yang (memilih|menggunakan|menyetujui) ({_N}) "
                       rf"(naik|turun|meningkat|menurun) ({_NUM}) poin persentase, dari {pct} pada {study} {first} "
                       rf"(?:ke|menjadi) {pct} pada \7 {last}",lines[0])
        if not m:
            return
        who,action,obj,op,delta,before,method,x,after,y=m.groups()
        if int(after)-int(before)!=int(delta)*(1 if op in ("naik","meningkat") else -1):
            return
    else:
        return
    if _noun(who,obj):
        return [Claim(("points",method,who,action,obj,x,before,y,after),tuple(range(1,len(lines)+1)))]


def _minutes(value):
    if value.isdigit():
        return int(value)
    digits=("nol","satu","dua","tiga","empat","lima","enam","tujuh","delapan","sembilan")
    if value in digits:
        return digits.index(value)
    if value in ("sepuluh","sebelas"):
        return 10 if value=="sepuluh" else 11
    if value.endswith(" belas") and value[:-6] in digits[2:]:
        return 10+digits.index(value[:-6])
    if " puluh" in value:
        n,_,tail=value.partition(" puluh")
        if n in digits[2:] and (not tail or tail.strip() in digits[1:]):
            return digits.index(n)*10+(digits.index(tail.strip()) if tail else 0)


def _clock(lines):
    stamp=r"((?:[01]\d|2[0-3])\.[0-5]\d)"
    events={"tutup":"ditutup","buka":"dibuka"}
    if len(lines)==2:
        base=re.fullmatch(rf"({_N}) (berangkat|tiba) pukul {stamp}",lines[0])
        if not base:
            return
        vehicle,verb,time=base.groups()
        noun="keberangkatan" if verb=="berangkat" else "kedatangan"
        link=re.fullmatch(rf"({_N}) (tutup|buka|dibuka|ditutup) ({_N}|\d{{1,2}}) menit "
                          rf"(sebelum|setelah|sesudah) {noun} {vehicle}",lines[1])
        if not link:
            return
        place,act,amount,order=link.groups()
        end=None
    elif len(lines)==1:
        link=re.fullmatch(rf"(?:tepat )?(\d{{1,2}}) menit (sebelum|setelah|sesudah) ({_N}) (berangkat|tiba) "
                          rf"pukul {stamp}, (?:yakni|yaitu) pukul {stamp}, ({_N}) (tutup|buka|dibuka|ditutup)",lines[0])
        if not link:
            return
        amount,order,vehicle,verb,time,end,place,act=link.groups()
    else:
        return
    gap=_minutes(amount)
    if not gap or not _noun(place,vehicle):
        return
    def minutes(t):
        h,m=t.split(".")
        return int(h)*60+int(m)
    offset=(-1 if order=="sebelum" else 1)*gap
    target=minutes(time)+offset
    if 0<=target<1440 and (end is None or minutes(end)==target):
        return [Claim(("time",vehicle,verb,time,place,events.get(act,act),offset),tuple(range(1,len(lines)+1)))]


def _repetition(lines):
    """Resolve explicit before/after sequence alongside unrelated periodic facts."""
    out=[]
    main=[]
    for i,line in enumerate(lines,1):
        periodic=re.fullmatch(rf"({_N}) ({_PAS}) (?:tiap|setiap) (menit|jam|hari|pekan|minggu|bulan|tahun)",line)
        if not periodic:
            main.append((i,line))
        elif _noun(periodic[1]):
            out.append(Claim(("periodic",*periodic.groups()),(i,)))
        else:
            return
    if len(main)==3:
        a=re.fullmatch(rf"({_N}) ({_ACT}) ({_N}) dua kali",main[0][1])
        if not a:
            return
        who,verb,obj=a.groups()
        task=_NOMINAL[verb]
        m=re.fullmatch(rf"{task} pertama berlangsung sebelum ({_N})",main[1][1])
        if not m or not re.fullmatch(rf"{task} kedua berlangsung (?:setelah|sesudah) {m[1]}",main[2][1]):
            return
        event=m[1]
    elif len(main)==1:
        a=re.fullmatch(rf"({_NOM}) ({_N}) oleh ({_N}) berlangsung dua kali, sebelum dan (?:sesudah|setelah) ({_N})",main[0][1])
        if not a:
            return
        task,obj,who,event=a.groups()
    else:
        return
    if _noun(who,obj,event):
        out.append(Claim(("twice",who,task,obj,event),tuple(i for i,_ in main)))
        return out


def _repeat_scope(lines):
    labels={"pengiriman":"barang dikirim","pengangkutan":"barang diangkut",
            "penyerahan":"barang diserahkan","pengemasan":"barang dikemas",
            "pengeringan":"dikeringkan","penyimpanan":"barang disimpan",
            "pemeriksaan":"diperiksa","pencucian":"dicuci","pembakaran":"dibakar"}
    if len(lines)==2:
        a=re.fullmatch(rf"(?:semua|seluruh) ({_N}) ({_ACT}) ({_N}) sebelum ({_N})",lines[0])
        if not a or a[4] not in labels:
            return
        who,verb,obj,event=a.groups()
        b=re.fullmatch(rf"(?:setelah|sesudah) {event}, hanya {who} ({_N}) yang kembali {verb}nya",lines[1])
        if not b:
            return
        task=_NOMINAL[verb]
        group=b[1]
        when=labels[event]
    elif len(lines)==1:
        a=re.fullmatch(rf"({_NOM}) ({_N}) sebelum ({_N}) dilakukan (?:oleh )?(?:semua|seluruh) ({_N}), "
                       rf"sedangkan (?:setelah|sesudah) \3 hanya \4 ({_N}) yang mengulangi \1",lines[0])
        if not a or a[3] not in labels.values():
            return
        task,obj,when,who,group=a.groups()
    else:
        return
    if _noun(who,obj,group):
        return [Claim(("twice_scope",who,group,task,obj,when),tuple(range(1,len(lines)+1)))]


def _delivery(lines):
    """Require exactly four distinct people and an unbroken two-step transfer."""
    person=r"([A-Za-z]{3,24})"
    if len(lines)==3:
        a=re.fullmatch(rf"{person} menitipkan ([a-z-]+) ({_N}) kepada {person}",lines[0])
        if not a:
            return
        sender,head,material,via=a.groups()
        last=re.fullmatch(rf"{person} menerima {head} (?:itu|tersebut) dari {via}",lines[2])
        if not last:
            return
        recipient=last[1]
        path=(1,3)
    elif len(lines)==2:
        a=re.fullmatch(rf"(?:lewat|melalui) {person}, ([a-z-]+) ({_N}) titipan {person} sampai ke {person}",lines[0])
        b=re.fullmatch(rf"([a-z-]+) ({_N}) titipan {person} sampai ke {person} (?:lewat|melalui) {person}",lines[0])
        if not (a or b):
            return
        via,head,material,sender,recipient = a.groups() if a else b.group(5,1,2,3,4)
        path=(1,)
    else:
        return
    if not _noun(head,material):
        return
    if not (record:=_clause(lines[1],2)):
        return
    event=record.event
    if event.modality or event.context or event.recipient or event.ref or not event.patient.endswith(" "+material):
        return
    names=tuple(s.casefold() for s in (sender,via,recipient,event.actor))
    if len(set(names))==4 and all(re.fullmatch("[a-z]{3,24}",n) and _noun(n) for n in names):
        return [Claim(("delivery",head,material,*names[:3]),path),
                Claim(("action",names[3],event.predicate,event.patient),(2,))]


def _delegation(lines):
    if len(lines)!=2:
        return
    active=re.fullmatch(rf"({_N}) menugaskan ({_N}) untuk ({_ACT}) ({_N})",lines[0])
    passive=re.fullmatch(rf"atas (?:tugas dari|penugasan) ({_N}), ({_N}) ({_PAS}) (?:oleh )?({_N})",lines[0])
    if not (active or passive):
        return
    boss,agent,task,target=active.groups() if active else passive.group(1,4,3,2)
    verb=_BASE[task]
    m=re.fullmatch(rf"({_N}) hanya ({_ACT}) ({_N})",lines[1])
    n=re.fullmatch(rf"(?:tugas|peran) ({_N}) (?:sebatas|terbatas pada) ({_ACT}) ({_N})",lines[1])
    if not (m or n):
        return
    observer,act,obj=(m or n).groups()
    if (obj not in (_NOMINAL[verb],"hasil "+_NOMINAL[verb]) or
            len({boss,agent,target,observer})!=4 or not _noun(boss,agent,target,observer)):
        return
    return [Claim(("assignment",boss,agent,verb,target),(1,)),Claim(("only",observer,act,obj),(2,),(1,))]


# Only these exhaustive numeric readers may explain a differing raw number inventory.
NUMERIC={"cohorts","bound_window","points","clock"}
_READERS=(_events,_cohorts,_bound_window,_points,_clock,_repetition,_repeat_scope,_delivery,_delegation)


def _unique(items,lines):
    return (items and len(items)<=12 and len({v.key for v in items})==len(items) and
            set().union(*(e.sentences for e in items))==set(range(1,len(lines)+1)))


def align(a,b):
    if not a.strip() or not b.strip() or max(len(a),len(b))>1000 or a.strip()==b.strip():
        return None
    refs=Counter(references(a))
    if refs!=Counter(references(b)) or any(v>1 for v in refs.values()):
        return None
    left,right=_parts(a),_parts(b)
    if max(len(left),len(right))>8 or any(len(s)>400 for s in left+right):
        return None
    equal=facts(a)==facts(b)
    for reader in _READERS:
        family=reader.__name__.lstrip("_")
        if (not equal and family not in NUMERIC) or (refs and reader is not _events):
            continue
        x=reader(left)
        if not _unique(x,left):
            continue
        y=reader(right)
        if _unique(y,right) and {e.key for e in x}=={e.key for e in y}:
            return Match(family,tuple(x),tuple(y))
    return None
