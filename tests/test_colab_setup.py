import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("colab_setup", ROOT / "tools" / "colab_setup.py")
colab_setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(colab_setup)

from recast.storage import Store  # noqa: E402


class ColabSetupTests(unittest.TestCase):
    def test_published_weights_are_pinned_to_the_upload_commit(self):
        pin = colab_setup.sealion_manifest()
        self.assertEqual(pin["repo"], "aisingapore/Llama-SEA-LION-v3-8B-IT-GGUF")
        self.assertEqual(pin["file"], "Llama-SEA-LION-v3-8B-IT-Q6_K.gguf")
        self.assertEqual(pin["revision"], "0660b67a584f4543e1d60b28a4c0a19b5a5f1ccf")
        self.assertEqual(pin["sha256"], "596f53336d75a15bbc877af471f1df53505cdfeb74fa01ccc76aaee7090d957a")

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


class PinnedColabTests(unittest.TestCase):
    """Never use the real model directory, network or Hub credentials."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.folder = self.root / "weights"
        self.preset = self.root / "preset.ini"
        self.payload = b"GGUF fixture"
        self.entry = dict(colab_setup.sealion_manifest(), sha256=hashlib.sha256(self.payload).hexdigest())
        self.model = self.folder / self.entry["file"]
        self.link = self.root / "models" / self.entry["file"]
        manifest = self.root / "manifest.json"
        manifest.write_text(json.dumps({"recast-default": self.entry}))
        self.hub = mock.Mock()
        for patch in (mock.patch.multiple(colab_setup, ROOT=self.root, MANIFEST=manifest),
                      mock.patch.dict(sys.modules, {"huggingface_hub": self.hub})):
            patch.start()
            self.addCleanup(patch.stop)

    def test_exact_download_preset_and_cache_hit(self):
        def fake_download(*args, **kwargs):
            self.model.write_bytes(self.payload)
            return str(self.model)

        self.hub.hf_hub_download.side_effect = fake_download
        for _ in range(2):
            self.assertEqual(colab_setup.prepare_sealion(self.folder, self.preset), self.entry)
        self.hub.hf_hub_download.assert_called_once_with(
            self.entry["repo"], self.entry["file"], revision=self.entry["revision"],
            local_dir=self.folder, token=False)
        self.hub.list_repo_files.assert_not_called()
        self.assertEqual(self.link.resolve(), self.model)
        self.assertEqual(colab_setup.preset_files(self.preset.read_text()),
                         {"recast-default": "models/" + self.model.name})
        self.assertIn("[*]", self.preset.read_text())

    def test_wrong_download_and_corrupt_cache_never_publish(self):
        def corrupt(*args, **kwargs):
            self.model.write_bytes(b"x" * len(self.payload))
            return self.model

        self.hub.hf_hub_download.side_effect = corrupt
        self.preset.write_text("existing")
        for _ in range(2):
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                colab_setup.prepare_sealion(self.folder, self.preset)
            self.assertEqual(self.preset.read_text(), "existing")
            self.assertFalse(self.link.is_symlink())
        self.hub.hf_hub_download.assert_called_once()
        self.link.parent.mkdir()
        self.link.write_bytes(self.payload)
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            colab_setup.local_copy(self.link, self.folder, sha256=self.entry["sha256"])

    def test_pins_and_colab_alias_required_before_download(self):
        for key, bad in (("revision", "main"), ("sha256", ""), ("revision", 10**39),
                         ("repo", "other/repo"), ("file", "other.gguf")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                entry = {**self.entry, key: bad}
                colab_setup.MANIFEST.write_text(json.dumps({"recast-default": entry}))
                colab_setup.prepare_sealion(self.folder, self.preset)
        colab_setup.MANIFEST.write_text(json.dumps({"recast-default": self.entry}))
        with mock.patch.object(colab_setup, "PRESET", ROOT / "config/models.ini"), self.assertRaises(ValueError):
            colab_setup.prepare_sealion(self.folder, self.preset)
        self.hub.hf_hub_download.assert_not_called()
        self.assertFalse(self.preset.exists())

    def test_renamed_file_is_not_a_fallback_even_if_contents_match(self):
        renamed = self.root / "other-Q6_K.gguf"
        renamed.write_bytes(self.payload)
        self.hub.hf_hub_download.return_value = renamed
        with self.assertRaisesRegex(ValueError, "Lokasi unduhan"):
            colab_setup.prepare_sealion(self.folder, self.preset)
        self.assertFalse(self.preset.exists())
        self.assertFalse(self.link.is_symlink())

    def test_model_in_repo_is_not_replaced_by_its_own_link(self):
        self.link.parent.mkdir()
        self.link.write_bytes(self.payload)
        colab_setup.prepare_sealion(self.link.parent, self.preset)
        self.assertFalse(self.link.is_symlink())
        self.assertEqual(self.link.read_bytes(), self.payload)
        self.hub.hf_hub_download.assert_not_called()


if __name__ == "__main__":
    unittest.main()
