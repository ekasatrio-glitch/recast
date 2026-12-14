"""Run the packaged notebook offline and test the GPU gate without starting a runtime."""

import base64
import hashlib
import io
import json
from pathlib import Path
from subprocess import TimeoutExpired
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

from tools.colab_bundle import ROOT, bundle, notebook


class NotebookTests(unittest.TestCase):
    def setUp(self):
        self.book = notebook()
        self.cells = {c["id"]: "".join(c["source"]) for c in self.book["cells"] if c["cell_type"] == "code"}

    def test_snapshot_is_reproducible_and_contains_only_public_runtime_and_development_data(self):
        state = {}
        exec(self.cells["snapshot"], state)
        body = base64.b64decode(state["PAKET"])
        self.assertEqual(hashlib.sha256(body).hexdigest(), state["SHA256"])
        self.assertEqual(body, bundle())
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            names = z.namelist()
            self.assertEqual([n for n in names if n.endswith(".jsonl")], ["tests/fixtures/p2_development.jsonl"])
            self.assertNotIn("config/models.ini", names)
            self.assertIn("scripts/launch.py", names)
            for name in names:
                self.assertFalse(any(word in name for word in ("private", "lora_", "answer_key", "heldout", ".gguf")))
            for name, digest in json.loads(z.read("snapshot.json"))["files"].items():
                self.assertEqual(hashlib.sha256(z.read(name)).hexdigest(), digest)

    def test_run_all_uses_offline_default_and_does_not_create_weights(self):
        state = {}
        self.assertNotIn("accelerator", self.book["metadata"])
        with TemporaryDirectory() as folder, patch.object(Path, "cwd", return_value=Path(folder)), patch("builtins.print"):
            for name, source in self.cells.items():
                exec(compile(source, name, "exec"), state)
            self.assertFalse(state["selesai"])
            self.assertNotIn("proses", state)
            self.assertFalse((state["REPO"] / "models").exists())
            self.assertFalse((state["REPO"] / ".runtime").exists())
            state["PAKET"] = base64.b64encode(b"unexpected").decode()
            with self.assertRaises(ValueError):
                exec(self.cells["extract"], state)

    def test_gpu_guard_and_timeout_stop_the_process_group(self):
        with TemporaryDirectory() as folder, patch.object(Path, "cwd", return_value=Path(folder)), patch("builtins.print"):
            state = {}
            for name in ("snapshot", "extract", "settings"):
                exec(self.cells[name], state)
            state.update(IZIN_UNDUH_DAN_INFERENSI=True, CCU_PER_JAM=2, BATAS_CCU=1, SALDO_AWAL=0.5)
            with patch("subprocess.Popen") as start, patch("os.killpg", create=True) as stop:
                with self.assertRaises(ValueError):
                    exec(self.cells["run"], state)
                start.assert_not_called()
                state["SALDO_AWAL"] = 2
                start.return_value.wait.side_effect = [TimeoutExpired("test", 30), 0]
                with patch("time.monotonic", side_effect=[0, 0, 30, 1800]), self.assertRaises(TimeoutExpired):
                    exec(self.cells["run"], state)
                self.assertTrue(start.call_args.kwargs["start_new_session"])
                self.assertEqual(start.return_value.wait.call_args_list[0].kwargs["timeout"], 30)
                stop.assert_called()
                self.assertFalse(state["selesai"])
                self.assertFalse(state["IZIN_UNDUH_DAN_INFERENSI"])
                exec(self.cells["run"], state)
                start.assert_called_once()

    def test_progress_does_not_reset_deadline_or_start_another_process(self):
        with TemporaryDirectory() as folder, patch.object(Path, "cwd", return_value=Path(folder)), patch("builtins.print") as out:
            state = {}
            for name in ("snapshot", "extract", "settings"):
                exec(self.cells[name], state)
            state.update(IZIN_UNDUH_DAN_INFERENSI=True, CCU_PER_JAM=2, BATAS_CCU=0.02, SALDO_AWAL=2)
            work = state["REPO"] / ".runtime"
            work.mkdir()
            result = {"rows": [], "status": "complete", "reused": 0, "estimated_ccu": 0.01,
                      "estimated_ccu_per_example": 0.001}
            (work / "result.json").write_text(json.dumps(result))
            with (patch("subprocess.Popen") as start, patch("os.killpg", create=True),
                  patch("time.monotonic", side_effect=[0, 0, 30, 30])):
                start.return_value.wait.side_effect = [TimeoutExpired("test", 30), 0, 0]
                exec(self.cells["run"], state)
                start.assert_called_once()
                out.assert_any_call(30, "detik", "Menunggu log", flush=True)
                self.assertEqual(start.return_value.wait.call_args_list[1].kwargs["timeout"], 6)
                self.assertTrue(state["selesai"])
                self.assertFalse(state["IZIN_UNDUH_DAN_INFERENSI"])
                self.assertEqual(state["laporan"], result)

    def test_old_lora_cells_are_archived_as_text(self):
        old = json.loads((ROOT / "notebooks/lora_siapkan_data.ipynb").read_text(encoding="utf-8"))
        self.assertNotIn("accelerator", old["metadata"])
        self.assertFalse(any(c["cell_type"] == "code" for c in old["cells"]))
