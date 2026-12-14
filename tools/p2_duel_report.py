"""Self-contained, searchable local report with separate measured and exploratory decisions."""
from __future__ import annotations

from argparse import ArgumentParser
from html import escape
from pathlib import Path

from tools.p2_duel import EDGES, GROUPS, RISKS
from tools.p2_duel_score import ALIASES, benchmark
from tools.p2_projection import replay
from tools.p2_retrieval import analyze

NAMES = dict(zip(ALIASES,["8B","27B"]))
LABELS = {"ringan":"Ringan","luas":"Luas terstruktur","bebas":"Bebas",
          "peran":"Peran","negasi":"Negasi","angka":"Angka","waktu":"Waktu","sitasi":"Sitasi",
          "changed":"Berubah","supported":"Didukung","invalid":"Tidak valid","uncertain":"Ragu",
          "rules":"Aturan","model":"Putusan model","evidence":"Bukti kurang","accepted":"Lolos",
          "accept":"Lolos","review":"Telaah","reject":"Tolak","incomplete":"Tidak lengkap"}
PAIRS = dict(zip(EDGES,["A ↔ B","A ↔ C","B ↔ C"]))
HEADER = """<!doctype html>
<html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>Recast P2 · SEA-LION 8B dan 27B</title><style>
*{box-sizing:border-box}body{margin:0;font:16px/1.6 system-ui,sans-serif;color:#18333e;background:#f5f6f1}main,header>div{max-width:1120px;padding:24px;margin:auto}header{background:#0d3240;color:#f8fafb;border-bottom:6px solid #45b999}header>div{padding-block:39px}header p{color:#d6e8ea}header a{color:#acebce;margin-right:18px}h1,h2{line-height:1.15;letter-spacing:-.03em}h1{font-size:clamp(1.9em,5vw,3.1em);margin:.28em 0}h2{margin:1.5em 0 .5em}h3{margin-top:1.1em}p{max-width:86ch;margin:8px 0}.eyebrow{color:#86e7bd;letter-spacing:.14em;font-weight:700;font-size:.8em}.callout{border-left:4px solid #c57a20;background:#fff5dc;padding:12px 18px;margin:14px 0}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(295px,100%),1fr));gap:16px}.box,details,.table{background:white;border:1px solid #d4dfdb;border-radius:10px}.box{padding:15px 18px;min-width:0}.box h3{margin:0 0 6px}.metric{font-variant-numeric:tabular-nums;font-size:1.8em;line-height:1.3;font-weight:700}.small,small{font-size:.875em;color:#49616b}table{border-collapse:collapse;text-align:right;width:100%;font-size:.92em;font-variant-numeric:tabular-nums;white-space:nowrap}.table{overflow-x:auto;margin:12px 0}th,td{padding:10px;border-bottom:1px solid #e0e7e2}th{background:#e9efeb;font-weight:600}th:first-child,td:first-child{text-align:left}tr:last-child td{border:0}.ok,.warn,.hold,.pill{display:inline-block;border-radius:5px;padding:2px 7px;font-size:.88em;font-weight:650}.ok{background:#daf3e6;color:#065441}.warn{background:#ffebe6;color:#942e1a}.hold{background:#fff1d0;color:#75460d}.pill{background:#e5edf2;color:#204659}summary{cursor:pointer;padding:12px;font-weight:600}details{margin:9px 0}details[open]>summary{background:#f1f6f5}.content{padding:0 15px 15px}.txt{display:grid;grid-template-columns:2em 1fr;gap:8px;margin-top:10px}.txt b{border:1px solid #c7d6d7;height:1.8em;width:1.8em;text-align:center;border-radius:6px}blockquote{margin:5px 0;padding:6px 10px;border-left:3px solid #77b9ad;background:#f0f6f4;font-size:.94em}code{overflow-wrap:anywhere;font-size:.88em}.vote{padding:10px 0;border-bottom:1px solid #e5eceb}.tools{display:flex;flex-wrap:wrap;gap:9px;align-items:center;margin:16px 0}select,input,button{font:inherit;color:inherit;padding:9px;border:1px solid #94aaa9;border-radius:7px;background:white;max-width:100%}input{flex:1}button{cursor:pointer;color:white;background:#174b58}.cases summary{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.cases>details>summary>strong{min-width:200px;margin-right:auto}.section{padding-block:8px}.note{margin-top:27px;padding:18px 0;border-top:1px solid #d1e3db}.small a{color:inherit}@media(max-width:640px){main,header>div{padding:17px}.box,.content{padding:10px}.grid{gap:9px}.cases summary{padding:10px}.cases>details>summary>strong{width:100%}select,input{flex:1 1 120px}h2{font-size:1.32em}}@media print{header{background:white;color:#123}header p,.eyebrow{color:inherit}.tools,nav{display:none}.table{overflow:visible}th,td{padding:5px}details{break-inside:avoid}}
</style></head><body><header><div><div class="eyebrow">RECAST / P2 &nbsp; · &nbsp; 14 DESEMBER 2026</div>
<h1>SEA-LION 8B dan 27B</h1><p>60 kasus fiktif baru &nbsp; · &nbsp; 180 pasang teks &nbsp; · &nbsp; 720 penilaian satu arah sebelum pengulangan &nbsp; · &nbsp; NVIDIA L4</p>
<nav><a href="#hasil">Hasil</a><a href="#risiko">Risiko</a><a href="#waktu">Waktu dan kuota</a><a href="#lanjutan">Eksperimen lanjutan</a><a href="#kasus">Per kasus</a></nav></div></header><main>"""
SCRIPT = """<script>
const $=k=>document.getElementById(k), cards=Array.from(document.querySelectorAll('[data-group]'));
function show(){let count=0;
 for(const el of cards){
 let ok=['group','risk'].every(k=>!$(k).value||el.dataset[k]===$(k).value);
 ok=ok&&(!$('flag').value||el.dataset.flags.split(' ').includes($('flag').value))&&el.dataset.search.includes($('search').value.trim().toLocaleLowerCase('id'));
 el.hidden=!ok;if(ok)count++;
 }$('count').textContent=count+' dari '+cards.length+' kasus';}
for(const k of ['group','risk','flag','search'])$(k).addEventListener('input',show);
$('reset').addEventListener('click',()=>{for(const k of ['group','risk','flag','search'])$(k).value='';show()});
show();
</script></main></body></html>"""


def fmt(x,digits=2):
    return f"{x:.{digits}f}".replace(".",",")


def table(labels,rows):
    return ('<div class="table"><table><thead><tr>'+''.join(f'<th scope="col">{s}</th>' for s in labels)
            +'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{s}</td>' for s in row)+'</tr>' for row in rows)
            +'</tbody></table></div>')


def badge(text,style="pill"):
    return f'<span class="{style}">{escape(str(text))}</span>'


def decision(e,name="",positive=True):
    kind=e["gate"]["screen"]
    cls="ok" if e["accepted"]==positive else ("hold" if positive else "warn")
    return badge(name+LABELS[kind],cls)


def quote(answer):
    if answer.get("error"):
        return "<p>Jawaban tidak valid.</p>"
    parts=[]
    if "initial_missing" in answer:
        parts.append('<p class="small">ID yang diminta ulang — '+escape(", ".join(answer["initial_missing"]))+'</p>')
    if answer["missing"]:
        parts.append('<p class="small">Bukti akhir belum lengkap — '+escape(", ".join(answer["missing"]))+'</p>')
    for c in answer["checks"]:
        q=''.join(f'<blockquote><b>{v["id"]}</b> · {v["start"]}–{v["end"]} &nbsp; {escape(v["text"])}</blockquote>'
                  for v in c["evidence"])
        parts.append(f'<div class="vote"><b>{c["claim_id"]}</b> {escape(c["claim"])} {q}'
                     f'{badge(LABELS[c["verdict"]])} {escape(c["explanation"])}</div>')
    return "".join(parts)


def card(rows,experiment,combination):
    e=rows[0]
    flags=[]
    if rows[0]["equivalent"]["accepted"]!=rows[1]["equivalent"]["accepted"]:
        flags.append("different")
    if any(item["equivalent"]["model"]=="changed" for item in rows):
        flags.append("miss")
    if any(item[key]["model"]=="supported" for item in rows for key in ("changed","cross")):
        flags.append("unsafe")
    if any(item[key]["accepted"] for item in rows for key in ("changed","cross")):
        flags.append("leak")
    if any(not r["equivalent"]["accepted"] for r in rows):
        flags.append("held")
    if any(alt["equivalent"]["accept"] and not r["equivalent"]["accepted"] for r,alt in zip(rows,combination)):
        flags.append("new")
    texts=[("A",e["texts"]["source"]),("B",e["texts"]["equivalent"]),("C",e["texts"]["changed"])]
    terms=escape(" ".join([e["id"]]+[s for _,s in texts]).lower(),quote=True)
    out=[f'<details id="{e["id"]}" data-group="{e["group"]}" data-risk="{e["risk"]}" data-flags="{" ".join(flags)}" '
         f'data-search="{terms}"><summary><strong>▸ {e["id"].upper()} · {LABELS[e["group"]]} · {LABELS[e["risk"]]}</strong>']
    for alias,row in zip(ALIASES,rows):
        out.append(decision(row["equivalent"],NAMES[alias]+" "))
    for flag,title,style in (("miss","Model menolak B","hold"),("unsafe","Model mendukung C","hold"),("leak","P2 meloloskan C","warn")):
        if flag in flags:
            out.append(badge(title,style))
    out.append('</summary><div class="content">')
    for marker,txt in texts:
        out.append(f'<div class="txt"><b>{marker}</b><div>{escape(txt)}</div></div>')
    summary=[]
    for edge in EDGES:
        for alias,row,alt,local in zip(ALIASES,rows,experiment,combination):
            x=row[edge]
            summary.append([PAIRS[edge],NAMES[alias],LABELS[x["first_model"]],LABELS[x["model"]],
                            ("Lengkap" if x["complete"] else "Kurang") if x["model"]=="supported" else "—",
                            decision(x,positive=edge=="equivalent"),"Lolos" if alt[edge]["accept"] else "Tahan",
                            "Lolos" if local[edge]["accept"] else "Tahan"])
    out.append(table(["Pasangan","Model","Awal","Akhir","Bukti positif","P2","Pemetaan","Dengan konteks"],summary))
    for alias,local in zip(ALIASES,combination):
        recovered=local["equivalent"]["additional"]
        if recovered:
            out.append('<details><summary>Bukti tambahan dari pencocokan lokal · '+NAMES[alias]+'</summary><div class="content">')
            for part in recovered:
                direction="A → B" if part["direction"]=="forward" else "B → A"
                out.append(f'<p class="small">{direction} · Kalimat tujuan {part["target_sentence"]} · '
                           f'{escape(part["relation"])}</p><blockquote><b>{part["source_id"]}</b> · '
                           f'{part["start"]}–{part["end"]} &nbsp; {escape(part["text"])}</blockquote>')
            out.append('</div></details>')
    for edge in EDGES:
        p,q=PAIRS[edge].split(" ↔ ")
        out.append(f'<details><summary>Putusan dan bukti {PAIRS[edge]}</summary><div class="content">')
        g=e[edge]["gate"]
        out.append('<p class="small">Aturan dua arah &nbsp; <code>'+escape(g["reason"])+" / "+escape(g["reverse_reason"])+
                   '</code> · Pencocokan <code>'+escape(g["alignment"] or "belum ditemukan")+'</code></p>')
        for direction,desc in (("forward",p+" → "+q),("reverse",q+" → "+p)):
            out.append(f'<h3>{desc}</h3><div class="grid">')
            for alias,row in zip(ALIASES,rows):
                a=row[edge]["answers"][direction]
                out.append(f'<div class="box"><b>{NAMES[alias]} · {LABELS[a["verdict"]]}</b>{quote(a)}</div>')
            out.append('</div>')
        out.append('</div></details>')
    out.append('</div></details>')
    return ''.join(out)


def render(report,extra):
    models=[report["models"][alias] for alias in ALIASES]
    variants=[extra["models"][alias] for alias in ALIASES]
    retrieval=analyze(report,extra)
    recovered=[retrieval["models"][a] for a in ALIASES]
    passed=[NAMES[a] for a in ALIASES if report["models"][a]["meets"]]
    verdict="Memenuhi syarat awal — "+", ".join(passed) if passed else "Target 95% per kelompok belum tercapai"
    out=[HEADER, f'<h2 id="hasil">{verdict}</h2>',
         '<p>Targetnya minimal 19 dari 20 parafrasa sah pada <b>setiap</b> kelompok. Satu perubahan makna yang lolos terhadap A maupun B menggugurkan hasil. Status telaah tetap dihitung sebagai tertahan.</p><div class="grid section">']
    for alias,model in zip(ALIASES,models):
        v=model["total"]
        out.append(f'<div class="box"><h3>SEA-LION {NAMES[alias]}</h3><div class="metric">{v["equivalent"]["accepted"]}/60</div>'
                   f'parafrasa sah lolos P2<p>{v["changed"]["accepted"]}/60 perubahan terhadap A lolos · '
                   f'{v["cross"]["accepted"]}/60 terhadap B</p><p class="small">Tanpa filter, model mendukung perubahan '
                   f'dalam {v["raw_unsafe_cases"]} dari 60 kasus, terhadap A atau B.</p></div>')
    out.append('</div><p>A adalah sumber, B adalah parafrasa sah dan C memuat perubahan makna. Model harus menyatakan dukungan di kedua arah. Setiap perbandingan terhadap C memakai ulang teks C yang sama.</p>')
    matrix=[]
    for group in GROUPS:
        for alias,m in zip(ALIASES,models):
            t=m["groups"][group]
            v=t["equivalent"]
            n=v["accepted"]
            matrix.append([LABELS[group],NAMES[alias],v["raw_supported"],v["evidence_complete"],v["optimistic_accept"],
                           badge(f"{n}/20 · {n*5}%","ok" if t["meets"] else "hold"),
                           t["changed"]["accepted"],t["cross"]["accepted"]])
    out.append(table(["Kelompok","Model","Dukungan B","Bukti lengkap","Batas aturan¹","P2 menerima B","C vs A lolos","C vs B lolos"],matrix))
    out.append('<p class="small">¹ Simulasi semua klaim didukung dengan bukti lengkap. Kolom ini menunjukkan batas yang diizinkan aturan pada set ini. Bukti lengkap berarti pemeriksaan otomatis atas ID, rentang dan cakupan lulus. Relevansi semantiknya belum diperiksa dua penelaah independen.</p>')
    rows=[]
    for kind in ("model","accepted"):
        both=report["difference"]["equivalent"][kind]
        rows.append(["Dukungan mentah" if kind=="model" else "Lolos P2"]+
                    [escape(", ".join(x.upper() for x in both[key]) or "—") for key in ("only_8B","only_27B")])
    out.append('<h3>Ketepatan model mentah</h3><p>Setiap model dinilai pada 180 pasangan. Pasangan B dengan C menggunakan kembali teks dari dua perbandingan utama. Jumlah ini tidak mewakili 180 kasus mandiri.</p>')
    out.append(table(["Model","B didukung","C terdeteksi vs A","C terdeteksi vs B","Benar","Ketepatan"],[
        [NAMES[n],v["total"]["equivalent"]["raw_supported"],v["total"]["changed"]["raw"].get("changed",0),
         v["total"]["cross"]["raw"].get("changed",0),str(v["total"]["raw_correct_pairs"])+"/180",
         fmt(v["total"]["raw_correct_pairs"]/1.8,1)+"%"] for n,v in zip(ALIASES,models)]))
    out.append('<h3>Kasus sah yang hasilnya berbeda</h3>'+table(["Tahap","Hanya 8B","Hanya 27B"],rows))
    out.append('<h2 id="risiko">Perubahan yang tidak terdeteksi</h2><p>Tiga kolom terakhir menghitung kasus dengan dukungan keliru terhadap C atau kelolosan C terhadap setidaknya satu pembanding. Setiap risiko terdiri atas 12 kasus.</p>')
    risk=[]
    for r in RISKS:
        x,y=[m["risks"][r] for m in models]
        risk.append([LABELS[r],x["equivalent"]["accepted"],y["equivalent"]["accepted"],
                     x["raw_unsafe_cases"],y["raw_unsafe_cases"],f'{x["p2_unsafe_cases"]} / {y["p2_unsafe_cases"]}'])
    out.append(table(["Risiko","B lolos 8B","B lolos 27B","C didukung 8B","C didukung 27B","C lolos P2 · 8B / 27B"],risk))
    out.append('<h2 id="waktu">Waktu dan kuota</h2>')
    timing=[]
    for alias,model in zip(ALIASES,models):
        u=model["usage"]
        timing.append([NAMES[alias],fmt(u["seconds"]/60,1),u["calls"],u["retries"],u["invalid"],
                       fmt(u["ccu"],3),fmt(u["ccu_per_100"],3)])
    out.append(table(["Model","Menit inferensi","Panggilan","Diulang","Tidak valid","CCU inferensi","CCU per 100 kasus"],timing))
    out.append(f'<p>Proses utama berlangsung {fmt(report["elapsed_seconds"]/60,1)} menit, termasuk persiapan '
               f'{fmt(report["preparation_seconds"]/60,1)} menit. Estimasi {fmt(report["estimated_ccu"],3)} unit '
               f'pada tarif {fmt(report["hourly"])} CCU per jam. Saldo dapat terpakai juga saat VM terhubung di luar proses.</p>')
    out.append('<p class="small">SEA-LION v3 Llama 8B Q6_K dan v4 Gemma 27B Q4_K_M memakai input, instruksi dan skema bukti yang sama. Keluarga dasar, versi pelatihan, tokenisasi dan kuantisasi berbeda. Selisih skor tidak bisa dikaitkan hanya dengan jumlah parameter.</p>')
    out.append('<h2 id="lanjutan">Eksperimen setelah melihat contoh kasus</h2><div class="callout">Versi ini diuji ulang secara lokal menggunakan jawaban yang sama. Aturannya disusun setelah meninjau kasus. Hasil hanya untuk pengembangan dan perlu dikonfirmasi pada contoh baru.</div>')
    matrix=[]
    for g in GROUPS:
        for alias,m,alt,local in zip(ALIASES,models,variants,recovered):
            stats=alt["groups"][g]
            expanded=local["groups"][g]
            matrix.append([LABELS[g],NAMES[alias],m["groups"][g]["equivalent"]["accepted"],stats["optimistic"],
                           stats["equivalent"],f'{expanded["equivalent"]}/20',expanded["changed"],expanded["cross"]])
    out.append('<p>Pemetaan mencocokkan hubungan antarklaim dengan bukti yang dipilih model. Pada kolom dengan konteks, pemeriksa juga mengambil kalimat pendukung dari sumber jika hubungannya dapat dibuktikan. Kedua putusan model harus tetap positif. Buka setiap kasus untuk membedakan kutipan model dari tambahan lokal.</p>')
    out.append(table(["Kelompok","Model","P2 awal","Batas simulasi","Pemetaan","Dengan konteks","C vs A lolos","C vs B lolos"],matrix))
    out.append('<h2 id="kasus">Telusuri 60 kasus</h2><p>Pilih satu kasus untuk melihat teks dan bukti. Huruf P menandai kalimat premis pada arah yang sedang ditampilkan. Nomor posisi menggunakan indeks karakter dari nol sampai sebelum batas akhir.</p><div class="tools">')
    for field, options, caption in [("group",[(g,LABELS[g]) for g in GROUPS],"Semua kelompok"),
                                    ("risk",[(r,LABELS[r]) for r in RISKS],"Semua risiko"),
                                    ("flag",[("different","Keputusan P2 berbeda"),("miss","Model menolak B"),("unsafe","Model mendukung C"),
                                             ("leak","P2 meloloskan C"),("held","Ada B tertahan"),
                                             ("new","B baru lolos eksperimen")],"Semua hasil")]:
        out.append(f'<select aria-label="{caption}" id="{field}"><option value="">{caption}</option>'+
                   "".join(f'<option value="{v}">{t}</option>' for v,t in options)+'</select>')
    out.append('<input aria-label="Cari kasus" type="search" id="search" placeholder="Kode atau potongan teks"><button id="reset">Atur ulang</button></div><div class="small" id="count" aria-live="polite">60 kasus</div><section class="cases">')
    for i in range(60):
        out.append(card([m["rows"][i] for m in models],[alt["rows"][i] for alt in variants],[v["rows"][i] for v in recovered]))
    out.append('</section><div class="note">SHA-256 hasil Colab<br><code>'+escape(report["raw_sha256"])+'</code><br>SHA-256 instruksi dan kontrak bukti<br><code>'+escape(report["settings"]["prompt"])+'</code><p class="small">Tidak ada keputusan ekspor atau persetujuan manusia yang diubah oleh pengujian ini.</p></div>')
    return "".join(out)+SCRIPT


def main():
    p=ArgumentParser()
    for field in ("raw","notebook","output"):
        p.add_argument(field,type=Path)
    args=p.parse_args()
    if args.output.suffix!=".html":
        raise ValueError("Gunakan berkas .html terpisah.")
    report=benchmark(args.raw,args.notebook)
    args.output.write_text(render(report,replay(report)),encoding="utf-8")


if __name__=="__main__":
    main()
