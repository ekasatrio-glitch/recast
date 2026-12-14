"""Development reader for explicit assertions. Every conversion has a typed inverse.

The unit of comparison is a predicate with arguments, scope, measurement and
reference, never a bag of words. Unsupported structures fail closed here.
"""
from __future__ import annotations

from collections import Counter
import re

from .evaluation import facts
from .indonesian_claims import units
from .indonesian_composition import Fact, Proof
from .indonesian_counts import _notation
from .indonesian_predicates import _ACTIVE, _PASSIVE, _choices

# Keep each valency distinct. In particular, passive "diberi" has a recipient
# subject whereas "diberikan" has a theme subject.
_EXTRA = {"dijawab":"menjawab", "dilewatkan":"melewatkan", "diikuti":"mengikuti",
          "diselesaikan":"menyelesaikan", "dibuktikan":"membuktikan",
          "ditimbang":"menimbang", "dihitung":"menghitung", "dikirimkan":"mengirimkan"}
_PASS = {**_PASSIVE, **_EXTRA}
_TRANSITIVE = {"mencatat","memverifikasi","mengisi","meninjau","memeriksa","menelaah","mengukur",
               "menguji","menilai","mengaudit","menyerahkan","menyusun","menimbang","menghitung",
               "menjawab","mengikuti","menyelesaikan","melewatkan","memotret","meneliti","mengirimkan"}
_VOICE = {v:k for v,k in _PASS.items() if k in _TRANSITIVE}
_ACTIVE_RX = _choices(_TRANSITIVE)
_PASSIVE_RX = _choices(_VOICE)
_V = _choices(set(_ACTIVE) | set(_PASS) | _TRANSITIVE)
_MODE = r"(?:(tidak|belum|telah|sedang|akan|harus|wajib|boleh|mungkin) )?"
_BLOCK = re.compile(rf"\b(?:{_V}|tanpa|tidak|belum|sudah|telah|dapat|mungkin|akan|harus|wajib|boleh|"
                    r"sedang|bukan|hanya|jangan|yang|kecuali|jika|kalau|setelah|sebelum|sesudah|"
                    r"sejak|selama|setiap|tiap|oleh|di|pada|ke|dari|kepada|untuk|dengan|dan|"
                    r"serta|atau|tetapi|karena|sehingga|sebagai|dalam|terhadap|selain|saat|ketika|"
                    r"lalu|kemudian|juga|pernah|ia|dia|mereka|tersebut|itu|ini|masih|\w+nya)\b")
_PHRASE = r"[a-z0-9%-]+(?: [a-z0-9%-]+){0,7}?"
_NUM = r"[0-9]{1,6}(?:,[0-9]{1,4})?"
_TIME = rf"(?:{_NUM} (?:detik|menit|jam|hari(?: kerja)?|minggu|bulan|tahun))"
_DELTA = rf"(?:{_NUM}%|{_NUM} poin(?: persentase)?|{_TIME})"
_MODS = re.compile(rf"\b(selama {_TIME}|setiap (?:{_NUM} )?(?:hari|minggu|bulan|tahun|jam)|"
                   rf"paling lambat \d{{1,2}} [a-z]+(?: \d{{4}})?)\b")
_JOIN = re.compile(r",? (?:dan|sedangkan|serta) ")
_REF = re.compile(r" (\[\d+\])$")


def _np(s):
    return bool(re.fullmatch(_PHRASE,s) and not _BLOCK.search(s) and not re.search(
        r"\b(?:me(?:ng|ny|m|n)[a-z]+kan|di[a-z]+kan|berdasarkan|sehingga|namun)\b",s))


def _scope(s):
    """Only detach unambiguous sentence-edge modifiers on a single assertion."""
    result={}
    for _ in range(2):
        candidates=[m for m in _MODS.finditer(s) if (m.start()==0 and s[m.end():].startswith(", "))
                    or (m.end()==len(s) and m.start()>0 and s[m.start()-1]==" ")]
        if not candidates:
            break
        m=candidates[0]
        key=m[0].split()[0]
        if key in result:
            return None
        result[key]=m[0]
        s=s[m.end()+2:] if m.start()==0 else s[:m.start()-1]
    if _MODS.search(s):
        return None
    return s,tuple(sorted(result.values()))


def _voice(s):
    for passive,verbs in ((False,_ACTIVE_RX),(True,_PASSIVE_RX)):
        m=re.fullmatch(rf"({_PHRASE}) {_MODE}({verbs}) "+(r"(?:oleh )?" if passive else "")+rf"({_PHRASE})",s)
        if not m:
            continue
        a,mode,verb,b=m.groups()
        if passive:
            a,b=b,a
            verb=_VOICE[verb]
        if not _np(a) or not _np(b) or a==b:
            return
        # Inverse voice can change the scope of modals or negated quantifiers.
        if mode and (re.search(r"\b(?:semua|seluruh|setiap|tiap|sebagian|beberapa|\d+)\b",a+" "+b)
                     or mode in ("harus","wajib","boleh")):
            return
        return ("action",a,mode,verb,b)


def _transfer(s):
    out=re.fullmatch(rf"({_PHRASE}) {_MODE}menyerahkan ({_PHRASE}) kepada ({_PHRASE})",s)
    back=re.fullmatch(rf"({_PHRASE}) {_MODE}menerima ({_PHRASE}) dari ({_PHRASE})",s)
    if not out and not back:
        return
    src,mode,item,dst=out.groups() if out else back.group(4,2,3,1)
    if (mode not in (None,"telah") or src==dst or not all(_np(v) for v in (src,item,dst))
            or not re.match(r"(?:formulir|laporan|data|berkas|naskah|dokumen|salinan|kartu|lembar|catatan)\b",item)):
        return
    return ("transfer",src,mode,item,dst)


def _measure(s):
    m=re.fullmatch(rf"({_PHRASE}) (meningkat|naik|turun|menurun) (?:(menjadi|sebesar|hingga|dari) )?({_DELTA})",s)
    if m and _np(m[1]):
        return ("change",m[1],m[2] in ("meningkat","naik"),m[3],m[4])
    a=re.fullmatch(rf"({_PHRASE}) (rerata|median) membutuhkan ({_TIME})",s)
    b=re.fullmatch(rf"(rerata|median) waktu ({_PHRASE}) (?:adalah |sebesar )?({_TIME})",s)
    if a or b:
        item,stat,value=a.groups() if a else b.group(2,1,3)
        if _np(item):
            return ("duration",item,stat,value)
    m=re.fullmatch(rf"({_PHRASE}) membutuhkan ({_TIME})",s)
    if m and _np(m[1]):
        return ("duration",m[1],None,m[2])
    m=re.fullmatch(rf"(rerata|median) ({_PHRASE}) (?:adalah |sebesar )?({_DELTA})",s)
    if m and _np(m[2]):
        return ("measure",m[2],m[1],m[3])


def _quantified(s):
    a=re.fullmatch(rf"({_PHRASE}) tidak mencakup semua (.+)",s)
    b=re.fullmatch(rf"tidak semua (.+) tercantum dalam ({_PHRASE})",s)
    if a or b:
        source,obj=a.groups() if a else b.group(2,1)
        head=re.sub(r" yang (?:diperlukan|diminta|disyaratkan)$","",obj)
        if (_np(source) and _np(head) and re.match(r"(?:daftar|laporan|catatan|formulir|dokumen|tabel)\b",source)
                and not re.search(r"\b(?:semua|seluruh|tiap|sebagian|beberapa)\b",source+" "+obj)):
            return ("not_all_listed",source,obj)


def _read(s):
    s=_notation(re.sub(r"\bselama setahun\b","selama satu tahun",s.lower()))
    s=re.sub(r"\brata-rata\b","rerata",s)
    s=re.sub(r"\btiap (?=(?:\d+ )?(?:hari|minggu|bulan|tahun|jam)\b)","setiap ",s)
    s=re.sub(r"\bselambat-lambatnya ","paling lambat ",s)
    s=re.sub(r"^sebanyak (?=\d+%? )","",s)
    scope=_scope(s)
    if scope is None:
        return
    s,mods=scope
    # Do not detach shared modifiers across two coordinated predicates.
    key=_voice(s) or _transfer(s) or _measure(s) or _quantified(s)
    if key:
        return key,mods


def _read_text(text):
    if (not 0<len(text)<=900 or not re.fullmatch(r"[\w .,%\[\]-]+",text,re.ASCII)
            or re.search(r"\b(?:nomor|kode|simbol|singkatan|label|identitas)\b",text,re.I)):
        return ()
    result=[]
    for sentence in units(text,split=False):
        body=sentence.text.removesuffix(".")
        pos=0
        for m in [*_JOIN.finditer(body),None]:
            part=body[pos:m.start() if m else None]
            cite=_REF.search(part)
            raw=part[:cite.start()] if cite else part
            reading=_read(raw)
            if not reading:
                return ()
            identity,scope=reading
            start=sentence.start+pos
            result.append(Fact((identity,scope),(sentence.sentence,),start,start+len(part),
                               (cite[1],) if cite else ()))
            if m:
                pos=m.end()
    if len(result)>1:
        # Multi-clause movement is restricted to fully attributed claims.
        # Never distribute one citation, modal, negation or qualifier implicitly.
        if (not all(f.citation for f in result) or any(f.key[1] for f in result)
                or any(f.key[0][0] not in ("duration","change","measure") for f in result)):
            return ()
    if len({f.key for f in result})!=len(result):
        return ()
    return tuple(result)


def _pair(sents, key, dependent):
    """Two exact claims, potentially compressed into the same sentence."""
    if len(sents) not in (1,2):
        return ()
    return tuple(Fact(k,(u.sentence,),u.start,u.end,context=(1,) if i and u.sentence==2 else ())
                 for i,(k,u) in enumerate(((key,sents[0]),(dependent,sents[-1]))))


def _cohort(sents,lines):
    # Resolve an explicitly bounded "di antara mereka" only with one eligible
    # antecedent. No other numeric values, populations, or qualifiers are dropped.
    people=r"(?:responden|mahasiswa|pasien|pengunjung|relawan|peserta|siswa|petugas)"
    phrase=r"(?:me|ber|tidak |belum )[a-z-]+(?: [a-z-]+){0,9}"
    if len(lines)==2:
        group=re.fullmatch(rf"(?:sebanyak )?(\d+) ({people}) ({phrase})",lines[0])
        subset=re.fullmatch(rf"di antara mereka, (\d+) ({phrase})",lines[1])
        if not group or not subset:
            return ()
        total,name,qualification=group.groups()
        n,outcome=subset.groups()
    elif len(lines)==1:
        match=re.fullmatch(rf"dari (\d+) ({people}) yang ({phrase}), (\d+) ({phrase})",lines[0])
        if not match:
            return ()
        total,name,qualification,n,outcome=match.groups()
    else:
        return ()
    if (int(n)>int(total) or int(total)==0 or re.search(
            rf"\b(?:{people}|atau|namun|serta|dan|hanya|sebagian|kecuali|ia|jika|dari|kepada|bersama|mereka|kami)\b",
            qualification+" "+outcome)):
        return ()
    population=("cohort",name,total,qualification)
    return _pair(sents,population,("count",population,n,outcome))


def _channel(sents,lines):
    # A handover is reported, and its channel stated separately or fronted.
    if len(lines)==2:
        key=_transfer(lines[0])
        via=re.fullmatch(rf"penyerahan (?:itu |tersebut )?dilakukan melalui ({_PHRASE})",lines[1])
        if not key or key[2] or not via:
            return ()
        channel=via[1]
    elif len(lines)==1:
        m=re.fullmatch(rf"({_PHRASE}) digunakan untuk menyampaikan ({_PHRASE}) dari ({_PHRASE}) kepada ({_PHRASE})",lines[0])
        if not m:
            return ()
        channel,item,origin,target=m.groups()
        key=_transfer(f"{origin} menyerahkan {item} kepada {target}")
        if not key:
            return ()
    else:
        return ()
    if not _np(channel):
        return ()
    return _pair(sents,key,("via",key,channel))


def _relative(sents,lines):
    # Both the active and passive clause must supply donor, item and recipient.
    # The embedded content clause must have an identical predicate and object.
    kind=r"((?:catatan|laporan|berkas|dokumen|formulir|lembar|salinan)(?: [a-z-]+){0,5}?)"
    desc=r"((?:mencakup|memuat|berisi) [a-z, -]+)"
    if len(lines)==2:
        a=re.fullmatch(rf"({_PHRASE}) (memberikan|menyerahkan) {kind} kepada ({_PHRASE})( secara [a-z-]+)?",lines[0])
        b=re.fullmatch(rf"([a-z-]+) (?:itu|tersebut) {desc}",lines[1])
        if not a or not b or a[3].split()[0]!=b[1]:
            return ()
        actor,verb,item,recipient,how=a.groups()
        content=b[2]
    elif len(lines)==1:
        m=re.fullmatch(rf"{kind} yang {desc} (diberikan|diserahkan) oleh ({_PHRASE}) kepada ({_PHRASE})( secara [a-z-]+)?",lines[0])
        if not m:
            return ()
        item,content,verb,actor,recipient,how=m.groups()
        verb={"diberikan":"memberikan","diserahkan":"menyerahkan"}[verb]
    else:
        return ()
    if (actor==recipient or not all(_np(x) for x in (actor,recipient,item))
            or re.search(r"\b(?:catatan|laporan|berkas|dokumen|formulir|lembar|salinan)\b",actor+" "+recipient)
            or re.search(r"\b(?:karena|jika|atau|sedangkan|meskipun|tetapi|sehingga|kemudian|telah|tidak|diberikan|diserahkan)\b",content)):
        return ()
    return _pair(sents,("action",actor,verb,item,recipient,how),("contents",item,content))


def _proportion(sents,lines):
    # When a nominal predicate is shared, every conjunct must restate its
    # population, numerator, denominator, method and citation.
    predicate={"berpartisipasi":"partisipasi","berkontribusi":"kontribusi",
               "merespons":"respons","berinteraksi":"interaksi"}
    sample=r"(\d+) dari (\d+) (responden|peserta|pasien|siswa|mahasiswa|petugas|relawan)"
    method=r"([a-z-]+(?: [a-z-]+){0,7})"
    qualifier=r"( aktif| pasif| positif| negatif)?"
    ref=r" (\[\d+\])"
    values=[]
    if len(lines)==2:
        for line,u in zip(lines,sents):
            m=re.fullmatch(rf"(?:dalam|pada) {method}, {sample} ({_choices(predicate)}){qualifier}{ref}",line)
            if not m:
                return ()
            how,n,total,group,action,qual,citation=m.groups()
            values.append((how,n,total,group,predicate[action],qual,citation,u,u.start,u.end))
    elif len(lines)==1:
        m=re.match(rf"({_choices(predicate.values())}){qualifier} tercatat ",lines[0])
        if not m:
            return ()
        u=sents[0]
        boundary=lines[0].find(" dan pada ",m.end())
        if boundary<0:
            return ()
        for pos,stop in ((m.end(),boundary),(boundary+5,len(lines[0]))):
            part=re.fullmatch(rf"pada {sample} dalam {method}{ref}",lines[0][pos:stop])
            if not part:
                return ()
            n,total,group,how,citation=part.groups()
            values.append((how,n,total,group,*m.groups(),citation,u,u.start+(0 if pos==m.end() else pos),u.start+stop))
    result=[]
    for how,n,total,group,what,qual,citation,u,start,end in values:
        how=how.replace(" yang menggunakan "," dengan ")
        if not (0<=int(n)<=int(total) and int(total)>0 and all(_np(part) for part in how.split(" dengan "))):
            return ()
        result.append(Fact(("proportion",what,qual,n,total,group,how),(u.sentence,),start,end,(citation,)))
    return tuple(result)


def align_assertions(a,b):
    if a==b or max(len(a),len(b))>900 or facts(a)!=facts(b):
        return
    docs=[]
    for text in (a,b):
        if (not text or not re.fullmatch(r"[A-Za-z0-9 .,%\[\]-]+",text)
                or re.search(r"\b(?:nomor|kode|simbol|singkatan|label|identitas)\b",text,re.I)):
            return
        sents=units(text,split=False)
        if not 1<=len(sents)<=4 or any(len(u.text)>400 for u in sents):
            return
        docs.append((sents,[u.text.removesuffix(".").lower() for u in sents]))
    for reader in (_read_text,_cohort,_relative,_channel,_proportion):
        if reader is _read_text:
            left,right=map(reader,(a,b))
        else:
            left,right=[reader(*doc) for doc in docs]
        if not left or not right or Counter(f.identity for f in left)!=Counter(f.identity for f in right):
            continue
        if any(len({f.key for f in side})!=len(side) for side in (left,right)):
            continue
        return Proof("assertions" if reader is _read_text else reader.__name__[1:],left,right)
