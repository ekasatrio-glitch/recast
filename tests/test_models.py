import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from recast.llm import LocalModel, configured_models

ROOT = Path(__file__).resolve().parent.parent


class ModelPresetTests(unittest.TestCase):
    def test_default_preset_keeps_original_prompt_budget(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("RECAST_CONFIG", None)
            models = configured_models()
        self.assertEqual(models["recast-default"]["prompt_budget"], 11264)

    def test_colab_preset_budgets_follow_context_and_output(self):
        with mock.patch.dict(os.environ, {"RECAST_CONFIG": str(ROOT / "config" / "models-colab.ini")}):
            models = configured_models()
            client = LocalModel("recast-sahabat")
        self.assertEqual(set(models), {"recast-default", "recast-apertus", "recast-sealion27", "recast-sahabat"})
        self.assertEqual(models["recast-default"]["prompt_budget"], 11264)
        self.assertEqual(models["recast-sahabat"]["context"], 8192)
        self.assertEqual(client.prompt_budget, 8192 - 2560 - 1024)
        self.assertEqual(client.max_output, 2560)

    def test_output_tokens_are_capped_by_the_preset(self):
        with tempfile.TemporaryDirectory() as folder:
            preset = Path(folder) / "small.ini"
            preset.write_text("version = 1\n[*]\nctx-size = 8192\nn-predict = 1000\n[recast-default]\nmodel = models/x.gguf\n", encoding="utf-8")
            with mock.patch.dict(os.environ, {"RECAST_CONFIG": str(preset)}):
                client = LocalModel("recast-default")
        sent = {}

        def fake_request(path, body=None, timeout=600):
            if path.startswith("/apply-template"):
                return {"prompt": "x"}
            if path.startswith("/tokenize"):
                return {"tokens": [1, 2, 3]}
            sent.update(body)
            return {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps({"rules": []})}}]}

        client.request = fake_request
        client.complete("system", {}, {"type": "object", "properties": {"rules": {"type": "array", "items": {"type": "string"}}}}, "style", max_tokens=4096)
        self.assertEqual(sent["max_tokens"], 1000)

    def test_colab_download_manifest_matches_preset(self):
        import json
        import re
        manifest = json.loads((ROOT / "config" / "colab-models.json").read_text(encoding="utf-8"))
        preset = (ROOT / "config" / "models-colab.ini").read_text(encoding="utf-8")
        sections = dict(re.findall(r"(?ms)^\[(recast-[^\]]+)\]\s*\nmodel = models/(\S+)", preset))
        self.assertEqual(set(sections), {key for key in manifest if not key.startswith("_")})
        for name, file in sections.items():
            self.assertEqual(manifest[name]["file"], file)
