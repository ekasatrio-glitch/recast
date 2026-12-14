"""Combine independently attested, nonoverlapping T4 batches. Never pass a previous reply to a model."""
from __future__ import annotations

import argparse
import socket
import subprocess
import time
from pathlib import Path
import tempfile

from recast.model_identity import file_sha256
from tools import p2_l4_delivery as delivery, p2_l4_verify as proof
from tools import p2_t4_fragments as fragments
from tools.p2_l4_report import metrics, save_or_check
from tools.p2_t4_subset import next_selection, runner, signature
from tools.pair_data import input_hash, read_report

BASE = delivery.FOLDER
SMALL, LARGE = delivery.ALIASES


def require(ok, why):
    if not ok:
        raise ValueError(why)


def ledger(folder):
    source = folder/"session.json"
    first = read_report(source)
    if (folder/"recovery.json").exists():
        row = read_report(folder/"recovery.json")
        require(row["initial_session_sha256"] == file_sha256(source)
                and all(row.get(k) == v for k,v in first.items() if k not in ("success","cleanup_error"))
                and row["endpoint_sha256"] == first["endpoint_sha256"], "Pemulihan bukan dari VM semula.")
        return row
    return first


def authenticate(folder, selection):
    row = ledger(folder)
    expected = delivery.bundle()
    if selection is not None:
        expected["worker"] = signature(selection)
    require(file_sha256(folder/"blind.zip") == expected["bundle"] and row["gpu"] in ("Tesla T4","NVIDIA T4")
            and row["ram_free_mib"] >= 8192 and row["disk_free_bytes"] >= 32*10**9
            and row["free_mib"] >= 14000 and "cleanup_error" not in row
            and read_report(folder/"manifest.json") == dict(expected, success=False, revision=row["revision"]),
            "Sumber daya, paket atau pelepasan tidak sesuai.")
    receipt = read_report(folder/"receipt.json")
    require(file_sha256(folder/"run.log") == row["run_log_sha256"] == receipt["run_log_sha256"],
            "Sidik log tidak cocok.")
    # A capped run may contribute its individually hashed copies, never a complete score.
    if row["success"] is True:
        proof.check_receipt(row,receipt,expected,delivery.START)
        require(file_sha256(folder/"raw.json") == row["raw_sha256"], "Sidik keluaran berbeda.")
    else:
        require(receipt["success"] is False and receipt["error"] == "TimeoutExpired"
                and "raw_sha256" not in row and "raw_sha256" not in receipt,
                "Kegagalan tidak dapat dipakai untuk penggabungan.")
        proof.check_launch(row, receipt, expected, delivery.START)
    log = (folder/"run.log").read_text(errors="replace").splitlines()
    from tools.p2_t4_server import TAG, COMMIT, ARTIFACT, HASH
    require(f"RELEASE {ARTIFACT} {HASH}" in log and f"SERVER {TAG} {COMMIT} T4" in log, "Server berbeda.")
    for alias in (delivery.ALIASES if selection is None else [LARGE]):
        require(any(s.startswith(alias+" SHA-256 cocok "+proof.sealion_manifest(alias)["sha256"]+" ") for s in log),
                "Bobot tidak terverifikasi.")
    if selection is not None:
        require(f"SUBSET {input_hash([selection])} {len(selection['pairs'])} {len(selection['texts'])}" in log,
                "Pilihan permintaan berbeda.")
    return row


def info(folder, row, parts):
    return dict(folder=folder.name, revision=row["revision"], worker=row["worker"],
                session_sha256=file_sha256(folder/"session.json"), receipt_sha256=file_sha256(folder/"receipt.json"),
                endpoint_sha256=row["endpoint_sha256"], before=row["before"], after=row["after"],
                raw_sha256=row.get("raw_sha256"), log_sha256=row["run_log_sha256"],
                copies_sha256=file_sha256(folder/"copies.json") if (folder/"copies.json").is_file() else None,
                success=row["success"], method="complete" if row["success"] else "verified_copies_at_timeout",
                counts={a:dict(pairs=len(v["results"]), texts=len(v["extractions"])) for a,v in parts.items()})


def initial():
    manifest, requests = proof.checked_plan()
    manifest = dict(manifest,bundle=delivery.bundle()["bundle"])
    row = authenticate(BASE,None)
    parts = fragments.read_parts(BASE,manifest,requests)
    require(parts[SMALL]["complete"], "Bukti 8B belum lengkap.")
    if row["success"]:
        raw = read_report(BASE/"raw.json")
        proof.check_copies(BASE,raw)
        decoded = proof.verify(raw,manifest,requests,row)
        parts = {a:dict(raw["models"][a],decoded=decoded[a],settings=raw["settings"]) for a in delivery.ALIASES}
    history = [info(BASE,row,parts)]
    return manifest,requests,parts,history


def add_stage(folder, spec, manifest, requests, parts, history):
    row = authenticate(folder,spec)
    require(row["endpoint_sha256"] not in {r["endpoint_sha256"] for r in history}, "VM berulang.")
    require(row["success"] is True, "Tahap tambahan belum lengkap.")
    raw = read_report(folder/"raw.json")
    hw = proof.check_runtime(raw,manifest,row)
    require(raw["settings"] == parts[SMALL]["settings"] and raw["models"][SMALL] is None,
            "Versi berubah atau 8B diulang.")
    model = raw["models"][LARGE]
    fragments._identity(LARGE,model["identity"])
    all_pairs = {input_hash(p):p for p in requests["pairs"]}
    batch = {k:requests["extraction"][LARGE][k] for k in spec["texts"]}
    subset = {k:all_pairs[k] for k in spec["pairs"]}
    decoded = proof._model(LARGE,model,hw,subset,batch)
    proof.check_copies(folder,raw)
    append(parts[LARGE],model,decoded)
    history.append(info(folder,row,{LARGE:model}))


def append(dest, model, decoded):
    for name in ("results","extractions"):
        require(not dest[name].keys() & model[name].keys(),"Jawaban ganda.")
    require(decoded.keys() == model["extractions"].keys(), "Teks tidak lengkap.")
    for name in ("results","extractions"):
        dest[name].update(model[name])
    dest["decoded"].update(decoded)


def series():
    manifest, requests, parts, history = initial()
    large = parts[LARGE]
    while True:
        selection = next_selection(requests,large["results"],large["extractions"])
        folder = BASE.parent / f"t4_27_stage_{len(history):02d}"
        if not any(selection.values()) or not folder.exists():
            return manifest,requests,parts,history,selection,folder
        add_stage(folder,selection,manifest,requests,parts,history)


def tolerate_dns(command, refused):
    """Only retry a read when DNS failed before any authentication response."""
    log = Path.home()/".config/colab-cli/colab.log"
    def wrapped(op, *args, **kwargs):
        while True:
            try:
                socket.getaddrinfo("oauth2.googleapis.com",443)
                socket.getaddrinfo("colab.research.google.com",443)
            except socket.gaierror:
                time.sleep(20)
                continue
            pos = log.stat().st_size if log.is_file() else 0
            try:
                return command(op,*args,**kwargs)
            except refused:
                if op not in ("sessions","status","usage","download","ls") or not log.is_file():
                    raise
                with log.open("rb") as src:
                    src.seek(pos)
                    rows = src.read().splitlines()
                if (not any(b"Failed to refresh token" in line and b"NameResolutionError" in line for line in rows)
                        or any(b"invalid_grant" in line or b'HTTP/1.1" 40' in line or b'HTTP/1.1" 429' in line
                               for line in rows)):
                    raise
            except subprocess.TimeoutExpired:
                if op not in ("sessions","status","usage","download","ls"):
                    raise
            time.sleep(20)
    return wrapped


def execute(selection, folder):
    from tools import p2_l4_plan as p
    original = delivery.WORKER,delivery.FOLDER,p.launcher.command
    with tempfile.TemporaryDirectory() as tmp:
        worker = Path(tmp)/"p2_l4_capture.py"
        worker.write_bytes(runner(selection))
        try:
            delivery.WORKER,delivery.FOLDER = worker,folder
            p.launcher.command = tolerate_dns(p.launcher.command,p.launcher.Refused)
            delivery.run()
        finally:
            delivery.WORKER,delivery.FOLDER,p.launcher.command = original


def main(mode):
    manifest, requests, parts, history, selection, folder = series()
    print("T4", [(a,len(v["results"]),len(v["extractions"])) for a,v in parts.items()])
    if any(selection.values()):
        print("Tahap berikut",folder.name,len(selection["pairs"]),len(selection["texts"]),input_hash([selection]))
        if mode == "run-t4":
            execute(selection,folder)
        elif mode == "score":
            raise ValueError("Respons belum lengkap.")
        return
    if mode == "score":
        for alias,part in parts.items():
            require(set(part["results"]) == {input_hash(p) for p in requests["pairs"]}
                    and part["extractions"].keys() == requests["extraction"][alias].keys(), "Cakupan berbeda.")
        report = metrics(parts,{a:v["decoded"] for a,v in parts.items()})
        report.update(source="independent_t4_stages", stages=history, manifest_sha256=proof.LOCK,
                      bundle=manifest["bundle"], settings=parts[SMALL]["settings"],
                      results_sha256={a:input_hash([v["results"],v["extractions"]]) for a,v in parts.items()})
        save_or_check(BASE/"series-score.json",report)
        print(report["gate"],report["candidate"])


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode",choices=["check","score","run-t4"])
    main(parser.parse_args().mode)
