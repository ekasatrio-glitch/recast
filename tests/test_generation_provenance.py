"""All weights, templates, data and router replies in this test are synthetic."""

from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from recast.llm import LocalModel, configured_models
from tools import generation_provenance as meta
from tools import lora_data
from tools.draft_generation import paraphrase_rows, verify_generation
from tools.pair_data import load, save


class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.weights = self.folder / "private-model.gguf"
        self.weights.write_bytes(b"GGUF" + b"x" * (1024 * 1024))
        self.config = self.folder / "private.ini"
        self.preset = f"[*]\ntop-p = 0.9\n[local]\nmodel = {self.weights}\n"
        self.config.write_text(self.preset)
        env = patch.dict(os.environ, RECAST_CONFIG=str(self.config))
        env.start()
        self.addCleanup(env.stop)
        self.out = self.folder / "ai.jsonl"
        self.record = self.folder / "generation.json"
        self.rows = [{"id": f"private-id-{i}", "original": f"Private source {i}.", "manifest_hash": "a" * 64}
                     for i in range(2)]
        self.requests = []
        self.reply = "Fiksi."

    def client(self):
        def fake_request(path, body=None, timeout=600):
            if path.startswith("/apply-template"):
                return {"prompt": "x"}
            if path.startswith("/tokenize"):
                return {"tokens": [1, 2, 3]}
            self.requests.append(body)
            return {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps({"text": self.reply})}}]}

        client = LocalModel("local")
        client.request = fake_request
        return client

    def generate(self, **kwargs):
        return paraphrase_rows(self.rows, self.client(), self.out, limit=1, log=lambda msg: None, **kwargs)

    def verify(self):
        return verify_generation(self.folder, self.rows, load(self.out))

    def assert_stale(self, **kwargs):
        before = self.out.read_bytes(), self.record.read_bytes(), len(self.requests)
        with self.assertRaises(ValueError):
            self.generate(**kwargs)
        self.assertEqual(before, (self.out.read_bytes(), self.record.read_bytes(), len(self.requests)))

    def test_seed_and_weight_identity_without_private_inputs(self):
        with patch.object(meta, "_file_hash", side_effect=AssertionError):
            self.assertNotIn("private-model", str(configured_models()))
            self.client().complete("system", {}, {}, "regular")
        self.assertNotIn("seed", self.requests[0])
        self.assertEqual(self.generate(seed=0), 1)
        self.assertEqual(self.requests[1]["seed"], 0)
        raw = self.record.read_text()
        for private in (str(self.folder), "private-model", "private-id", "Private source", "Anda adalah asisten"):
            self.assertNotIn(private, raw)
        if os.name != "nt":
            self.assertEqual(self.record.stat().st_mode & 0o077, 0)
        run = json.loads(raw)
        expected = hashlib.sha256(self.weights.read_bytes()).hexdigest()
        self.assertEqual(run["manifest_hash"], "a" * 64)
        self.assertEqual(run["seed"], 0)
        self.assertTrue(run["seed_sent"])
        self.assertEqual(run["model"]["id"], "local")
        self.assertEqual(run["model"]["weights_sha256"], expected)
        self.assertEqual(run["model"]["revision"], expected)
        for component in ("tokenizer", "chat_template"):
            self.assertEqual(run["model"][component], {"source": "gguf", "sha256": expected})
        self.assertEqual(load(self.out)[0]["generation_hash"], run["generation_hash"])
        self.weights.unlink()  # Build does not require the original model files.
        self.assertEqual(self.verify(), run)
        with self.assertRaises(ValueError):
            self.generate(seed=0)

    def test_same_size_and_time_cannot_mask_changed_weights(self):
        self.generate()
        stat, fingerprint = self.weights.stat(), self.client().fingerprint
        with self.weights.open("r+b") as handle:
            handle.seek(-1, os.SEEK_END)
            handle.write(b"y")
        os.utime(self.weights, ns=(stat.st_atime_ns, stat.st_mtime_ns))
        self.assertEqual(self.client().fingerprint, fingerprint)
        self.assert_stale()

    def test_overrides_and_runtime_settings_are_bound_to_actual_contents(self):
        template = self.folder / "private-template.txt"
        tokenizer = self.folder / "private-tokenizer.json"
        template.write_bytes(b"private instructions")
        tokenizer.write_bytes(b"private vocabulary")
        settings = self.preset + f"chat-template-file = {template}\ntokenizer-file = {tokenizer}\n"
        self.config.write_text(settings)
        self.generate(revision="v1.3")
        model = self.verify()["model"]
        self.assertEqual(model["revision"], "v1.3")
        self.assertNotIn("private", self.record.read_text())
        for key, path in (("chat_template", template), ("tokenizer", tokenizer)):
            original = path.read_bytes()
            self.assertEqual(model[key], {"source": "file", "sha256": hashlib.sha256(original).hexdigest()})
            path.write_bytes(b"other")
            self.assert_stale(revision="v1.3")
            path.write_bytes(original)
        self.config.write_text(settings.replace("0.9", "0.8"))
        self.assert_stale(revision="v1.3")
        self.config.write_text(settings)
        self.assertEqual(self.generate(revision="v1.3"), 1)

    def test_seed_revision_manifest_commit_or_local_filter_change_stops_resume(self):
        self.generate()
        self.assert_stale(seed=43)
        self.assert_stale(revision="different")
        other = self.client()
        other.port += 1
        with patch.object(self, "client", return_value=other):
            self.assert_stale()
        changed = self.folder / "filter.py"
        changed.write_bytes(b"new rules")
        for setting in [patch.object(meta, "_commit", return_value="f" * 40),
                        patch.dict(meta._CODE, filter=str(changed)),
                        patch.dict(meta._CODE, indonesian=str(changed)),
                        patch.dict(meta._CODE, evaluation=str(changed))]:
            with setting:
                self.assert_stale()
                with self.assertRaises(ValueError):
                    self.verify()
        for row in self.rows:
            row["manifest_hash"] = "b" * 64
        self.assert_stale()
        with self.assertRaises(ValueError):
            self.verify()

    def test_missing_modified_or_detached_metadata_rejected(self):
        self.generate()
        manual = [{"id": "1", "ai": "Contoh."}]
        with self.assertRaises(ValueError):
            verify_generation(self.folder, self.rows, manual)
        run = self.verify()
        self.record.write_text(json.dumps({**run, "seed": 31}))
        self.assert_stale()
        with self.assertRaises(ValueError):
            self.verify()
        self.record.unlink()
        with self.assertRaises(ValueError):
            self.verify()
        with self.assertRaises(ValueError):
            self.generate()
        self.assertIsNone(verify_generation(self.folder, self.rows, manual))

    def test_interrupted_run_can_resume_only_with_matching_seed_and_model(self):
        client = self.client()
        request = client.request

        def interrupt(path, body=None):
            if self.requests:
                raise KeyboardInterrupt
            return request(path, body)

        client.request = interrupt
        with self.assertRaises(KeyboardInterrupt):
            paraphrase_rows(self.rows, client, self.out, seed=7, log=lambda msg: None)
        run = self.verify()
        self.assertEqual(len(load(self.out)), 1)
        with self.out.open("ab") as handle:
            handle.write(b'{"id": "partial')
        self.assert_stale(seed=42)
        self.assertEqual(self.generate(seed=7), 1)
        self.assertEqual(self.verify(), run)
        self.assertEqual([d["id"] for d in load(self.out)], [r["id"] for r in self.rows])
        self.assertEqual([request["seed"] for request in self.requests], [7, 7])

    def test_invalid_seed_or_revision_never_reaches_router(self):
        for args in ({"seed": -1}, {"seed": True}, {"seed": 2**32}, {"revision": "/path/private"}):
            with self.assertRaises(ValueError):
                self.generate(**args)
        self.assertFalse(self.requests)

    def test_cli_seed_and_revision_change_block_resume_before_inference(self):
        save(self.folder / "paragraphs.jsonl", [
            {"id": "p", "doc": "d", "split": "train", "original": "Kadar laktat diukur saat pasien masuk ICU."}
        ])
        self.reply = "Kadar laktat diukur pada saat pasien masuk ICU."
        args = ["paraphrase", str(self.folder), "--model", "local", "--revision", "v3", "--seed"]
        output = io.StringIO()
        with patch("recast.llm.LocalModel", return_value=self.client()), redirect_stderr(output), redirect_stdout(output):
            self.assertEqual(lora_data.main(args + ["123"]), 0)
            self.assertNotEqual(lora_data.main(args + ["124"]), 0)
            self.assertEqual(lora_data.main(["build", str(self.folder)]), 0)
        self.assertEqual([request["seed"] for request in self.requests], [123])
        self.assertEqual(json.loads(self.record.read_text())["model"]["revision"], "v3")
        self.assertNotIn(str(self.folder), output.getvalue())
        self.assertEqual(len(load(self.folder / "train.jsonl")), 1)
