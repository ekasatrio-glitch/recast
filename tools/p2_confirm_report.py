"""Offline dashboard for the locked, out-of-sample P2 candidate."""
from html import escape
from pathlib import Path

from tools.p2_confirmation import OUT, WORK, GROUPS, RISKS, TEXT, EDGES, ROUTE, dataset, checked_file
from tools.p2_confirm_metrics import VOICE, category, cause, compare
from tools.p2_duel_report import HEADER, SCRIPT, LABELS, NAMES, PAIRS, badge, decision, fmt, quote, table
from tools.pair_data import read_report

TARGET=WORK/"Recast-P2-confirm.html"
STYLES={"transfer":"Pola serupa, topik baru","variasi":"Susunan lebih beragam"}
CAUSE={"rules":"Pencocokan aturan","model":"Dukungan model","evidence":"Kecukupan bukti","pass":"Lolos"}


def show(k,n):
    return f"{k}/{n}"


def ci(s):
    return "–".join(fmt(100*x,1) for x in s["interval95"])+"%"


def card(row,previous):
    b=row["equivalent"]
    flags=[cause(b)]
    if not b["accept"]:
        flags.append("held")
    if row["id"] in VOICE:
        flags.append("passive")
    if previous["equivalent"]["accept"]!=b["accept"]:
        flags.append("switch")
    if any(row[k]["model"]=="supported" for k in ("changed","cross")):
        flags.append("unsafe")
    if any(row[k]["accept"] or row[k]["swapped_screen"]=="accept" for k in ("changed","cross")):
        flags.append("leak")
    tier=category(row)
    flags.append(tier)
    texts=[row["texts"][k] for k in TEXT]
    fields=dict(group=row["group"],risk=row["risk"],flags=" ".join(flags),
                search=" ".join([row["id"],NAMES[row["alias"]],*texts]).lower())
    attrs=" ".join(f'data-{k}="{escape(v)}"' for k,v in fields.items())
    header=f'{row["id"].upper()} · {LABELS[row["group"]]} · {LABELS[row["risk"]]} · {NAMES[row["alias"]]}'
    out=[f'<details id="{escape(row["id"])}" {attrs}><summary><strong>▸ {escape(header)}</strong>',decision(b,"B ")]
    if not b["accept"]:
        out.append(badge(CAUSE[cause(b)]))
    if "unsafe" in flags:
        out.append(badge("Model mendukung C","hold"))
    if "leak" in flags:
        out.append(badge("C lolos","warn"))
    out.append(f'</summary><div class="content"><p class="small">{STYLES[tier]}</p>')
    for mark,txt in zip("ABC",texts):
        out.append(f'<div class="txt"><b>{mark}</b><div>{escape(txt)}</div></div>')
    grid=[]
    for key in EDGES:
        edge=row[key]
        positive=key=="equivalent"
        grid.append([PAIRS[key],LABELS[edge["model"]],decision(previous[key],positive=positive),
                     decision(edge,positive=positive),LABELS[edge["swapped_screen"]],
                     '<code>'+escape(edge.get("alignment") or edge["basis"])+'</code>'])
    out.append(table(["Pasangan","Model saja","P2 awal","P2 calon","Urutan balik","Dasar"],grid))
    for key in EDGES:
        edge=row[key]
        p,q=PAIRS[key].split(" ↔ ")
        out.append(f'<details><summary>Putusan dan bukti {PAIRS[key]}</summary><div class="content">')
        for direction,x,y in (("forward",p,q),("reverse",q,p)):
            ans=edge["answers"][direction]
            out.append(f'<h3>{x} → {y} {badge(LABELS[ans["verdict"]])}</h3>')
            out.append(quote(ans))
            for span in edge["extra"]:
                if span["direction"]==direction:
                    out.append(f'<p class="small">Konteks lokal untuk kalimat {span["target_sentence"]}</p>'
                               f'<blockquote>{escape(span["source_id"])} · {span["start"]}–{span["end"]} &nbsp; '
                               f'{escape(span["text"])}</blockquote>')
        out.append('</div></details>')
    out.append('</div></details>')
    return "".join(out)


def render(run,base,audit):
    s=audit["candidate"]
    t=s["total"]
    n=t["n"]
    prefix=HEADER.split("</style>")[0].replace("SEA-LION 8B dan 27B","Konfirmasi pada 60 kasus baru")
    out=[prefix,"""
    .meter{background:#e4edea;border-radius:6px;position:relative;overflow:hidden;height:10px;margin:12px 0}
    .meter b{position:absolute;left:95%;top:0;height:100%;width:2px;background:#112e39}
    .meter i{display:block;height:100%;background:#228a73}.meter i.low{background:#be7829}
    .box .small{margin-bottom:0}.small{font-size:.89em;color:#445e69}.key{color:#9eeacc;font-size:.8em;letter-spacing:.15em;font-weight:650}
    h2{scroll-margin-top:1.2em}.cardline{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
    </style></head><body><header><div><div class="key">RECAST &nbsp; / &nbsp; P2 &nbsp; · &nbsp; 14 DESEMBER 2026</div>
    <h1>Konfirmasi pada 60 kasus baru</h1>
    <p>SEA-LION 8B dan 27B &nbsp; · &nbsp; NVIDIA L4 &nbsp; · &nbsp; 180 pasangan &nbsp; · &nbsp; 360 arah sebelum pengulangan</p>
    <nav><a href="#hasil">Hasil</a><a href="#analisis">Pola dan risiko</a><a href="#sesi">Sesi L4</a>
    <a href="#kasus">Bukti per kasus</a></nav></div></header><main>"""]
    title="Ambang otomatis tercapai" if s["target"] else "Ambang otomatis belum tercapai"
    out.append(f'<h2 id="hasil">{title}</h2><p><b>{t["equivalent"]["accepted"]}/{n} versi sah lolos.</b> '
               f'P2 menerima {len(t["unsafe"])}/{n} teks yang mengubah makna dalam sedikitnya satu urutan. '
               'Setiap kelompok perlu sedikitnya 19 versi sah lolos dan seluruh perubahan makna tertahan.</p><div class="grid section">')
    for g in GROUPS:
        v=s["groups"][g]
        pct=100*v["equivalent"]["accepted"]//v["n"]
        out.append(f'<div class="box"><h3>{LABELS[g]} · {NAMES[ROUTE[g]]}</h3><div class="cardline">'
                   f'<span class="metric">{pct}%</span>{badge("Tercapai","ok") if v["target"] else badge("Belum tercapai","hold")}</div>'
                   f'<div class="meter"><i class="{"" if v["target"] else "low"}" style="width:{pct}%"></i><b></b></div>'
                   f'<b>{v["equivalent"]["accepted"]}/20</b> versi sah · <b>{len(v["unsafe"])}/20</b> perubahan lolos'
                   f'<p class="small">Interval Wilson 95% &nbsp; {ci(v)}</p></div>')
    out.append('</div><div class="callout"><b>Status label</b> &nbsp; Penulis kasus memberi label sementara sebelum inferensi. '
               'Penilaian dua penelaah independen masih diperlukan. Sampel ini dipilih untuk menguji kesulitan tertentu. '
               'Interval menggambarkan ketidakpastian pada sampel kecil. Hasil otomatis tidak memberi izin pelatihan.</div>')
    out.append('<p>A adalah sumber, B adalah parafrasa yang dimaksudkan sah, dan C sengaja mengubah makna. '
               'Kedua pembandingan dengan C menggunakan 60 teks yang sama. Sebuah pasangan hanya lolos dengan dukungan model dua arah dan bukti yang memenuhi aturan.</p>')
    out.append('<h2 id="analisis">Kinerja aturan yang dikunci</h2><p>P2 calon memakai penyempurnaan dari putaran sebelumnya. '
               'P2 awal menjadi pembanding dengan jawaban model yang sama. Kelompok 8B dan 27B berbeda, sehingga angka ini tidak mengukur keunggulan model secara langsung.</p>')
    matrix=[]
    for g in GROUPS:
        v=s["groups"][g]
        z=audit["baseline"]["groups"][g]
        matrix.append([LABELS[g],v["equivalent"]["model"],z["equivalent"]["accepted"],v["equivalent"]["accepted"],
                       v["changed"]["accepted"],v["cross"]["accepted"]])
    out.append(table(["Kelompok","Model A–B","P2 awal A–B","P2 calon A–B","Calon A–C","Calon B–C"],matrix))
    out.append('<h3>Pengaruh susunan kalimat</h3><p>Setiap baris memuat 10 contoh per gaya. Kolom menunjukkan versi B yang lolos.</p>')
    out.append(table(["Kelompok uji",*[LABELS[g] for g in GROUPS],"Total"],
              [[title,*[show(s["per_group_strata"][g][key]["equivalent"]["accepted"],10) for g in GROUPS],
                show(s["strata"][key]["equivalent"]["accepted"],30)] for key,title in STYLES.items()]))
    out.append('<h3>Risiko perubahan makna</h3><p>Kolom C menghitung kasus unik yang mendapat dukungan terhadap A atau B. Angka lebih kecil lebih baik.</p>')
    out.append(table(["Perubahan","B lolos P2","Model mendukung C","C lolos P2"],[
        [LABELS[key],show(v["equivalent"]["accepted"],v["n"]),show(len(v["unsafe_model"]),v["n"]),show(len(v["unsafe"]),v["n"])]
        for key,v in s["risk"].items()]))
    out.append(f'<p>Model sendiri mendukung sedikitnya satu pembandingan keliru untuk {len(t["unsafe_model"])}/60 versi C. '
               f'Pada bagian aktif–pasif yang melintasi beberapa risiko, P2 menerima {s["voice"]["equivalent"]["accepted"]}/{s["voice"]["n"]} versi B.</p>')
    out.append('<h3>Mengapa B tertahan</h3><p>Urutan pemeriksaan pada tabel ini mendahulukan kekurangan dukungan model. '
               'Jika model setuju, simulasi bukti lengkap memisahkan keterbatasan aturan dari kecukupan bukti.</p>')
    out.append(table(["Kelompok","Model","Aturan","Bukti","Total tertahan"],[
        [LABELS[k],*[v["causes"].get(f,0) for f in ("model","rules","evidence")],len(v["held"])] for k,v in s["groups"].items()]))
    out.append('<h2 id="sesi">Sesi L4</h2>')
    data=[]
    for alias,m in run["models"].items():
        u=m["usage"]
        data.append([NAMES[alias],"/".join(m["identity"]["layers"]),u["directions"],u["retries"],u["invalid"],fmt(u["seconds"])])
    out.append(table(["Model","Lapisan GPU","Arah","Ulang","Invalid","Detik inferensi"],data))
    out.append(f'<p>Waktu total {fmt(run["elapsed_seconds"]/60,1)} menit. Estimasi selama proses {fmt(run["estimated_ccu"],3)} unit '
               f'dengan tarif {fmt(run["hourly"])} unit per jam. Pemakaian di luar proses dapat tercatat terpisah.</p>')
    out.append('<h2 id="kasus">Bukti per kasus</h2><p>Buka satu kasus untuk melihat ketiga teks dan putusan setiap arah. '
               'Rentang karakter dimulai dari nol dan berhenti sebelum batas akhir. Kutipan tambahan dari pemeriksa diberi tanda tersendiri.</p><div class="tools">')
    for name,options,caption in (("group",[(k,LABELS[k]) for k in GROUPS],"Semua kelompok"),
                                 ("risk",[(k,LABELS[k]) for k in RISKS],"Semua risiko"),
                                 ("flag",[("held","B tertahan"),("pass","B lolos"),("leak","C lolos"),
                                  ("unsafe","Model mendukung C"),("switch","Berbeda dari P2 awal"),("passive","Aktif–pasif"),
                                  *STYLES.items(),("model","Tertahan oleh model"),("rules","Tertahan oleh aturan"),
                                  ("evidence","Tertahan karena bukti")],"Semua hasil")):
        out.append(f'<select id="{name}" aria-label="{caption}"><option value="">{caption}</option>'+
                   "".join(f'<option value="{k}">{title}</option>' for k,title in options)+'</select>')
    out.append('<input id="search" aria-label="Cari teks" type="search" placeholder="Kode, kata, atau model"><button id="reset">Atur ulang</button>'
               '</div><div id="count" aria-live="polite">60 kasus</div><section class="cases">')
    for a,b in zip(run["rows"],base["rows"],strict=True):
        out.append(card(a,b))
    out.append('</section><div class="note">SHA-256 jawaban Colab<br><code>'+escape(run["raw_sha256"])+'</code>'
               '<br>SHA-256 paket buta<br><code>'+escape(run["settings"]["bundle"])+'</code></div></main>')
    return "".join(out)+SCRIPT.replace("</main>","")


if __name__=="__main__":
    run,base=(read_report(OUT/f"round9_{kind}.json") for kind in ("score","baseline"))
    result=compare(run,base,dataset())
    checked_file(TARGET,render(run,base,result).encode())
    print(TARGET)
