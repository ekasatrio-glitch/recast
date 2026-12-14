"""Exercise the blind runner without loading a GPU or a model."""
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
import zipfile

from recast.llm import ModelError, RouterError
from tools import colab_benchmark as runtime
from tools.colab_bundle import bundle, notebook
from tools.colab_setup import PRESET
from tools.pair_data import input_hash


class BlindTests(TestCase):
    def test_broad_set_includes_previous_inputs_and_fresh_unlabelled_pairs(self):
        from tools.p2_blind import plan
        book = notebook(benchmark=True, broad=True)
        self.assertEqual(book["metadata"]["colab"]["gpuType"], "L4")
        self.assertIn("== 408", "".join(book["cells"][-1]["source"]))
        self.assertNotIn("Recast-P2-indexed.json", json.dumps(book))
        with TemporaryDirectory() as tmp, zipfile.ZipFile(io.BytesIO(bundle(benchmark=True, broad=True))) as z:
            self.assertFalse(any(p.endswith((".jsonl", "p2_blind.py", "p2_score.py")) for p in z.namelist()))
            z.extractall(tmp)
            _, pairs = runtime.read_inputs(Path(tmp))
            self.assertEqual(len(pairs), 408)
            self.assertEqual(len({x for pair in pairs for x in pair}), 204)
            self.assertTrue(all([b, a] in pairs for a, b in pairs))
            self.assertTrue(all(pair in pairs for pair in plan(transfer=True)["pairs"]))
            self.assertEqual(plan(broad=True), plan(broad=True, transfer=True))
        with self.assertRaises(ValueError):
            bundle(broad=True)

    def test_bundle_contains_only_unlabeled_pairs_and_no_fixture(self):
        raw = bundle(benchmark=True)
        with TemporaryDirectory() as tmp, zipfile.ZipFile(io.BytesIO(raw)) as z:
            self.assertFalse(any(p.startswith('tests/') or p.endswith('.jsonl') or p.endswith('p2_blind.py')
                                 for p in z.namelist()))
            z.extractall(tmp)
            _, pairs = runtime.read_inputs(Path(tmp))
            self.assertEqual(240, len(pairs))
            self.assertEqual(120, len({v for p in pairs for v in p}))
            self.assertTrue(all([b, a] in pairs for a, b in pairs))
            self.assertEqual(set(json.loads(z.read("requests.json"))), {"source_sha256", "pairs"})
            (Path(tmp) / "requests.json").write_text("{}")
            with self.assertRaises(ValueError):
                runtime.read_inputs(Path(tmp))

    def test_transfer_uses_new_inputs_and_separate_counts(self):
        from tools.p2_blind import plan
        book = notebook(benchmark=True, transfer=True)
        self.assertIn("== 312", "".join(book["cells"][-1]["source"]))
        self.assertEqual(book["metadata"]["colab"]["gpuType"], "L4")
        with TemporaryDirectory() as tmp, zipfile.ZipFile(io.BytesIO(bundle(benchmark=True, transfer=True))) as z:
            self.assertFalse(any(x.endswith(".jsonl") or "p2_blind" in x for x in z.namelist()))
            z.extractall(tmp)
            _, pairs = runtime.read_inputs(Path(tmp))
            self.assertEqual(len(pairs), 312)
            self.assertEqual(len({v for p in pairs for v in p}), 156)
            self.assertTrue(all([b, a] in pairs for a, b in pairs))
            self.assertTrue(all(p in pairs for p in plan()["pairs"]))
        with self.assertRaises(ValueError):
            bundle(transfer=True)

    def test_notebook_default_and_empty_authorization(self):
        ns = {}
        with (TemporaryDirectory() as tmp, patch.object(Path, "cwd", return_value=Path(tmp)),
              patch("builtins.input", return_value=""), redirect_stdout(io.StringIO())):
            for c in notebook(benchmark=True)["cells"]:
                if c["cell_type"] == "code":
                    exec(compile("".join(c["source"]), c["id"], "exec"), ns)
            self.assertEqual(hashlib.sha256(bundle(benchmark=True)).hexdigest(), ns["SHA256"])
            self.assertFalse((ns["REPO"] / ".runtime").exists())
            self.assertFalse((ns["REPO"] / "models").exists())

    def test_raw_label_free_call_and_hard_error(self):
        pair = ["Hasil A.", "Hasil B."]
        with patch.object(runtime, "ColabModel") as cls:
            client = cls.return_value
            client.calls = [{"stage": "equivalence"}]
            client.complete.return_value = {"H1": {"verdict": "uncertain", "evidence_id": "P1", "explanation": "Ragu."}}
            response = runtime.predict(pair)
            self.assertEqual(client.complete.call_args.args[1], {"premise": {"P1": pair[0]}, "hypothesis": {"H1": pair[1]}})
            self.assertEqual(response["answer"]["H1"]["verdict"], "uncertain")
            client.complete.side_effect = ModelError("truncated")
            self.assertIsNone(runtime.predict(pair)["answer"])
            client.complete.side_effect = RouterError("offline")
            with self.assertRaises(RouterError):
                runtime.predict(pair)

    def test_checkpoints_reuse_by_pair_and_validate_integrity(self):
        a, b = ["A", "B"], ["B", "A"]
        with TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            root = Path(tmp)
            settings = {"seed": 42}
            worker = Mock(return_value={"answer": None})
            runtime.collect(root, [a], settings, worker=worker)
            worker.reset_mock()
            result, reused = runtime.collect(root, [a, b], settings, worker=worker)
            self.assertEqual(reused, 1)
            self.assertEqual(set(result), {input_hash(a), input_hash(b)})
            worker.assert_called_once_with(b)
            worker.reset_mock()
            with self.assertRaises(ValueError):
                runtime.collect(root, [a, b], {"seed": 8}, worker=worker)
            saved = root / "predictions.json"
            obj = json.loads(saved.read_text())
            obj["results"].pop(input_hash(a))
            saved.write_text(json.dumps(obj))
            with self.assertRaises(ValueError):
                runtime.collect(root, [a, b], settings, worker=worker)
            worker.assert_not_called()

    def test_fixed_context_per_slot(self):
        preset = runtime.concurrent_preset(PRESET.read_text())
        self.assertIn("parallel = 4\n", preset)
        with self.assertRaises(ValueError):
            runtime.concurrent_preset(preset)
