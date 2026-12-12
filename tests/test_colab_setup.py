import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("colab_setup", ROOT / "tools" / "colab_setup.py")
colab_setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(colab_setup)

from recast.storage import Store  # noqa: E402


class ColabSetupTests(unittest.TestCase):
    def test_trimmed_preset_keeps_shared_settings_and_chosen_models(self):
        text = (ROOT / "config" / "models-colab.ini").read_text(encoding="utf-8")
        trimmed = colab_setup.trim_preset(text, {"recast-default", "recast-sahabat"})
        self.assertIn("[*]", trimmed)
        self.assertIn("ctx-size = 16384", trimmed)
        self.assertEqual(set(colab_setup.preset_files(trimmed)), {"recast-default", "recast-sahabat"})
        self.assertIn("ctx-size = 8192", trimmed)  # Sahabat keeps its own override.
        with self.assertRaises(ValueError):
            colab_setup.trim_preset(text, {"recast-unknown"})

    def test_existing_drive_files_are_reused_and_linked(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            model = folder / "models" / "x.gguf"
            model.parent.mkdir()
            with model.open("wb") as handle:
                handle.truncate(101 * 1024 * 1024)  # Sparse file: no real disk use.
            self.assertEqual(colab_setup.download({"repo": "unused/unused", "file": "x.gguf", "pattern": "x.gguf"}, model.parent), model)
            copied = colab_setup.local_copy(model, folder / "local")
            self.assertEqual(copied.stat().st_size, model.stat().st_size)
            destination = folder / "repo" / "models" / "x.gguf"
            colab_setup.link(model, destination)
            colab_setup.link(model, destination)  # Idempotent.
            self.assertEqual(destination.resolve(), model.resolve())

    def test_lock_can_live_outside_the_jobs_folder(self):
        with tempfile.TemporaryDirectory() as jobs, tempfile.TemporaryDirectory() as locks:
            with mock.patch.dict(os.environ, {"RECAST_LOCK_DIR": locks}):
                store = Store(Path(jobs) / "jobs")
                with store.inference_lease():
                    pass
            self.assertTrue((Path(locks) / ".inference.lock").exists())
            self.assertFalse((Path(jobs) / ".inference.lock").exists())


if __name__ == "__main__":
    unittest.main()
