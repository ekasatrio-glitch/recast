"""Local, audited preparation and scoring for the optional P3 style adapter."""
from __future__ import annotations

import argparse
from collections import Counter
import io
import json
import math
from pathlib import Path
import re
import statistics
import zipfile

from recast.evaluation import (FUNCTION_WORDS_ID, facts, phrase_count, score, sentences,
                               style_distance, style_features, words)
from recast.medical_messages import MEDICAL_SYSTEM, paragraph_input, training_messages
from recast.pair_checks import assess_pair
from recast.protection import ProtectedDocument
from tools.draft_generation import verify_generation
from tools.heldout import checked_report
from tools.pair_data import (index_rows, input_hash, load, read_inventory, read_report,
                             validate_drafts)
from tools.style_recipe import VERSION, digest, encoded, profile, validate_job

ROOT = Path(__file__).resolve().parents[1]
PHRASES = [s.strip() for s in (ROOT/"recast/prompts/id/ai_phrases.txt").read_text().splitlines()
           if s.strip() and not s.startswith("#")]
NONPROSE = re.compile(r"(?m)^(?: {4}|\t| {0,3}(?:#{1,6}\s|>|[-+*]\s|\d+[.)]\s|~~~|"
                      r"\x60{3}|---\s*$|\||!\[|<\w|\\(?:begin|section|chapter)\b))")
SPECIAL = re.compile(r"<\||\|>|<turn\||<channel\||<bos>|<eos>")


def prose(text):
    if (not isinstance(text,str) or not text.strip() or text.strip()!=text or len(text.splitlines())!=1
            or "\x00" in text or NONPROSE.search(text) or SPECIAL.search(text)
            or text.count("|") >= 2 or len(text)>6000):
        return False
    document = ProtectedDocument(text, "markdown", whole_paragraphs=True)
    return any(block.editable for block in document.blocks) and document.assemble({}) == text


def protected(source, output):
    """Conservative text-level checks, independent of any style score."""
    if not prose(source) or not prose(output) or facts(source) != facts(output):
        return False
    try:
        document = ProtectedDocument(source, "markdown", whole_paragraphs=True)
        restored = document.restore(document.remask(document.masked, output))
        if restored != output:
            return False
        if "\\" in source+output or "$" in source+output:
            tex = ProtectedDocument(source, "latex", whole_paragraphs=True)
            if tex.restore(tex.remask(tex.masked, output)) != output:
                return False
        return True
    except ValueError:
        return False


def profile_text(texts):
    if not texts:
        raise ValueError("Tidak ada teks untuk profil.")
    ss = [sentences(p) for p in texts]
    counts = [len(s) for s in ss]
    lengths = [len(words(s)) for group in ss for s in group]
    openers = Counter(w[0] for group in ss for s in group if (w:=words(s)) and w[0] in FUNCTION_WORDS_ID)
    features = style_features(texts)
    n = max(1, features["words"])
    return dict(paragraphs=len(texts), words=features["words"],
                one_sentence_pct=round(100*counts.count(1)/len(texts),2),
                three_plus_pct=round(100*sum(k>=3 for k in counts)/len(texts),2),
                sentences_mean=round(statistics.fmean(counts),3),
                median_words=statistics.median(lengths) if lengths else None,
                sd_words=features["sentence_length_sd"],
                passive_di_estimate_per100=features["passive_di_per_100_words"],
                ai_phrases_per1000=round(1000*sum(phrase_count(t,PHRASES) for t in texts)/n,3),
                function_openers_per100={k:round(v*100/max(1,len(lengths)),2) for k,v in sorted(openers.items())})


def example():
    # Only short, synthetic placeholders. No project cases or author texts.
    rows = []
    for i,(draft,target) in enumerate((
        ("Tim mencatat jadwal pada saat rapat dimulai.", "Tim mencatat jadwal saat rapat dimulai."),
        ("Petugas mengukur suhu ruangan pada setiap pagi.", "Petugas mengukur suhu ruangan setiap pagi."))):
        rows.append(dict(key=digest(f"demo{i}".encode()), group=digest(f"g{i}".encode()),
                         messages=training_messages(paragraph_input(draft),target)))
    return dict(version=VERSION, purpose="fiction", source=digest(encoded(rows)),
                train=rows[:1], dev=rows[1:])


def audit(path):
    """Read exactly train and dev from the existing two-split export. No test keys."""
    if path.is_symlink() or (path/".recast-export.pending").exists():
        raise ValueError("Periksa folder data dan status penerbitan.")
    report = read_report(path/"build-report.json")
    if (report.get("ready") is not True or sorted(report.get("files",[])) != ["dev.jsonl","train.jsonl"]
            or report.get("test_pairs") != 0 or report.get("heldout_check") == "pending"):
        raise ValueError("Perlu ekspor train dan dev lengkap tanpa uji akhir.")
    sources,inventory = read_inventory(path)
    if {r["split"] for r in sources} != {"train","dev"}:
        raise ValueError("Gunakan direktori pengembangan terpisah.")
    versions = load(path/"ai.jsonl")
    drafts = index_rows(versions)
    validate_drafts(sources,drafts)
    verify_generation(path,sources,versions)
    heldout = checked_report(path,sources,versions)
    if (report["input_hash"]!=input_hash(sources) or report["drafts_hash"]!=input_hash(versions)
            or report["manifest_hash"]!=sources[0].get("manifest_hash")
            or report["training_prompt_sha256"]!=digest(MEDICAL_SYSTEM.encode())
            or report.get("overlap_report_hash")!=(input_hash([heldout]) if heldout else None)):
        raise ValueError("Ekspor kedaluwarsa. Jalankan build kembali.")
    if (report["manifest_hash"] and not inventory["pilot"] and
            inventory["manifest_totals"]["test"]["paragraphs"] and not heldout):
        raise ValueError("Laporan pemeriksaan lintas bagian masih diperlukan.")
    decisions = report["decisions"]
    if set(decisions)!=set(index_rows(sources)):
        raise ValueError("Laporan keputusan tidak lengkap.")
    pairs = {}
    for split in ("train","dev"):
        name = split+".jsonl"
        f = path/name
        if f.is_symlink() or digest(f.read_bytes())!=report["sha256"][name]:
            raise ValueError("Isi berkas berbeda dari ekspor.")
        part = index_rows(load(f))
        expected = {r["id"] for r in sources if r["split"]==split and decisions[r["id"]]["status"]=="accept"}
        if set(part)!=expected or len(part)!=report[split+"_pairs"]:
            raise ValueError("Ekspor memuat pasangan tanpa keputusan yang sesuai.")
        pairs[split] = part
    rows = [r for r in sources if r["id"] in pairs[r["split"]]]
    # Rebuild both contexts from accepted drafts only, with exact adjacency.
    neighbors = {(r["doc"],r["position"]):drafts[r["id"]]["ai"] for r in rows if "position" in r}
    source_hash = digest((path/"build-report.json").read_bytes())
    job = dict(version=VERSION, purpose="approved", source=source_hash, train=[], dev=[])
    summary = {"report_sha256":source_hash, "manifest":report["manifest_hash"],
               "origin":report.get("source"), "pilot":inventory.get("pilot",False)}
    for r in rows:
        key,doc,split = r["id"],r["doc"],r["split"]
        position = r.get("position")
        d = drafts[key]
        decision = decisions[key]
        if (decision["split"]!=split or decision["pair_hash"]!=input_hash([r,d]) or key in report["overlaps"]
                or not protected(d["ai"], r["original"])):
            raise ValueError("Pasangan, unsur terlindungi, atau keputusan tidak cocok. Periksa ID "+key)
        user = paragraph_input(d["ai"],section=r.get("section",""),glossary=r.get("glossary"),
                previous=neighbors.get((doc,position-1),"") if position is not None else "",
                following=neighbors.get((doc,position+1),"") if position is not None else "")
        messages = training_messages(user,r["original"])
        expected = (dict(id=key,style=d["style"],messages=messages) if split=="train" else
                    dict(id=key,file=doc,original=r["original"],ai=d["ai"],ai_source="lora-data:"+d["style"]))
        if expected != pairs[split][key]:
            raise ValueError("Draf, acuan, atau konteks tidak cocok.")
        job[split].append(dict(key=decision["pair_hash"],
                               group=input_hash([source_hash,r.get("group_id",doc)]), messages=messages))
    validate_job(job,"fit")
    for split in ("train","dev"):
        originals = [r["messages"][2]["content"] for r in job[split]]
        inputs = [json.loads(r["messages"][1]["content"])["target"] for r in job[split]]
        summary[split] = dict(groups=len({r["group"] for r in job[split]}),
                              variants=dict(Counter(drafts[k]["style"] for k in pairs[split])),
                              original=profile_text(originals), draft=profile_text(inputs),
                              distance=style_distance(style_features(inputs),style_features(originals)))
    return job,summary


def compare(job, result):
    """Conservative local diagnostic. Never treat fallback or rejected output as style gains."""
    if (result["job_sha256"]!=digest(encoded(job)) or result["version"]!=VERSION
            or result["cpu_test"] is not False or job["purpose"]!="approved"):
        raise ValueError("Hasil bukan pelatihan pada paket ini.")
    validate_job(job,"fit")
    cfg = result["config"]
    if (cfg!=profile(cfg["gpu"],"sealion8","fit",None) or result["train_pairs"]!=len(job["train"])
            or result["dev_pairs"]!=len(job["dev"])):
        raise ValueError("Rute atau jumlah data tidak cocok.")
    dev = job["dev"]
    originals = [r["messages"][2]["content"] for r in dev]
    drafts = [json.loads(r["messages"][1]["content"])["target"] for r in dev]
    out = dict(job=result["job_sha256"], original=profile_text(originals), draft=profile_text(drafts),
               loss_improved=result["improved"], best_step=result["best_step"], human_decision=None,
               training_approval=None, evaluation="dev", automatic_promotion=False)
    def summary(outputs):
        rows = [dict(id=r["key"],ai=d,original=o,recast=v)
                for r,d,o,v in zip(dev,drafts,originals,outputs,strict=True)]
        return dict(profile=profile_text(outputs),metrics=score(rows,PHRASES)["summary"])
    out["draft_baseline"] = summary(drafts)
    for name in ("base","adapted"):
        if set(result[name])!={r["key"] for r in dev}:
            raise ValueError("Keluaran dev tidak lengkap atau bercampur.")
        raw, safe, flags = [], [], Counter()
        for row,src,ref in zip(dev,drafts,originals,strict=True):
            pred = result[name][row["key"]]
            text = pred["text"]
            if not isinstance(text,str) or type(pred["complete"]) is not bool:
                raise ValueError("Jenis prediksi tidak valid.")
            raw.append(text)
            why = "eligible"
            if not pred["complete"] or not text.strip():
                why = "incomplete"
            elif text==src:
                why = "unchanged"
            elif not protected(src,text):
                why = "protection"
            elif any(assess_pair(a,b,approved_copy=True).status!="accept" for a,b in
                     ((src,text),(text,src),(ref,text),(text,ref))):
                why = "content_review"
            flags[why]+=1
            safe.append(text if why=="eligible" else src)
        # For empty/unfinished generations, raw metrics may not represent a full sample.
        valid = all(r.strip() and result[name][item["key"]]["complete"] for r,item in zip(raw,dev))
        out[name] = dict(status=dict(flags), total=len(dev), raw=summary(raw) if valid else None,
                         with_fallback=summary(safe))
        clean = flags["eligible"]+flags["unchanged"]==len(dev)
        for key in ("raw","with_fallback"):
            if out[name][key] and not clean:
                out[name][key]["metrics"]["eligible_style_gain"] = False
    a,b = out["base"],out["adapted"]
    out["beats_base_and_draft_on_dev"] = bool(
        a["raw"] and b["raw"] and b["raw"]["metrics"]["eligible_style_gain"]
        and b["raw"]["metrics"]["style_distance_recast"] < a["raw"]["metrics"]["style_distance_recast"]
        and b["with_fallback"]["metrics"]["style_distance_recast"] <
            a["with_fallback"]["metrics"]["style_distance_recast"])
    return out


def verify_archive(path, sha256, job=None):
    """Read the Colab output in memory. Never extract files or load a model."""
    if path.stat().st_size > 256*2**20:
        raise ValueError("Arsip melebihi batas hasil P3.")
    payload = path.read_bytes()
    if digest(payload) != sha256:
        raise ValueError("Sidik ZIP berbeda dari keluaran Colab.")
    mode = "probe" if job is None else "fit"
    if job is None:
        job = example()
    validate_job(job, mode)
    expected = ["result.json"]
    if mode == "fit":
        expected += ["best/adapter_config.json","best/adapter_model.safetensors"]
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        if (sorted(archive.namelist()) != sorted(expected)
                or sum(r.file_size for r in archive.infolist()) > 256*2**20):
            raise ValueError("Daftar berkas atau ukuran hasil tidak sesuai.")
        result = json.loads(archive.read("result.json"))
        cfg = result["config"]
        if (result["version"] != VERSION or result["cpu_test"] is not False
                or result["job_sha256"] != digest(encoded(job))
                or cfg != profile(cfg["gpu"],cfg["name"],mode,None)
                or result["train_pairs"] != len(job["train"]) or result["dev_pairs"] != len(job["dev"])
                or not re.fullmatch("[0-9a-f]{64}", result["adapter_sha256"])
                or result["trainable"] <= 0 or result["peak_mib"] <= 0):
            raise ValueError("Model, data, atau catatan GPU tidak sesuai.")
        steps = math.ceil(len(job["train"])/cfg["accumulation"])*cfg["epochs"]
        history = result["history"]
        if (not history or result["steps"] != steps or history[-1]["step"] != steps
                or not math.isfinite(result["initial_loss"])
                or any(not math.isfinite(r["dev_loss"]) for r in history)
                or (result["best_loss"],result["best_step"]) != min(
                    (r["dev_loss"],r["step"]) for r in history)
                or result["improved"] is not (result["best_loss"] < result["initial_loss"])):
            raise ValueError("Pembaruan atau validasi tidak lengkap.")
        if mode == "probe":
            if result["base"] != {} or result["adapted"] != {}:
                raise ValueError("Uji fiktif tidak mengekspor prediksi.")
        else:
            adapter = json.loads(archive.read("best/adapter_config.json"))
            if (digest(archive.read("best/adapter_model.safetensors")) != result["adapter_sha256"]
                    or adapter["base_model_name_or_path"] != cfg["model"]
                    or adapter["r"] != cfg["rank"] or adapter["lora_alpha"] != cfg["alpha"]
                    or sorted(adapter["target_modules"]) != sorted(cfg["targets"])):
                raise ValueError("Identitas adapter tidak sesuai.")
    return result


def private_file(path, value):
    import os
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb") as f:
        f.write(encoded(value))


def main():
    p = argparse.ArgumentParser(description="Audit, kemas, atau bandingkan adapter gaya Recast.")
    sub = p.add_subparsers(dest="cmd",required=True)
    probe = sub.add_parser("verify-probe", help="Periksa arsip uji fiktif dari Colab.")
    probe.add_argument("archive",type=Path)
    probe.add_argument("--sha256",required=True)
    for cmd in ("audit","prepare","compare"):
        action=sub.add_parser(cmd)
        action.add_argument("work",type=Path)
        if cmd=="prepare":
            action.add_argument("--approved-report",required=True,
                                help="SHA-256 laporan dengan izin data, telaah, dan persetujuan pelatihan.")
            action.add_argument("--out",type=Path,required=True)
        elif cmd=="compare":
            action.add_argument("result",type=Path)
            action.add_argument("--sha256",help="Sidik ZIP yang dicetak Colab.")
    args=p.parse_args()
    try:
        if args.cmd=="verify-probe":
            result=verify_archive(args.archive,args.sha256)
            print(json.dumps({k:result[k] for k in ("config","steps","trainable","peak_mib",
                              "initial_loss","best_loss","improved")},indent=2,ensure_ascii=False))
            return
        job,summary=audit(args.work)
        if args.cmd=="prepare":
            if args.approved_report!=job["source"]:
                raise ValueError("Persetujuan mengacu pada versi lain.")
            if args.out.resolve().is_relative_to(ROOT):
                raise ValueError("Simpan data privat di luar repo.")
            private_file(args.out,job)
            summary={"job_sha256":digest(encoded(job)), "train":len(job["train"]), "dev":len(job["dev"])}
        elif args.cmd=="compare":
            if args.result.suffix.lower()==".zip" and not args.sha256:
                raise ValueError("Masukkan --sha256 dari keluaran Colab.")
            result=verify_archive(args.result,args.sha256,job) if args.sha256 else read_report(args.result)
            summary=compare(job,result)
        print(json.dumps(summary,indent=2,ensure_ascii=False))
    except (ValueError, KeyError, TypeError, OSError, zipfile.BadZipFile) as exc:
        p.error(str(exc))


if __name__=="__main__":
    main()
