"""Prepare the style-routed evaluation locally. Keep all labels off Colab."""
import base64
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import subprocess
import zipfile

from recast.model_identity import file_sha256
from tools.colab_bundle import FILES, ROOT
from tools.colab_routed import BLIND, FIXTURE, COUNTS
from tools.p2_routed import ROUTE
from tools.p2_duel import cases as previous_cases
from tools.pair_data import input_hash, load
from tools.semantic_challenge import EDGES, FIXTURES, SETS, examples

DATA = FIXTURES / "p2_routed60.jsonl"
GROUPS = ("ringan", "luas", "bebas")
RISKS = ("peran", "negasi", "angka", "waktu", "sitasi")
TEXTS = ("source", "equivalent", "changed")


def cases():
    if file_sha256(DATA) != FIXTURE:
        raise ValueError("Kunci jawaban berubah.")
    rows = load(DATA)
    if (len(rows) != 60 or len({r["id"] for r in rows}) != 60
            or any(set(r) != {"id","group","risk",*TEXTS} for r in rows)
            or Counter((r["group"],r["risk"]) for r in rows) != Counter({(g,r):4 for g in GROUPS for r in RISKS})):
        raise ValueError("Periksa setiap kelompok dan label risiko.")
    def phrases(data):
        return {" ".join(e[k].casefold().split()) for e in data for k in TEXTS}
    new = phrases(rows)
    if phrases(previous_cases()) & new or len(new) != 180 or "" in new or any(phrases(examples(name)) & new for name in SETS):
        raise ValueError("Teks berulang atau kosong.")
    return rows


def directions(rows):
    return [[e[x],e[y]] for e in rows for a,b in EDGES.values() for x,y in ((a,b),(b,a))]


def plan():
    rows = cases()
    batches = {}
    for alias,n in COUNTS.items():
        batch = [e for e in rows if ROUTE[e["group"]] == alias]
        batches[alias] = sorted(directions(batch[:1]),key=input_hash)+sorted(directions(batch[1:]),key=input_hash)
        if len(batches[alias]) != n:
            raise ValueError("Jumlah permintaan untuk model berbeda.")
    if input_hash([batches]) != BLIND:
        raise ValueError("Arah permintaan berubah.")
    return {"source_sha256":FIXTURE,"batches":batches}


def bundle():
    names = [p for p in FILES if not p.startswith("tests/")]
    names.extend(["recast/indonesian_claims.py","tools/colab_compare.py","tools/p2_claims.py",
                  "tools/colab_routed.py","tools/p2_direction.py"])
    files = {"tools/__init__.py": b"", "scripts/__init__.py": b"",
             "requests.json": json.dumps(plan(),ensure_ascii=False).encode()}
    for name in names:
        path = ROOT/name
        if path.resolve() != path or not path.is_file():
            raise ValueError(name)
        files[name] = path.read_bytes()
    revision = subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    manifest = {"revision": revision,"files": {k:hashlib.sha256(v).hexdigest() for k,v in files.items() if v}}
    files["snapshot.json"] = json.dumps(manifest,sort_keys=True).encode()
    buff = io.BytesIO()
    with zipfile.ZipFile(buff, "w") as archive:
        for k,v in sorted(files.items()):
            archive.writestr(zipfile.ZipInfo(k), v, compress_type=zipfile.ZIP_DEFLATED)
    return buff.getvalue()


def notebook():
    nb = json.loads((ROOT/"notebooks/recast_p2_40.ipynb").read_text())
    nb["metadata"]["colab"]["machine_shape"] = "hm"
    payload = bundle()
    sha = hashlib.sha256(payload).hexdigest()
    for cell in nb["cells"]:
        key, text = cell["id"], "".join(cell["source"])
        if key == "snapshot":
            text = (f'#@title Paket buta · 60 triplet fiktif · SEA-LION 8B dan 27B\nSHA256 = "{sha}"\n'
                    f'PAKET = "{base64.b64encode(payload).decode()}"\n')
        elif key == "intro":
            text = """# Recast P2 · SEA-LION berdasarkan gaya parafrasa
60 kasus fiktif · 360 arah seluruhnya · satu NVIDIA L4 · tanpa pemasangan Drive

Jalankan semua sel. Periksa GPU, saldo dan tarif di panel Resources. Isi perintah sekali pakai `MULAI saldo tarif batas` dengan angka desimal bertitik. Enter kosong membatalkan. Timer proses tidak membatasi biaya VM.

8B menilai 40 kasus ringan dan luas terstruktur, 27B menilai 20 kasus bebas. Kunci jawaban tetap di komputer lokal. Enam arah pertama per model dijalankan berurutan. Sisa kasus memakai hingga empat slot sekaligus. Hasil per model disimpan di VM. Unduh hasil, lalu pilih **Runtime → Disconnect and delete runtime** setelah memeriksa berkas.
"""
        elif key == "check":
            text = (text.replace("len(read_inputs(ROOT)[1])", "{k:len(v) for k,v in read_inputs(ROOT)[1].items()}")
                    .replace("prompt_hash()", "fingerprint()"))
        elif key == "export":
            text = '''hasil = REPO / ".runtime/Recast-P2-routed.json"
if hasil.is_file():
    from google.colab import files
    laporan = json.loads(hasil.read_text())
    assert laporan["settings"]["bundle"] == SHA256 and len(laporan["models"]) == 2
    print("SHA-256 laporan", hashlib.sha256(hasil.read_bytes()).hexdigest())
    for nama, data in laporan["models"].items():
        assert len(data["results"]) == {"recast-default":240, "recast-sealion27":120}[nama]
        print(nama, laporan["gpu"]["name"], len(data["results"]), "arah", round(data["inference_seconds"], 2), "detik")
    files.download(str(hasil))
else:
    print("Belum ada laporan lengkap.")
'''
        text = (text.replace("Recast-P2-indexed","Recast-P2-routed").replace("recast-40-", "recast-route-")
                .replace("tools.colab_benchmark","tools.colab_routed"))
        cell["source"] = text.splitlines(keepends=True)
    return nb


if __name__ == "__main__":
    path = ROOT.parent / "Recast_P2_routed.ipynb"
    path.write_text(json.dumps(notebook(), ensure_ascii=False,indent=1)+"\n", encoding="utf-8")
    print(path,file_sha256(path))
