"""The normal suite is fully offline and has no GPU or ML package dependency."""
from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from unittest.mock import Mock, patch

from tools import lora_data, style_lora as local, style_notebook as nb, style_recipe as recipe
from tools.pair_data import load, save
from tests.test_pair_build import source, draft


class FakeTokens:
    all_special_tokens = ["<eos>", "<bos>"]

    def __init__(self, gemma=False):
        self.gemma = gemma

    def apply_chat_template(self,msgs,tokenize,add_generation_prompt,enable_thinking):
        assert not tokenize and not enable_thinking
        prompt = "<bos>"+msgs[0]["content"]+msgs[1]["content"]
        if self.gemma:
            prompt += "<|turn>model\n"
            if add_generation_prompt:
                return prompt+"<|channel>thought\n<channel|>"
        if add_generation_prompt:
            return prompt
        return prompt+msgs[2]["content"]+"<eos>"

    def encode(self,text,add_special_tokens):
        assert not add_special_tokens
        return list(text.encode())


def make_result(job):
    mode = "probe" if job["purpose"]=="fiction" else "fit"
    cfg=recipe.profile("Tesla T4","sealion8",mode,None)
    steps=cfg["epochs"]
    return dict(version=recipe.VERSION,config=cfg,cpu_test=False,
        job_sha256=recipe.digest(recipe.encoded(job)), train_pairs=len(job["train"]),
        dev_pairs=len(job["dev"]),trainable=8,peak_mib=8000,adapter_sha256=recipe.digest(b"adapter"),
        steps=steps,history=[dict(step=i,epoch=i,dev_loss=2/i) for i in range(1,steps+1)],
        initial_loss=3,best_step=steps,best_loss=2/steps,improved=True,base={},adapted={})


def make_archive(path,result,extra=None):
    with zipfile.ZipFile(path,"w") as z:
        z.writestr("result.json",recipe.encoded(result))
        for k,v in (extra or {}).items():
            z.writestr(k,v)
    return recipe.digest(path.read_bytes())


class RecipeTest(unittest.TestCase):
    def test_fp16_retries_entire_batch_only_once_on_overflow(self):
        batch=[dict(input_ids=[1,2],prefix=[1]),dict(input_ids=[3,4,5],prefix=[3])]
        torch,optim,scaler=Mock(),Mock(),Mock()
        scaler.is_enabled.return_value=True
        scaler.get_scale.return_value=recipe.FP16_SCALE
        torch.isfinite.return_value.item.side_effect=[False,True]
        torch.nn.utils.get_total_norm.return_value.item.return_value=1.0
        visited=[]
        def forward(row):
            visited.append(row["input_ids"][0])
            return 1.0,len(row["input_ids"])-len(row["prefix"])
        with redirect_stdout(io.StringIO()):
            n=recipe.step_batch(batch,forward,[Mock()],optim,scaler,torch)
        self.assertEqual(n,1)
        self.assertEqual(visited,[1,3,1,3])
        scaler.update.assert_any_call(new_scale=32.0)
        scaler.step.assert_called_once_with(optim)
        torch.nn.utils.clip_grad_norm_.assert_called_once()

    def test_persistent_overflow_cannot_update_weights(self):
        for enabled in (False,True):
            torch,optim,scaler=Mock(),Mock(),Mock()
            scaler.is_enabled.return_value=enabled
            scaler.get_scale.return_value=recipe.FP16_SCALE
            torch.isfinite.return_value.item.return_value=False
            batch=[dict(input_ids=[1,2],prefix=[1])]
            with self.assertRaises(ArithmeticError), redirect_stdout(io.StringIO()):
                recipe.step_batch(batch,lambda row:(1.0,1),[Mock()],optim,scaler,torch)
            scaler.step.assert_not_called()
            torch.nn.utils.clip_grad_norm_.assert_not_called()
            self.assertEqual(scaler.unscale_.call_count,1+recipe.MAX_RETRIES if enabled else 1)

    def test_verify_fictional_archive(self):
        result=make_result(local.example())
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"probe.zip"
            sha=make_archive(path,result)
            self.assertEqual(local.verify_archive(path,sha),result)
            with self.assertRaises(ValueError):
                local.verify_archive(path,"a"*64)
            with self.assertRaises(ValueError):
                local.verify_archive(path,make_archive(path,result,{"../other":b"extra"}))
            for wrong in (dict(steps=0),dict(best_loss=0),dict(cpu_test=True),dict(trainable=0),
                          dict(base={"wrong":"text"}),dict(job_sha256="3"*64)):
                with self.assertRaises(ValueError):
                    local.verify_archive(path,make_archive(path,{**result,**wrong}))

    def test_explicit_hardware(self):
        p = recipe.profile("Tesla T4","sealion8","fit",14000)
        self.assertEqual((p["dtype"],p["rank"],p["max_length"]),("float16",8,1024))
        p = recipe.profile("NVIDIA L4","sealion8","fit",22000)
        self.assertEqual((p["dtype"],p["rank"],p["max_length"]),("bfloat16",16,1536))
        g = recipe.profile("NVIDIA L4","gemma31","probe",22000)
        self.assertEqual((g["batch"],g["epochs"],g["accumulation"]),(1,1,1))
        for gpu,name,mode,mem in (
            ("Tesla T4","gemma31","probe",15000),("NVIDIA L4","gemma31","fit",22000),
            ("NVIDIA L4","gemma31","probe",19800),("NVIDIA A100","sealion8","probe",40000),
            ("NVIDIA RTX PRO 6000 Blackwell","gemma31","probe",90000),
            ("NVIDIA L4","sealion27","fit",23000)):
            with self.assertRaises(ValueError):
                recipe.profile(gpu,name,mode,mem)

    def test_response_only_and_no_truncation(self):
        msgs = local.example()["train"][0]["messages"]
        for gemma in (False,True):
            tok=FakeTokens(gemma)
            row=recipe.tokens(tok,msgs,2000)
            n=len(row["prefix"])
            self.assertEqual(row["labels"][:n],[-100]*n)
            self.assertEqual(bytes(row["labels"][n:]).decode(),msgs[2]["content"]+"<eos>")
            self.assertNotIn(msgs[2]["content"],bytes(row["prefix"]).decode())
            with self.assertRaises(ValueError):
                recipe.tokens(tok,msgs,len(row["input_ids"])-1)
        msgs[1]["content"]+="<bos>"
        with self.assertRaises(ValueError):
            recipe.tokens(FakeTokens(),msgs,2000)

    def test_unsafe_template(self):
        msgs=local.example()["dev"][0]["messages"]
        tok=FakeTokens()
        orig=tok.apply_chat_template
        def malformed(*args, **kwargs):
            return ("X" if kwargs["add_generation_prompt"] else "")+orig(*args, **kwargs)
        tok.apply_chat_template=malformed
        with self.assertRaises(ValueError):
            recipe.tokens(tok,msgs,2000)

    def test_no_overlap_or_private_probe(self):
        job = local.example()
        recipe.validate_job(job,"probe")
        with self.assertRaises(ValueError):
            recipe.validate_job(job,"fit")
        for name in ("key","group","messages"):
            bad=deepcopy(job)
            bad["train"][0][name]=bad["dev"][0][name]
            with self.assertRaises(ValueError):
                recipe.validate_job(bad,"probe")
        job["test"]=[]
        with self.assertRaises(ValueError):
            recipe.validate_job(job,"probe")

    def test_reproducible_notebook_and_default_no_download(self):
        self.assertEqual(nb.BOOK.read_text(),nb.render())
        scope={}
        with patch("subprocess.run") as command, patch("builtins.input",side_effect=AssertionError), redirect_stdout(io.StringIO()):
            command.return_value.stdout="Tesla T4, 14200\n"
            for cell in nb.build()["cells"]:
                if cell["cell_type"]=="code":
                    self.assertFalse(cell["outputs"])
                    exec("".join(cell["source"]),scope)
        command.assert_called_once()
        self.assertEqual(command.call_args.args[0][0],"nvidia-smi")
        self.assertIsNone(scope["RUTE"])
        self.assertIsNone(scope["HASIL"])
        self.assertEqual(scope["CONTOH"],local.example())
        self.assertNotIn("drive.mount",nb.render())
        self.assertNotIn("kunci.jsonl",nb.render())

    def test_fixed_anchors_and_fallback(self):
        a="Tim memeriksa 18 laporan [7] menggunakan `versi-2` dan [panduan](https://contoh.test/a)."
        self.assertTrue(local.protected(a,a.replace("Tim","Petugas")))
        for b in (a.replace("18","19"),a.replace("[7]","[8]"),a.replace("versi-2","versi-3"),
                  a.replace("test/a","test/b"),"# "+a,"- "+a,"|"+a+"|",a+"\n\nTambahan.",a+"<|turn>"):
            self.assertFalse(local.protected(a,b),b)
        self.assertFalse(local.protected("Nilai $x+y$ diketahui.","Nilai $x-y$ diketahui."))

    def test_profile(self):
        v=local.profile_text(["Untuk penilaian ini cukup.","Pada pagi hari. Pasien tiba. Hasil keluar."])
        self.assertEqual(v["one_sentence_pct"],50)
        self.assertEqual(v["three_plus_pct"],50)
        self.assertEqual(v["sentences_mean"],2)
        self.assertEqual(v["function_openers_per100"]["untuk"],25)


class LocalWorkflowTest(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.sources=[source(2,"train"), source(3,"train"), source(4,"dev")]
        for i,row in enumerate(self.sources[:2]):
            row.update(doc="manuskrip-lokal",position=i)
        save(self.root/"paragraphs.jsonl",self.sources)
        save(self.root/"ai.jsonl",[draft(r) for r in self.sources])
        with redirect_stdout(io.StringIO()):
            self.assertEqual(lora_data.main(["build",str(self.root)]),0)

    def test_exact_export_no_heldout(self):
        (self.root/"kunci.jsonl").write_bytes(b"never read test")
        job,stats=local.audit(self.root)
        self.assertNotIn("manuskrip-lokal",recipe.encoded(job).decode())
        self.assertNotIn("manuskrip-lokal",str(stats))
        self.assertEqual(stats["train"]["groups"],1)
        self.assertEqual(stats["train"]["variants"],{"formal":2})
        first=job["train"][0]["messages"]
        self.assertEqual(json.loads(first[1]["content"])["context"]["next"],draft(self.sources[1])["ai"])
        self.assertEqual(first[2]["content"],self.sources[0]["original"])
        self.assertEqual(job["dev"][0]["messages"][2]["content"],self.sources[2]["original"])
        self.assertTrue(not json.loads(job["dev"][0]["messages"][1]["content"])["context"]["previous"])
        out=self.root/"job.json"
        with patch("sys.argv",["style_lora","prepare",str(self.root),"--approved-report",job["source"],"--out",str(out)]),redirect_stdout(io.StringIO()):
            local.main()
        self.assertEqual(out.read_bytes(),recipe.encoded(job))
        self.assertEqual(out.stat().st_mode & 0o077,0)
        with self.assertRaises(FileExistsError):
            local.private_file(out,job)

    def test_stale_or_swapped(self):
        for name in ("train.jsonl","dev.jsonl","ai.jsonl","paragraphs.jsonl"):
            f=self.root/name
            data=f.read_bytes()
            rows=load(f)
            rows[0]["id"]="injected"
            save(f,rows)
            with self.assertRaises(ValueError):
                local.audit(self.root)
            f.write_bytes(data)
        path=self.root/"build-report.json"
        report=json.loads(path.read_text())
        report["decisions"][self.sources[0]["id"]]["status"]="review"
        path.write_text(json.dumps(report))
        with self.assertRaises(ValueError):
            local.audit(self.root)

    def test_fit_archive_bound_to_model_and_adapter(self):
        job,_=local.audit(self.root)
        result=make_result(job)
        cfg=result["config"]
        path=self.root/"fit.zip"
        extra={"best/adapter_config.json":recipe.encoded(dict(
            base_model_name_or_path=cfg["model"],r=cfg["rank"],lora_alpha=cfg["alpha"],
            target_modules=cfg["targets"])), "best/adapter_model.safetensors":b"adapter"}
        sha=make_archive(path,result,extra)
        self.assertEqual(local.verify_archive(path,sha,job),result)
        with self.assertRaises(ValueError):
            local.verify_archive(path,sha)
        extra["best/adapter_model.safetensors"]=b"other"
        with self.assertRaises(ValueError):
            local.verify_archive(path,make_archive(path,result,extra),job)

    def test_compare_same_rows_no_promotion(self):
        job,_=local.audit(self.root)
        row=job["dev"][0]
        target=row["messages"][2]["content"]
        draft_text=json.loads(row["messages"][1]["content"])["target"]
        pred=lambda text:{row["key"]:dict(text=text,complete=True)}
        run=dict(job_sha256=recipe.digest(recipe.encoded(job)),config=recipe.profile("NVIDIA L4","sealion8","fit",22500),
                 cpu_test=False,version=job["version"],base=pred(draft_text),adapted=pred(target),
                 improved=True,best_step=2,train_pairs=2,dev_pairs=1)
        results=local.compare(job,run)
        self.assertFalse(results["automatic_promotion"])
        self.assertEqual(results["adapted"]["status"],{"eligible":1})
        self.assertEqual(results["base"]["status"],{"unchanged":1})
        run["adapted"]=pred(target.replace("4","8"))
        flagged=local.compare(job,run)["adapted"]
        self.assertEqual(flagged["status"],{"protection":1})
        self.assertFalse(flagged["raw"]["metrics"]["eligible_style_gain"])
        self.assertEqual(flagged["with_fallback"]["profile"],results["draft"])
        run["adapted"]=pred("")
        self.assertIsNone(local.compare(job,run)["adapted"]["raw"])
        run["adapted"]={}
        with self.assertRaises(ValueError):
            local.compare(job,run)
        run["job_sha256"]="0"*64
        with self.assertRaises(ValueError):
            local.compare(job,run)
