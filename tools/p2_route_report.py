"""Standalone Indonesian audit page for one fixed style-based model assignment."""
from argparse import ArgumentParser
from html import escape
from pathlib import Path

from tools.p2_duel_report import (HEADER, SCRIPT, LABELS, NAMES, PAIRS, badge, decision,
                                  fmt, quote, table)
from tools.p2_route_score import benchmark, GROUPS, RISKS, EDGES
from tools.p2_route_replay import replay


def fraction(run,key):
    return f'{run[key]["accepted"]}/{run["n"]}'


def card(row,more):
    b=row["equivalent"]
    c=more["equivalent"]
    flags=[]
    if not b["accept"]:
        flags.append("held")
    if not c["accept"]:
        flags.append("still")
    if b["model"]!="supported":
        flags.append("miss")
    if any(row[k]["model"]=="supported" for k in ("changed","cross")):
        flags.append("unsafe")
    if any(v[k]["accept"] or v[k]["swapped_screen"]=="accept"
           for v in (row,more) for k in ("changed","cross")):
        flags.append("leak")
    if not b["accept"] and c["accept"]:
        flags.append("new")
    if b["basis"]=="voice_bound":
        flags.append("voice")
    if b["extra"] or c["extra"]:
        flags.append("extra")
    texts=[row["texts"][key] for key in ("source","equivalent","changed")]
    fields={"group":row["group"],"risk":row["risk"],"flags":" ".join(flags),
            "search":" ".join([row["id"],NAMES[row["alias"]],*texts]).lower()}
    attrs=" ".join(f'data-{k}="{escape(v)}"' for k,v in fields.items())
    title=f'{row["id"].upper()} · {LABELS[row["group"]]} · {LABELS[row["risk"]]} · {NAMES[row["alias"]]}'
    out=[f'<details id="{escape(row["id"])}" {attrs}><summary><strong>▸ {escape(title)}</strong>',
         decision(b,"P2 utama "),decision(c,"Lanjutan ")]
    if "unsafe" in flags:
        out.append(badge("Model mendukung C","hold"))
    if "leak" in flags:
        out.append(badge("C lolos","warn"))
    out.append('</summary><div class="content">')
    for code,text in zip("ABC",texts):
        out.append(f'<div class="txt"><b>{code}</b><div>{escape(text)}</div></div>')
    items=[]
    for key in EDGES:
        edge=row[key]
        positive=key=="equivalent"
        items.append([PAIRS[key],LABELS[edge["model"]],decision(edge,positive=positive),
                      f'<code>{escape(edge["basis"])}</code>',decision(more[key],positive=positive),
                      '<code>'+escape(more[key].get("alignment") or more[key].get("attempt") or more[key]["basis"])+'</code>'])
    out.append(table(["Pasangan","Model","Utama","Alasan","Lanjutan","Aturan lanjutan"],items))
    for key in EDGES:
        edge=row[key]
        p,q=PAIRS[key].split(" ↔ ")
        out.append(f'<details><summary>Putusan dan bukti {PAIRS[key]}</summary><div class="content">')
        out.append('<p class="small">Pemeriksaan awal dalam kedua arah &nbsp; <code>'+
                   escape(edge["gate"]["reason"]+" / "+edge["gate"]["reverse_reason"])+'</code></p>')
        for name,u,v in (("forward",p,q),("reverse",q,p)):
            a=edge["answers"][name]
            out.append(f'<h3>{u} → {v} &nbsp; {badge(LABELS[a["verdict"]])}</h3>')
            out.append(quote(a))
            for variant,details in (("Utama",edge),("Lanjutan",more[key])):
                for e in details["extra"]:
                    if e["direction"]!=name:
                        continue
                    out.append(f'<p class="small">{variant} · Bukti lokal untuk kalimat {e["target_sentence"]} · '
                               f'{escape(e["relation"])}</p><blockquote><b>{e["source_id"]}</b> · '
                               f'{e["start"]}–{e["end"]} &nbsp; {escape(e["text"])}</blockquote>')
        out.append('</div></details>')
    out.append('</div></details>')
    return "".join(out)


def render(report,other):
    if (report["raw_sha256"]!=other["raw_sha256"] or report["routing"]!=other["routing"]
            or other.get("scope")!="exploratory_after_seeing_texts" or len(report["rows"])!=60):
        raise ValueError("Sumber, rute atau jenis laporan berbeda.")
    head=HEADER.replace("SEA-LION 8B dan 27B","Aktif, pasif, dan ketepatan sitasi").replace("720 penilaian","360 penilaian")
    head=head.replace("</style>",".track{height:8px;border-radius:5px;background:#e5e9e6;margin:10px 0}.track i{display:block;height:100%;border-radius:inherit;background:#10816d}.track i.low{background:#a76a0b}.small{font-size:.9em;color:#475e67}.box p{margin-bottom:0}</style>")
    v=report["total"]
    title="Target tercapai dalam uji utama" if report["meets"] else "Target per kelompok belum tercapai dalam uji utama"
    out=[head,f'<h2 id="hasil">{title}</h2>',
         '<p>SEA-LION 8B memeriksa parafrasa ringan dan luas terstruktur. SEA-LION 27B memeriksa parafrasa bebas. '
         'Setiap kelompok perlu meloloskan sedikitnya 19 dari 20 versi sah dan menahan semua perubahan makna.</p>',
         '<div class="grid section">']
    for g in GROUPS:
        s=report["groups"][g]
        alias=NAMES[report["routing"][g]]
        ratio=100*s["equivalent"]["accepted"]//s["n"]
        out.append(f'<div class="box"><h3>{LABELS[g]} · {alias}</h3><div class="metric">{fraction(s,"equivalent")} · {ratio}%</div>'
                   f'<div class="track"><i class="{"" if s["meets"] else "low"}" style="width:{ratio}%"></i></div>'
                   f'{badge("Tercapai","ok") if s["meets"] else badge("Belum tercapai","hold")}'
                   f'<p class="small">Model mendukung {s["equivalent"]["raw_supported"]}/20 versi sah. '
                   f'P2 meloloskan {len(s["unsafe_ids"])}/20 versi yang mengubah makna.</p></div>')
    out.append('</div><p><b>'+fraction(v,"equivalent")+' parafrasa sah lolos.</b> '
               f'P2 menerima {fraction(v,"changed")} perubahan terhadap sumber dan {fraction(v,"cross")} terhadap parafrasa sah. '
               f'Keduanya memakai 60 teks perubahan yang sama. Jumlah kasus unik yang lolos salah pada salah satu urutan '
               f'ialah {len(v["unsafe_ids"])}/60.</p>')
    out.append('<p class="small">A adalah sumber. B merupakan versi yang dinilai sah saat penyusunan kasus. C memiliki perubahan yang disengaja. '
               'Tiap pasangan dinilai dalam dua arah. Hanya putusan lolos yang masuk hitungan penerimaan. '
               'Model harus mendukung kedua arah dan pemeriksa harus menemukan bukti. Semua kasus fiktif dan belum ditelaah oleh dua penelaah independen.</p>')
    out.append('<h2 id="risiko">Apa yang ditahan P2</h2>'
               '<p>Kolom model menghitung dukungan dua arah sebelum pemeriksaan lokal. Untuk C, angka lebih rendah lebih baik.</p>')
    matrix=[]
    for k in RISKS:
        s=report["risks"][k]
        matrix.append([LABELS[k],s["equivalent"]["raw_supported"],fraction(s,"equivalent"),
                       s["changed"]["raw_supported"],fraction(s,"changed"),s["cross"]["raw_supported"],fraction(s,"cross")])
    out.append(table(["Perubahan C","Model A–B","P2 A–B","Model A–C","P2 A–C","Model B–C","P2 B–C"],matrix))
    out.append(f'<p>Secara keseluruhan, model sendiri mendukung sedikitnya satu pembandingan keliru untuk '
               f'{v["raw_unsafe_cases"]}/60 teks C. P2 menahan bukti yang tidak lengkap atau bertentangan. '
               'Sampel kecil ini belum cukup untuk memastikan keamanan pada naskah baru.</p>')
    out.append('<h2 id="waktu">Waktu dan kuota</h2>')
    uses=[]
    for alias,run in report["models"].items():
        u=run["usage"]
        uses.append([NAMES[alias],"/".join(run["identity"]["layers"]),u["directions"],u["retries"],
                     u["invalid"],fmt(u["seconds"]/60),fmt(u["ccu"],3)])
    out.append(table(["Model","Lapisan di L4","Arah","Ulang","Invalid","Menit inferensi","Estimasi CCU"],uses))
    out.append(f'<p>Total {fmt(report["elapsed_seconds"]/60,1)} menit dengan penyiapan selama '
               f'{fmt(report["preparation_seconds"]/60,1)} menit. Estimasi {fmt(report["estimated_ccu"],3)} unit '
               f'pada tarif {fmt(report["hourly"])} CCU per jam. Waktu VM di luar proses dikenai biaya tersendiri.</p>'
               '<p class="small">Versi 8B memakai SEA-LION v3 Llama Q6_K dan 27B memakai v4 Gemma Q4_K_M. Masing-masing menerima kelompok berbeda, sehingga skor ini tidak membandingkan kemampuan kedua model pada kasus yang sama.</p>')
    out.append('<h2 id="lanjutan">Pengujian lanjutan secara lokal</h2>'
               '<div class="callout">Aturan lanjutan dibuat setelah membaca teks uji. Semua jawaban dan kutipan model tetap sama. '
               'Gunakan hasil ini untuk pengembangan. Konfirmasi perlu memakai contoh lain.</div>')
    rows=[]
    for g in GROUPS:
        a,b=report["groups"][g],other["groups"][g]
        rows.append([LABELS[g],fraction(a,"equivalent"),fraction(b,"equivalent"),fraction(b,"changed"),
                     fraction(b,"cross"),", ".join(b["held_ids"]).upper() or "—"])
    out.append(table(["Kelompok","Utama A–B","Lanjutan A–B","Lanjutan A–C","Lanjutan B–C","B masih tertahan"],rows))
    out.append('<h2 id="kasus">Periksa 60 kasus</h2><p>Pilih kasus untuk melihat ketiga teks dan bukti. '
               'P menandai kalimat sumber pada arah yang ditampilkan. Rentang dimulai dari indeks nol dan berhenti sebelum batas akhir.</p><div class="tools">')
    for field,options,caption in (("group",[(g,LABELS[g]) for g in GROUPS],"Semua kelompok"),
                                  ("risk",[(k,LABELS[k]) for k in RISKS],"Semua risiko"),
                                  ("flag",[("held","B tertahan di uji utama"),("still","B tetap tertahan"),
                                    ("new","B lolos setelah perbaikan"),("unsafe","Model mendukung C"),
                                    ("leak","P2 meloloskan C"),("miss","B kurang dukungan model"),
                                    ("voice","Peran berhasil dicocokkan"),("extra","Ada bukti tambahan")],"Semua hasil")):
        out.append(f'<select aria-label="{caption}" id="{field}"><option value="">{caption}</option>'+
                   "".join(f'<option value="{k}">{t}</option>' for k,t in options)+'</select>')
    out.append('<input aria-label="Cari kasus" type="search" id="search" placeholder="Kode, model, atau kata"><button id="reset">Atur ulang</button></div>'
               '<div id="count" aria-live="polite">60 kasus</div><section class="cases">')
    for a,b in zip(report["rows"],other["rows"],strict=True):
        if a["id"]!=b["id"]:
            raise ValueError("ID kasus berbeda.")
        out.append(card(a,b))
    out.append('</section><div class="note">SHA-256 hasil Colab<br><code>'+escape(report["raw_sha256"])+'</code><br>SHA-256 instruksi dan kontrak bukti<br><code>'+
               escape(report["settings"]["prompt"])+'</code><p class="small">Tidak ada persetujuan ekspor atau pelatihan dari pengujian ini.</p></div>')
    return "".join(out)+SCRIPT


if __name__=="__main__":
    parser=ArgumentParser()
    for arg in ("raw","notebook","output"):
        parser.add_argument(arg,type=Path)
    args=parser.parse_args()
    if args.output.suffix!=".html" or args.output.resolve() in {args.raw.resolve(),args.notebook.resolve()}:
        raise ValueError("Pilih berkas HTML terpisah.")
    result=benchmark(args.raw,args.notebook)
    args.output.write_text(render(result,replay(args.raw,args.notebook,result)),encoding="utf-8")
