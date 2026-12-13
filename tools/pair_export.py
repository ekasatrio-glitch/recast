"""Publish a small export as a recoverable batch on a local filesystem.

Each rename is atomic. Readers must wait for the batch to finish. The journal
handles process interruption, not storage loss or a filesystem without renames.
"""

from __future__ import annotations

from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile

_PENDING = ".recast-export.pending"


@contextmanager
def _exclusive(directory: Path):
    if directory.is_symlink():
        raise ValueError("Folder ekspor tidak boleh berupa symlink.")
    if os.name == "nt":
        # An exclusive temporary file disappears on close, including process exit.
        fd = os.open(directory / ".recast-export.lock", os.O_CREAT | os.O_EXCL | os.O_TEMPORARY | os.O_RDWR, 0o600)
    else:
        fd = os.open(directory, os.O_RDONLY)
    try:
        if os.name != "nt":
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


def _validate(names):
    if not names or any(not name or name.startswith(".") or Path(name).name != name
                        or "\\" in name or ":" in name for name in names):
        raise ValueError("Nama berkas ekspor tidak sah.")
    if len({name.casefold() for name in names}) != len(names):
        raise ValueError("Nama berkas ekspor ganda.")


def _read(path: Path) -> bytes | None:
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(mode):
        raise ValueError("Tujuan ekspor harus berupa berkas biasa.")
    return path.read_bytes()


def _digest(data: bytes | None) -> str | None:
    return hashlib.sha256(data).hexdigest() if data is not None else None


def _stage(path: Path, data: bytes) -> None:
    path.write_bytes(data)
    path.chmod(0o600)
    if path.read_bytes() != data:
        raise OSError("Berkas sementara ekspor tidak lengkap.")


def _recover(directory: Path) -> None:
    pending = directory / _PENDING
    if pending.is_symlink():
        raise ValueError("Jurnal ekspor tidak boleh berupa symlink.")
    if not pending.exists():
        return
    contents = list(pending.iterdir())
    if any(p.is_symlink() or not p.is_file() for p in contents):
        raise ValueError("Jurnal ekspor tidak sah.")
    journal = json.loads((pending / "index.json").read_text(encoding="utf-8"))
    if not isinstance(journal, dict) or any(not isinstance(v, list) or len(v) != 2 for v in journal.values()):
        raise ValueError("Jurnal ekspor tidak sah.")
    _validate(journal)
    allowed = {"index.json"} | {prefix + name for name in journal for prefix in ("old-", "new-")}
    if any(p.name not in allowed for p in contents):
        raise ValueError("Berkas asing dalam jurnal ekspor.")

    # Check every destination before rolling back. A second interruption is
    # harmless: a restored file already has its original digest.
    restore = []
    for name, (before, after) in journal.items():
        target, backup = directory / name, pending / ("old-" + name)
        current = _digest(_read(target))
        if current == before:
            continue
        if current != after or _digest(_read(backup)) != before:
            raise ValueError("Ekspor atau cadangan berubah saat pemulihan.")
        restore.append((target, backup if before is not None else None))
    for target, backup in restore:
        if backup is None:
            target.unlink()
        else:
            backup.replace(target)
    with tempfile.TemporaryDirectory(dir=directory, ignore_cleanup_errors=True) as trash:
        pending.rename(Path(trash) / "restored")


def recover(directory: Path) -> None:
    """Roll back a process-interrupted export before reading the previous batch."""
    with _exclusive(directory):
        _recover(directory)


def publish(directory: Path, files: dict[str, str]) -> None:
    """Stage all UTF-8 files and preserve prior bytes on any failed swap."""
    _validate(files)
    directory.mkdir(parents=True, exist_ok=True)
    pending = directory / _PENDING
    with _exclusive(directory), tempfile.TemporaryDirectory(dir=directory, ignore_cleanup_errors=True) as tmp:
        _recover(directory)
        stage = Path(tmp)
        journal = {}
        for name, text in files.items():
            before = _read(directory / name)
            if before is not None:
                _stage(stage / ("old-" + name), before)
            payload = text.encode("utf-8")
            _stage(stage / ("new-" + name), payload)
            journal[name] = (_digest(before), _digest(payload))
        _stage(stage / "index.json", json.dumps(journal).encode("utf-8"))

        # Only a fully prepared batch can become a live journal. Renaming it
        # back commits the batch, then TemporaryDirectory discards backups.
        stage.rename(pending)
        try:
            for name in files:
                (pending / ("new-" + name)).replace(directory / name)
            pending.rename(stage)
        except BaseException:
            _recover(directory)
            raise
