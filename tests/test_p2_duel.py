"""Regression checks on masking, model identity, evidence and verification."""
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch
import zipfile

from tools import colab_compare as worker
from tools import p2_duel as duel
from tools.colab_setup import download, sealion_manifest
from tools.p2_claims import optimistic, resolve
from tools.p2_duel_score import evaluate, score, validate_record, notebook_id
from tools.pair_data import input_hash


class DuelTests(TestCase):
    def test_no_local_labels_and_both_orientations(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with zipfile.ZipFile(io.BytesIO(duel.bundle())) as z:
                self.assertFalse(any(k.startswith("tests/") for k in z.namelist()))
                self.assertNotIn("tools/p2_duel.py", z.namelist())
                z.extractall(root)
            _, pairs = worker.read_inputs(root)
            self.assertEqual(len(pairs),360)
            self.assertEqual(len({tuple(sorted(p)) for p in pairs[:24]}),12)
            self.assertEqual(sorted(pairs),sorted(duel.directions(duel.cases())))
            self.assertTrue(all(list(reversed(p)) in pairs for p in pairs))
            data = root/"requests.json"
            data.write_text(data.read_text()+" ")
            with self.assertRaises(ValueError):
                worker.read_inputs(root)

    def test_verify_snapshot_before_reading_local_answers(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"test.ipynb"
            nb = duel.notebook()
            path.write_text(json.dumps(nb))
            self.assertEqual(len(notebook_id(path)[0]),64)
            nb["cells"][1]["source"][1] = 'SHA256 = "untrusted"'
            path.write_text(json.dumps(nb))
            with self.assertRaises(ValueError):
                notebook_id(path)

    def test_no_fuzzy_match_or_cached_weight_without_hash(self):
        pin = sealion_manifest("recast-sealion27")
        self.assertEqual(pin["file"],"Gemma-SEA-LION-v4-27B-IT-Q4_K_M.gguf")
        self.assertEqual(pin["sha256"],"ad8c7bdfcdaa702c91c10a3b8fdffd0f4fa6a50f868a7b4bf778414ef76eb5ad")
        with tempfile.TemporaryDirectory() as d:
            target = Path(d)/pin["file"]
            target.write_bytes(b"malformed")
            with self.assertRaises(ValueError):
                download(pin,Path(d))
            with self.assertRaises(ValueError):
                download(dict(pin,revision="0"*40),Path(d))

    def test_server_reply_and_request_digest(self):
        a = "Pengajar membaca laporan. Editor menguji kamera."
        b = "Laporan dibaca pengajar dan kamera diuji editor."
        full = optimistic(a,b)[0]
        incomplete = deepcopy(full)
        for v in incomplete.values():
            v["evidence_id"] = "P1"
        self.assertIn("P2",resolve(a,b,incomplete)["missing"])
        alias = worker.ALIASES[0]

        def payload(value):
            return {"choices":[{"message":{"content":json.dumps(value)},"finish_reason":"stop"}],
                    "model":alias,"usage":{"prompt_tokens":560,"completion_tokens":95}}
        with patch.object(worker,"api",side_effect=[payload(incomplete),payload(full)]):
            record = worker.predict(alias,[a,b])
        self.assertEqual(len(record["calls"]),2)
        for call in record["calls"]:
            call["seconds"] = 0.1
        validate_record(alias,[a,b],record)
        with self.assertRaises(ValueError):
            validate_record(alias,[b,a],record)
        with self.assertRaises(ValueError):
            validate_record(worker.ALIASES[1],[a,b],record)
        with self.assertRaises(ValueError):
            validate_record(alias,[a,b],{k:v[:1] if isinstance(v,list) else v for k,v in record.items()})
        with patch.object(worker,"api",return_value=payload(full)), self.assertRaises(RuntimeError):
            worker.predict(worker.ALIASES[1],[a,b])

    def test_negative_model_only_votes_are_still_measured(self):
        answers = {input_hash(pair):{"replies":optimistic(*pair)} for pair in duel.plan()["pairs"]}
        result = score(duel.cases(),answers)
        self.assertEqual(result["total"]["raw_unsafe_cases"],60)
        self.assertEqual(result["total"]["p2_unsafe_cases"],0)
        self.assertFalse(result["meets"])
        for g in result["groups"].values():
            self.assertEqual(g["n"],20)
            self.assertEqual(g["changed"]["accepted_swapped"] + g["cross"]["accepted_swapped"],0)

    def test_invalid_or_missing_direction_is_not_a_pass(self):
        r = duel.cases()[0]
        x,y = r["source"],r["equivalent"]
        answers = {input_hash(pair):{"replies":optimistic(*pair)} for pair in [[x,y],[y,x]]}
        answers[input_hash([x,y])]["replies"] = [{}]
        result = evaluate(x,y,answers)
        self.assertEqual(result["model"],"invalid")
        self.assertFalse(result["accepted"])

    def test_report_keeps_risk_and_holds_separate(self):
        from tools.p2_projection import replay
        from tools.p2_duel_report import render
        results = {input_hash(p):{"replies":optimistic(*p)} for p in duel.plan()["pairs"]}
        run = score(duel.cases(),results)
        run["usage"] = dict(seconds=1,calls=360,retries=0,invalid=0,ccu=0.1,ccu_per_100=0.2)
        run["rows"][0]["equivalent"]["answers"]["forward"]["checks"][0]["explanation"]="<script>bad()</script>"
        report = {"raw_sha256":"test","models":dict.fromkeys(worker.ALIASES,run),
                  "difference":{"equivalent":dict.fromkeys(["model","accepted"],{"only_8B":[],"only_27B":[]})},
                  "settings":{"prompt":"test"},"hourly":1,"preparation_seconds":1,
                  "elapsed_seconds":3,"estimated_ccu":0.1}
        variant=replay(report)
        html=render(report,variant)
        self.assertIn("&lt;script&gt;bad()&lt;/script&gt;",html)
        self.assertNotIn("<script>bad()",html)
        self.assertEqual(html.count(" data-group="),60)
        self.assertEqual(html.count("Putusan dan bukti "),180)
        self.assertIn("Target 95% per kelompok belum tercapai",html)
        self.assertEqual(html.count('class="warn"'),0)
