"""Closed Indonesian fact alignment for the P2 candidate.

Parse the texts independently. A match must account for every clause, exact
citation owner, status, modifier and argument. No similarity thresholds.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass
import re

from .evaluation import CITATION, facts
from .indonesian_claims import units
from .indonesian_quantities import (N, NP, NUM, RATIO, WORD, READERS, noun, quantity, ratio)
from .indonesian_relations import _ACTIONS, _action, _finding, _minutes
from .indonesian_voice import _atom, _lower, marker, references


@dataclass(frozen=True)
class Fact:
    key: tuple
    anchors: tuple[int, ...]
    start: int
    end: int
    citation: tuple = ()
    calculation: str = ""
    context: tuple[int,...] = ()

    @property
    def identity(self):
        return (self.key, self.citation)


@dataclass(frozen=True)
class Proof:
    family: str
    left: tuple[Fact,...]
    right: tuple[Fact,...]

    def trace(self):
        return asdict(self)


# The active and passive forms share a predicate. Distinct derivations
# such as mendengar and mendengarkan are intentionally separate.
FORMS = [*_ACTIONS,
    ("mendengarkan","didengarkan","kegiatan mendengarkan"),
    ("menyapa","disapa","sapaan"), ("menghubungi","dihubungi","kegiatan menghubungi"),
    ("membawa","dibawa","pembawaan"), ("mengirimkan","dikirimkan","pengiriman"),
    ("memperbarui","diperbarui","pembaruan"), ("menyaring","disaring","penyaringan"),
    ("membuka","dibuka","pembukaan"), ("menutup","ditutup","penutupan"),
    ("melibatkan","dilibatkan","pelibatan"), ("menanyai","ditanyai","kegiatan menanyai"),
    ("memanggil","dipanggil","pemanggilan"), ("mengonfirmasi","dikonfirmasi","konfirmasi"),
    ("menghentikan","dihentikan","penghentian"), ("mengirim ulang","dikirim ulang","pengiriman ulang"),
    ("mengelola","dikelola","pengelolaan"), ("mengawali","diawali","awal"),
    ("mendampingi","didampingi","pendampingan"), ("memandu","dipandu","pemanduan"),
    ("menguji","diuji","pengujian"), ("menulis ulang","ditulis ulang","penulisan ulang"),
    ("mengevaluasi","dievaluasi","evaluasi"), ("menyajikan","disajikan","penyajian"),
    ("menyiapkan","disiapkan","penyiapan"), ("mempersiapkan","dipersiapkan","persiapan"),
    ("mendistribusikan","didistribusikan","pendistribusian"),
    ("mengidentifikasi","diidentifikasi","identifikasi"),
    ("mengelompokkan","dikelompokkan","pengelompokan"),
    ("menugaskan","ditugaskan","penugasan"),
    ("menjadwalkan","dijadwalkan","penjadwalan"), ("mengawasi","diawasi","pengawasan"),
    ("menghubungkan","dihubungkan","penghubungan"),
    ("memperkenalkan","diperkenalkan","pengenalan"), ("mendata","didata","pendataan"),
    ("merujuk","dirujuk","perujukan"), ("meneruskan","diteruskan","penerusan"),
    ("menyambut","disambut","penyambutan"), ("memimpin","dipimpin","kepemimpinan"),
    ("menunjuk","ditunjuk","penunjukan"), ("menempatkan","ditempatkan","penempatan"),
    ("menetapkan","ditetapkan","penetapan"), ("mengantar","diantar","pengantaran"),
]
PRED = {v:a for a,p,_ in FORMS for v in (a,p)}
NOMINAL = {a:n for a,p,n in FORMS}
ACT, PAS = ("|".join(map(re.escape,sorted(set(v),key=lambda w:(-len(w),w))))
            for v in list(zip(*FORMS))[:2])
MODES = {
    "boleh":"permission","diizinkan":"permission","diperbolehkan":"permission",
    "wajib":"obligation","harus":"obligation","diwajibkan":"obligation",
    "tidak perlu":"optional","tidak wajib":"optional","tidak harus":"optional",
    "tidak boleh":"prohibited","dilarang":"prohibited","tidak diizinkan":"prohibited",
    "mungkin":"possible","belum":"not_yet","tidak":"negative","telah":"done","sudah":"done",
    "belum pernah":"never_yet","tidak pernah":"never","akan":"future","dapat":"ability",
    "belum dapat":"not_yet_able","tidak dapat":"unable",
}
MODE = "|".join(sorted(MODES,key=len,reverse=True))
VERB = re.compile(rf"\b(?:{ACT}|{PAS}|{MODE}|wajib|sebagai|oleh|kepada|dari|selama|juga|baru|"
                  r"jika|meskipun|lalu|setelahnya|agar|sejak|karena|tanpa|disertai|bersama)\b")
ACTIVE = re.compile(rf"({NP}) (?:(?:({MODE})) )?({ACT}) ({NP})(?: (kepada|dari|sebagai) ({NP}))?")
PASSIVE = re.compile(rf"({NP}) (?:(?:({MODE})) )?({PAS}) (?:oleh )?({NP})(?: (kepada|sebagai) ({NP}))?")
CONTEXT = rf"(?:pada|di|sebelum|setelah|sesudah|saat|selama|seusai) {NP}"
PREFIX = re.compile(rf"^({CONTEXT}), (.+)$")
SUFFIX = re.compile(rf"^(.+?) ({CONTEXT})$")
ADJ = {"seusai":"setelah","sesudah":"setelah"}
FREQUENCY = r"(?:tiap|setiap) (?:(%s) )?(menit|jam|hari|pekan|minggu|bulan|tahun)" % WORD
LINK = re.compile(r"\b(?:jika|apabila|bila|sehingga|karena|sebab|kecuali|namun jika|meskipun|walaupun|"
                  r"agar|asalkan|lalu|kemudian|selanjutnya|terakhir kali|sebelumnya|akibatnya)\b",re.I)


def _name(s):
    return noun(s) and not VERB.search(s) and not re.search(
        r"\b(?:juga|yang|oleh|untuk|di|ke|dari|pada|serta|setelahnya|per|masing-masing|[a-z]+nya)\b",s)


def _context(s):
    front,back=PREFIX.fullmatch(s),SUFFIX.fullmatch(s)
    if front or back:
        ctx,s=front.groups() if front else back.group(2,1)
        prep,obj=ctx.split(" ",1)
        if _name(obj):
            return s,(ADJ.get(prep,prep),obj)
        return s,None
    return s,()


def _event(s):
    body,context=_context(s)
    if context is None:
        return
    appointed=re.fullmatch(rf"({NP}) ditunjuk sebagai ({NP}) oleh ({NP})",body)
    if appointed:
        body=f"{appointed[1]} ditunjuk oleh {appointed[3]} sebagai {appointed[2]}"
    active, passive = ACTIVE.fullmatch(body), PASSIVE.fullmatch(body)
    if active or passive:
        actor,mode,verb,obj,prep,receiver = (active.groups() if active else passive.group(4,2,3,1,5,6))
        if not active and mode and MODES[mode] in ("permission","obligation","optional","prohibited"):
            return
        if not all(_name(t) for t in (actor,obj,receiver) if t) or actor==obj:
            return
        return ("action",_lower(actor),PRED[verb],_lower(obj),MODES.get(mode,""),
                prep,_lower(receiver) if receiver else "",context)
    if re.search(r"\b(?:boleh|diizinkan|diwajibkan|diperbolehkan|dilarang|ditugaskan)\b",s):
        return
    # Retain the previous independently parsed nominal/quantified events.
    old=_action(s,None)
    if old and old[0]=="event" and not old[1] and not old[5] and not old[6] and not old[7]:
        return ("action",old[2],old[3],old[4],"",None,"",())
    return old


def _status(s):
    # The request is asserted, not the performance of the requested event.
    m = re.fullmatch(rf"({NP}) (?:sudah |telah )?menyampaikan permintaan ({NP}) kepada ({NP})",s)
    if m and _name(m[1]) and _name(m[3]):
        pairs={(a, m[2][len(n)+1:]) for a,p,n in FORMS if m[2].startswith(n+" ")}
        if len(pairs)==1:
            op,obj=pairs.pop()
            if _name(obj):
                return ("order",_lower(m[1]),"ask",_lower(m[3]),op,obj)
    m = re.fullmatch(rf"(laporan|berkas|dokumen|paket) yang (?:diterima|masuk) (?:hanya berisi|sebatas|terbatas pada) ({NP})",s)
    if m and noun(m[2]):
        return ("incoming_only",m[1],m[2])
    a = re.fullmatch(rf"({NP}) (menugaskan|meminta) ({NP}) (?:untuk )?({ACT}) ({NP})",s)
    b = re.fullmatch(rf"({NP}) (?:mendapat|menerima) (tugas|permintaan) dari ({NP}) untuk ({ACT}) ({NP})",s)
    if a or b:
        boss,kind,agent,op,obj = a.groups() if a else b.group(3,2,1,4,5)
        if all(map(_name,(boss,agent,obj))) and boss!=agent:
            return ("order",_lower(boss),"assign" if kind in ("menugaskan","tugas") else "ask",
                    _lower(agent),op,obj)
    a = re.fullmatch(rf"({NP}) (belum|telah|sudah) (memulai|menyelesaikan) ({NP})",s)
    b = re.fullmatch(rf"({NP})(?: itu| tersebut)? (belum|telah|sudah) (dimulai|diselesaikan) oleh ({NP})",s)
    if a or b:
        actor,mode,op,item=a.groups() if a else b.group(4,2,3,1)
        if _name(actor) and _name(item):
            return ("stage",_lower(actor),MODES[mode],"start" if op in ("memulai","dimulai") else "finish",item)
    a = re.fullmatch(rf"pelaksanaan ({NP}) (belum|sudah|telah) dikonfirmasi",s)
    b = re.fullmatch(rf"(belum|sudah|telah) ada konfirmasi bahwa ({NP}) terlaksana",s)
    if a or b:
        event, mode = a.groups() if a else b.group(2,1)
        if noun(event):
            return ("confirmation",event,MODES[mode])
    m = re.fullmatch(rf"({NP}) (belum|tidak|telah|sudah) terbukti (.+)",s)
    if m and noun(m[1]) and not LINK.search(m[3]):
        return ("evidence",m[1],MODES[m[2]],m[3])
    a = re.fullmatch(rf"({NP}) (?:sudah|telah) (?:dipastikan|pasti)",s)
    if a and noun(a[1]):
        return ("certainty",a[1],"confirmed")
    m=re.fullmatch(rf"({NP}) (?:tidak|tak) (?:menguji|meneliti) apakah ({NP}) menyebabkan ({NP})",s)
    n=re.fullmatch(rf"apakah ({NP}) menyebabkan ({NP}) (?:tidak|tak) (?:diuji|diteliti) oleh ({NP})",s)
    if m or n:
        study,cause,result = m.groups() if m else n.group(3,1,2)
        if all(map(noun,(study,cause,result))):
            return ("causal_not_tested",study,cause,result)
    a = re.fullmatch(rf"({NP}) mungkin (diundur|ditunda|dibatalkan)",s)
    b = re.fullmatch(rf"(pengunduran|penundaan|pembatalan) ({NP}) masih berupa kemungkinan",s)
    if a or b:
        item,kind=a.groups() if a else b.group(2,1)
        if noun(item):
            return ("possibility",item,{"diundur":"pengunduran","ditunda":"penundaan",
                    "dibatalkan":"pembatalan"}.get(kind,kind))
    a = re.fullmatch(rf"({NP}) (tidak )?diperlukan untuk ({NP})",s)
    b = re.fullmatch(rf"untuk ({NP}), ({NP}) (tidak )?diperlukan",s)
    c = re.fullmatch(rf"({NP}) (tidak )?memerlukan ({NP})",s)
    if a or b or c:
        req,neg,activity=a.groups() if a else (b.group(2,3,1) if b else c.group(3,2,1))
        if noun(req) and noun(activity):
            return ("require",req,not neg,activity)
    a=re.fullmatch(rf"({NP}) (?:tidak|tak) (?:wajib|diharuskan)",s)
    if a and noun(a[1]):
        return ("optional",a[1])
    a=re.fullmatch(rf"(?:belum|tidak) semua ({NP}) menyediakan ({NP})",s)
    b=re.fullmatch(rf"({NP}) (belum|tidak) tersedia di semua ({NP})",s)
    if a or b:
        group,item=a.groups() if a else b.group(3,1)
        if _name(group) and _name(item):
            return ("not_all",s.split()[0] if a else b[2],group,item)


def _time(s):
    a=re.fullmatch(rf"({NP}) (berlangsung|dilakukan|dilaksanakan) (sebelum|setelah|sesudah|saat|selama) ({NP})",s)
    if a and noun(a[1]) and noun(a[4]):
        return ("timed",a[1],ADJ.get(a[3],a[3]),a[4])
    a=re.fullmatch(rf"({NP}) (dihentikan|dimulai|ditutup|dibuka) (selama|sesudah|setelah|sebelum|saat) ({NP})",s)
    b=re.fullmatch(rf"(selama|sesudah|setelah|sebelum|saat) ({NP}) yang (dihentikan|dimulai|ditutup|dibuka) adalah ({NP})",s)
    if a or b:
        obj,verb,prep,when=a.groups() if a else b.group(4,3,1,2)
        if noun(obj) and noun(when):
            return ("timed_action",obj,verb,ADJ.get(prep,prep),when)
    direct=re.fullmatch(rf"({NP}) ({PAS}) {FREQUENCY}",s)
    nominal=re.fullmatch(rf"({NP}) dilakukan {FREQUENCY}",s)
    if direct or nominal:
        if direct:
            obj,verb,num,unit=direct.groups()
            event=NOMINAL[PRED[verb]]+" "+obj
        else:
            event,num,unit=nominal.groups()
        if noun(event):
            return ("frequency",event,_minutes(num) if num else 1,unit)


def _measurement(s):
    # Keep the statistic distinct from the phenomenon, direction and unit.
    m = re.fullmatch(rf"(rerata|rata-rata|median) ({NP}) (?:mencapai|tercatat sebesar|sebesar|adalah|tercatat) "
                     rf"({NUM}%?)(?: ([\w/µ-]+(?: per [\w-]+)?))?",s)
    if m and noun(m[2]):
        return ("statistic","median" if m[1]=="median" else "mean",*m.group(2,3,4))
    a=re.fullmatch(rf"(?:kapasitas|daya tampung) ({NP}) (?:tercatat |sebesar |adalah )?({N}) (orang|peserta|kursi)",s)
    b=re.fullmatch(rf"({NP}) (?:berkapasitas|dapat menampung) ({N}) (orang|peserta|kursi)",s)
    if (a or b) and noun((a or b)[1]):
        return ("capacity",*(a or b).groups())
    t=re.fullmatch(rf"({NP}) (bertambah|berkurang|meningkat|menurun|tetap sama|tidak berubah|naik|turun)",s)
    if t and noun(t[1]):
        direction = "up" if t[2] in ("bertambah","meningkat","naik") else (
                    "down" if t[2] in ("berkurang","menurun","turun") else "stable")
        return ("trend",t[1],direction)
    return _finding(s) or _atom(s)


def _read(s):
    return quantity(s) or _measurement(s) or _time(s) or _status(s) or _event(s)


def _part(u):
    body=" ".join(u.text.split()).removesuffix(".")
    refs=list(CITATION.finditer(body))
    if refs and (len(refs)!=1 or refs[0].end()!=len(body)):
        return
    ref=tuple(marker(m[0]) for m in refs)
    if refs:
        body=body[:refs[0].start()].rstrip()
    return _lower(body),ref


def _separate(text):
    clauses=units(text)
    if len(clauses)>12 or LINK.search(text):
        return
    parsed=[]
    for u in clauses:
        z=_part(u)
        if not z:
            return
        s,ref=z
        if parsed and not ref and len(clauses)==2 and parsed[-1].key[0]=="require":
            # Bind both the condition and the object suffix to explicit, unique antecedents.
            _,req,required,activity=parsed[-1].key
            m=re.fullmatch(rf"({NP}) itu (tidak )?diperlukan untuk (me[a-z]+)nya",s)
            if (m and m[1]==req.split()[0] and activity.startswith(("membaca ","menyalin ","mengubah "))
                    and " " in activity and not parsed[-1].citation):
                obj=activity.split(" ",1)[1]
                parsed.append(Fact(("require",req,not m[2],m[3]+" "+obj),(u.sentence,),
                                   u.start,u.end,context=parsed[-1].anchors))
                continue
        if s.startswith("meski demikian, ") and parsed and parsed[-1].key[0]=="trend":
            s=s.removeprefix("meski demikian, ")
            if not (candidate:=_measurement(s)) or candidate[0]!="trend":
                return
        # The omitted predicate is licensed only by an explicit parallel construction.
        pair=re.fullmatch(rf"({NP}) (?:dilakukan|berlangsung) (sebelum|sesudah|setelah) ({NP}) dan "
                          rf"({NP}) (sebelum|sesudah|setelah|saat) ({NP})",s)
        if pair and not ref and all(map(noun,pair.group(1,3,4,6))):
            for obj,prep,when in (pair.group(1,2,3),pair.group(4,5,6)):
                parsed.append(Fact(("timed",obj,ADJ.get(prep,prep),when),(u.sentence,),u.start,u.end))
            continue
        k=_read(s)
        if not k:
            return
        parsed.append(Fact(k,(u.sentence,),u.start,u.end,ref))
    # A single end citation on a merged sentence could govern multiple clauses.
    for idx in {c.sentence for c in clauses}:
        if len({bool(f.citation) for f in parsed if idx in f.anchors})>1:
            return
    return tuple(parsed)


def _association(clauses):
    """Two groups, one named relationship and one explicit negative finding."""
    if len(clauses) not in (2,3):
        return
    pair=[]
    shared=None
    for u in clauses:
        z=_part(u)
        if not z or not z[1]:
            return
        s,ref=z
        a=re.fullmatch(rf"di (kelompok [\w-]+), ({NP}) berkaitan dengan ({NP})",s)
        b=re.fullmatch(rf"(?:kaitan|hubungan) antara ({NP}) dan ({NP}) ditemukan pada (kelompok [\w-]+)",s)
        n=re.fullmatch(r"di (kelompok [\w-]+), hubungan (?:itu|tersebut) tidak ditemukan",s)
        short=re.fullmatch(r"tidak pada (kelompok [\w-]+)",s)
        x=re.fullmatch(rf"kedua kelompok (ber[a-z]+) di ({NP})",s)
        y=re.fullmatch(rf"kedua kelompok menggunakan ({NP}) untuk (ber[a-z]+)",s)
        if (a or b) and not pair:
            group,first,second=a.groups() if a else b.group(3,1,2)
            if not noun(first) or not noun(second):
                return
            var=re.sub(r"^lama (?=\w)","durasi ",first)
            pair.append(Fact(("association",group,var,second,True),(u.sentence,),u.start,u.end,ref))
        elif (n or short) and len(pair)==1:
            other=(n or short)[1]
            if other==pair[0].key[1] or (short and u.sentence!=pair[0].anchors[0]):
                return
            pair.append(Fact(("association",other,*pair[0].key[2:4],False),(u.sentence,),
                             u.start,u.end,ref,context=pair[0].anchors))
        elif (x or y) and not shared:
            action,place=x.groups() if x else y.group(2,1)
            if not noun(place):
                return
            shared=Fact(("both_at",action,place),(u.sentence,),u.start,u.end,ref)
        else:
            return
    if len(pair)==2:
        return tuple(sorted(pair+([shared] if shared else []),key=lambda v:v.start))


def _comparison(sentences):
    """A comparison carries two independent values, locations and attribution markers."""
    if len(sentences) not in (1,2):
        return
    items=[]
    if len(sentences)==2:
        parts=[_part(u) for u in sentences]
        if any(not part or not part[1] for part in parts):
            return
        a=re.fullmatch(rf"pengukuran di ({NP}) mencatat (kecepatan|suhu|ketinggian) ({NP}) ({NUM}) ({NP})",parts[0][0])
        b=re.fullmatch(rf"pengukuran di ({NP}) mencatat ({NUM}) ({NP})",parts[1][0])
        if not a or not b or a[5]!=b[3]:
            return
        loc1,metric,item,value1,unit=a.groups()
        loc2,value2,_=b.groups()
        points=[(loc1,value1,parts[0][1],sentences[0],()),(loc2,value2,parts[1][1],sentences[1],(1,))]
    else:
        u=sentences[0]
        s=_lower(" ".join(u.text.split()).removesuffix("."))
        refs=list(CITATION.finditer(s))
        if len(refs)!=2 or refs[-1].end()!=len(s):
            return
        x=re.fullmatch(rf"({NP}) (bertiup lebih lambat|bertiup lebih cepat|lebih dingin|lebih panas|lebih rendah|lebih tinggi) "
                       rf"di ({NP}), (?:yakni|yaitu) ({NUM}) ({NP})",s[:refs[0].start()].strip())
        y=re.fullmatch(rf", dibandingkan dengan ({NUM}) ({NP}) di ({NP})",s[refs[0].end():refs[1].start()].rstrip())
        if not x or not y or x[5]!=y[2]:
            return
        item,op,loc1,value1,unit=x.groups()
        value2,_,loc2=y.groups()
        # Some variables cannot be identified from an unqualified comparison.
        if not op.startswith("bertiup") or unit not in ("kilometer per jam","meter per detik"):
            return
        metric="kecepatan"
        from fractions import Fraction
        v,w=map(lambda n:Fraction(n.replace(",",".")),(value1,value2))
        if v==w or (v<w)!=op.endswith("lambat"):
            return
        points=[(loc1,value1,(marker(refs[0][0]),),u,()),(loc2,value2,(marker(refs[1][0]),),u,())]
    if loc1==loc2 or not all(map(noun,(loc1,loc2,item,unit))):
        return
    for loc,val,ref,u,ctx in points:
        items.append(Fact(("measurement_at",metric,item,loc,val,unit),(u.sentence,),u.start,u.end,ref,context=ctx))
    return tuple(items)


def _grouped(lines):
    # Two named strata. Never resolve a selection from a pool of equal alternatives.
    if len(lines)!=2:
        return
    start=re.fullmatch(rf"terdapat ({N}) ({NP}) di ({NP}) dan ({N}) \2 di ({NP})",lines[0])
    back=re.fullmatch(rf"({NP}) memiliki ({N}) ({NP})",lines[0])
    if start:
        n,item,g,m,h=start.groups()
        tail=re.fullmatch(rf"dari {item} di {h}, ({N}) (.+)",lines[1])
    elif back:
        g,n,item=back.groups()
        z=re.fullmatch(rf"di ({NP}) terdapat ({N}) {item}, ({N}) di antaranya (.+)",lines[1])
        if not z:
            return
        h,m=z.group(1,2)
        tail=(None,z[3],z[4])
    else:
        return
    if (tail and g!=h and all(map(noun,(item,g,h))) and int(tail[1])<=int(m) and
            re.fullmatch(r"me[a-z]+ [a-z-]+(?: [a-z-]+){0,3}",tail[2])):
        return ("groups",g,n,item,h,m,tail[1],tail[2]),f"{tail[1]}/{m} dari {h}"


def _strata(lines):
    if len(lines)==3:
        a=re.fullmatch(rf"({NP}) diikuti ({N}) ({NP}) dan ({NP}) ({N}) \3",lines[0])
        if not a:
            return
        g,n,item,h,m=a.groups()
        b=re.fullmatch(rf"({WORD}) {item} {g} memilih ({NP})",lines[1])
        c=re.fullmatch(rf"{h} tidak ditanya tentang ({NP})",lines[2])
        if not b or not c:
            return
        k,outcome,topic=_minutes(b[1]),b[2],c[1]
    elif len(lines)==2:
        a=re.fullmatch(rf"di antara ({N}) ({NP}) (kelas [\w-]+|kelompok [\w-]+), ({RATIO})nya memilih ({NP})",lines[0])
        if not a:
            return
        n,item,g,part,outcome=a.groups()
        b=re.fullmatch(rf"pertanyaan mengenai ({NP}) tidak diajukan kepada ({N}) {item} ({NP})",lines[1])
        if not b:
            return
        topic,m,h=b.groups()
        k=ratio(part)*int(n)
    else:
        return
    if k==int(k) and 0<k<=int(n) and g!=h and all(map(noun,(g,h,item,outcome,topic))):
        return ("strata",item,g,n,h,m,int(k),outcome,topic),f"{int(k)}/{n} dari {g}"


def analyze(text):
    if not text.strip() or len(text)>1200:
        return ()
    sentences=units(text,split=False)
    if not 1<=len(sentences)<=8 or any(len(u.text)>480 for u in sentences):
        return ()
    if CITATION.search(text):
        specialized=_association(units(text)) or _comparison(sentences)
        if specialized:
            return specialized
    else:
        lines=[_lower(" ".join(u.text.split()).removesuffix(".")) for u in sentences]
        for reader in (*READERS,_grouped,_strata):
            result=reader(lines)
            if result:
                key,calculation=result
                return (Fact(key,tuple(u.sentence for u in sentences),sentences[0].start,
                             sentences[-1].end,calculation=calculation),)
    return _separate(text) or ()


def align(x,y):
    if x.strip()==y.strip() or Counter(references(x))!=Counter(references(y)):
        return
    left,right=analyze(x),analyze(y)
    if not left or len(left)!=len(right):
        return
    # No duplicates, even where the two identical claims have different references.
    if any(len({a.key for a in side})!=len(side) for side in (left,right)):
        return
    if {a.identity for a in left}!={a.identity for a in right}:
        return
    derived=any(a.calculation for a in (*left,*right))
    if facts(x)!=facts(y) and not derived:
        return
    return Proof("calculated" if derived else "clauses",left,right)
