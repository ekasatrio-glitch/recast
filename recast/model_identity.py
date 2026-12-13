"""Local metadata for models exported after training, independent of the router INI."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re


def file_sha256(path: Path) -> str:
    if not path.is_file() or not path.stat().st_size:
        raise ValueError("Berkas untuk identifikasi versi hilang atau kosong.")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
        after = path.stat()
        if (before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns):
            raise ValueError("Berkas berubah saat hash dihitung.")
    return digest.hexdigest()


def _unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Entri versi ganda.")
    return dict(pairs)


def trained_models() -> dict:
    """Only a registered, hash-pinned model can be marked as a Recast candidate."""
    path = os.environ.get("RECAST_TRAINING_MANIFEST")
    if not path:
        return {}
    try:
        records = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_unique)
        if not isinstance(records, dict):
            raise ValueError
        for item in records.values():
            if (not isinstance(item, dict)
                    or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", item.get("training_version", ""))
                    or not re.fullmatch("[0-9a-f]{64}", item.get("weights_sha256", ""))):
                raise ValueError
    except (ValueError, OSError, TypeError):
        raise ValueError("Periksa format dan lokasi manifest model hasil pelatihan.") from None
    return records
