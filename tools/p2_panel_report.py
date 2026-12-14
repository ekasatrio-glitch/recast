"""Verify two complete, independent SEA-LION panels on identical anonymous requests."""
from __future__ import annotations

from tools import p2_l4_finish as finish, p2_l4_verify as proof
from tools import p2_t4_fragments as fragments
from tools.p2_l4_report import metrics, save_or_check
from tools.p2_t4_series import initial, SMALL, LARGE, require
from tools.p2_t4_server import TAG, COMMIT, ARTIFACT, HASH, CUDA_HASH
from tools.pair_data import input_hash, read_report
from recast.model_identity import file_sha256


def final_panel(manifest, requests):
    folder = finish.FOLDER
    expected, _ = finish.payload()
    session = read_report(folder/"session.json")
    receipt = read_report(folder/"receipt.json")
    proof.check_receipt(session, receipt, expected, finish.START)
    from tools.p2_l4_plan import git
    require(session["revision"] == git("rev-parse","refs/tags/recast-p2-27b-l4-full^{commit}"),"Versi peluncur berbeda.")
    for file in ("manifest.json","active.json"):
        saved = read_report(folder/file)
        require(saved.get("success") is False and all(v==session[k] for k,v in saved.items() if k!="success"),
                "Manifes atau sidik sesi berbeda.")
    require(session["bundle"] == manifest["bundle"] and
            session["raw_sha256"] == file_sha256(folder/"raw.json") and
            session["run_log_sha256"] == file_sha256(folder/"run.log"),"Sidik hasil atau log berbeda.")
    log = (folder/"run.log").read_text(errors="replace").splitlines()
    markers = [f"RELEASE {ARTIFACT} {HASH}",f"SERVER {TAG} {COMMIT} L4",
               f"SUBSET {expected['selection']} 208 60", f"PAIRS {LARGE} 208",f"TEXTS {LARGE} 60 / 60"]
    require(all(log.count(k)==1 for k in markers)
            and all(x==f"RELEASE cudart-{ARTIFACT} {CUDA_HASH}" for x in log if x.startswith("RELEASE cudart-"))
            and any(x.startswith(LARGE+" SHA-256 cocok "+proof.sealion_manifest(LARGE)["sha256"]+" ") for x in log),
            "Log runtime tidak cocok.")
    raw = read_report(folder/"raw.json")
    proof.check_copies(folder,raw)
    hw = proof.check_runtime(raw,manifest,session)
    require(hw["name"] == "NVIDIA L4" and raw["models"][SMALL] is None
            and raw["settings"]["server_sha256"] == fragments._SERVER,"GPU, server atau rute keliru.")
    model = raw["models"][LARGE]
    identity = model["identity"]
    require(identity["layers"] == ["63","63"] and
            (identity["template_sha256"],identity["tokenizer_sha256"]) == fragments._FINGERPRINTS[LARGE],
            "Lapisan, templat atau tokenizer 27B berbeda.")
    require(f"READY {LARGE} ['63', '63'] {identity['slots']}" in log, "Tidak ada bukti seluruh lapisan di L4.")
    pairs = {input_hash(pair):pair for pair in requests["pairs"]}
    answers = proof._model(LARGE,model,hw,pairs,requests["extraction"][LARGE])
    for record in model["results"].values():
        for call in record["calls"]:
            fragments._metadata(call)
    for answer in model["extractions"].values():
        fragments._metadata(answer,extraction=True)
    return dict(model,decoded=answers,settings=raw["settings"]),session


def combine(small,large,requests):
    left, right = small["settings"],large["settings"]
    require({k:v for k,v in left.items() if k!="bundle"} == {k:v for k,v in right.items() if k!="bundle"}
            and left["blind"]==input_hash([requests]),"Permintaan, versi atau konfigurasi model berbeda.")
    models = {SMALL:small,LARGE:large}
    for alias, panel in models.items():
        require(panel["identity"]["alias"] == alias and panel["results"].keys()=={input_hash(p) for p in requests["pairs"]}
                and panel["decoded"].keys()==panel["extractions"].keys()==requests["extraction"][alias].keys(),
                "Cakupan panel tidak lengkap.")
    return metrics(models,{k:v["decoded"] for k,v in models.items()})


def report():
    _, requests, parts, history = initial()
    manifest, original = proof.checked_plan()
    require(requests==original,"Masukan kedua VM berbeda.")
    large, ledger = final_panel(manifest,requests)
    small = parts[SMALL]
    result = combine(small,large,requests)
    source = {SMALL:dict(archive=history[0], selection="verified_complete_8B_copy",gpu="Tesla T4"),
              LARGE:dict(selection="whole_27B_L4_panel",gpu="NVIDIA L4", raw_sha256=ledger["raw_sha256"],
                         session_sha256=file_sha256(finish.FOLDER/"session.json"),log_sha256=ledger["run_log_sha256"])}
    for alias,panel in ((SMALL,small),(LARGE,large)):
        source[alias].update(settings=panel["settings"],identity=panel["identity"],
                             results_sha256=input_hash([panel["results"]]),
                             extractions_sha256=input_hash([panel["extractions"]]))
    return dict(result,panels=source,manifest_sha256=proof.LOCK,excluded_t4_27b=len(parts[LARGE]["results"]))


if __name__=="__main__":
    result=report()
    save_or_check(finish.FOLDER/"score.json",result)
    print(result["counts"],result["gate"],result["candidate"])
