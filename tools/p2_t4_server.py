"""Install the official CUDA release of the existing llama.cpp commit on Colab only."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import urllib.request

TAG = "b13171"
COMMIT = "88405c1afe4557e6e90e078650d94d61a3a568aa"
ARTIFACT = "llama-b13171-bin-ubuntu-cuda-12.8-x64"
HASH = "cf3216ad10c759152cefae78fd99ed06c3463a0fbe0ca90d03acf237cf666742"
CUDA_HASH = "ae71fc04fd352174d58f64280ffec8fef0b082e78abab54cf32b711581878699"


def unpack(folder, name, expected):
    asset = name + ".tar.gz"
    url = f"https://github.com/ggml-org/llama.cpp/releases/download/{TAG}/{asset}"
    archive = folder / asset
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent":"Recast"}), timeout=120) as response:
        with archive.open("xb") as file:
            shutil.copyfileobj(response, file)
    with archive.open("rb") as file:
        if hashlib.file_digest(file,"sha256").hexdigest() != expected:
            raise ValueError("Sidik rilis berbeda.")
    print("RELEASE", name, expected, flush=True)
    with tarfile.open(archive) as tar:
        tar.extractall(folder, filter="data")
    archive.unlink()


def install(folder, download=None):
    if sys.platform != "linux" or not folder.resolve().is_relative_to(Path("/content")):
        raise RuntimeError("Khusus VM Colab.")
    unpack(folder, ARTIFACT, HASH)
    path, = folder.rglob("llama-server")
    path.chmod(0o755)
    env = os.environ
    env["LD_LIBRARY_PATH"] = str(path.parent) + ":" + env.get("LD_LIBRARY_PATH","")
    test = subprocess.run([path,"--list-devices"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if test.returncode or "T4" not in test.stdout:
        unpack(folder, "cudart-"+ARTIFACT, CUDA_HASH)
        for lib in (folder/("cudart-"+ARTIFACT)).glob("*.so.12"):
            lib.rename(path.parent/lib.name)
        test = subprocess.run([path,"--list-devices"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if test.returncode or "T4" not in test.stdout:
        raise RuntimeError("CUDA T4 tidak terdeteksi " + test.stdout[-350:])
    version = subprocess.check_output([path,"--version"], stderr=subprocess.STDOUT, text=True)
    if COMMIT[:7] not in version:
        raise ValueError("Revisi server tidak cocok " + version[-220:])
    print("SERVER",TAG,COMMIT,"T4",flush=True)
    return path
