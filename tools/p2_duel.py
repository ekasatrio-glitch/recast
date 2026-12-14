"""Prepare the two-model comparison locally. Keep all labels off Colab."""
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
from tools.colab_compare import BLIND, FIXTURE
from tools.pair_data import input_hash, load
from tools.semantic_challenge import EDGES, FIXTURES, SETS, examples

DATA = FIXTURES / "p2_comparison60.jsonl"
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
    if len(new) != 180 or "" in new or any(phrases(examples(name)) & new for name in SETS):
        raise ValueError("Teks berulang atau kosong.")
    return rows


def directions(rows):
    return [[e[x],e[y]] for e in rows for a,b in EDGES.values() for x,y in ((a,b),(b,a))]


def plan():
    rows = cases()
    # Cover four different lengths in the single-worker calibration. Randomize
    # the directions identically for both models, never send case identifiers.
    sizes = sorted(rows, key=lambda e: sum(len(e[k]) for k in TEXTS))
    first = [sizes[i] for i in (0, 19, 39, 59)]
    pairs = sorted(directions(first),key=input_hash)
    pairs += sorted(directions([e for e in rows if e not in first]),key=input_hash)
    if input_hash(pairs) != BLIND:
        raise ValueError("Arah permintaan berubah.")
    return {"source_sha256":FIXTURE,"pairs":pairs}


def bundle():
    names = [p for p in FILES if not p.startswith("tests/")]
    names.extend(["recast/indonesian_claims.py","tools/colab_compare.py","tools/p2_claims.py"])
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
            text = """# Recast P2 · Perbandingan SEA-LION 8B dan 27B
60 kasus fiktif · 360 arah per model · satu NVIDIA L4 · tanpa pemasangan Drive

Jalankan semua sel. Periksa GPU, saldo dan tarif di panel Resources. Isi perintah sekali pakai `MULAI saldo tarif batas` dengan angka desimal bertitik. Enter kosong membatalkan. Timer proses tidak membatasi biaya VM.

Kedua model menerima pasangan dan instruksi yang sama. Empat kasus pertama dijalankan satu arah sekaligus. Sisa kasus memakai hingga empat slot sekaligus. Hasil per model disimpan di VM. Unduh hasil, lalu pilih **Runtime → Disconnect and delete runtime** setelah memeriksa berkas.
"""
        elif key == "export":
            text = '''hasil = REPO / ".runtime/Recast-P2-duel.json"
if hasil.is_file():
    from google.colab import files
    laporan = json.loads(hasil.read_text())
    assert laporan["settings"]["bundle"] == SHA256 and len(laporan["models"]) == 2
    print("SHA-256 laporan", hashlib.sha256(hasil.read_bytes()).hexdigest())
    for nama, data in laporan["models"].items():
        assert len(data["results"]) == 360
        print(nama, laporan["gpu"]["name"], len(data["results"]), "arah", round(data["inference_seconds"], 2), "detik")
    files.download(str(hasil))
else:
    print("Belum ada laporan lengkap.")
'''
        text = (text.replace("Recast-P2-indexed","Recast-P2-duel").replace("recast-40-", "recast-duel-")
                .replace("tools.colab_benchmark","tools.colab_compare"))
        cell["source"] = text.splitlines(keepends=True)
    return nb


if __name__ == "__main__":
    path = ROOT.parent / "Recast_P2_duel.ipynb"
    path.write_text(json.dumps(notebook(), ensure_ascii=False,indent=1)+"\n", encoding="utf-8")
    print(path,file_sha256(path))
