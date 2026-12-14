"""Text-only QLoRA. This file is embedded verbatim in the self-contained P3 notebook."""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import math
from pathlib import Path
import random
import re
import time

MODELS = {
    "sealion8": ("aisingapore/Llama-SEA-LION-v3-8B-IT", "8c47429ff91723eb72dc2845e6d6f47ef6d49e18"),
    "gemma31": ("unsloth/gemma-4-31B-it-unsloth-bnb-4bit", "8e256fc6d63003fc0ca8c91b976e6dcc38433385"),
}
SEED = 42
VERSION = "recast-style-1"
FP16_SCALE = 128.0
MAX_RETRIES = 6


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n").encode()


def profile(gpu, name, mode, free_mib):
    if name not in MODELS or mode not in ("probe", "fit"):
        raise ValueError("Pilih model dan mode yang tersedia.")
    if gpu not in ("Tesla T4", "NVIDIA T4", "NVIDIA L4"):
        raise ValueError("Gunakan satu T4 atau L4.")
    l4 = gpu == "NVIDIA L4"
    large = name == "gemma31"
    if large and (not l4 or mode != "probe"):
        raise ValueError("Gemma 31B hanya untuk uji fiktif satu langkah di L4.")
    minimum = 21000 if large else (16000 if l4 else 12500)
    if free_mib is not None and free_mib < minimum:
        raise ValueError(f"Memori GPU bebas kurang dari {minimum} MiB. Mulai dari sesi kosong.")
    rank = 4 if large else (16 if l4 else 8)
    return dict(model=MODELS[name][0], revision=MODELS[name][1], gpu=gpu, name=name,
                mode=mode, rank=rank, alpha=2*rank, max_length=512 if large else (1536 if l4 else 1024),
                dtype="bfloat16" if l4 else "float16", batch=1, accumulation=8 if mode=="fit" else 1,
                epochs=2 if mode=="fit" else 1, lr=3e-5, seed=SEED, targets=["q_proj","v_proj"])


def validate_job(job, mode):
    if (not isinstance(job, dict) or set(job) != {"version", "purpose", "source", "train", "dev"}
            or job["version"] != VERSION or mode not in ("probe", "fit")
            or job["purpose"] != {"probe":"fiction", "fit":"approved"}[mode]
            or not re.fullmatch("[0-9a-f]{64}", job["source"])):
        raise ValueError("Paket data tidak sesuai dengan mode.")
    seen, groups, texts, systems = set(), {}, {}, set()
    for split in ("train", "dev"):
        if not isinstance(job[split], list) or not job[split]:
            raise ValueError("Kedua bagian harus terisi.")
        for row in job[split]:
            if (set(row) != {"key", "group", "messages"} or row["key"] in seen
                    or not re.fullmatch("[0-9a-f]{64}", row["key"])
                    or not re.fullmatch("[0-9a-f]{64}", row["group"])
                    or groups.setdefault(row["group"], split) != split):
                raise ValueError("Kunci berulang atau grup bocor.")
            seen.add(row["key"])
            msg = row["messages"]
            if ([m["role"] for m in msg] != ["system","user","assistant"]
                    or any(set(m) != {"role","content"} or not isinstance(m["content"], str)
                           or not m["content"].strip() for m in msg)):
                raise ValueError("Susunan pesan tidak valid.")
            systems.add(msg[0]["content"])
            user = json.loads(msg[1]["content"])
            if set(user) != {"target","context"} or set(user["context"]) != {"section","glossary","previous","next"}:
                raise ValueError("Konteks atau target pengguna tidak valid.")
            for text in (user["target"], msg[2]["content"]):
                norm = " ".join(text.casefold().split())
                if not norm or texts.setdefault(norm, split) != split:
                    raise ValueError("Teks kosong atau berulang lintas bagian.")
    if len(systems) != 1:
        raise ValueError("Prompt sistem bercampur.")


def tokens(tokenizer, messages, limit):
    """Mask all prompt tokens, including generation headers. Never truncate a target."""
    def render(chat, generating):
        return tokenizer.apply_chat_template(chat, tokenize=False, add_generation_prompt=generating,
                                             enable_thinking=False)
    for msg in messages:
        if any(s and s in msg["content"] for s in tokenizer.all_special_tokens):
            raise ValueError("Isi pesan memuat token kendali.")
    prompt = render(messages[:2], True)
    complete = render(messages, False)
    answer = messages[-1]["content"]
    # Gemma 4 renders its empty, non-thinking channel only for generation.
    # Keep the inference header in the masked prompt; never teach the channel.
    empty_channel = "<|channel>thought\n<channel|>"
    if prompt.endswith("<|turn>model\n"+empty_channel):
        short = prompt.removesuffix(empty_channel)
        if complete.startswith(short+answer):
            complete = prompt+complete[len(short):]
    if (not complete.startswith(prompt + answer) or answer != answer.strip()
            or not complete[len(prompt+answer):].strip()):
        raise ValueError("Templat tidak mempertahankan batas atau isi jawaban.")
    prefix, ids = [tokenizer.encode(s, add_special_tokens=False) for s in (prompt, complete)]
    if ids[:len(prefix)] != prefix or not 0 < len(prefix) < len(ids):
        raise ValueError("Awal jawaban tidak dapat dibuktikan pada tingkat token.")
    if len(ids) > limit:
        raise ValueError(f"Butuh {len(ids)} token dengan batas {limit}. Jangan memangkas tulisan asli.")
    return {"input_ids": ids, "labels": [-100]*len(prefix)+ids[len(prefix):], "prefix": prefix}


def prepare_tokens(tokenizer, job, cfg):
    validate_job(job, cfg["mode"])
    return {s:[dict(tokens(tokenizer, row["messages"], cfg["max_length"]), key=row["key"])
               for row in job[s]] for s in ("train","dev")}


def load_gpu(cfg):
    """Import GPU-specific dependencies only on the selected path."""
    if cfg["name"] == "gemma31":
        from unsloth import FastModel
        import torch
        from huggingface_hub import snapshot_download
        # A local, commit-pinned snapshot prevents automatic model substitution.
        local = snapshot_download(cfg["model"], revision=cfg["revision"],
                                  allow_patterns=["*.json","*.jinja","*.safetensors","*.model","*.txt"])
        model, processor = FastModel.from_pretrained(
            model_name=local, max_seq_length=cfg["max_length"], dtype=torch.bfloat16,
            load_in_4bit=True, trust_remote_code=False)
        tokenizer = getattr(processor, "tokenizer", processor)
        model = FastModel.get_peft_model(
            model, finetune_vision_layers=False, finetune_language_layers=True,
            finetune_attention_modules=True, finetune_mlp_modules=False,
            target_modules=cfg["targets"], r=cfg["rank"], lora_alpha=cfg["alpha"],
            lora_dropout=0, bias="none", use_gradient_checkpointing="unsloth", random_state=SEED)
    else:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
        from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
        spec = dict(revision=cfg["revision"], trust_remote_code=False)
        tokenizer = AutoTokenizer.from_pretrained(cfg["model"], **spec)
        dtype = getattr(torch, cfg["dtype"])
        quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                   bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=dtype)
        model = AutoModelForCausalLM.from_pretrained(
            cfg["model"], **spec, device_map={"":0}, use_safetensors=True,
            quantization_config=quant, dtype=dtype, attn_implementation="sdpa")
        model.config.use_cache = False
        model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True,
                                                gradient_checkpointing_kwargs={"use_reentrant":False})
        model = get_peft_model(model, LoraConfig(r=cfg["rank"], lora_alpha=cfg["alpha"],
                               target_modules=cfg["targets"], bias="none", lora_dropout=0, task_type="CAUSAL_LM"))
    if any(p.device.type != "cuda" for p in model.parameters() if p.requires_grad):
        raise RuntimeError("Parameter latih tidak berada di GPU.")
    if not any(type(layer).__name__ == "Linear4bit" for layer in model.modules()):
        raise RuntimeError("Bobot 4-bit tidak terdeteksi.")
    return model, tokenizer


def step_batch(batch, forward, params, optim, scaler, torch):
    """Overflow must never advance AdamW, skip a row, or count as a successful update."""
    total = sum(len(r["input_ids"])-len(r["prefix"]) for r in batch)
    for retry in range(MAX_RETRIES+1):
        optim.zero_grad(set_to_none=True)
        for row in batch:
            loss, n = forward(row)
            scaler.scale(loss * (n/total)).backward()
            del loss
        scaler.unscale_(optim)
        grads = [p.grad for p in params if p.grad is not None]
        if not grads:
            raise ArithmeticError("Gradien adapter kosong.")
        norm = torch.nn.utils.get_total_norm(grads)
        if not torch.isfinite(norm).item():
            optim.zero_grad(set_to_none=True)
            if not scaler.is_enabled() or retry == MAX_RETRIES:
                raise ArithmeticError("Gradien tidak berhingga. Pembaruan dibatalkan.")
            new_scale = scaler.get_scale() / 4
            scaler.update(new_scale=new_scale)
            print("Ulangi batch FP16 dengan skala",new_scale,flush=True)
            continue
        if norm.item() == 0:
            raise ArithmeticError("Gradien adapter nol.")
        torch.nn.utils.clip_grad_norm_(params, 1.0, error_if_nonfinite=True)
        scaler.step(optim)
        scaler.update()
        optim.zero_grad(set_to_none=True)
        return retry


def run(model, tokenizer, job, cfg, out, *, cpu_test=False):
    """Train with microbatch one, token-weighted updates and checkpoint selection on dev."""
    import torch
    from peft import get_peft_model_state_dict, set_peft_model_state_dict
    start = time.monotonic()
    if cpu_test and job["purpose"] != "fiction":
        raise ValueError("Uji CPU khusus data fiktif.")
    if not cpu_test:
        if (not torch.cuda.is_available() or torch.cuda.device_count() != 1
                or cfg != profile(torch.cuda.get_device_name(0), cfg["name"], cfg["mode"], None)):
            raise ValueError("Profil berbeda dari GPU atau mode sebenarnya.")
    data = prepare_tokens(tokenizer, job, cfg)
    device = "cpu" if cpu_test else "cuda"
    dtype = torch.float32 if cpu_test else getattr(torch, cfg["dtype"])
    adapter = {n:p for n,p in model.named_parameters() if p.requires_grad}
    if not adapter or any("lora_" not in k or "vision" in k or "audio" in k for k in adapter):
        raise ValueError("Periksa parameter yang dapat berubah.")
    paths = Path(out)
    paths.mkdir(parents=True, exist_ok=False)
    probe = cfg["mode"] == "probe"
    train = data["train"][:1] if probe else data["train"]
    dev = data["dev"][:1] if probe else data["dev"]
    rng = random.Random(SEED)
    optim = torch.optim.AdamW(adapter.values(), lr=cfg["lr"], weight_decay=0.01, foreach=False)
    scaler = torch.amp.GradScaler("cuda", enabled=dtype == torch.float16, init_scale=FP16_SCALE)
    retries = 0

    def tensor(seq):
        return torch.tensor([seq], dtype=torch.long, device=device)

    def forward(row):
        with torch.autocast(device_type=device, dtype=dtype, enabled=not cpu_test):
            ids = tensor(row["input_ids"])
            loss = model(input_ids=ids, attention_mask=torch.ones_like(ids),
                         labels=tensor(row["labels"]), use_cache=False).loss
        if not torch.isfinite(loss).item():
            raise ArithmeticError("Loss tidak berhingga.")
        return loss, len(row["input_ids"])-len(row["prefix"])

    @torch.no_grad()
    def evaluate():
        model.eval()
        n = total = 0
        for row in dev:
            loss, count = forward(row)
            total += loss.item()*count
            n += count
        return total/n

    @torch.no_grad()
    def predict():
        model.eval()
        predictions = {}
        for row in dev:
            prompt = tensor(row["prefix"])
            with torch.autocast(device_type=device, dtype=dtype, enabled=not cpu_test):
                out_ids = model.generate(input_ids=prompt, attention_mask=torch.ones_like(prompt),
                    max_new_tokens=min(8 if cpu_test else 512, cfg["max_length"]-prompt.shape[1]), do_sample=False,
                    use_cache=True, pad_token_id=tokenizer.eos_token_id)
            tail = out_ids[0, prompt.shape[1]:].tolist()
            stop = model.generation_config.eos_token_id
            endings = set(stop if isinstance(stop, list) else [stop])
            predictions[row["key"]] = dict(text=tokenizer.decode(tail, skip_special_tokens=True).strip(),
                                             complete=bool(tail and tail[-1] in endings))
        return predictions

    before = {k:p.detach().cpu().clone() for k,p in adapter.items()}
    with model.disable_adapter():
        baseline = {} if probe and not cpu_test else predict()
        initial = evaluate()
    steps, best, best_loss, best_step, history = 0, None, math.inf, 0, []
    accum = cfg["accumulation"]
    batches = math.ceil(len(train)/accum)
    every = max(1, math.ceil(batches/2))
    for epoch in range(cfg["epochs"]):
        rng.shuffle(train)
        for pos in range(0, len(train), accum):
            model.train()
            batch = train[pos:pos+accum]
            retries += step_batch(batch, forward, list(adapter.values()), optim, scaler, torch)
            steps += 1
            if steps % every == 0 or pos+accum >= len(train):
                val = evaluate()
                history.append({"step":steps, "epoch":epoch+1, "dev_loss":val})
                print("Langkah", steps, "loss dev", round(val, 5), flush=True)
                if val < best_loss:
                    state = get_peft_model_state_dict(model,save_embedding_layers=False)
                    best = {k:v.detach().cpu().clone() for k,v in state.items()}
                    best_loss, best_step = val, steps
                    model.save_pretrained(paths/"best", safe_serialization=True, save_embedding_layers=False)
    if best is None or not any(not torch.equal(before[n],p.detach().cpu()) for n,p in adapter.items()):
        raise ArithmeticError("Bobot adapter tidak berubah.")
    set_peft_model_state_dict(model, best)
    restored = get_peft_model_state_dict(model,save_embedding_layers=False)
    if set(best)!=set(restored) or not all(torch.equal(best[k],v.detach().cpu()) for k,v in restored.items()):
        raise RuntimeError("Pemulihan checkpoint terbaik gagal.")
    adapted = {} if probe and not cpu_test else predict()
    versions = {}
    for pkg in ("torch","peft","transformers","bitsandbytes","accelerate","unsloth"):
        try:
            versions[pkg] = importlib.metadata.version(pkg)
        except importlib.metadata.PackageNotFoundError:
            continue
    result = dict(version=VERSION, job_sha256=digest(encoded(job)), config=cfg, cpu_test=cpu_test,
                  versions=versions, steps=steps, train_pairs=len(train), dev_pairs=len(dev),
                  initial_scale=FP16_SCALE if scaler.is_enabled() else None, overflow_retries=retries,
                  trainable=sum(p.numel() for p in adapter.values()), initial_loss=initial,
                  history=history, best_step=best_step, best_loss=best_loss, improved=best_loss < initial,
                  seconds=round(time.monotonic()-start, 3), base=baseline, adapted=adapted,
                  peak_mib=None if cpu_test else round(torch.cuda.max_memory_allocated()/2**20),
                  adapter_sha256=digest((paths/"best/adapter_model.safetensors").read_bytes()))
    (paths/"result.json").write_bytes(encoded(result))
    return result
