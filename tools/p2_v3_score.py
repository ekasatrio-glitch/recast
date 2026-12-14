"""Separate evidence-link probes from the matched 120-text 8B regression."""
from collections import Counter
from pathlib import Path
import json

from recast.model_identity import file_sha256
from tools import p2_extraction_v3 as ex, p2_v2_score as v2score
from tools.p2_l4_plan import H
from tools.p2_routed import DEFAULT, FREE
from tools.pair_data import input_hash, load, read_report

FIXTURE = H.with_name("p2_cross36.jsonl")
OLD = H.parents[3]/"filter_auto/l4_extraction_v2"
OLD_SCORE = "cfa92a0ca52685f52abbab37f7c6f8eff3af73387574946ad623d6685c4b36ea"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def input_id(text):
    return input_hash([text])


def groups():
    probes = load(FIXTURE)
    cases = [r for r in load(H) if r["group"] in ("ringan","luas")]
    texts = [r[k] for r in cases for k in ("source","equivalent","changed")]
    all_texts = texts + [p["text"] for p in probes]
    require(len(cases)==40 and len(probes)==36 and len(set(all_texts))==156, "Panel atau teks berbeda.")
    return probes, cases, texts


def baseline(texts):
    require(file_sha256(OLD/"score.json")==OLD_SCORE, "Skor pembanding berubah.")
    score = read_report(OLD/"score.json")
    require(file_sha256(OLD/"raw.json")==score["runtime"]["raw_sha256"], "Sidik respons v2 berbeda.")
    batch = read_report(OLD/"raw.json")["models"][DEFAULT]["extractions"]
    require(set(batch)==set(map(input_id,texts)), "Teks pembanding berbeda.")
    return {key:json.loads(reply["content"]) for key,reply in batch.items()}


def evidence(facts):
    return Counter(tuple(sorted(f["evidence"])) for f in facts)


def keyed(facts):
    return Counter((tuple(sorted(f["evidence"])), ex.v2._key(f)) for f in facts)


def probe(row, raw):
    check = ex.inspect(row["text"],raw)
    decoded = check["decoded"]
    facts = decoded["facts"] if decoded else []
    predicted = evidence(facts)
    gold = row["facts"]
    actual = decoded["certainty"] if decoded else "invalid"
    clear = row["kind"] != "ambiguous"
    target = [f for f in gold if len(f["evidence"])>1]
    hits = bool(target and not (evidence(target)-predicted))
    bound = bool(hits and check["complete"] and not (keyed(target)-keyed(facts)))
    # Take all events into account. Duplicate, unrelated or missing facts cannot earn an exact hit.
    strict = bool(clear and check["complete"] and keyed(facts)==keyed(gold))
    return dict(kind=row["kind"], sources=len(ex.v2._sources(row["text"])), label=actual,
                complete=check["complete"], reason=check["reason"], duplicate=bool(check["normalized"]),
                n_facts=len(facts), multi=any(len(k)>1 for k in predicted),
                target_link=hits, target_fact=bound,
                exact_sources=bool(clear and predicted==evidence(gold)),
                exact_facts=strict, correct=(strict if clear else actual=="ragu" and not facts))


def summarize(rows):
    keys = ("complete","duplicate","multi","target_link","target_fact","exact_sources","exact_facts","correct")
    return dict(n=len(rows), labels=dict(Counter(r["label"] for r in rows)),
                errors=dict(Counter(r["reason"] for r in rows if not r["complete"])),
                **{k:sum(r[k] for r in rows) for k in keys})


def cross_panel(probes,batch):
    rows = {r["id"]:probe(r,batch[input_id(r["text"])]) for r in probes}
    cuts = {"cross":lambda r:r["kind"]=="cross",
            "adjacent":lambda r:r["kind"]=="cross" and r["sources"]==2,
            "intervening":lambda r:r["kind"]=="cross" and r["sources"]==3,
            "separate":lambda r:r["kind"]=="separate",
            "ambiguous":lambda r:r["kind"]=="ambiguous"}
    return dict(rows=rows,groups={k:summarize([r for r in rows.values() if test(r)]) for k,test in cuts.items()})


def describe(text,raw,engine):
    if engine is ex:
        result=ex.inspect(text,raw)
        obj=result["decoded"]
    else:
        obj=raw
        result=engine.resolve(text,obj)
    facts=obj["facts"] if obj else []
    d=ex.repetitions(facts)
    return dict(label=obj["certainty"] if obj else "invalid", n=len(facts), complete=result["complete"],
                reason=result["reason"], **d)


def repeat_summary(items):
    return dict(texts=len(items), raw_facts=sum(x["n"] for x in items),
                labels=dict(Counter(x["label"] for x in items)), at_cap=sum(x["n"]==ex.CAP for x in items),
                complete=sum(x["complete"] for x in items),
                errors=dict(Counter(x["reason"] for x in items if not x["complete"])),
                **{k:dict(texts=sum(x[k]>0 for x in items), extra=sum(x[k] for x in items),
                          valid_texts=sum(x[k]>0 and x["complete"] for x in items))
                   for k in ("exact","normalized")})


def regression(cases,texts,previous,current):
    arms = {}
    for label,batch,engine in (("v2",previous,ex.v2),("v3",current,ex)):
        info = {input_id(t):describe(t,batch[input_id(t)],engine) for t in texts}
        pairs = {row["id"]:v2score._replay(row,batch,engine) for row in cases}
        summary = v2score._summary(pairs)
        arms[label] = dict(repeats=repeat_summary(list(info.values())),rows=info, pairs=summary,
                           by_group={g:v2score._summary({k:v for k,v in pairs.items() if v["group"]==g})
                                     for g in ("ringan","luas")})
    old,new=arms["v2"]["rows"], arms["v3"]["rows"]
    transitions=Counter()
    for key,a in old.items():
        b=new[key]
        if a["exact"]:
            tag=("invalid" if b["label"]=="invalid" else "still_repeated" if b["exact"] else
                 "now_clear" if b["complete"] else "not_repeated_but_held")
        else:
            tag="new_repeats" if b["exact"] else "neither"
        transitions[tag]+=1
    return dict(**arms, transitions=dict(transitions))


def score(answers):
    probes,cases,texts=groups()
    ids={input_id(r["text"]) for r in probes}
    require(set(answers)=={DEFAULT,FREE} and set(answers[FREE])==ids and
            set(answers[DEFAULT])==ids|set(map(input_id,texts)), "Model atau respons tidak lengkap.")
    panels={a:cross_panel(probes,batch) for a,batch in answers.items()}
    reg=regression(cases,texts,baseline(texts),answers[DEFAULT])
    return dict(diagnostic_only=True, confirmation=False, automatic_release=False, human_review_required=True,
                training_approval=None, human_decision=None, shared=panels, regression_8b=reg, baseline_sha256=OLD_SCORE)


def controls():
    probes,cases,texts=groups()
    oracle={input_id(r["text"]):ex.encode_reply(r["facts"],"ragu" if not r["facts"] else "lengkap")
            for r in probes}
    summary=cross_panel(probes,oracle)["groups"]
    require(all(r["correct"]==r["n"] for r in summary.values()),"Kontrol acuan lintas kalimat gagal.")
    previous=baseline(texts)
    replay={k:ex.encode_reply(v["facts"],v["certainty"]) for k,v in previous.items()}
    reg=regression(cases,texts,previous,replay)
    before,after=reg["v2"]["repeats"], reg["v3"]["repeats"]
    require((before["exact"]["texts"],before["exact"]["extra"],before["exact"]["valid_texts"])==(17,75,5)
            and after["normalized"]["valid_texts"]==0 and after["complete"]==37,
            "Pengaman duplikasi tidak konsisten.")
    require(all((r["pairs"]["b_matches"],r["pairs"]["c_leaks"])==(6,0)
                for r in (reg["v2"],reg["v3"])), "Regresi lokal berubah.")
    return dict(model_calls=0, oracle=summary, oracle_sha256=input_hash([oracle]),
                old_8b=before, same_answers_with_duplicate_guard=after, baseline_sha256=OLD_SCORE)
