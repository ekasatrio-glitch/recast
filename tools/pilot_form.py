"""Self-contained, private review form. The exported JSONL remains untrusted input."""

from __future__ import annotations

from base64 import b64encode
from hashlib import sha256
import json


_TEXT = {"id", "packet", "pair_hash", "draft", "original", "author_text", "section_hint", "role_hint"}
_EMPTY = {"reviewer": "", "section": "", "role": "", "meaning": None, "terminology": None,
          "needs_edit": None, "critical": None, "approve": None, "reason": ""}


def render_form(rows: list[dict], *, provisional: bool) -> str:
    """Render one blank packet. Saved answers are read by the page, never embedded here."""
    if not rows or type(provisional) is not bool:
        raise ValueError("Paket telaah kosong atau statusnya tidak sah.")
    ids = set()
    for row in rows:
        if (not isinstance(row, dict) or row.keys() != _TEXT | _EMPTY.keys()
                or not all(isinstance(row[k], str) for k in _TEXT)
                or any(row[k] != v for k, v in _EMPTY.items())
                or not row["id"].strip() or row["id"] in ids
                or row["packet"] not in ("1", "2", "3") or row["packet"] != rows[0]["packet"]):
            raise ValueError("Gunakan satu paket dengan ID unik dan semua jawaban kosong.")
        ids.add(row["id"])
    # The HTML parser recognizes closing script tags even inside application/json.
    data = json.dumps(rows, ensure_ascii=True, separators=(",", ":"))
    data = data.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    script = _LOGIC + _UI
    digest = b64encode(sha256(script.encode()).digest()).decode("ascii")
    notice = ('<p class="notice"><strong>Telaah sementara.</strong> Label asli tetap dipertahankan. '
              'Hasil telaah ini tidak digunakan untuk pelatihan.</p>') if provisional else ""
    return (_PAGE.replace("@digest@", digest).replace("@notice@", notice)
            + '<script type="application/json" id="packet">' + data + "</script>\n"
            + "<script>" + script + "</script>\n</body></html>\n")


_PAGE = """<!doctype html>
<html lang="id" translate="no">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-@digest@'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Telaah paragraf · Recast</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f6f6f1;color:#213933;font:1rem/1.5 system-ui,sans-serif}
main{width:min(75rem,94%);margin:2rem auto}
h1,h2,p,fieldset,legend{margin:0;padding:0;border:0}
h1{font:normal 2.2rem/1.2 Georgia,serif}
h2{font-size:1.2rem}
header,nav,.bar,.actions,.options{display:flex;align-items:center;flex-wrap:wrap;gap:.65rem}
header,nav,.bar{justify-content:space-between}
small,.help{display:block;color:#486059;font-size:.9rem}
.tag{color:#166153;letter-spacing:.1em;text-transform:uppercase;font-size:.8rem;font-weight:750}
.notice{margin-top:.9rem;padding:.6rem 1rem;background:#fff0cf;color:#683e00;border-left:4px solid #a26b15}
button,input,select,textarea{background:white;color:inherit;font:inherit;border:1px solid #829a91;border-radius:.5rem;padding:.5rem .75rem}
button,.options label,select{cursor:pointer}
button:hover:enabled,.options label:hover{background:#eaf4ef}
button.primary,button.primary:hover:enabled{background:#125b4f;color:white;border-color:#125b4f}
button.primary:hover:enabled{background:#0b443b}
button:disabled{opacity:.53;cursor:default}
:focus-visible{outline:3px solid #b45708;outline-offset:3px}
.bar{margin:1.1rem 0}
.meter{flex:1;min-width:10rem}
progress,input[type=text],textarea{display:block;width:100%}
progress,input{accent-color:#125b4f}
.grid{display:grid;grid-template-columns:1.28fr 1fr;gap:1.2rem;align-items:start}
.panel{background:white;border:1px solid #d7ded7;border-radius:1rem;padding:clamp(.9rem,2vw,1.5rem);min-width:0}
.passage{margin-top:1.1rem;overflow-wrap:anywhere}
.author{background:#eaf4ef;padding:1rem;border-radius:.5rem}
.text{white-space:pre-wrap;margin-top:.35rem;font:1.13rem/1.65 Georgia,serif}
.context{display:grid;grid-template-columns:1fr 1fr;gap:.7rem;margin-top:.8rem}
.context label,fieldset{min-width:0;overflow-wrap:anywhere}
label,legend{font-weight:600}
label input,label textarea,.options label,small{font-weight:400}
fieldset,.reason,nav{display:block;margin-top:1rem}
.options{gap:.4rem;margin-top:.25rem}
.options label{display:flex;align-items:center;gap:.4rem;padding:.4rem .6rem;border:1px solid #c1cdc6;border-radius:.5rem}
.options label:has(:checked){background:#e0f3eb;border-color:#125b4f}
.options label:has(:disabled){cursor:default;color:#65736f}
input[type=radio]{width:1.1rem;height:1.1rem;margin:0}
[aria-invalid=true]{border:2px solid #943709}
textarea{resize:vertical}
nav{display:flex;border-top:1px solid #d7ded7;padding-top:1rem}
#message{color:#125b4f;font-weight:600}
#error{color:#943709;font-weight:600}
@media(max-width:54rem){.grid{grid-template-columns:1fr}main{margin:1rem auto}.bar>label{width:100%}}
@media(max-width:30rem){.context{grid-template-columns:1fr}.options label{flex:auto}}
</style>
</head>
<body spellcheck="false">
<main>
<header>
  <div><p class="tag">Recast · Paket <span id="number"></span> · Luring</p><h1>Telaah paragraf</h1></div>
  <div class="actions">
    <input id="file" type="file" accept=".jsonl" hidden>
    <button id="load">Buka jawaban</button>
    <button id="save">Unduh progres</button>
    <button class="primary" id="finish" disabled>Unduh hasil akhir</button>
  </div>
</header>
@notice@
<noscript>Aktifkan JavaScript di peramban untuk mengisi formulir luring ini.</noscript>
<p class="help">Halaman ini tidak menyimpan jawaban secara otomatis. Unduh progres sebelum menutup halaman.
Untuk melanjutkan, pilih “Buka jawaban” dan buka berkas JSONL. Simpan berkas di tempat pribadi.</p>
<p id="message" role="status"></p>
<p id="error" role="alert"></p>
<div class="bar">
  <label>Kode penelaah <small>Satu kode untuk semua pasangan, maks. 64 karakter</small>
    <input type="text" id="reviewer" autocomplete="off" spellcheck="false" required>
  </label>
  <div class="meter"><label for="meter" id="count"></label><progress id="meter" value="0"></progress></div>
  <label>Pasangan <select id="jump" aria-label="Pilih nomor pasangan"></select></label>
  <button id="pending">Cari yang belum selesai</button>
</div>
<div class="grid">
  <article class="panel" aria-labelledby="position">
    <h2 id="position" tabindex="-1"></h2>
    <p class="help">Gunakan gaya penulis sebagai acuan utama. Bandingkan draf dengan target.
    Periksa juga angka, satuan, negasi, tingkat kepastian, dan kaitan klaim dengan sitasi.</p>
    <section class="passage author"><strong id="authorLabel"></strong><p class="text" id="author_text"></p></section>
    <section class="passage"><strong>Draf</strong><p class="text" id="draft"></p></section>
    <section class="passage" id="edited"><strong>Target suntingan editor</strong><p class="text" id="original"></p></section>
    <p id="same" class="notice">Draf dan target identik. Jika draf masih perlu disunting, pasangan ini tidak dapat disetujui.</p>
  </article>
  <section class="panel" aria-labelledby="review">
    <h2 id="review">Penilaian</h2>
    <p class="help">Semua isian wajib. Jika bagian atau fungsi paragraf tidak jelas, tulis “tidak diketahui”.</p>
    <div class="context">
      <label>Bagian naskah<input id="section" type="text" autocomplete="off" required><small id="section_hint"></small></label>
      <label>Fungsi paragraf<input id="role" type="text" autocomplete="off" required><small id="role_hint"></small></label>
    </div>
    <div id="questions"></div>
    <label class="reason">Alasan singkat
      <textarea id="reason" rows="2" autocomplete="off" required aria-describedby="reasonHelp"></textarea>
    </label>
    <small id="reasonHelp">Jelaskan keputusan Anda dalam satu baris, maksimal 1.000 karakter.</small>
    <p id="status" role="status"></p>
    <nav aria-label="Pindah pasangan">
      <button id="prev">← Sebelumnya</button>
      <button id="next" class="primary">Berikutnya →</button>
    </nav>
  </section>
</div>
</main>
"""


_LOGIC = r"""
"use strict";
const limits = {reviewer:64, section:200, role:200, reason:1000};
const yesNo = [[true, "Ya"], [false, "Tidak"]];
const questions = {
  meaning: ["Makna draf dibandingkan dengan target", [["intact","Utuh"], ["changed","Berubah"], ["uncertain","Belum pasti"]]],
  terminology: ["Ketepatan istilah", [["correct","Tepat"], ["review","Perlu diperiksa"], ["wrong","Salah"]]],
  needs_edit: ["Apakah draf perlu disunting?", yesNo],
  critical: ["Adakah kesalahan kritis?", yesNo, "Pilih “Ya” hanya jika makna berubah atau belum pasti, atau ada istilah yang salah."],
  approve: ["Setujui pasangan ini?", yesNo, "Persetujuan memerlukan makna utuh, istilah tepat, dan tidak ada kesalahan kritis."]
};
const textFields = Object.keys(limits);
const ratings = Object.keys(questions);
function allowed(row, key) {
  if (key === "critical") return ["changed", "uncertain"].includes(row.meaning) || row.terminology === "wrong";
  if (key === "approve") return row.meaning === "intact" && row.terminology === "correct" &&
    row.critical === false && (row.draft !== row.original || row.needs_edit === false);
  return true;
}
function invalidLine(text, max) {
  return /[\x00-\x1f\x7f\x85\u2028\u2029]/.test(text) || [...text].length > max;
}
function validRating(row, key) {
  return questions[key][1].some(([choice]) => row[key] === choice) && (row[key] !== true || allowed(row, key));
}
function complete(row) {
  return textFields.every(k => row[k].trim() && !invalidLine(row[k], limits[k])) &&
    ratings.every(k => validRating(row, k));
}
function jsonl(rows) {
  return rows.map(row => JSON.stringify(row)).join("\n") + "\n";
}
function restore(text, templates) {
  const saved = text.split("\n").filter(line => line.trim()).map(line => JSON.parse(line));
  const byId = new Map(saved.map(row => [row.id, row]));
  if (saved.length !== templates.length || byId.size !== saved.length) throw Error();
  return templates.map(template => {
    const row = byId.get(template.id);
    if (!row || Object.keys(row).length !== Object.keys(template).length) throw Error();
    for (const key of Object.keys(template)) {
      const value = row[key];
      if (textFields.includes(key)) {
        if (typeof value !== "string" || (key !== "reason" && /[\r\n]/.test(value))) throw Error();
      } else if (ratings.includes(key)) {
        if (value !== null && !validRating(row, key)) throw Error();
      } else if (value !== template[key]) throw Error();
    }
    if (row.reviewer !== saved[0].reviewer) throw Error();
    return row;
  });
}
"""


_UI = r"""
const el = id => document.getElementById(id);
let rows = JSON.parse(el("packet").textContent);
let index = 0, dirty = false;
const packet = rows[0].packet;
el("number").textContent = packet;
el("meter").max = rows.length;
rows.forEach((row, i) => el("jump").add(new Option(String(i+1), String(i))));
const choices = {};
for (const [key, [question, options, hint]] of Object.entries(questions)) {
  const group = document.createElement("fieldset");
  const legend = document.createElement("legend");
  legend.textContent = question;
  const list = document.createElement("div");
  list.className = "options";
  group.append(legend, list);
  choices[key] = options.map(([value, text]) => {
    const input = document.createElement("input");
    input.type = "radio";
    input.name = key;
    input.required = true;
    input.autocomplete = "off";
    input.onchange = () => edit(key, value);
    const label = document.createElement("label");
    label.append(input, text);
    list.append(label);
    return {input, value};
  });
  if (hint) {
    const help = document.createElement("small");
    help.textContent = hint;
    group.append(help);
  }
  el("questions").append(group);
}
function update() {
  const row = rows[index];
  for (const key of ratings) {
    for (const {input, value} of choices[key]) {
      input.checked = row[key] === value;
      input.disabled = value === true && !allowed(row, key);
    }
  }
  const count = rows.filter(complete).length;
  el("count").textContent = count + " dari " + rows.length + " selesai";
  el("meter").value = count;
  el("pending").disabled = count === rows.length;
  el("finish").disabled = count !== rows.length;
  let warning = "";
  for (const key of textFields) {
    const bad = invalidLine(row[key], limits[key]);
    el(key).setAttribute("aria-invalid", String(bad));
    if (bad && !warning) {
      const names = {reviewer:"Kode penelaah", section:"Bagian naskah", role:"Fungsi paragraf", reason:"Alasan"};
      warning = names[key] + " harus satu baris, maksimal " + limits[key] + " karakter.";
    }
  }
  el("status").textContent = warning || (count === rows.length ? "Semua lengkap. Pilih “Unduh hasil akhir” di atas."
    : complete(row) ? "Penilaian lengkap." : "Penilaian belum lengkap.");
}
function edit(key, value) {
  dirty = true;
  el("message").textContent = el("error").textContent = "";
  const row = rows[index];
  if (key === "reviewer") rows.forEach(item => item.reviewer = value);
  else row[key] = value;
  for (const flag of ["critical", "approve"]) {
    if (row[flag] === true && !allowed(row, flag)) {
      row[flag] = null;
      el("message").textContent = "Pilihan sebelumnya tidak lagi sesuai. Jawab kembali pertanyaan “" + questions[flag][0] + "”";
    }
  }
  update();
}
function show(i, focus = true) {
  index = i;
  const row = rows[i];
  el("jump").value = String(i);
  el("position").textContent = "Pasangan " + (i+1) + " dari " + rows.length;
  const authorTarget = row.author_text === row.original;
  el("authorLabel").textContent = authorTarget ? "Teks penulis · Target" : "Teks penulis · Acuan gaya";
  el("edited").hidden = authorTarget;
  el("same").hidden = row.draft !== row.original;
  for (const k of ["draft", "author_text", "original"]) el(k).textContent = row[k];
  for (const k of ["section_hint", "role_hint"]) el(k).textContent = row[k] ? "Petunjuk · " + row[k] : "";
  for (const key of textFields) el(key).value = row[key];
  el("prev").disabled = i === 0;
  el("next").disabled = i === rows.length - 1;
  update();
  if (focus) el("position").focus();
}
for (const key of textFields) el(key).oninput = () => edit(key, el(key).value);
el("prev").onclick = () => show(index-1);
el("next").onclick = () => show(index+1);
el("jump").onchange = () => show(Number(el("jump").value));
el("pending").onclick = () => {
  const code = rows[index].reviewer;
  if (!code.trim() || invalidLine(code, limits.reviewer)) return el("reviewer").focus();
  for (let step = 1; step <= rows.length; step++) {
    const i = (index + step) % rows.length;
    if (!complete(rows[i])) return show(i);
  }
};
el("load").onclick = () => el("file").click();
el("file").onchange = async () => {
  const file = el("file").files[0];
  if (!file) return;
  el("file").value = "";
  el("error").textContent = el("message").textContent = "";
  try {
    const text = new TextDecoder("utf-8", {fatal:true}).decode(await file.arrayBuffer());
    const saved = restore(text, rows);
    if (dirty && !confirm("Ganti jawaban yang belum diunduh dengan isi berkas ini?")) return;
    rows = saved;
    dirty = false;
    show(Math.max(0, rows.findIndex(row => !complete(row))), false);
    el("message").textContent = "Jawaban dibuka. Periksa kode penelaah sebelum melanjutkan.";
  } catch {
    el("error").textContent = "Berkas tidak cocok. Gunakan JSONL dari paket ini dengan semua pasangan dan satu kode penelaah.";
  }
};
function download(final) {
  if (final && !rows.every(complete)) return;
  const link = document.createElement("a");
  link.download = "pilot-" + (final ? "answer-" : "progress-") + packet + ".jsonl";
  link.href = URL.createObjectURL(new Blob([jsonl(rows)], {type:"application/x-ndjson"}));
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  dirty = false;
  el("error").textContent = "";
  el("message").textContent = "Periksa unduhan " + link.download + " sebelum menutup halaman.";
}
el("save").onclick = () => download(false);
el("finish").onclick = () => download(true);
window.addEventListener("beforeunload", event => {
  if (dirty) { event.preventDefault(); event.returnValue = true; }
});
show(0, false);
"""
