"""Build a self-contained Colab notebook with code and fictional data only."""
import json
from pathlib import Path

from tools.style_lora import ROOT, example
from tools import style_recipe

BOOK = ROOT/"notebooks/recast_p3_qlora.ipynb"
TITLE = """# Recast · Adaptasi gaya Bahasa Indonesia

Gunakan satu GPU T4 atau L4. Mulai dengan sesi baru. Tahap **periksa** membaca nama GPU dan memori bebas. Tidak ada pemasangan Drive. Tahap **probe** menjalankan satu pembaruan dan validasi dengan dua paragraf fiktif. **fit** memakai berkas train dan dev yang telah disetujui untuk Colab. Jangan unggah kunci uji akhir, korpus mentah, data pasien, atau folder proyek.

- SEA-LION 8B tersedia untuk T4 dan L4. Model P2 27B tetap terpisah.
- Gemma 4 31B hanya untuk probe L4. Ketersediaan memori harus dibuktikan saat proses berjalan.
- Periksa tarif Colab sebelum menyambungkan GPU. Memilih periksa tidak menghentikan biaya mesin yang sudah tersambung.
- Untuk probe pilih satu model, ubah mode, kemudian jalankan semua sel. Untuk fit gunakan sesi baru dan sidik SHA-256 paket lokal.
"""
SETTINGS = '''#@title Model dan tujuan eksekusi
MODEL = "sealion8" #@param ["sealion8", "gemma31"]
MODE = "periksa" #@param ["periksa", "probe", "fit"]
PAKET_SHA256 = "" #@param {type:"string"}
'''
CHECK = '''#@title Periksa GPU sebelum instalasi atau unduhan
import subprocess, os, sys, shutil
def hardware():
    proc = subprocess.run(["nvidia-smi","--query-gpu=name,memory.free","--format=csv,noheader,nounits"],
                          text=True, capture_output=True, check=True)
    rows = proc.stdout.strip().splitlines()
    if len(rows)!=1:
        raise RuntimeError("Pilih satu GPU.")
    gpu, free = rows[0].split(",")
    return gpu.strip(), int(free)

def preflight():
    gpu, free = hardware()
    action = "probe" if MODE=="periksa" else MODE
    cfg = profile(gpu, MODEL, action, free)
    print(gpu, free, "MiB bebas.", cfg["model"], cfg["dtype"], cfg["max_length"], "token.")
    if MODE=="periksa":
        print("Pemeriksaan saja. Model belum dimuat.")
        return
    if MODE=="fit" and not re.fullmatch("[0-9a-f]{64}",PAKET_SHA256):
        raise ValueError("Isi sidik paket yang telah disetujui.")
    if shutil.disk_usage("/content").free < (28 if MODEL=="gemma31" else 24)*10**9:
        raise ValueError("Ruang disk tidak cukup.")
    print("Hanya lanjutkan jika penggunaan kuota sesuai. Hentikan runtime setelah hasil disalin.")
    if input("Ketik MULAI untuk melanjutkan, Enter untuk batal. ").strip()!="MULAI":
        return
    return cfg

RUTE = None
RUTE = preflight()
'''
LOAD = '''#@title Instalasi, model 4-bit, dan pemeriksaan adapter
def setup(cfg):
    os.environ.update(HF_HUB_DISABLE_TELEMETRY="1",WANDB_DISABLED="true",TOKENIZERS_PARALLELISM="false",
                      UNSLOTH_DISABLE_STATISTICS="1")
    packages = (["unsloth==2026.12.8","transformers==5.18.0"] if cfg["name"]=="gemma31" else
                ["transformers==4.57.3","peft==0.18.0","accelerate==1.12.0","bitsandbytes==0.49.1"])
    subprocess.check_call([sys.executable,"-m","pip","install","--quiet","--no-input",*packages])
    if cfg["name"]=="gemma31":
        import unsloth
    import torch
    if cfg["dtype"]=="bfloat16" and not torch.cuda.is_bf16_supported():
        raise RuntimeError("Periksa dukungan BF16.")
    gpu, free = hardware()
    if profile(gpu, MODEL, MODE, free) != cfg:
        raise RuntimeError("Konfigurasi berubah. Ulangi pemeriksaan.")
    torch.manual_seed(SEED)
    random.seed(SEED)
    torch.cuda.reset_peak_memory_stats()
    return load_gpu(cfg)

MODEL_SIAP = None
if RUTE:
    MODEL_SIAP = setup(RUTE)
'''
TRAIN = '''#@title Pelatihan dan evaluasi. Tidak ada data pengguna dalam mode probe
def execute(cfg, loaded):
    import tempfile
    if not loaded or cfg["mode"]!=MODE or cfg["name"]!=MODEL:
        raise RuntimeError("Jalankan persiapan dengan konfigurasi yang sama.")
    if cfg["mode"]=="probe":
        job = CONTOH
    else:
        from google.colab import files
        if input("Ketik SETUJU jika izin data, telaah, pembanding dan pelatihan telah siap. ").strip()!="SETUJU":
            return
        # Read a single JSON payload in memory. Do not mount Drive or unpack uploaded archives.
        with tempfile.TemporaryDirectory() as tmp:
            uploaded = files.upload(target_dir=tmp)
            if len(uploaded)!=1:
                raise ValueError("Unggah satu paket JSON.")
            payload = next(iter(uploaded.values()))
            if digest(payload)!=PAKET_SHA256:
                raise ValueError("Paket berbeda dari versi yang disetujui.")
            job = json.loads(payload)
            if encoded(job)!=payload:
                raise ValueError("Isi JSON tidak sesuai.")
    validate_job(job, MODE)
    root = Path(tempfile.mkdtemp(prefix="recast-p3-",dir="/content"))
    out = root/"hasil"
    result = run(*loaded, job, cfg, out)
    print("Pembaruan",result["steps"],"memori alokasi puncak",result["peak_mib"],"MiB")
    print("Loss awal",round(result["initial_loss"],5),"terbaik",round(result["best_loss"],5))
    if MODE=="probe":
        print("Hanya uji teknis. Parameter sintetis tidak boleh digunakan untuk menyunting.")
    elif not result["improved"]:
        print("Loss validasi belum membaik. Jangan gunakan adapter.")
    return out

HASIL = None
if RUTE and MODEL_SIAP:
    HASIL = execute(RUTE,MODEL_SIAP)
'''
EXPORT = '''#@title Unduh hasil tanpa menyertakan pasangan atau bobot dasar
def download(out):
    import zipfile
    from google.colab import files
    report = json.loads((out/"result.json").read_bytes())
    names = ["result.json"]
    if report["config"]["mode"]=="fit":
        names.extend(["best/adapter_config.json","best/adapter_model.safetensors"])
    archive = out.parent / ("Recast-"+report["config"]["name"]+"-"+report["config"]["mode"]+".zip")
    with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED) as z:
        for n in names:
            z.write(out/n,n)
    print("SHA-256", digest(archive.read_bytes()))
    files.download(str(archive))

if HASIL:
    download(HASIL)
'''
ENDING = """## Setelah eksekusi

Periksa ZIP dan simpan di luar repo. Hasil fit berisi prediksi dev yang bersifat privat. Jalankan pemeriksaan lokal terhadap kedua keluaran dengan perintah dalam panduan P3. Jangan mengaktifkan adapter otomatis berdasarkan loss. Jika kehabisan memori, hentikan sesi dan gunakan SEA-LION 8B pada sesi baru. Jangan memotong target.

Setelah berkas terverifikasi, pilih **Runtime → Disconnect and delete runtime**. Tidak ada pembatas biaya VM di dalam notebook ini.
"""


def build():
    cells=[]
    def add(name, text, kind="code"):
        cell=dict(id=name,cell_type=kind,metadata={"id":name},source=text.splitlines(keepends=True))
        if kind=="code":
            compile(text,name,"exec")
            cell.update(execution_count=None,outputs=[])
        cells.append(cell)
    add("mulai",TITLE,"markdown")
    add("pilihan",SETTINGS)
    add("kode",Path(style_recipe.__file__).read_text())
    add("contoh","CONTOH = "+repr(example())+"\n")
    for title,src in [("gpu",CHECK),("bobot",LOAD),("jalankan",TRAIN),("unduh",EXPORT)]:
        add(title,src)
    add("akhir",ENDING,"markdown")
    return dict(nbformat=4,nbformat_minor=5,metadata=dict(
        accelerator="GPU",colab={"gpuType":"T4","provenance":[]},
        kernelspec=dict(name="python3",display_name="Python 3",language="python")),cells=cells)


def render():
    return json.dumps(build(),ensure_ascii=False,indent=1)+"\n"


if __name__=="__main__":
    BOOK.write_text(render())
    print(BOOK,style_recipe.digest(BOOK.read_bytes()))
