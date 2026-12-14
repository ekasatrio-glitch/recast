"""Create a self-contained Indonesian review of the paired P2 runs and optional transfer set."""
from __future__ import annotations

import argparse
from html import escape
import json
from pathlib import Path

from recast.contracts import validate
from recast.evaluation import sentences
from recast.model_identity import file_sha256
from tools.colab_benchmark import COMBINED, CORPUS, digest
from tools.p2_evidence import resolve, missing_anchor
from tools.p2_blind import broad_cases, cases, transfer_cases
from tools.p2_score import benchmark, score as replay_score
from tools.pair_data import input_hash, read_report
from tools.pilot_semantics import DIRECTIONS, MULTI_SCHEMA, SCHEMA
from tools.semantic_challenge import EDGES, FIXTURES, report as filter_report
from tools.semantic_metrics import _classify, model_metrics

EDGES_ID = {"equivalent": "A ↔ B", "changed": "A ↔ C", "cross": "B ↔ C"}
LABELS = {"supported": "Setara", "changed": "Berubah", "invalid": "Tidak valid",
          "uncertain": "Ragu"}
DIRECTION_ID = dict(LABELS, supported="Didukung")
SCREENS = {"reject": "Ditolak", "review": "Telaah", "accept": "Lolos",
           "supported": "Telaah dengan dukungan"}
FRAMES = {
    "independent_actions": "pelaku, tindakan dan objek tiap klausa",
    "paired_measurements": "kelompok, statistik, nilai dan satuan",
    "paired_counts": "tahap pengamatan dan jumlah tiap tahap",
    "session_duration": "waktu sesi, lama dan satuan",
    "strict_duration": "batas durasi yang tidak mencakup nilai ambang",
    "baseline_delta": "periode, nilai awal, arah dan besar selisih",
    "statistical_trend": "arah perubahan dan kemaknaan statistik",
    "group_outcome": "kesamaan awal dan arah perbandingan antarkelompok pada akhir studi",
    "review_delivery": "penulis, penelaah, objek dan penerima",
    "authorship_review": "penyusun, naskah dan penelaah berikutnya",
    "denial_scope": "pelaku dan kejadian yang disangkal atau tidak disangkal",
    "error_scope": "letak kesalahan dan bagian yang tidak ditemukan salah",
    "conditional_exclusion": "syarat, pemilik data dan analisis yang tetap menyertakannya",
    "exclusion_criterion": "populasi, riwayat dan kriteria eksklusi",
    "optional_explanation": "bagian formulir, pengisi dan tujuan penjelasan",
    "unanimous_consent": "pemohon, objek dan persetujuan semua pihak sebagai syarat perlu dan cukup",
}


def label_only(answer, target):
    """Secondary diagnostic only. Ignore text fidelity, keep shape and check count."""
    targets = sentences(target)
    multiple = len(targets) > 1
    try:
        if isinstance(answer, dict) and "H1" in answer:
            if answer.keys() != {f"H{i+1}" for i in range(len(targets))}:
                return "invalid"
            checks = list(answer.values())
            for vote in checks:
                if (not isinstance(vote, dict) or set(vote) != {"verdict", "explanation", "evidence_id"}
                        or vote["verdict"] not in ("changed", "uncertain", "supported")):
                    return "invalid"
        else:
            validate(answer, MULTI_SCHEMA if multiple else SCHEMA)
            checks = answer["checks"] if multiple else [answer]
        if len(checks) != len(targets):
            return "invalid"
        votes = {x["verdict"] for x in checks}
        return next(v for v in ("changed", "uncertain", "supported") if v in votes)
    except (KeyError, ValueError, TypeError):
        return "invalid"


def records(example, edge, results):
    a, b = EDGES[edge]
    for direction, (p, h) in zip(DIRECTIONS, [(a, b), (b, a)]):
        result = results[input_hash([example[p], example[h]])]
        yield direction, example[h], result


def diagnostic(examples, results):
    rows = []
    for item in examples:
        row = {field: item[field] for field in ("id", "group", "risk")}
        for edge in EDGES:
            row[edge] = {"directions": {d: label_only(r["answer"], h)
                                        for d, h, r in records(item, edge, results)}}
        rows.append(row)
    return model_metrics(rows)["overall"]


def rate(n, total):
    return f"{n / total:.1%}".replace(".0%", "%").replace(".", ",")


def breakdown(label, data):
    n = data["cases"]
    return (f'<tr><th>{label}</th><td>{data["equivalent"]["correct"]}/{n}</td>'
            f'<td>{data["changed"]["correct"]}/{n}</td><td>{data["changed"]["supported"]}/{n}</td>'
            f'<td>{data["both_correct"]}/{n}</td></tr>')


def distribution(label, obj):
    return (f'<tr><th>{label}</th>' + "".join(f'<td>{obj[key]}</td>' for key in LABELS)
            + '</tr>')


def decision(edge, result):
    if result in ("uncertain", "invalid"):
        return "pending"
    expected = "supported" if edge == "equivalent" else "changed"
    return "good" if result == expected else "miss"


def detail(edge, item, votes, gate, results):
    a, b = EDGES_ID[edge].split(" ↔ ")
    out = [f'<h4>{a} ↔ {b} · Aturan {SCREENS[gate["rule"]].lower()} '
           f'(<code>{escape(gate["reason"])}</code>) · P2 {SCREENS[gate["screen"]].lower()}</h4>']
    if gate.get("hold"):
        out.append(f'<small>Alasan penahanan P2 · <code>{escape(gate["hold"])}</code></small>')
    if "alignment" in gate:
        name = gate["alignment"]
        out.append(f'<p><b>Pemeriksaan tambahan</b> P2 mencocokkan {escape(FRAMES.get(name, name))}.</p>')
    for direction, target, result in records(item, edge, results):
        label = f"{a} → {b}" if direction == "forward" else f"{b} → {a}"
        state = votes[edge]["directions"][direction]
        out.append(f'<div><b>{label} · {DIRECTION_ID[state]}</b>')
        answer = result["answer"]
        if isinstance(answer, dict) and state != "invalid":
            if "H1" in answer:
                premise = item[EDGES[edge][0 if direction == "forward" else 1]]
                answer = resolve(premise, target, answer)
                if missing_anchor(answer):
                    out.append('<p class="miss">Ada angka atau sitasi dalam klaim yang didukung '
                               'tetapi tidak terdapat pada kutipan yang dipilih.</p>')
            for check in answer.get("checks", [answer]):
                if "sentence" in check:
                    out.append(f'<p>{DIRECTION_ID[check["verdict"]]} · {escape(check["sentence"])}</p>')
                if "evidence_id" in check:
                    out.append(f'<small>{escape(check["evidence_id"])} · karakter '
                               f'{check["start"] + 1}–{check["end"]}</small><br>')
                out.append(f'<q>{escape(check["evidence"])}</q> {escape(check["explanation"])}')
        else:
            out.append('<pre>' + escape(json.dumps(answer or result.get("error"), ensure_ascii=False,
                                                  indent=2)) + '</pre>')
        out.append('</div>')
    return "".join(out)


def card(item, model, gate, results, *, group="utama", prior=None, previous_gate=None, stratum=None):
    if not item["id"] == model["id"] == gate["id"]:
        raise ValueError("ID hasil dan teks tidak cocok.")
    preds = {edge: _classify(model[edge]["directions"]) for edge in EDGES}
    flags = [item["group"], group]
    if stratum:
        flags.append(stratum)
    if gate["changed"]["screen"] == "supported":
        flags.append("risky")
    if preds["changed"] == "supported":
        flags.append("unsafe")
    if preds["equivalent"] == "supported" and preds["changed"] == "changed":
        flags.append("both")
    if any(decision(k, preds[k]) == "pending" for k in ("changed", "equivalent")):
        flags.append("pending")
    if gate["equivalent"]["screen"] == "accept":
        flags.append("passed")
        if gate["equivalent"].get("alignment"):
            flags.append("aligned")
    elif item["group"] == "luas":
        flags.append("held")
    chips = "".join(f'<span class="{decision(edge, value)}">{EDGES_ID[edge]} · {LABELS[value]}</span>'
                    for edge, value in preds.items())
    for edge, label in (("equivalent", "B"), ("changed", "C")):
        status = gate[edge]["screen"]
        style = "pending" if status != "accept" else ("good" if label == "B" else "miss")
        chips += f'<span class="{style}">P2 {label} · {SCREENS[status]}</span>'
    texts = "".join(f'<p><b>{label}</b> {escape(item[key])}</p>'
                    for key, label in (("source", "A · Sumber"), ("equivalent", "B · Parafrasa sah"),
                                       ("changed", "C · Makna berubah")))
    if prior:
        earlier = {edge: _classify(prior[edge]["directions"]) for edge in EDGES}
        if earlier["changed"] == "changed" and preds["changed"] != "changed":
            flags.append("lost")
        if earlier["changed"] != "changed" and preds["changed"] == "changed":
            flags.append("found")
        texts += '<p class="note">Penilaian model sebelumnya · ' + ' · '.join(
            f'{EDGES_ID[k]} {LABELS[v].lower()}' for k, v in earlier.items()) + '</p>'
    if previous_gate:
        last = previous_gate["equivalent"]["screen"]
        now = gate["equivalent"]["screen"]
        texts += f'<p class="note">P2 untuk B · {SCREENS[last]} → {SCREENS[now]}</p>'
        if last != "accept" and now == "accept":
            flags.append("gained")
    info = "".join(detail(edge, item, model, gate[edge], results) for edge in EDGES)
    return (f'<details class="case" data-flags="{" ".join(flags)}"><summary>'
            f'<b>{escape(item["id"])}</b> {escape(item["risk"].replace("_", " "))} · {item["group"]} · {group}'
            + (f' · {stratum}' if stratum else '') +
            f'<div class="chips">{chips}</div></summary><section>{texts}'
            f'<details><summary>Enam jawaban SEA-LION dan keputusan P2</summary>{info}</details>'
            '</section></details>')


def read_previous(score_path, raw_path):
    """The previous gates may differ. Never recompute their results with the new rules."""
    score, raw = read_report(score_path), read_report(raw_path)
    if (score["raw_sha256"] != file_sha256(raw_path) or score["settings"] != raw["settings"]
            or raw["settings"]["source_sha256"] not in (CORPUS, COMBINED) or raw["simulation"] is not False
            or raw["digest"] != digest(raw["settings"], raw["results"])
            or score["model"] != model_metrics(score["model_rows"])
            or score["filter"] != filter_report(score["filter_rows"])
            or [row["id"] for row in score["filter_rows"]] != [e["id"] for e in cases()]
            or ("transfer" in score) != (raw["settings"]["source_sha256"] == COMBINED)):
        raise ValueError("Skor pembanding tidak cocok dengan 40 kasus dan hasil asli.")
    replay = replay_score(cases(), raw["results"])
    if replay["model_rows"] != score["model_rows"] or replay["invalid"] != score["invalid"]:
        raise ValueError("Jawaban pembanding berbeda dari putusan yang tersimpan.")
    if "transfer" in score:
        saved = score["transfer"]
        extra = replay_score(transfer_cases(), raw["results"])
        if (any(saved[k] != extra[k] for k in ("model_rows", "model", "invalid"))
                or [r["id"] for r in saved["filter_rows"]] != [e["id"] for e in transfer_cases()]
                or saved["filter"] != filter_report(saved["filter_rows"])):
            raise ValueError("Skor 12 kasus pembanding tidak cocok.")
        replay["transfer"] = extra
    return score, diagnostic(cases(), raw["results"]), replay


def comparison(data, raw, previous):
    if previous is None:
        return ""
    before, old_raw, rerun = previous
    replay = rerun["filter"]["overall"]
    a, b = before["settings"], data["settings"]
    if (any(a["model"][k] != b["model"][k] for k in ("weights_sha256", "llama_revision", "config_sha256"))
            or any(a[k] != b[k] for k in ("slots", "seed", "gpu"))):
        raise ValueError("Model dan konfigurasi pembanding berbeda.")
    if "broad" in data:
        if "transfer" not in before or a["prompt_hash"] != b["prompt_hash"]:
            raise ValueError("Gunakan pembanding 52 kasus dengan instruksi model yang sama.")
        groups = (before, rerun, data)
        matrices = [g["filter_rows"] + g["transfer"]["filter_rows"] for g in groups]
        def passed(group, stratum):
            return sum(r["group"] == stratum and r["equivalent"]["screen"] == "accept" for r in group)
        counts = [passed(g, "luas") for g in matrices]
        same = sum(
            old[edge]["directions"][direction] == new[edge]["directions"][direction]
            for name in ("utama", "transfer")
            for old, new in zip((before if name == "utama" else before[name])["model_rows"],
                                (data if name == "utama" else data[name])["model_rows"], strict=True)
            for edge in EDGES for direction in DIRECTIONS)
        return (f'<p class="note"><b>Pengaruh aturan pada 26 parafrasa luas lama.</b> '
                f'Filter sebelumnya meloloskan {counts[0]}. Dengan jawaban lama yang sama, filter baru '
                f'meloloskan {counts[1]}. Dengan inferensi ulang, jumlahnya {counts[2]}. '
                f'Pada 52 kasus lama, {same}/312 putusan satu arah model sama dengan uji sebelumnya. '
                'Bobot, instruksi, seed dan jumlah slot tetap sama.</p>')
    def row(title, report, labels):
        m = report["model"]["overall"]
        gates = report["filter"]["overall"]
        return (f'<tr><th>{title}</th><td>{m["equivalent"]["correct"] + m["changed"]["correct"]}/80</td>'
                f'<td>{m["both_correct"]}/40</td><td>{m["changed"]["supported"]}/40</td>'
                f'<td>{len(report["invalid"])}/240</td>'
                f'<td>{labels["equivalent"]["correct"] + labels["changed"]["correct"]}/80</td>'
                f'<td>{gates["equivalent"]["screen"].get("accept", 0)}/40</td></tr>')
    return ('<h2>Apa yang berubah pada 40 kasus yang sama?</h2><div class="box"><table><thead>'
            '<tr><th>Metode</th><th>Pasangan benar</th><th>Keduanya benar</th>'
            '<th>Perubahan dianggap setara</th><th>Arah tidak valid</th>'
            '<th>Label saja, benar</th><th>Sah lolos P2</th></tr></thead><tbody>'
            + row("Kutipan bebas", before, old_raw) + row("Bukti bernomor", data, raw)
            + '</tbody></table></div><p class="note">Kolom label saja mengabaikan keabsahan kutipan. '
            'Perbedaan dengan skor utama membantu memisahkan dampak format dari kemampuan membedakan makna. '
            'Instruksi dan cara pengambilan bukti berubah bersamaan. Kasus ini telah dipakai untuk perbaikan.</p>'
            '<p class="note"><b>Efek aturan saja.</b> Jika jawaban model lama dipertahankan, jumlah kasus '
            'yang mendapat dukungan P2 untuk versi yang berubah, termasuk uji silang, '
            f'beralih dari {before["filter"]["overall"]["changed_supported_for_review"]} menjadi '
            f'{replay["changed_supported_for_review"]}. Status ini tetap memerlukan telaah.</p>')


def transfer_summary(scores, heading="Uji terpisah pada 12 kasus baru"):
    if not scores:
        return ""
    rows = []
    for risk, stats in scores["model"]["by_risk"].items():
        n = stats["cases"]
        wrong = sum(m["risk"] == risk and _classify(m["changed"]["directions"]) == "supported"
                    for m in scores["model_rows"])
        passed = sum(g["risk"] == risk and g["equivalent"]["screen"] == "accept"
                     for g in scores["filter_rows"])
        rows.append(f'<tr><th>{escape(risk.capitalize())}</th><td>{stats["equivalent_supported"]}/{n}</td>'
                    f'<td>{stats["changed_detected"]}/{n}</td><td>{wrong}/{n}</td>'
                    f'<td>{stats["both_correct"]}/{n}</td><td>{passed}/{n}</td></tr>')
    m = scores["model"]["overall"]
    f = scores["filter"]["overall"]
    n = m["cases"]
    passed = f["equivalent"]["screen"].get("accept", 0)
    total = breakdown("Semua", m).removesuffix("</tr>") + f'<td>{passed}/{n}</td></tr>'
    return (f'<h2>{heading}</h2><div class="box"><table class="group"><thead><tr><th>Risiko</th>'
            '<th>Sah dikenali</th><th>Perubahan terdeteksi</th><th>Keliru dianggap setara</th>'
            '<th>Keduanya benar</th><th>Sah lolos P2</th></tr></thead><tbody>'
            + ''.join(rows) + total + '</tbody></table></div>'
            f'<p class="note">Dari {2*n} pasangan utama, {m["equivalent"]["correct"] + m["changed"]["correct"]} '
            f'benar dan {m["equivalent"]["unresolved"] + m["changed"]["unresolved"]} belum tuntas. '
            f'P2 meloloskan {f["changed"]["screen"].get("accept", 0)}/{n} perubahan terhadap sumber. '
            f'Sebanyak {len(scores["invalid"])}/{6*n} jawaban satu arah gagal validasi. '
            'Empat kasus per risiko hanya memberi indikasi awal.</p>')


def broad_groups():
    groups = read_report(FIXTURES / "p2_broad_groups.json")
    if (set(groups) != {"pola", "bebas"} or any(len(ids) != 8 for ids in groups.values())
            or set(groups["pola"] + groups["bebas"]) != {r["id"] for r in broad_cases()}):
        raise ValueError("Pembagian pola 16 kasus tidak sesuai.")
    return {key: name for name, ids in groups.items() for key in ids}


def broad_overview(data, old, strata):
    """Count joint P2 decisions per pair, not the two raw model votes."""
    first = data["filter_rows"]
    extra = data["transfer"]["filter_rows"]
    fresh = data["broad"]["filter_rows"]
    known = [r for r in first + extra if r["group"] == "luas"]
    rows = first + extra + fresh

    def passes(items, edge="equivalent"):
        return sum(r[edge]["screen"] == "accept" for r in items)

    def line(title, subset):
        n = len(subset)
        past = [old[r["id"]] for r in subset if r["id"] in old]
        last = f"{passes(past)}/{n}" if len(past) == n else "—"
        return (f'<tr><th>{title}</th><td>{last}</td><td>{passes(subset)}/{n}</td>'
                f'<td>{passes(subset, "changed")}/{n}</td><td>{passes(subset, "cross")}/{n}</td></tr>')

    body = []
    for title, part in (("40 utama", first), ("12 tambahan", extra)):
        for label in ("ringan", "luas"):
            body.append(line(f"{title} · {label}", [r for r in part if r["group"] == label]))
    for label, name in (("pola", "pola yang ditangani"), ("bebas", "susunan lain")):
        body.append(line(f"16 baru · {name}", [r for r in fresh if strata[r["id"]] == label]))
    n = len(rows)
    return (f'<div class="grid"><div><strong>{passes(known)}/{len(known)}</strong>Parafrasa luas lama lolos P2</div>'
            f'<div><strong>{passes(fresh)}/{len(fresh)}</strong>Parafrasa luas baru lolos P2</div>'
            f'<div><strong>{passes(rows, "changed")}/{n}</strong>Perubahan lolos terhadap sumber</div>'
            f'<div><strong>{passes(rows, "cross")}/{n}</strong>Perubahan lolos terhadap parafrasa sah</div></div>'
            '<h2>Apa yang lolos filter P2?</h2><p>Satu kasus berisi sumber A, parafrasa sah B dan versi C '
            'yang sengaja mengubah makna. Setiap putusan memeriksa kedua arah. Satu kasus yang sama digunakan '
            'untuk menguji C terhadap A dan terhadap B.</p>'
            '<div class="box"><table><thead><tr><th>Set dan jenis</th><th>B lolos sebelumnya</th>'
            '<th>B lolos kini</th><th>C lolos vs A</th><th>C lolos vs B</th></tr></thead><tbody>'
            + "".join(body) + '</tbody></table></div>'
            '<p class="note">Tanda — berarti tidak ada uji L4 terdahulu pada set itu. '
            'Sebanyak 52 kasus lama dipakai dalam pengembangan. Setelah aturan dikunci, dibuat 16 kasus baru. '
            'Delapan mengikuti pola yang ditangani dengan isi berbeda. Delapan memakai susunan lain. '
            'Proporsi ini dipilih untuk pengujian dan belum tentu mencerminkan naskah nyata.</p>'
            '<p>Untuk parafrasa luas yang semula tertahan, P2 dapat mencocokkan seluruh klaim dan peran '
            'setiap unsur. Jalur ini memerlukan kutipan lengkap, dua dukungan dan tidak adanya konflik '
            'khusus. Lolos P2 tetap memerlukan persetujuan manusia.</p>')


def render(examples, data, results, *, previous=None):
    overall = data["model"]["overall"]
    filters = data["filter"]["overall"]
    primary = overall["equivalent"]["correct"] + overall["changed"]["correct"]
    raw = diagnostic(examples, results)
    all_rows = [breakdown(group.capitalize(), data["model"]["by_group"][group])
                for group in ("ringan", "luas")]
    if len(examples) != len(data["model_rows"]) or len(examples) != len(data["filter_rows"]):
        raise ValueError("Jumlah hasil dan teks tidak cocok.")
    extra, fresh = data.get("transfer"), data.get("broad")
    old, gates = {}, {}
    if previous:
        for part in (previous[0], previous[0].get("transfer")):
            if part:
                old.update({m["id"]: m for m in part["model_rows"]})
                gates.update({g["id"]: g for g in part["filter_rows"]})
    strata = broad_groups() if fresh else {}
    sets = [("utama", examples, data)]
    if extra:
        sets.append(("tambahan" if fresh else "baru", transfer_cases(), extra))
    if fresh:
        sets.append(("baru", broad_cases(), fresh))
    items = "".join(card(item, m, g, results, group=group, prior=old.get(item["id"]),
                         previous_gate=gates.get(item["id"]), stratum=strata.get(item["id"]))
                    for group, texts, report in sets
                    for item, m, g in zip(texts, report["model_rows"], report["filter_rows"], strict=True))
    options = "".join(f'<option value="{name}">{len(texts)} kasus {name}</option>'
                      for name, texts, _ in sets) if extra else ""
    if fresh:
        options += ('<option value="pola">Baru · pola yang ditangani</option>'
                    '<option value="bebas">Baru · susunan lain</option>'
                    '<option value="aligned">Lolos lewat pencocokan klaim</option>'
                    '<option value="held">Parafrasa luas tertahan</option>')
        if previous:
            options += '<option value="gained">Baru lolos setelah perbaikan</option>'
    one = sum(len(sentences(item[key])) == 1 for item in examples for key in ("source", "equivalent", "changed")) * 2
    table = "".join(distribution(label, overall[k]) for k, label in
                    (("equivalent", "A ↔ B · Sah"), ("changed", "A ↔ C · Berubah"),
                     ("cross", "B ↔ C · Uji silang")))
    reviews = []
    for edge, label in (("equivalent", "Sah"), ("changed", "Berubah")):
        e = filters[edge]
        reviews.append(f'<tr><th>{label}</th><td>{e["rules"]["forward"].get("accept", 0)}</td>'
                       + "".join(f'<td>{e["screen"].get(k, 0)}</td>'
                                 for k in ("accept", "supported", "review", "reject")) + "</tr>")
    return TEMPLATE.format(
        score=rate(primary, 2 * len(examples)), primary=primary, both=overall["both_correct"],
        size=sum(len(texts) for _, texts, _ in sets),
        title="Parafrasa luas dan perubahan makna" if fresh else "Uji ulang makna dan bukti",
        overview=broad_overview(data, gates, strata) if fresh else "",
        previous=comparison(data, raw, previous), one=one,
        transfer=(transfer_summary(extra, "12 kasus regresi tambahan") +
                  transfer_summary(fresh, "16 parafrasa luas baru")) if fresh else transfer_summary(extra),
        sets=options,
        changes=('<option value="found">Perubahan kini terdeteksi</option>'
                 '<option value="lost">Perubahan tak lagi terdeteksi</option>') if previous else '',
        false=overall["changed"]["supported"], passed=filters["equivalent"]["screen"].get("accept", 0),
        groups="".join(all_rows) + breakdown("Semua", overall), table=table, reviews="".join(reviews),
        raw_equiv=raw["equivalent"]["correct"], raw_changed=raw["changed"]["correct"],
        raw_false=raw["changed"]["supported"], raw_both=raw["both_correct"], invalid=len(data["invalid"]),
        missed=filters["unsafe_rule_directions"], items=items, gpu=escape(data["settings"]["gpu"]),
        sha=escape(data["raw_sha256"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("raw", "notebook", "output"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--previous", nargs=2, type=Path, metavar=("SKOR", "HASIL"))
    args = parser.parse_args()
    data = benchmark(args.raw, args.notebook)
    previous = read_previous(*args.previous) if args.previous else None
    page = render(cases(), data, read_report(args.raw)["results"], previous=previous)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(page)


TEMPLATE = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")

if __name__ == "__main__":
    main()
