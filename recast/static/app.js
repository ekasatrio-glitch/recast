"use strict";
const $ = id => document.getElementById(id);
const busyStates = new Set(["queued", "analyzing", "rewriting", "cancelling"]);
const stoppedStates = new Set(["cancelled", "interrupted", "failed"]);
const enc = new TextEncoder();
let job = null, reference = null, sourceRaw = null, pollTimer = null;
let showChanges = true, models = [];

function showError(message) {
  $("error").textContent = message;
  $("error").hidden = !message;
  if (message) $("error").scrollIntoView({ block: "nearest" });
}
async function api(path, options = {}) {
  const response = await fetch(path, { ...options, headers: { "Content-Type": "application/json" } });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "Permintaan lokal gagal.");
  return result;
}
function base64(bytes) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(",")[1]);
    reader.onerror = () => reject(new Error("Berkas tidak dapat dibaca."));
    reader.readAsDataURL(new Blob([bytes]));
  });
}
function sourceChanged() {
  const count = $("source-text").value.trim().split(/\s+/u).filter(Boolean).length;
  $("word-count").textContent = count.toLocaleString("id-ID") + " kata";
  $("example-button").hidden = count > 0 || !!job;
}
function setBusy(busy) {
  for (const id of ["mode", "analyze-button", "example-button", "source-text", "source-file", "source-format",
                    "reference-file", "model", "strength", "language", "section", "glossary"]) {
    $(id).disabled = busy || !!job;
  }
  for (const id of ["resume-button", "rewrite-button", "profile-summary", "profile-rules", "profile-avoid", "delete-button", "new-button"]) {
    $(id).disabled = busy;
  }
  $("progress-section").hidden = !busy;
}
function setStep(step) {
  for (const item of ["documents", "style", "rewrite"]) {
    if (item === step) $("step-" + item).setAttribute("aria-current", "step");
    else $("step-" + item).removeAttribute("aria-current");
  }
}
function updateMode() {
  const medical = $("mode").value === "medical", profile = $("mode").value === "profile";
  $("documents-heading").textContent = medical ? "Tulis ulang naskah medis" : "Tulis ulang dengan referensi gaya";
  $("intro").textContent = medical ? "Masukkan draf ilmiah berbahasa Indonesia untuk ditulis ulang dan diperiksa per paragraf."
    : profile ? "Tinjau ciri penulisan referensi sebelum menerapkannya pada draf." : "Model menggunakan contoh tulisan dari referensi secara langsung.";
  $("step-style").hidden = !profile;
  $("medical-context").hidden = !medical;
  for (const id of ["reference-pane", "strength-wrap", "language-wrap", "letter-a"]) $(id).hidden = medical;
  $("analyze-button").textContent = profile ? "Analisis gaya" : "Tulis ulang naskah";
  $("source-text").lang = medical ? "id" : $("language").value;
  updateModel();
}
function resetJobView() {
  clearTimeout(pollTimer);
  job = null;
  localStorage.removeItem("recast-job");
  for (const id of ["profile-section", "result-section", "progress-section", "delete-button", "new-button", "reference-preview-wrap", "resume-button"]) $(id).hidden = true;
  $("inputs").hidden = false;
  $("analyze-button").hidden = false;
  $("warnings").replaceChildren();
  setBusy(false);
  setStep("documents");
}
function clearJob() {
  resetJobView();
  showError("");
  sourceRaw = reference = null;
  for (const id of ["source-text", "source-file", "reference-file", "section", "glossary", "profile-summary", "profile-rules", "profile-avoid"]) $(id).value = "";
  for (const id of ["reference-preview", "findings", "original-output", "rewritten-output", "traits", "outcome-list"]) $(id).replaceChildren();
  $("reference-picker").classList.remove("selected");
  $("reference-name").textContent = "Pilih contoh tulisan";
  $("reference-description").textContent = "Gunakan dokumen dengan gaya penulisan yang konsisten.";
  $("source-name").textContent = "Maks. 4 MB";
  $("source-format").value = ".txt";
  $("source-format").dispatchEvent(new Event("change"));
  $("source-text").removeAttribute("data-job");
  updateMode();
  sourceChanged();
  window.scrollTo(0, 0);
  $("source-text").focus({ preventScroll: true });
}
function referenceSelected(name, description) {
  $("reference-name").textContent = name;
  $("reference-description").textContent = description;
  $("reference-picker").classList.add("selected");
}
$("mode").addEventListener("change", updateMode);
$("language").addEventListener("change", updateMode);
$("source-text").addEventListener("input", () => { sourceRaw = null; sourceChanged(); });
$("source-format").addEventListener("change", () => {
  $("format-note").textContent = $("source-format").value === ".tex" ? "Perintah LaTeX, persamaan, dan sitasi dilindungi." : "Angka, kutipan, dan sitasi dilindungi.";
});
$("source-file").addEventListener("change", async event => {
  try {
    showError(""); const file = event.target.files[0]; if (!file) return;
    if (file.size > 4 * 1024 * 1024) throw new Error("Ukuran draf maksimal 4 MB.");
    if (!/\.(txt|md|markdown|tex|latex)$/i.test(file.name)) throw new Error("Gunakan berkas teks, Markdown, atau LaTeX.");
    sourceRaw = new TextDecoder("utf-8", { fatal: true }).decode(await file.arrayBuffer());
    $("source-text").value = sourceRaw;
    $("source-name").textContent = file.name;
    $("source-format").value = /\.(tex|latex)$/i.test(file.name) ? ".tex" : /\.(md|markdown)$/i.test(file.name) ? ".md" : ".txt";
    $("source-format").dispatchEvent(new Event("change"));
    sourceChanged();
  } catch (error) { showError(error.message); }
});
$("reference-file").addEventListener("change", async event => {
  try {
    showError(""); const file = event.target.files[0]; if (!file) return;
    if (file.size > 40 * 1024 * 1024) throw new Error("Ukuran referensi maksimal 40 MB.");
    if (!/\.(docx|pdf|txt|md|markdown)$/i.test(file.name)) throw new Error("Gunakan referensi DOCX, PDF, TXT, atau Markdown.");
    reference = { name: file.name, data: await base64(await file.arrayBuffer()) };
    referenceSelected(file.name, Math.ceil(file.size / 1024).toLocaleString("id-ID") + " KB");
  } catch (error) { showError(error.message); }
});
$("reference-picker").addEventListener("keydown", event => {
  if (event.target !== $("reference-picker")) return;
  if (event.key === "Enter" || event.key === " ") { event.preventDefault(); if (!$("reference-file").disabled) $("reference-file").click(); }
});
$("example-button").addEventListener("click", async () => {
  showError("");
  const medical = $("mode").value === "medical";
  const sample = "Dalam penelitian ini, sebanyak 120 neonatus prematur diikutsertakan. Dari seluruh neonatus yang diikutsertakan dalam penelitian ini, sebanyak 18 (15%) mengalami sepsis awitan lambat.\n\nPada neonatus yang mengalami sepsis awitan lambat tersebut, didapatkan median lama rawat sebesar 24 hari (IQR 18–31).";
  $("source-text").value = medical || $("language").value === "id" ? sample : "The study included 120 preterm infants. Of these infants, 18 (15%) developed late-onset sepsis.";
  sourceRaw = null;
  $("source-format").value = ".txt";
  $("source-format").dispatchEvent(new Event("change"));
  $("source-name").textContent = "Contoh fiktif";
  sourceChanged();
  if (medical) {
    if (!$("section").value) $("section").value = "Hasil";
    return;
  }
  if (!reference) {
    const text = $("language").value === "id"
      ? "Sebagian besar peserta menjalani dua pemeriksaan. Pemeriksaan pertama dilakukan saat peserta tiba di klinik, sedangkan pemeriksaan berikutnya dilakukan sebulan kemudian.\n\nLama pengamatan berbeda antarkelompok. Oleh karena itu, kami melaporkan hasil dari setiap kelompok secara terpisah agar pembaca dapat menafsirkan temuan sesuai dengan waktu pengamatan."
      : "Most participants had two assessments. The first took place when they arrived at the clinic, and the second a month later.\n\nThe duration of follow-up varied across groups. We present the findings separately for each group so that readers can interpret the results in light of the observation period.";
    reference = { name: "contoh.txt", data: await base64(enc.encode(text)) };
    referenceSelected("Contoh referensi", "Teks ilmiah fiktif.");
  }
});
function readGlossary() {
  const terms = Object.create(null);
  for (const [index, line] of $("glossary").value.split("\n").entries()) {
    if (!line.trim()) continue;
    const at = line.indexOf("="), key = line.slice(0, at).trim(), value = line.slice(at + 1).trim();
    if (at < 1 || !key || !value || key.length > 120 || value.length > 500 || key in terms) {
      $("glossary").focus();
      throw new Error("Periksa baris " + (index + 1) + " pada glosarium. Gunakan format istilah = padanan dan tulis setiap istilah satu kali.");
    }
    terms[key] = value;
  }
  if (Object.keys(terms).length > 100) throw new Error("Glosarium melebihi 100 istilah.");
  return terms;
}
$("analyze-button").addEventListener("click", async () => {
  try {
    showError("");
    const text = sourceRaw ?? $("source-text").value;
    const mode = $("mode").value, medical = mode === "medical";
    if (!text.trim()) { $("source-text").focus(); throw new Error("Masukkan draf yang akan ditulis ulang."); }
    if (!medical && !reference) throw new Error("Pilih referensi gaya terlebih dahulu.");
    const bytes = enc.encode(text);
    if (bytes.length > 4 * 1024 * 1024) throw new Error("Ukuran draf maksimal 4 MB.");
    const settings = medical ? { language: "id", section: $("section").value.trim(), glossary: readGlossary() }
      : { language: $("language").value, strength: $("strength").value, reference };
    resetJobView(); setBusy(true);
    $("progress-label").textContent = "Menyiapkan draf…";
    const source = { name: "source" + $("source-format").value, data: await base64(bytes) };
    const created = await api("/api/jobs", { method: "POST", body: JSON.stringify({ source, mode, model: $("model").value, ...settings }) });
    localStorage.setItem("recast-job", created.id);
    await poll(created.id);
  } catch (error) { setBusy(false); showError(error.message); }
});
function renderProfile(current) {
  const profile = current.profile;
  if (!profile) return;
  $("profile-section").hidden = false;
  if ($("profile-section").dataset.profileJob !== current.id || $("profile-section").dataset.profileVersion !== JSON.stringify(profile)) {
    $("profile-summary").value = profile.summary;
    $("profile-rules").value = profile.rules.join("\n");
    $("profile-avoid").value = profile.avoid.join("\n");
    $("profile-section").dataset.profileJob = current.id;
    $("profile-section").dataset.profileVersion = JSON.stringify(profile);
    $("traits").replaceChildren();
    for (const trait of profile.traits) {
      const item = document.createElement("div"); item.className = "trait";
      const title = document.createElement("div"); title.className = "trait-title";
      const dimension = document.createElement("strong"); dimension.textContent = trait.dimension;
      const confidence = document.createElement("span"); confidence.textContent = "Keyakinan " + trait.confidence;
      const observation = document.createElement("p"); observation.textContent = trait.observation;
      title.append(dimension, confidence); item.append(title, observation);
      if (trait.evidence) { const quote = document.createElement("blockquote"); quote.textContent = trait.evidence; item.append(quote); }
      $("traits").append(item);
    }
  }
  $("download-profile").href = `/api/jobs/${current.id}/download?artifact=profile`;
}
function renderComparison(current) {
  const original = $("original-output"), rewritten = $("rewritten-output");
  if (!showChanges) {
    original.textContent = current.source_text;
    rewritten.textContent = current.output_text;
    return;
  }
  const left = document.createDocumentFragment(), right = document.createDocumentFragment();
  for (const run of RecastDiff.compare(current.source_text, current.output_text)) {
    for (const [side, target] of [["remove", left], ["add", right]]) {
      if (run.kind !== side && run.kind !== "equal") continue;
      if (run.kind === "equal") target.append(document.createTextNode(run.text));
      else {
        const highlight = document.createElement("span");
        highlight.className = side === "remove" ? "change-removed" : "change-added";
        highlight.textContent = run.text;
        target.append(highlight);
      }
    }
  }
  original.replaceChildren(left);
  rewritten.replaceChildren(right);
}
const disposition = {
  edited: "Ditulis ulang", kept: "Dipertahankan", unchanged_needs_edit: "Belum berubah, perlu ditinjau",
  source_retained: "Dikembalikan ke draf awal"
};
function roleName(model) {
  if (!model) return "Memeriksa model…";
  return model.model_role === "recast" && model.training_version ? "Recast · " + model.training_version : "Model dasar";
}
function updateModel() {
  const selected = models.find(model => model.id === $("model").value);
  $("model-role").textContent = roleName(selected);
  $("model-detail").textContent = !selected ? "" : selected.model_role === "recast" && selected.training_version
    ? "Versi pelatihan pada korpus penulis." : "Belum dilatih dengan korpus Recast.";
}
function renderResult(current) {
  const focus = $("result-section").hidden;
  $("result-section").hidden = false;
  const { report } = current;
  const findings = report.findings || [];
  const label = models.find(model => model.id === current.model)?.label || current.model;
  $("result-model").textContent = [label, report.model_role && roleName(report), current.section].filter(Boolean).join(" · ");
  $("result-status").textContent = findings.length ? "Ada " + findings.length + " catatan untuk ditinjau." : "Tidak ada masalah yang terdeteksi secara otomatis.";
  $("download-output").href = "/api/jobs/" + current.id + "/download?artifact=output";
  $("download-report").href = "/api/jobs/" + current.id + "/download?artifact=report";
  const outcomes = Object.entries(report.outcomes || {});
  $("outcomes").hidden = !outcomes.length;
  $("outcome-summary").textContent = outcomes.filter(([, value]) => value === "edited").length + " dari " + outcomes.length + " bagian ditulis ulang. Lihat rincian";
  $("outcome-list").replaceChildren(...outcomes.map(([id, status]) => {
    const li = document.createElement("li");
    li.textContent = id + " · " + (disposition[status] || status);
    return li;
  }));
  $("findings").replaceChildren();
  for (const finding of findings) {
    const detail = document.createElement("details"); detail.className = "finding";
    const summary = document.createElement("summary");
    const where = [finding.block_id, finding.related_block_id, finding.location, finding.locations]
      .flat().filter(item => typeof item === "string" || typeof item === "number");
    const name = finding.source_retained ? disposition.source_retained : (finding.type || "Catatan").replaceAll("_", " ");
    summary.textContent = [name, ...new Set(where)].join(" · ");
    const explanation = document.createElement("p"); explanation.textContent = finding.explanation;
    detail.append(summary, explanation);
    for (const [label, text] of [["Draf awal", finding.source_excerpt], ["Usulan", finding.output_excerpt]]) {
      if (text) { const quote = document.createElement("blockquote"); quote.textContent = label + " — " + text; detail.append(quote); }
    }
    $("findings").append(detail);
  }
  renderComparison(current);
  if (focus) $("result-heading").focus();
}
function render(current) {
  job = current;
  const busy = busyStates.has(current.status), stopped = stoppedStates.has(current.status);
  const finished = ["completed", "needs_review"].includes(current.status);
  const profileMode = current.mode === "profile";
  setBusy(busy);
  if ($("source-text").dataset.job !== current.id) {
    $("source-text").dataset.job = current.id;
    $("source-text").value = sourceRaw = current.source_text;
    sourceChanged();
    $("source-name").textContent = current.source.name;
    $("source-format").value = current.source.format === "latex" ? ".tex" : current.source.format === "markdown" ? ".md" : ".txt";
    $("source-format").dispatchEvent(new Event("change"));
    $("mode").value = current.mode || "profile";
    $("model").value = current.model;
    $("strength").value = current.strength;
    $("language").value = current.language || "en";
    $("section").value = current.section || "";
    $("glossary").value = Object.entries(current.glossary || {}).map(([key, text]) => key + " = " + text).join("\n");
    if (current.reference) referenceSelected(current.reference.name, "Referensi tersimpan secara lokal.");
    updateMode();
  }
  $("inputs").hidden = finished && !profileMode;
  $("delete-button").hidden = false; $("new-button").hidden = false;
  $("analyze-button").hidden = true;
  $("resume-button").hidden = !stopped || (profileMode && !!current.profile);
  $("resume-button").textContent = profileMode ? "Ulangi analisis" : "Lanjutkan penulisan";
  $("progress-label").textContent = current.stage;
  $("progress-detail").textContent = current.status === "rewriting" ? "Setiap bagian diperiksa dan disimpan." : "Pemuatan model dapat memerlukan waktu.";
  if (current.status === "rewriting") $("progress-bar").value = current.progress;
  else $("progress-bar").removeAttribute("value");
  $("cancel-button").disabled = current.status === "cancelling";
  $("reference-preview-wrap").hidden = !current.reference;
  $("reference-preview").textContent = (current.reference_preview || "") + (current.reference_preview_truncated ? "\n\n[Pratinjau dipersingkat.]" : "");
  $("warnings").replaceChildren();
  for (const warning of current.warnings || []) { const text = document.createElement("p"); text.textContent = warning; $("warnings").append(text); }
  if (profileMode && current.profile) renderProfile(current);
  setStep(finished || current.status === "rewriting" ? "rewrite" : profileMode && current.profile ? "style" : "documents");
  if (finished) renderResult(current);
  if (current.error || stopped) showError(current.error || current.stage);
  $("rewrite-button").textContent = stopped ? "Lanjutkan penulisan" : "Tulis ulang naskah";
}
async function poll(id) {
  clearTimeout(pollTimer);
  try {
    const current = await api("/api/jobs/" + id);
    render(current);
    if (busyStates.has(current.status)) pollTimer = setTimeout(() => poll(id), 1100);
  } catch (error) { setBusy(false); showError(error.message); }
}
async function submitAction(action, body = {}) {
  try {
    showError(""); setBusy(true);
    await api("/api/jobs/" + job.id + "/" + action, { method: "POST", body: JSON.stringify(body) });
    $("result-section").hidden = true;
    await poll(job.id);
  } catch (error) { setBusy(false); showError(error.message); }
}
$("rewrite-button").addEventListener("click", () => {
  const profile = structuredClone(job.profile);
  profile.summary = $("profile-summary").value.trim();
  profile.rules = $("profile-rules").value.split("\n").map(x => x.trim()).filter(Boolean);
  profile.avoid = $("profile-avoid").value.split("\n").map(x => x.trim()).filter(Boolean);
  submitAction("rewrite", { profile });
});
$("resume-button").addEventListener("click", () => submitAction(job.mode === "profile" ? "analyze" : "rewrite"));
$("cancel-button").addEventListener("click", () => { if (job) submitAction("cancel"); });
$("copy-button").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(job.output_text);
    $("copy-button").textContent = "Tersalin"; setTimeout(() => { $("copy-button").textContent = "Salin hasil"; }, 1800);
  } catch { showError("Pilih teks hasil untuk menyalinnya atau unduh naskah."); }
});
$("changes-button").addEventListener("click", () => {
  showChanges = !showChanges;
  $("changes-button").textContent = showChanges ? "Sembunyikan sorotan" : "Tampilkan sorotan";
  $("changes-button").setAttribute("aria-pressed", String(showChanges));
  if (job && job.output_text !== undefined) renderComparison(job);
});
$("delete-button").addEventListener("click", async () => {
  if (!window.confirm("Hapus naskah, hasil, dan laporan pekerjaan ini dari perangkat?")) return;
  try { await api("/api/jobs/" + job.id, { method: "DELETE" }); clearJob(); }
  catch (error) { showError(error.message); }
});
$("new-button").addEventListener("click", clearJob);
async function loadModels() {
  try {
    const result = await api("/api/models");
    const selected = job?.model || $("model").value;
    models = result.models;
    $("model").replaceChildren(...models.map(model => new Option(model.label, model.id)));
    if (models.some(model => model.id === selected)) $("model").value = selected;
    else if (job) $("model").add(new Option(selected, selected, true, true));
    updateModel();
    $("connection-text").textContent = result.available ? "Model lokal terhubung" : "Model lokal belum terhubung";
    $("connection-dot").classList.toggle("available", result.available);
    $("offline-help").hidden = result.available;
  } catch (error) { showError(error.message); }
}
$("model").addEventListener("change", updateModel);
updateMode();
loadModels();
setInterval(loadModels, 15000);
const savedJob = localStorage.getItem("recast-job");
if (savedJob && /^[a-f0-9]{32}$/.test(savedJob)) poll(savedJob);
