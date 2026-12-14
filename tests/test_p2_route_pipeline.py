from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch
import zipfile

from recast.llm import ModelMismatch
from tools import colab_routed as worker
from tools import p2_route_bundle as route
from tools.colab_setup import sealion_manifest
from tools.p2_assess import assess
from tools.p2_route_score import notebook_id, validate_record
from tools.p2_routed import ROUTE,DEFAULT,FREE
from tests.test_p2_routed import supported


class RoutedTests(TestCase):
    def test_blind_batches(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with zipfile.ZipFile(io.BytesIO(route.bundle())) as z:
                self.assertFalse(any(k.startswith("tests/") or "route_score" in k for k in z.namelist()))
                self.assertNotIn("tools/p2_routed.py",z.namelist())
                z.extractall(root)
            _,batches=worker.read_inputs(root)
            self.assertEqual({k:len(v) for k,v in batches.items()},{DEFAULT:240,FREE:120})
            for alias,pairs in batches.items():
                chosen=[e for e in route.cases() if ROUTE[e["group"]]==alias]
                self.assertEqual(sorted(pairs),sorted(route.directions(chosen)))
                self.assertEqual(len({s for pair in pairs[:6] for s in pair}),3)
            (root/"requests.json").write_text("{}")
            with self.assertRaises(ValueError):
                worker.read_inputs(root)

    def test_locked_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"trial.ipynb"
            n=route.notebook()
            path.write_text(json.dumps(n))
            self.assertEqual(len(notebook_id(path)[0]),64)
            n["cells"][1]["source"][1]='SHA256 = "untrusted"'
            path.write_text(json.dumps(n))
            with self.assertRaises(ValueError):
                notebook_id(path)

    @staticmethod
    def response(endpoint,body):
        assert endpoint=="/v1/chat/completions"
        instruction,content=body["messages"][0]["content"].split("\n\n",1)
        data=json.loads(content)
        labels=supported(instruction,data,body["response_format"]["json_schema"]["schema"])
        return {"model":body["model"],"usage":{"completion_tokens":39,"prompt_tokens":421},
                "choices":[{"message":{"content":json.dumps(labels)},"finish_reason":"stop"}]}

    def test_replay_requests(self):
        pair=route.plan()["batches"][DEFAULT][0]
        with patch.object(worker,"api",side_effect=self.response):
            r=worker.predict(DEFAULT,pair)
        for c in r["calls"]:
            c["seconds"]=0.5
        validate_record(DEFAULT,pair,r)
        for k,v in (("finish","length"),("request_sha256","a"*64),("model",FREE),("seconds",0)):
            item=deepcopy(r)
            item["calls"][0][k]=v
            with self.assertRaises(ValueError):
                validate_record(DEFAULT,pair,item)
        with self.assertRaises(ValueError):
            validate_record(FREE,pair,r)

    def test_pinned_local_model(self):
        with patch("tools.p2_assess.LocalModel") as load:
            model=load.return_value
            pair=("Guru menandai buku.","Buku ditandai oleh guru.")
            model.medical_identity.return_value={"model":DEFAULT,"weights_sha256":"f"*64}
            with self.assertRaises(ModelMismatch):
                assess(*pair)
            model.request.assert_not_called()
            for style,alias in ROUTE.items():
                model.medical_identity.return_value={"model":alias,"weights_sha256":sealion_manifest(alias)["sha256"]}
                model.request.side_effect=self.response
                d=assess(*pair,style=style)
                self.assertTrue(d["accept"])
                self.assertEqual(d["model_alias"],alias)
                self.assertIsNone(d["human_decision"])
                load.assert_called_with(alias)
                model.request.side_effect=lambda endpoint,body:dict(self.response(endpoint,body),model="unconfirmed")
                with self.assertRaises(ModelMismatch):
                    assess(*pair,style=style)
