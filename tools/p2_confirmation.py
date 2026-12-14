"""Replay the archived candidate on a disjoint confirmation set. No changes to decision logic."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT.parent
OUT=WORK/"filter_auto"
FROZEN=OUT/"round8_final_source.zip"
SHA="886930c2af1ac0160f575d92e32b3e091557e42c71fb1f4eea1ac586718d073d"
SOURCE=ROOT/"tests/fixtures/p2_confirm60.jsonl"
BOOK=WORK/"Recast_P2_confirm.ipynb"
RAW=WORK/"Recast-P2-confirm.json"
LOCK=OUT/"round9_lock.json"
GROUPS=("ringan","luas","bebas")
RISKS=("peran","negasi","angka","waktu","sitasi")
TEXT=("source","equivalent","changed")
EDGES={"equivalent":("source","equivalent"),"changed":("source","changed"),"cross":("equivalent","changed")}
ALIASES=("recast-default","recast-sealion27")
ROUTE=dict(zip(GROUPS,(ALIASES[0],ALIASES[0],ALIASES[1])))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return digest(json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode())


def checked_file(path,data):
    if path.exists() and path.read_bytes()!=data:
        raise ValueError(f"Artefak sudah terkunci dan berbeda. Periksa {path.name}.")
    if not path.exists():
        with path.open("xb") as f:
            f.write(data)


def dataset(path=SOURCE):
    data=[json.loads(s) for s in path.read_text().splitlines()]
    if (len(data)!=60 or len({e["id"] for e in data})!=60 or
            any(set(e)!={"id","group","risk",*TEXT} or e["id"]!=f"c{i+1:02d}"
                or e["group"]!=GROUPS[i//20] or e["risk"]!=RISKS[i%20//4]
                or any(not isinstance(e[k],str) or not e[k].strip() for k in TEXT)
                for i,e in enumerate(data))):
        raise ValueError("Urutan atau label triplet tidak sah.")
    phrases={" ".join(e[k].casefold().split()) for e in data for k in TEXT}
    if len(phrases)!=180:
        raise ValueError("Teks konfirmasi berulang.")
    return data


def batches(data):
    def directions(rows):
        return sorted(([r[x],r[y]] for r in rows for a,b in EDGES.values()
                       for x,y in ((a,b),(b,a))),key=canonical)
    out={}
    for alias in ALIASES:
        sample=[r for r in data if ROUTE[r["group"]]==alias]
        out[alias]=directions(sample[:1])+directions(sample[1:])
    return out


def stage(folder):
    raw=FROZEN.read_bytes()
    if digest(raw)!=SHA:
        raise ValueError("Arsip versi calon tidak cocok.")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for k in z.namelist():
            if k.startswith("repo/"):
                z.extract(k,folder)
        old=json.loads(z.read("Recast-P2-routed.json"))["settings"]
    project=folder/"repo"
    root=project/"tools"
    data=dataset()
    new={"source":digest(SOURCE.read_bytes()),"blind":canonical([batches(data)])}
    (project/"tests/fixtures"/SOURCE.name).write_bytes(SOURCE.read_bytes())
    # Only the archived runtime's pins and the output file name change.
    worker=root/"colab_routed.py"
    s=worker.read_text()
    for key in ("blind","source"):
        if s.count(old[key])!=1:
            raise ValueError("Pin data versi lama tidak ditemukan.")
        s=s.replace(old[key],new[key])
    worker.write_text(s.replace("Recast-P2-routed","Recast-P2-confirm"))
    bundler=root/"p2_route_bundle.py"
    s=bundler.read_text().replace('p2_routed60.jsonl',SOURCE.name)
    s=s.replace('subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()',repr(old["revision"]))
    s=s.replace("Recast-P2-routed","Recast-P2-confirm").replace("Recast_P2_routed","Recast_P2_confirm")
    s=s.replace("SEA-LION berdasarkan gaya parafrasa","Konfirmasi pada 60 kasus fiktif baru")
    bundler.write_text(s)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        diff=sorted(k for k in z.namelist() if k.startswith("repo/") and (folder/k).read_bytes()!=z.read(k))
    if diff!=["repo/tools/colab_routed.py","repo/tools/p2_route_bundle.py"]:
        raise ValueError("Ada perubahan kode penilaian.")
    return project,dict(archive=SHA,**new,prompt=old["prompt"],routing=ROUTE,
                        decision="tools.p2_relations.screen",adjusted_files=diff,
                        protocol=digest((OUT/"round9_protocol.md").read_bytes()))


def isolated(project,code,*args):
    # Ignore user-site packages and import only the verified checkout.
    return subprocess.check_output([sys.executable,"-I","-B","-c",
        "import sys,os;sys.path.insert(0,os.getcwd())\n"+code,*map(str,args)],cwd=project)


GENERATE="""
from tools.p2_route_bundle import notebook
from tools.p2_route_score import notebook_id, fingerprint
from pathlib import Path
import json
p=Path('../candidate.ipynb')
n=notebook()
p.write_text(json.dumps(n,ensure_ascii=False,indent=1)+'\\n')
for c in n["cells"]:
    if c["cell_type"]=="code":
        compile(''.join(c['source']),c['id'],'exec')
print(json.dumps([notebook_id(p)[0],fingerprint()]))
"""
REPLAY="""
from pathlib import Path
from tools.p2_route_score import benchmark
from tools.p2_relations import screen
from tools.p2_routed import screen as original
import json
raw,book=map(Path,sys.argv[1:3])
for name,fn in (("score",screen),("baseline",original)):
    out=benchmark(raw,book,scorer=fn)
    Path('../'+name+'.json').write_text(json.dumps(out,ensure_ascii=False,allow_nan=False,indent=2)+'\\n')
"""


def run(action):
    with tempfile.TemporaryDirectory() as d:
        folder=Path(d)
        project,lock=stage(folder)
        bundle,prompt=json.loads(isolated(project,GENERATE))
        nb=(folder/"candidate.ipynb").read_bytes()
        if prompt!=lock["prompt"]:
            raise ValueError("Prompt berbeda dari pengujian sebelumnya.")
        lock.update(bundle=bundle,notebook=digest(nb))
        locked=(json.dumps(lock,indent=2,ensure_ascii=False)+"\n").encode()
        if action=="prepare":
            checked_file(LOCK,locked)
            checked_file(BOOK,nb)
            print(locked.decode())
            return
        if LOCK.read_bytes()!=locked or BOOK.read_bytes()!=nb:
            raise ValueError("Kontrak konfirmasi berubah.")
        if action=="check":
            print("Paket dan aturan sesuai.")
            return
        isolated(project,REPLAY,RAW,BOOK)
        for name in ("score","baseline"):
            result=(folder/(name+".json")).read_bytes()
            report=json.loads(result)
            checked_file(OUT/("round9_"+name+".json"),result)
            print(name,report["meets"],{g:v["equivalent"]["accepted"] for g,v in report["groups"].items()},
                  report["total"]["unsafe_ids"],report["total"]["asymmetric"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=("prepare","check","score"))
    run(p.parse_args().action)
