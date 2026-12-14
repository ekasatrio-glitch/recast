"""Embed the reviewed P2 runtime in one notebook without publishing a checkout."""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "notebooks/recast_colab.ipynb"
# Explicit paths only. Neither working directories nor arbitrary Python, JSON or text files are copied.
MODULES = {
    "recast": """__init__ contracts documents equivalence evaluation indonesian_alignment
        indonesian_bindings indonesian_clauses indonesian_comparisons indonesian_counts indonesian_editorial
        indonesian_frames indonesian_observations indonesian_pairs indonesian_reports indonesian_units llm medical
        medical_messages medical_review model_identity pair_checks pipeline protection storage""",
    "tools": """colab_setup colab_smoke corpus_overlap pair_data pair_export pilot_baseline
        pilot_semantics p2_evidence semantic_challenge""",
    "scripts": "launch",
}
FILES = ["config/colab-models.json", "config/models-colab.ini", "tests/fixtures/p2_development.jsonl",
         "recast/prompts/id/ai_phrases.txt"] + [
             f"{package}/{name}.py" for package, names in MODULES.items() for name in names.split()]


def bundle(*, benchmark=False, transfer=False, broad=False):
    if (transfer or broad) and not benchmark:
        raise ValueError("Gunakan --transfer atau --broad bersama --benchmark.")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    contents = {"tools/__init__.py": b"", "scripts/__init__.py": b""}
    names = FILES
    if benchmark:
        from tools.p2_blind import plan
        names = [p for p in FILES if not p.startswith("tests/")] + ["tools/colab_benchmark.py"]
        contents["requests.json"] = json.dumps(plan(transfer=transfer, broad=broad), ensure_ascii=False).encode()
    for name in names:
        path = ROOT / name
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"Periksa isi paket {name}.")
        contents[name] = path.read_bytes()
    snapshot = {"revision": revision, "files": {k: hashlib.sha256(v).hexdigest() for k, v in contents.items()
                                               if v}}
    contents["snapshot.json"] = json.dumps(snapshot, sort_keys=True).encode()
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as z:
        for name, data in sorted(contents.items()):
            z.writestr(zipfile.ZipInfo(name), data, compress_type=zipfile.ZIP_DEFLATED)
    return archive.getvalue()


def notebook(*, benchmark=False, transfer=False, broad=False):
    template = TEMPLATE.with_name("recast_p2_40.ipynb") if benchmark else TEMPLATE
    notebook = json.loads(template.read_text(encoding="utf-8"))
    payload = bundle(benchmark=benchmark, transfer=transfer, broad=broad)
    digest = hashlib.sha256(payload).hexdigest()
    cell, = [c for c in notebook["cells"] if c["id"] == "snapshot"]
    title = "Paket buta untuk 40 kasus fiktif" if benchmark else "Kode P2 terverifikasi untuk satu paragraf fiktif"
    if transfer or broad:
        from tools.colab_benchmark import specification
        count = specification(transfer, broad=broad)[2]
        label = "52 kasus regresi + 16 parafrasa luas baru" if broad else "40 kasus regresi + 12 kasus baru"
        title = "Paket " + label
        edits = {"40 kasus fiktif": label,
                 "120 pasangan · 240 permintaan": f"{count // 2} pasangan · {count} permintaan",
                 "--benchmark ../": "--benchmark --broad ../" if broad else "--benchmark --transfer ../",
                 "Prioritaskan L4.": "Uji ini hanya berjalan pada NVIDIA L4.",
                 'len(laporan["results"]) == 240': f'len(laporan["results"]) == {count}'}
        if broad:
            edits.update({"Recast_P2_indexed": "Recast_P2_broad", "Recast-P2-indexed": "Recast-P2-broad",
                          "Bukti bernomor": "Parafrasa luas", "recast-40-": "recast-68-"})
        for part in notebook["cells"]:
            for before, after in edits.items():
                part["source"] = [line.replace(before, after) for line in part["source"]]
        notebook["metadata"]["colab"]["machine_shape"] = "hm"
    cell["source"] = [f"#@title {title}\n",
                      f'SHA256 = "{digest}"\n', f'PAKET = "{base64.b64encode(payload).decode()}"\n']
    return notebook


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--benchmark", action="store_true", help="Paket khusus konfirmasi 3 tanpa label")
    parser.add_argument("--transfer", action="store_true", help="Sertakan 12 kasus fiktif tambahan di L4")
    parser.add_argument("--broad", action="store_true", help="Uji ulang 52 kasus dan 16 parafrasa luas baru di L4")
    args = parser.parse_args()
    if (args.transfer or args.broad) and not args.benchmark:
        parser.error("--transfer dan --broad memerlukan --benchmark")
    destination = args.output
    if destination.suffix != ".ipynb":
        parser.error("Gunakan berkas .ipynb baru.")
    result = notebook(benchmark=args.benchmark, transfer=args.transfer, broad=args.broad)
    with destination.open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=1, ensure_ascii=False)
        out.write("\n")
    print(destination)
