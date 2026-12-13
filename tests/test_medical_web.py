"""Exercise real HTTP parsing, storage, worker, and downloads with an offline model."""

import base64
from http.client import HTTPResponse
from io import BytesIO
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from recast import web
from recast.storage import Store
from .helpers import FakeModel, REFERENCE

TEXT = "Kadar laktat diukur pada saat pasien masuk ICU.\n\nPemantauan berlangsung selama 24 jam."


def upload(text):
    return {"name": "sample.txt", "data": base64.b64encode(text.encode()).decode()}


class OfflineModel(FakeModel):
    def __init__(self):
        super().__init__()
        self.paragraphs = []

    def complete(self, system, data, schema, stage, **kwargs):
        if stage != "medical":
            return super().complete(system, data, schema, stage, **kwargs)
        self.calls.append({"stage": stage})
        self.paragraphs.append(data)
        return data["target"].replace("pada saat", "saat")


class MedicalWebTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = Store(Path(temp.name) / "jobs")
        self.jobs = web.Jobs(self.store)
        self.addCleanup(self.jobs.close)
        self.model = OfflineModel()
        client = patch.object(web, "LocalModel", return_value=self.model)
        client.start()
        self.addCleanup(client.stop)

    def request(self, method, path, body=None, expected=200):
        data = json.dumps(body).encode() if body is not None else b""
        raw = (f"{method} {path} HTTP/1.1\r\nHost: localhost:8020\r\nContent-Type: application/json\r\n"
               f"Content-Length: {len(data)}\r\n\r\n").encode() + data
        output = bytearray()
        wire = SimpleNamespace(makefile=lambda *args: BytesIO(raw), sendall=output.extend)
        web.handler_for(self.store, self.jobs)(wire, ("127.0.0.1", 54321), SimpleNamespace(server_port=8020))
        response = HTTPResponse(SimpleNamespace(makefile=lambda *args: BytesIO(output)))
        response.begin()
        result = response.read()
        self.assertEqual(response.status, expected, result)
        self.headers = response.headers
        return json.loads(result) if response.headers.get_content_type() == "application/json" else result.decode()

    def submit(self, **kwargs):
        result = self.request("POST", "/api/jobs", {"source": upload(TEXT), **kwargs}, 202)
        self.jobs.executor.submit(lambda: None).result(timeout=5)
        return "/api/jobs/" + result["id"]

    def test_medical_defaults_skip_reference_and_preserve_context_and_report(self):
        terms = {"ICU": "intensive care unit"}
        url = self.submit(section="Hasil", glossary=terms)
        job = self.request("GET", url)
        self.assertEqual((job["mode"], job["language"]), ("medical", "id"))
        self.assertIsNone(job["reference"])
        self.assertEqual(job["reference_preview"], "")
        self.assertIsNone(job["profile"])
        self.assertEqual(job["glossary"], terms)
        self.assertEqual(job["section"], "Hasil")
        self.assertEqual(job["status"], "completed", job.get("error"))
        self.assertNotIn("style", [call["stage"] for call in self.model.calls])
        self.assertEqual(self.model.paragraphs[0]["context"]["glossary"], terms)
        self.assertEqual(self.model.paragraphs[1]["context"]["previous"], TEXT.split("\n\n")[0])
        report = self.request("GET", url + "/download?artifact=report")
        self.assertIn("recast-review.json", self.headers["Content-Disposition"])
        self.assertEqual(report["model_role"], "base")
        self.assertIsNone(report["training_version"])
        self.assertEqual(list(report["outcomes"].values()), ["edited", "kept"])
        self.assertEqual(self.request("GET", url + "/download"), TEXT.replace("pada saat", "saat"))
        self.request("GET", url + "/download?artifact=profile", expected=400)
        self.request("POST", url + "/analyze", {}, 400)
        self.request("POST", url + "/rewrite", {"profile": {}}, 400)
        self.request("POST", url + "/rewrite", {"section": "Changed"}, 400)
        self.request("POST", url + "/rewrite", {}, 202)
        self.jobs.executor.submit(lambda: None).result(timeout=5)
        self.assertEqual(self.request("GET", url)["report"]["resumed_paragraphs"], 2)
        self.request("DELETE", url)

    def test_invalid_context_reference_or_user_supplied_training_claim(self):
        base = {"source": upload(TEXT), "mode": "medical"}
        for invalid in ({"language": "en"}, {"mode": "other"}, {"glossary": []}, {"glossary": {"ICU": ""}},
                        {"glossary": {"ICU": "x", "icu": "y"}}, {"section": "a\nb"}, {"section": "x" * 201},
                        {"model_role": "recast"}, {"training_version": "fake"}, {"profile": {}},
                        {"reference": upload(REFERENCE)}, {"strength": "strong"}, {"mode": "direct"}):
            with self.subTest(invalid=invalid):
                self.request("POST", "/api/jobs", {**base, **invalid}, 400)
        self.assertFalse(self.model.calls)
        self.assertFalse(list(self.store.root.iterdir()))

    def test_reference_modes_maintain_distinct_workflows(self):
        url = self.submit(reference=upload(REFERENCE))
        self.assertEqual(self.request("GET", url)["status"], "profile_ready")
        self.assertEqual([c["stage"] for c in self.model.calls], ["style"])
        self.model.calls.clear()
        url = self.submit(mode="direct", reference=upload(REFERENCE))
        self.assertNotIn("style", [c["stage"] for c in self.model.calls])
        self.assertIn("rewrite", [c["stage"] for c in self.model.calls])
        self.assertEqual(self.request("GET", url)["mode"], "direct")

    def test_model_list_shows_configured_versions_only_including_offline(self):
        models = {
            "a": {"id": "a", "label": "A", "model_role": "base", "training_version": None, "private": "hidden"},
            "b": {"id": "b", "label": "B", "model_role": "recast", "training_version": "v7"},
        }
        with patch.object(web, "configured_models", return_value=models):
            self.model.request = Mock(return_value={"data": [{"id": "a", "status": {"value": "loaded"}}]})
            for available in (True, False):
                listed = self.request("GET", "/api/models")
                self.assertIs(listed["available"], available)
                self.assertNotIn("private", listed["models"][0])
                self.assertEqual(listed["models"][0]["model_role"], "base")
                self.assertEqual(listed["models"][1]["training_version"], "v7")
                self.model.request.side_effect = OSError("offline")
