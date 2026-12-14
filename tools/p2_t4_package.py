"""Repackage the locked fictional workload for a T4 without changing the requests."""
from __future__ import annotations

import hashlib
import io
import json
import zipfile


def adapt(files):
    def change(name, old, new):
        path = "tools/" + name + ".py"
        src = files[path].decode()
        if src.count(old) != 1:
            raise ValueError("Sumber runtime berbeda pada " + path)
        files[path] = src.replace(old, new).encode()

    vm, server = "p2_l4_vm", "colab_compare"
    change(vm, 'hardware["name"] != "NVIDIA L4" or hardware["free_mib"] < 18000',
           'hardware["name"] not in ("Tesla T4", "NVIDIA T4") or hardware["free_mib"] < 14000')
    change(vm, 'budget_seconds(balance, hourly, cap)', 'budget_seconds(balance, max(1.0, hourly), cap)')
    change(vm, 'for slots in (SLOTS, 2, 1):', 'for slots in ((SLOTS, 2, 1) if alias == ALIASES[0] else (2, 1)):')
    change(server, '"--n-gpu-layers", "99"', '"--n-gpu-layers", ("99" if alias == ALIASES[0] else ("48" if slots == 2 else "44"))')
    change(server, 'def verify(alias, path, log):', 'def verify(alias, path, log, slots):')
    change(server, 'dict(verify(alias, path, log),', 'dict(verify(alias, path, log, slots),')
    change(server, 'if not layers or int(layers[-1][0]) < 1 or layers[-1][0] != layers[-1][1]:',
           '''expected = ("33", "33") if alias == ALIASES[0] else ("48" if slots == 2 else "44", "63")
    if not layers or layers[-1] != expected:''')
    change(server, 'Semua lapisan harus berada di GPU.', 'Jumlah lapisan GPU berbeda dari rencana T4.')


def package(source):
    with zipfile.ZipFile(source) as base:
        files = {k:base.read(k) for k in base.namelist()}
    snap = json.loads(files.pop("snapshot.json"))
    adapt(files)
    snap["files"] = {k:hashlib.sha256(b).hexdigest() for k,b in files.items()}
    files["snapshot.json"] = json.dumps(snap, sort_keys=True, indent=2).encode()
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as z:
        for key, body in sorted(files.items()):
            z.writestr(zipfile.ZipInfo(key), body, compress_type=zipfile.ZIP_DEFLATED)
    return archive.getvalue()
