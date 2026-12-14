"""Bound Indonesian events for semantic review. A parser abstains on any unmatched text.

The comparison preserves the actor, patient, recipient, event, qualifiers, local
time/place and citations. Never compare a bag of names or a bag of references.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
import re
import unicodedata

from .evaluation import CITATION, facts
from .indonesian_claims import units
from .indonesian_projection import _VERBS

# Forms are deliberately lexical. Removing di-/me- by prefix alone is unsound.
_FORMS = [*_VERBS,
    ("merekam","direkam","perekaman"), ("menghimpun","dihimpun","penghimpunan"),
    ("mengamankan","diamankan","pengamanan"), ("memerinci","diperinci","pemerincian"),
    ("memilah","dipilah","pemilahan"), ("meninjau ulang","ditinjau ulang","peninjauan ulang"),
    ("mengklasifikasikan","diklasifikasikan","pengklasifikasian"),
    ("membimbing","dibimbing","pembimbingan"), ("menunjuk","ditunjuk","penunjukan"),
    ("menyurvei","disurvei","survei"), ("mengulas","diulas","ulasan"),
    ("menguraikan","diuraikan","penguraian"), ("membahas","dibahas","pembahasan"),
    ("mewakili","diwakili","perwakilan"), ("menemui","ditemui","pertemuan langsung dengan"),
    ("menyeleksi","diseleksi","seleksi"), ("menelaah ulang","ditelaah ulang","penelaahan ulang"),
    ("mengangkut","diangkut","pengangkutan"), ("menyegel","disegel","penyegelan"),
    ("mendanai","didanai","pendanaan"), ("menyediakan","disediakan","penyediaan"),
    ("mengecek","dicek","pengecekan"), ("mewarnai","diwarnai","pewarnaan"),
    ("mengganti","diganti","penggantian"), ("mengecat","dicat","pengecatan"),
    ("menemukan","ditemukan","penemuan"), ("menyortir","disortir","penyortiran"),
    ("menggambar","digambar","penggambaran"),
    ("menguji coba","diuji coba","uji coba"), ("menandai","ditandai","penandaan"),
    ("menafsirkan","ditafsirkan","penafsiran"), ("mengawetkan","diawetkan","pengawetan"),
    ("menerjemahkan","diterjemahkan","penerjemahan"), ("menelusuri","ditelusuri","penelusuran"),
    ("mencetak","dicetak","pencetakan"), ("mengemas","dikemas","pengemasan"),
    ("menata","ditata","penataan"), ("mengevaluasi ulang","dievaluasi ulang","evaluasi ulang"),
    ("merawat","dirawat","perawatan"), ("mengaudit","diaudit","audit"),
    ("menyalurkan","disalurkan","penyaluran"), ("menanam","ditanam","penanaman"),
    ("menerbitkan","diterbitkan","penerbitan"), ("memindai","dipindai","pemindaian"),
    ("menyunting","disunting","penyuntingan"), ("mengendalikan","dikendalikan","pengendalian"),
    ("menyaksikan","disaksikan","penyaksian"), ("memantau ulang","dipantau ulang","pemantauan ulang"),
    ("menyampaikan","disampaikan","penyampaian"), ("menyelenggarakan","diselenggarakan","penyelenggaraan"),
    ("mengelilingi","dikelilingi","pengelilingan"), ("mendampingi","didampingi","pendampingan"),
    ("merancang","dirancang","perancangan"), ("memesan","dipesan","pemesanan"),
    ("mengisi ulang","diisi ulang","pengisian ulang"), ("menjemput","dijemput","penjemputan"),
]
_KEY = {f: row[0].replace("mengirimkan","mengirim") for row in _FORMS for f in row}
_ACT, _PAS, _NOM = ("|".join(map(re.escape,sorted(set(v),key=lambda val:(-len(val),val)))) for v in zip(*_FORMS))
_VERB = re.compile(rf"\b(?:{_ACT}|{_PAS}|melakukan|melaksanakan|dilakukan|dilaksanakan)\b")
_FORBIDDEN = re.compile(
    r"\b(?:dan|atau|serta|bukan|bahwa|yang|hanya|tidak|belum|mungkin|kecuali|tetapi|"
    r"walaupun|tanpa|pernah|dapat|harus|wajib|akan|sudah|telah|oleh|jika|untuk|sebelum|"
    r"setelah|sesudah|dari|kepada|saat|pada|sejak|karena|sehingga|kemudian|selanjutnya|"
    r"setiap|seluruh|semua|dia|ia|mereka|itu|tersebut|ini|sebagian|antara|lebih|kurang|"
    r"berdasarkan|diduga|turut|terbukti|menurut|tampaknya|sepertinya|lain|selalu|segera|"
    r"masih|di|ke|dalam|dengan|lalu|juga|terutama|secara|bahkan|sambil|sebagai|masing-masing)\b",re.I)
_NOUN = r"[\w%-]+(?:[.,]\d+%?)?(?: [\w%-]+(?:[.,]\d+%?)?){0,6}?"
_MODAL = r"(?P<mode>(?:(?:tidak|belum|sudah|telah|wajib|akan|harus|dapat|pernah|mungkin|hanya) ){0,2})"
_SUB = rf"(?P<actor>{_NOUN})"
_OBJ = rf"(?P<obj>{_NOUN})"
_END = rf"(?: (?P<prep>kepada|dari) (?P<receiver>{_NOUN}))?"
_M = (
    ("active", re.compile(rf"{_SUB} {_MODAL}(?P<verb>{_ACT}) {_OBJ}{_END}")),
    ("passive", re.compile(rf"{_OBJ} {_MODAL}(?P<verb>{_PAS}) (?:oleh )?{_SUB}{_END}")),
    ("nominal", re.compile(rf"(?P<verb>{_NOM}) (?:terhadap )?{_OBJ} {_MODAL}(?:dilakukan|dilaksanakan) (?:oleh )?{_SUB}{_END}")),
    ("agent", re.compile(rf"{_SUB} {_MODAL}(?:melakukan|melaksanakan) (?P<verb>{_NOM}) (?:terhadap )?{_OBJ}{_END}")),
    ("focus", re.compile(rf"{_SUB} (?:merupakan|adalah) pihak yang {_MODAL}(?P<verb>{_ACT}) {_OBJ}{_END}")),
)
_CONTEXT = rf"(?:pada|sebelum|sesudah|setelah|selama|saat|di|dalam) {_NOUN}"
_CONJ = re.compile(r"; |,? (?:dan|serta|sedangkan) ")
_FIRST = re.compile(r"^[A-Z](?=[a-z])")


def _lower(s):
    # Retain capitals inside a name, an acronym and all units.
    return _FIRST.sub(lambda m:m[0].lower(),s)


def _phrase(s):
    return bool(s and not _FORBIDDEN.search(s) and not _VERB.search(s)
                and not re.search(r"\b[a-z]+nya\b",s) and len(s)<=93)


def marker(s):
    if s.startswith("["):
        return re.sub(r"\s+","",s)
    return re.sub(r"\s+"," ",s.strip())


def references(t):
    return tuple(marker(m[0]) for m in CITATION.finditer(t))


@dataclass(frozen=True)
class Event:
    actor: str
    predicate: str
    patient: str
    modality: str
    recipient: tuple
    context: tuple
    ref: tuple


@dataclass(frozen=True)
class Fragment:
    event: Event
    sentence: int
    voice: str


def _context(t):
    # Adjuncts can be fronted or follow a clause. Preserve their internal order.
    prefix=re.fullmatch(rf"({_CONTEXT}), (.+)",t)
    suffix=re.fullmatch(rf"(.+?) ({_CONTEXT})",t)
    if prefix or suffix:
        ctx,body=prefix.groups() if prefix else suffix.group(2,1)
        if not _phrase(ctx.split(" ",1)[1]):
            return None,None
        ctx=re.sub(r"^pada bulan (?=Januari|Februari|Maret|April|Mei|Juni|Juli|Agustus|September|Oktober|November|Desember)", "pada ",ctx)
        return (ctx.replace("sesudah ","setelah "),),body
    return (),t


def _clause(t,i,shared=None):
    t=_lower(t.removesuffix("."))
    ref=references(t)
    if ref:
        # Consume all markers only as an explicit suffix to the same predicate.
        tail=re.search(rf"(?:\s*(?:{CITATION.pattern}))+$",t)
        if not tail or references(t[tail.start():])!=ref or len(ref)!=len(set(ref)):
            return None
        t=t[:tail.start()].rstrip()
    context,t=_context(t)
    if not t:
        return None
    if shared and re.match(rf"(?:{_ACT}) ",t):
        t=shared+" "+t
    for voice,pattern in _M:
        m=pattern.fullmatch(t)
        if not m:
            continue
        actor,obj,receiver=m["actor"],m["obj"],m["receiver"]
        if not all(_phrase(v) for v in (actor,obj,receiver) if v):
            continue
        obj=re.sub(r"^sebanyak (?=\d)", "",obj)
        if re.search(r"\b(?:\d+|sebanyak)\b",actor) or actor==obj:
            return None
        if voice=="passive" and " oleh " not in t and (len(actor.split())>3 or re.search(r"\b(?:dua|tiga|empat|kali|per)\b",actor)):
            return None
        if m["mode"] == "hanya ":
            return None
        if voice in ("nominal","agent") and (m["mode"] or receiver):
            return None
        if m["mode"].count(" ")>1 and m["mode"] not in ("tidak pernah ","belum pernah ","tidak dapat "):
            return None
        if receiver and m["prep"]=="dari" and voice=="passive":
            return None
        return Fragment(Event(_lower(actor),_KEY[m["verb"]],_lower(obj),
                              m["mode"].strip().replace("sudah","telah"),
                              (m["prep"],_lower(receiver)) if receiver else (),context,ref),i,voice)
    return None


def _joint(t,i):
    """Distribute an explicit shared predicate only when each object has its own marker."""
    ref=rf"((?:{CITATION.pattern}))"
    pair=rf"({_NOUN}) {ref} (?:dan|serta) ({_NOUN}) {ref}"
    active=re.fullmatch(rf"({_NOUN}) ({_ACT}) {pair}",t)
    passive=re.fullmatch(rf"{pair} ({_PAS}) oleh ({_NOUN})",t)
    if not (active or passive):
        return ()
    who,verb,x,a,y,b=active.groups() if active else passive.group(6,5,1,2,3,4)
    if (_KEY[verb] not in {"memeriksa","meneliti","mencatat","memotret","menandai","mendokumentasikan",
                         "menilai","meninjau","mengukur","mengamati","mengulas","menelaah","membahas",
                         "menyalin","mengarsipkan","memetakan","menguji","menguraikan","memantau"}
            or not all(_phrase(s) for s in (who,x,y)) or marker(a)==marker(b)):
        return ()
    return tuple(Fragment(Event(_lower(who),_KEY[verb],_lower(obj),"",(),(),(marker(cite),)),i,"joint")
                 for obj,cite in ((x,a),(y,b)))


def parse(t):
    """Consume entire sentences including coordinated predicates, or abstain."""
    if len(t)>1200:
        return ()
    out=[]
    for i,u in enumerate(units(t,split=False),1):
        line=unicodedata.normalize("NFC"," ".join(u.text.split()))
        if len(line)>470:
            return ()
        single=_clause(line,i)
        if single:
            out.append(single)
            continue
        joint=_joint(_lower(line.removesuffix(".")),i)
        if joint:
            out.extend(joint)
            continue
        pieces=_CONJ.split(line)
        cuts=_CONJ.findall(line)
        if len(pieces)<2 or len(pieces)>5 or any(not x for x in pieces):
            return ()
        shared=None
        for j,part in enumerate(pieces):
            inherit=shared if j and cuts[j-1] in (" dan "," serta ") else None
            f=_clause(part,i,inherit)
            if not f or f.event.context:
                return ()
            # An uncited first claim plus a single trailing marker has ambiguous scope.
            if j and bool(f.event.ref)!=bool(out[-1].event.ref):
                return ()
            out.append(f)
            shared=f.event.actor if (f.voice=="active" and not f.event.modality
                                     and not f.event.recipient) else None
    if not out or len(out)>10 or len({replace(f.event,ref=()) for f in out})!=len(out):
        return ()
    return tuple(out)


def _atom(t):
    """Bind the citation on an independent measurement even without an explicit agent."""
    s=_lower(t.removesuffix("."))
    if re.search(r"\b(?:keduanya|itu|ini|kemudian|karena|sehingga|sebelumnya|akhirnya|tersebut|juga|[a-z]+nya)\b",s):
        return None
    trend=re.fullmatch(rf"({_NOUN}) (naik|turun|meningkat|menurun|tetap sama|tidak berubah)",s)
    nominal=re.fullmatch(rf"(kenaikan|penurunan|peningkatan) (?:terjadi pada|tercatat pada|tercatat untuk) ({_NOUN})",s)
    val=re.fullmatch(rf"({_NOUN}) (?:adalah |sebesar |tercatat sebesar |berjumlah )?(\d+(?:[.,]\d+)?%?)(?: ({_NOUN}))?",s)
    if trend or nominal:
        topic,verb=trend.groups() if trend else nominal.group(2,1)
        if _phrase(topic):
            direction={"naik":"up","kenaikan":"up","meningkat":"up","peningkatan":"up",
                       "turun":"down","menurun":"down","penurunan":"down"}
            return ("trend",topic,direction.get(verb,"stable"))
    if val and _phrase(val[1]) and (not val[3] or _phrase(val[3])):
        return ("measurement",*val.groups())
    return None


def _findings(t):
    result={}
    for i,u in enumerate(units(t,split=False),1):
        s=" ".join(u.text.split()).removesuffix(".")
        refs=list(CITATION.finditer(s))
        if not refs or len(refs)>6 or refs[-1].end()!=len(s):
            return {}
        pos=0
        carried=None
        for j,ref in enumerate(refs):
            claim=s[pos:ref.start()].rstrip()
            if j:
                link=re.match(r"(?:,? (dan|serta|sedangkan) |; )",claim)
                if not link:
                    return {}
                claim=claim[link.end():]
                if link[1] not in ("dan","serta"):
                    carried=None
            atom=_atom(claim)
            if not atom and carried and re.fullmatch(_NOUN,claim) and _phrase(claim):
                atom=("trend",claim,carried)
            if not atom or atom in result:
                return {}
            carried=atom[2] if (atom[0]=="trend" and re.match(r"(?i)(?:penurunan|kenaikan|peningkatan) ",claim)) else None
            result[atom]=(marker(ref[0]),i)
            pos=ref.end()
    return result


def _links(tag,left,right):
    # The target order within a sentence matters when the model has to
    # supply a separate evidence span for each predicate in that sentence.
    return {"match":True, "reason":tag,
            "links":[(left[k],right[k]) for k in left],
            "evidence":{"forward":[left[k] for k in right],
                        "reverse":[right[k] for k in left]}}


def compare(a,b):
    """Return a proof or a hard mismatch when both analyses are exhaustive."""
    if not a.strip() or not b.strip() or max(len(a),len(b))>1200:
        return None
    if Counter(references(a))!=Counter(references(b)):
        return {"match":False,"reason":"citation_inventory","links":[]}
    x,y=parse(a),parse(b)
    if x and y:
        left={f.event:f for f in x}
        right={f.event:f for f in y}
        if left.keys()==right.keys():
            return _links("voice_bound",{k:v.sentence for k,v in left.items()},
                          {k:v.sentence for k,v in right.items()})
        bare=lambda v:Counter(replace(k,ref=()) for k in v)
        if bare(left)==bare(right):
            return {"match":False,"reason":"citation_owner","links":[]}
        if facts(a)==facts(b):
            return {"match":False,"reason":"event_changed","links":[]}
    if references(a):
        left,right=_findings(a),_findings(b)
        if left and right:
            if left.keys()!=right.keys() or any(left[k][0]!=right[k][0] for k in left):
                return {"match":False,"reason":"citation_owner","links":[]}
            return _links("finding_bound",{k:v[1] for k,v in left.items()},
                          {k:v[1] for k,v in right.items()})
    return None
