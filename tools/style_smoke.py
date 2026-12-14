"""Test masking, a real PEFT update and adapter reload on a random toy model. No network."""
from __future__ import annotations

from pathlib import Path
import tempfile

from tools.style_lora import example
from tools.style_recipe import FP16_SCALE, profile, run, step_batch


def check_scaling(torch):
    """Exercise a real GradScaler on CPU and force one FP16 overflow before recovery."""
    weight = torch.nn.Parameter(torch.ones(1))
    optim = torch.optim.SGD([weight], lr=0.25)
    scaler = torch.amp.GradScaler("cpu", init_scale=FP16_SCALE)
    def forward(row):
        return weight.half().float().sum()*1024, 1
    # 128 × 1024 exceeds the FP16 limit in backward. 32 × 1024 fits.
    retries = step_batch([dict(input_ids=[1,2],prefix=[1])],forward,[weight],optim,scaler,torch)
    if retries != 1 or scaler.get_scale() != 32.0:
        raise ArithmeticError("Pengulangan FP16 tidak sesuai.")
    torch.testing.assert_close(weight.detach(),torch.tensor([0.75]))


def smoke():
    import torch
    from peft import get_peft_model, LoraConfig, PeftModel
    from tokenizers import Tokenizer, models, pre_tokenizers, trainers, decoders
    from transformers import PreTrainedTokenizerFast, LlamaConfig, LlamaForCausalLM
    job = example()
    torch.set_num_threads(2)
    check_scaling(torch)
    torch.manual_seed(42)
    token = Tokenizer(models.BPE(unk_token="<unk>"))
    token.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
    token.decoder = decoders.ByteLevel()
    token.train_from_iterator((m["content"] for part in ("train","dev") for row in job[part]
                               for m in row["messages"]), trainers.BpeTrainer(
        vocab_size=700, show_progress=False, special_tokens=["<unk>","<stop>","<prompt>","<answer>"]))
    tokenizer = PreTrainedTokenizerFast(tokenizer_object=token, unk_token="<unk>",eos_token="<stop>",
        additional_special_tokens=["<prompt>","<answer>"],
        chat_template="{% for m in messages %}{{ '<answer>' if m.role=='assistant' else '<prompt>' }}"
                      "{{ m.content + '<stop>' }}{% endfor %}{% if add_generation_prompt %}{{ '<answer>' }}{% endif %}")
    cfg = profile("Tesla T4","sealion8","probe",14000)
    cfg.update(model="random-llama-cpu", revision="synthetic", gpu="CPU", dtype="float32", name="tiny")
    base_config = LlamaConfig(vocab_size=len(tokenizer),hidden_size=32,num_hidden_layers=2,
                              num_attention_heads=4,num_key_value_heads=2,intermediate_size=64,
                              eos_token_id=tokenizer.eos_token_id,bos_token_id=None,max_position_embeddings=1024)
    base = LlamaForCausalLM(base_config)
    original = {k:v.detach().clone() for k,v in base.state_dict().items()}
    model = get_peft_model(base,LoraConfig(task_type="CAUSAL_LM",r=cfg["rank"],lora_alpha=cfg["alpha"],
                                           target_modules=cfg["targets"]))
    with tempfile.TemporaryDirectory() as work:
        out = Path(work)/"probe"
        result = run(model,tokenizer,job,cfg,out,cpu_test=True)
        clean = LlamaForCausalLM(base_config)
        clean.load_state_dict(original)
        loaded = PeftModel.from_pretrained(clean,str(out/"best"),local_files_only=True)
        model.eval()
        loaded.eval()
        with torch.no_grad():
            ids = torch.tensor([[20,25,30]])
            torch.testing.assert_close(model(input_ids=ids).logits,loaded(input_ids=ids).logits)
        if result["steps"]!=1 or not result["cpu_test"] or not result["base"] or not result["adapted"]:
            raise RuntimeError("Latihan, pengujian atau pemulihan tidak lengkap.")
        print("Uji CPU dengan bobot acak dan pasangan fiktif berhasil.",result["trainable"],"parameter LoRA.")
        return result


if __name__=="__main__":
    smoke()
