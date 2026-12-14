"""Prepare the pinned SEA-LION GGUF on a Colab VM with prepare_sealion().

The separate legacy CLI supports additional models on Drive:

    python tools/colab_setup.py --drive /content/drive/MyDrive/recast \
        --models recast-default recast-sealion27 --preset-out /content/recast-colab.ini

Both SEA-LION 8B Q6_K and 27B Q4_K_M are pinned and fully hashed, including on cache hits.
"""

from __future__ import annotations

import argparse
import configparser
import json
import os
from pathlib import Path
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from recast.model_identity import file_sha256  # noqa: E402

PRESET = ROOT / "config" / "models-colab.ini"
MANIFEST = ROOT / "config" / "colab-models.json"
SEALION_REPO = "aisingapore/Llama-SEA-LION-v3-8B-IT-GGUF"
SEALION_FILE = "Llama-SEA-LION-v3-8B-IT-Q6_K.gguf"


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


PINS = {
    "recast-default": (SEALION_REPO, SEALION_FILE),
    "recast-sealion27": ("aisingapore/Gemma-SEA-LION-v4-27B-IT-GGUF", "Gemma-SEA-LION-v4-27B-IT-Q4_K_M.gguf"),
}


def sealion_manifest(alias="recast-default") -> dict:
    """Read the committed lock without importing a Hub client or contacting the network."""
    if alias not in PINS:
        raise ValueError("Alias SEA-LION tidak terverifikasi.")
    repo, name = PINS[alias]
    entry = json.loads(MANIFEST.read_text(encoding="utf-8")).get(alias)
    if (not isinstance(entry, dict) or entry.get("repo") != repo or entry.get("file") != name
            or not isinstance(entry.get("revision"), str) or not re.fullmatch("[a-f0-9]{40}", entry["revision"])
            or not isinstance(entry.get("sha256"), str) or not re.fullmatch("[a-f0-9]{64}", entry["sha256"])):
        raise ValueError("Periksa repo, nama berkas, revisi dan SHA-256 SEA-LION di manifest.")
    return entry


def _check_preset(text: str) -> None:
    config = configparser.ConfigParser(interpolation=None)
    config.read_string("[DEFAULT]\n" + text)
    if (not config.has_section("*") or "model" in config["*"]
            or config.get("recast-default", "model", fallback="") != f"models/{SEALION_FILE}"):
        raise ValueError("Preset recast-default harus menunjuk ke SEA-LION v3 8B IT Q6_K.")


def _verify(path: Path, sha256: str) -> None:
    if file_sha256(path) != sha256:
        raise ValueError(f"SHA-256 tidak cocok. Periksa berkas {path} sebelum melanjutkan.")


def prepare_sealion(folder: Path, preset_out: Path) -> dict:
    """Fetch only the pinned GGUF to the VM and expose its preset after verification."""
    entry = sealion_manifest()
    trimmed = trim_preset(PRESET.read_text(encoding="utf-8"), {"recast-default"})
    _check_preset(trimmed)
    folder = folder.resolve()
    destination = ROOT / "models" / SEALION_FILE
    if preset_out.resolve() in {PRESET, MANIFEST, destination.resolve(), folder / SEALION_FILE}:
        raise ValueError("Gunakan lokasi terpisah untuk preset keluaran.")
    folder.mkdir(parents=True, exist_ok=True)
    path = download(entry, folder)
    link(path, destination)
    preset_out.parent.mkdir(parents=True, exist_ok=True)
    preset_out.write_text(trimmed, encoding="utf-8")
    return entry


def download(entry: dict, folder: Path) -> Path:
    """Return the model file in the requested directory, downloading it the first time."""
    target = folder / entry["file"]
    for alias, (repo, name) in PINS.items():
        if entry["file"] != name and entry["repo"] != repo:
            continue
        if entry != sealion_manifest(alias):
            raise ValueError("Identitas SEA-LION berbeda dari manifest.")
        if not target.exists():
            from huggingface_hub import hf_hub_download
            path = Path(hf_hub_download(entry["repo"], entry["file"], revision=entry["revision"],
                                        local_dir=folder, token=False))
            if path.resolve() != target.resolve():
                raise ValueError("Lokasi unduhan SEA-LION berbeda dari target.")
        _verify(target, entry["sha256"])
        return target

    # Legacy optional models only.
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


def local_copy(path: Path, folder: Path, *, sha256: str | None = None) -> Path:
    """Copy a model from Drive to the VM's local disk; llama.cpp loads much faster from local disk."""
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / path.name
    if not (target.is_file() and target.stat().st_size == path.stat().st_size):
        print(f"  copying to local disk: {target}", flush=True)
        shutil.copyfile(path, target)
    if sha256:
        _verify(target, sha256)
    return target


def link(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.is_symlink() or destination.exists():
        if destination.resolve() == source.resolve():
            return
        if not destination.is_symlink():
            raise FileExistsError(f"Tidak dapat mengganti bobot yang sudah ada di {destination}.")
        destination.unlink()
    os.symlink(source.resolve(), destination)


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
    _check_preset(trimmed)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    manifest["recast-default"] = sealion_manifest()
    folder = args.drive / "models"
    folder.mkdir(parents=True, exist_ok=True)
    for name, relative in preset_files(trimmed).items():
        print(f"{name}:")
        path = download(manifest[name], folder)
        if args.copy_to:
            path = local_copy(path, args.copy_to, sha256=manifest[name].get("sha256"))
        link(path, ROOT / relative)
        print(f"  ready: {path}")
    args.preset_out.parent.mkdir(parents=True, exist_ok=True)
    args.preset_out.write_text(trimmed, encoding="utf-8")
    print(f"Preset written to {args.preset_out} with: {', '.join(sorted(keep))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
