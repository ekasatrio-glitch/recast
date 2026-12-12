"""Prepare Recast on Google Colab: download GGUF models to Google Drive once, link them into
models/, and write a model preset that lists only the models you downloaded.

    python tools/colab_setup.py --drive /content/drive/MyDrive/recast \
        --models recast-default recast-sealion27 --preset-out /content/recast-colab.ini

Downloads use huggingface_hub (preinstalled on Colab). Files already on Drive are reused.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
PRESET = ROOT / "config" / "models-colab.ini"
MANIFEST = ROOT / "config" / "colab-models.json"


def trim_preset(text: str, keep: set[str]) -> str:
    """Keep the header, the shared [*] section, and only the chosen [recast-...] sections."""
    out, include = [], True
    for line in text.splitlines():
        header = re.match(r"^\s*\[([^\]]+)\]\s*$", line)
        if header:
            name = header.group(1)
            include = name == "*" or name in keep
        if include:
            out.append(line)
    missing = keep - set(re.findall(r"(?m)^\s*\[(recast-[^\]]+)\]", text))
    if missing:
        raise ValueError(f"Unknown model preset(s): {', '.join(sorted(missing))}")
    return "\n".join(out).rstrip() + "\n"


def preset_files(text: str) -> dict[str, str]:
    files, section = {}, None
    for line in text.splitlines():
        header = re.match(r"^\s*\[([^\]]+)\]\s*$", line)
        if header:
            section = header.group(1)
            continue
        model = re.match(r"^\s*model\s*=\s*(.+?)\s*$", line)
        if model and section and section != "*":
            files[section] = model.group(1)
    return files


def download(entry: dict, folder: Path) -> Path:
    """Return the model file on Drive, downloading it the first time."""
    target = folder / entry["file"]
    if target.is_file() and target.stat().st_size > 100 * 1024 * 1024:
        return target
    from huggingface_hub import hf_hub_download, list_repo_files
    name = entry["file"]
    available = list_repo_files(entry["repo"])
    if name not in available:  # The repository renamed its files; fall back to the quantization pattern.
        matches = sorted(f for f in available if f.endswith(entry["pattern"]) and "mmproj" not in f)
        if not matches:
            raise SystemExit(f"{entry['repo']} has no file ending in {entry['pattern']}. Check config/colab-models.json.")
        name = matches[0]
        print(f"  {entry['file']} not found; using {name}")
    print(f"  downloading {entry['repo']}/{name} (about {entry.get('size_gb', '?')} GB)…", flush=True)
    path = Path(hf_hub_download(entry["repo"], name, local_dir=folder))
    if path.name != entry["file"]:
        path = path.replace(target)
    return path


def local_copy(path: Path, folder: Path) -> Path:
    """Copy a model from Drive to the VM's local disk; llama.cpp loads much faster from local disk."""
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / path.name
    if not (target.is_file() and target.stat().st_size == path.stat().st_size):
        print(f"  copying to local disk: {target}", flush=True)
        shutil.copyfile(path, target)
    return target


def link(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.is_symlink() or destination.exists():
        if destination.is_symlink() and destination.resolve() == source.resolve():
            return
        destination.unlink()
    os.symlink(source, destination)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--drive", type=Path, required=True, help="Recast folder on Google Drive")
    parser.add_argument("--models", nargs="+", default=["recast-default"], help="presets from config/models-colab.ini")
    parser.add_argument("--preset-out", type=Path, required=True, help="where to write the trimmed preset")
    parser.add_argument("--copy-to", type=Path, help="copy models to this local folder before use (faster loading)")
    args = parser.parse_args(argv)
    keep = set(args.models) | {"recast-default"}  # The CLI's default model must exist.
    text = PRESET.read_text(encoding="utf-8")
    trimmed = trim_preset(text, keep)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    folder = args.drive / "models"
    folder.mkdir(parents=True, exist_ok=True)
    for name, relative in preset_files(trimmed).items():
        print(f"{name}:")
        path = download(manifest[name], folder)
        if args.copy_to:
            path = local_copy(path, args.copy_to)
        link(path, ROOT / relative)
        print(f"  ready: {path}")
    args.preset_out.parent.mkdir(parents=True, exist_ok=True)
    args.preset_out.write_text(trimmed, encoding="utf-8")
    print(f"Preset written to {args.preset_out} with: {', '.join(sorted(keep))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
