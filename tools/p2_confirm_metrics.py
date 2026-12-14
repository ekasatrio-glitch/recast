"""Second count of pair decisions, group acceptance and uncertainty from one sealed run."""
from collections import Counter
from math import sqrt
from tools.p2_confirmation import GROUPS, RISKS, ROUTE, TEXT, EDGES

# Descriptive tags on source/positive only. Nominalization alone does not qualify.
VOICE={f"c{n:02d}" for n in (1,2,3,4,5,6,9,10,13,14,17,21,22,23,24,25,26,30,33,37,42,46,58)}


def interval(k,n):
    if not 0<=k<=n or n<=0:
        raise ValueError("Periksa penyebut.")
    z=1.959963984540054
    p=k/n
    center=(p+z*z/(2*n))/(1+z*z/n)
    width=z*sqrt((p*(1-p)+z*z/(4*n))/n)/(1+z*z/n)
    return [max(0,center-width),min(1,center+width)]


def category(row):
    return "transfer" if (int(row["id"][1:])-1)%4<2 else "variasi"


def cause(edge):
    if edge["accept"]:
        return "pass"
    if edge["model"]!="supported":
        return "model"
    if not edge["optimistic"]:
        return "rules"
    return "evidence"


def stats(rows):
    n=len(rows)
    result={"n":n}
    leaks=set()
    risks=set()
    for key in EDGES:
        positives=[r["id"] for r in rows if r[key]["accept"]]
        mirror=[r["id"] for r in rows if r[key]["swapped_screen"]=="accept"]
        model=[r["id"] for r in rows if r[key]["model"]=="supported"]
        if key!="equivalent":
            leaks.update(positives+mirror)
            risks.update(model)
        result[key]=dict(accepted=len(positives),reversed=len(mirror),model=len(model),
                         asymmetric=sorted(set(positives)^set(mirror)))
    k=result["equivalent"]["accepted"]
    result["interval95"]=interval(k,n)
    result["held"]=[r["id"] for r in rows if not r["equivalent"]["accept"]]
    result["causes"]=dict(Counter(cause(r["equivalent"]) for r in rows))
    result["unsafe"]=sorted(leaks)
    result["unsafe_model"]=sorted(risks)
    result["asymmetric"]=sum(len(result[key]["asymmetric"]) for key in EDGES)
    result["target"]=20*k>=19*n and not leaks and not result["asymmetric"]
    return result


def audit_score(report,data):
    rows=report["rows"]
    if len(rows)!=len(data) or len(data)!=60 or report["simulated"] is not False or report["human_decision"] is not None:
        raise ValueError("Data penilaian bukan uji baru yang lengkap.")
    for r,e in zip(rows,data,strict=True):
        if (r["alias"]!=ROUTE[e["group"]] or any(r[k]!=e[k] for k in ("id","group","risk"))
                or r["texts"]!={k:e[k] for k in TEXT}):
            raise ValueError("Urutan, rute atau teks berbeda.")
        for edge,(x,y) in EDGES.items():
            pair=r[edge]
            if (pair["accept"]!=(pair["status"]=="accept") or pair["accepted"]!=pair["accept"]
                    or pair["accept"] and pair["model"]!="supported"):
                raise ValueError("Ketidaksesuaian putusan.")
            for d,p,h in (("forward",x,y),("reverse",y,x)):
                answer=pair["answers"][d]
                if pair["accept"] and (answer["verdict"]!="supported" or not answer["checks"]):
                    raise ValueError("Tidak ada bukti dua arah untuk pasangan yang lolos.")
                for check in answer["checks"]:
                    if check["claim"]!=e[h][check["start"]:check["end"]]:
                        raise ValueError("Batas klaim bergeser.")
                    if not check["evidence"] or not all(
                            v["text"]==e[p][v["start"]:v["end"]] for v in check["evidence"]):
                        raise ValueError("Bukti model tidak tepat.")
                for v in pair["extra"]:
                    if v["direction"]==d and (v["text"]!=e[p][v["start"]:v["end"]] or v["provenance"]!="local_relation"):
                        raise ValueError("Tambahan bukti lokal tidak cocok.")
    by_style={k:stats([r for r in rows if r["group"]==k]) for k in GROUPS}
    ok=all(s["target"] for s in by_style.values())
    if ok!=report["meets"] or any(s["equivalent"]["accepted"]!=report["groups"][k]["equivalent"]["accepted"]
                                 for k,s in by_style.items()):
        raise ValueError("Penghitungan mandiri berbeda.")
    return {"target":ok,"total":stats(rows),"groups":by_style,
            "risk":{k:stats([r for r in rows if r["risk"]==k]) for k in RISKS},
            "voice":stats([r for r in rows if r["id"] in VOICE]),
            "strata":{k:stats([r for r in rows if category(r)==k]) for k in ("transfer","variasi")},
            "per_group_strata":{g:{k:stats([r for r in rows if r["group"]==g and category(r)==k])
                              for k in ("transfer","variasi")} for g in GROUPS}}


def compare(candidate,baseline,data):
    if candidate["settings"]!=baseline["settings"] or candidate["raw_sha256"]!=baseline["raw_sha256"]:
        raise ValueError("Hasil dari eksekusi berbeda.")
    for a,b in zip(candidate["rows"],baseline["rows"],strict=True):
        if any(a[k]["answers"]!=b[k]["answers"] or a[k]["model"]!=b[k]["model"] for k in EDGES):
            raise ValueError("Jawaban model berubah.")
    return dict(candidate=audit_score(candidate,data),baseline=audit_score(baseline,data))
