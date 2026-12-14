"""Local tests only. No Colab access, model files or user data."""
from copy import deepcopy
from pathlib import Path
import hashlib
import json
import tempfile
import unittest

from tools import p2_direction
from tools import p2_l4_verify as proof
from tools.colab_routed import payload
from tools.pair_data import input_hash
from tools.p2_l4_report import save_or_check


class ProofTests(unittest.TestCase):
    def setUp(self):
        self.alias = proof.ALIASES[0]
        self.body = {"model": self.alias}
        self.response = dict(model=self.alias, request_sha256=input_hash([self.body]), seconds=0.5,
                             usage=dict(prompt_tokens=5, completion_tokens=4), finish="stop", content='{"K1":1}')

    def test_incomplete_output_held_without_retry(self):
        def extract(**changes):
            return proof.extraction(self.alias, self.body, dict(self.response, **changes))

        self.assertEqual(extract(), {"K1": 1})
        self.assertIsNone(extract(finish="length"))
        for content in ('{"K1":', '{"K1":1,"K1":1}', '{"K1":NaN}', '[]', None):
            self.assertIsNone(extract(content=content))
        for changes in ({"model": "other"}, {"request_sha256": "b"*64}, {"seconds": -1},
                        {"usage": dict(prompt_tokens=4096, completion_tokens=4)}):
            with self.assertRaises(ValueError):
                extract(**changes)

    def test_verify_request_body_direction_and_model_before_reading_scores(self):
        hw = dict(name="Tesla T4", total_mib=23034, free_mib=22000, driver="test")
        identity = dict(alias=self.alias, gguf=proof.sealion_manifest(self.alias), layers=["33", "33"], slots=4,
                        flags=["--n-gpu-layers", "99", "--parallel", "4", "--ctx-size", str(proof.CONTEXT*4)],
                        gpu_loaded=dict(hw, free_mib=1024), tokenizer_sha256="a"*64, template_sha256="b"*64)
        pair = ["Tamu datang.", "Tamu tiba."]
        calls = []

        def fake(prompt, data, schema):
            body = payload(self.alias, prompt, data, schema)
            calls.append(dict(model=self.alias, seconds=1.0, request_sha256=input_hash([body]),
                              usage=dict(prompt_tokens=20, completion_tokens=15), finish="stop"))
            return {k: dict(evidence_id="P1", explanation="Simulasi", verdict="SESUAI") for k in data["claims"]}

        records = {"p": dict(replies=p2_direction.request(*pair, fake), calls=calls, error=None)}
        answers = {"t": self.response}
        model = dict(resumed=0, identity=identity, results=records, results_sha256=input_hash([records]),
                     extractions=answers, extractions_sha256=input_hash([answers]))

        def check(**changes):
            return proof._model(self.alias, dict(model, **changes), hw, {"p": pair}, {"t": self.body})

        self.assertEqual(check(), {"t": {"K1": 1}})
        self.assertRaises(ValueError, check, resumed=1)
        self.assertRaises(ValueError, check, identity=dict(identity, layers=["33", "32"]))
        self.assertRaises(ValueError, check, extractions={})
        self.assertRaises(ValueError, check, results_sha256="c"*64)
        damaged = deepcopy(records)
        damaged["p"]["calls"][0]["request_sha256"] = "d"*64
        self.assertRaises(ValueError, check, results=damaged, results_sha256=input_hash([damaged]))
        pair.reverse()
        self.assertRaises(ValueError, check)

    def test_delivery_receipt_requires_full_verified_release_and_inputs(self):
        receipt = dict(bundle="b"*64, worker="w"*64, server_installer="i"*64, raw_sha256="r"*64, run_log_sha256="l"*64, success=True)
        args = [receipt["bundle"], "15.0", "2.73", "3.0"]
        launch = f"installer={receipt['server_installer']!r}\nworker={receipt['worker']!r}\nargs={args!r}\nstart"
        idle = dict(active=0, hourly=0)
        ledger = dict(receipt, before=idle, after=idle, remaining_endpoints=0, endpoint_sha256="a"*64,
                      attempts=1, prior_responses_used=False, active=dict(active=1, balance=15.0, hourly=2.73),
                      cap=3.0, launch_sha256=hashlib.sha256(launch.encode()).hexdigest())
        expected = dict(worker="w"*64, cap=3.0)
        proof.check_receipt(ledger, receipt, expected, "start")
        for change in (dict(remaining_endpoints=1), dict(success=False), dict(prior_responses_used=True),
                       dict(worker="v"*64), dict(launch_sha256="x"*64), dict(after=dict(active=1, hourly=2.73))):
            self.assertRaises(ValueError, proof.check_receipt, dict(ledger, **change), receipt, expected, "start")
        for change in (dict(success=False), dict(run_log_sha256="z"*64)):
            self.assertRaises(ValueError, proof.check_receipt, ledger, dict(receipt, **change), expected, "start")

    def test_recovery_cannot_change_the_endpoint_or_failed_initial_receipt(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            start = folder / "session.json"
            initial = dict(success=False, endpoint_sha256="a"*64, cleanup_error="network")
            start.write_text(json.dumps(initial))
            final = dict(success=True, endpoint_sha256="a"*64, transfer_recovered=True,
                         initial_session_sha256=proof.file_sha256(start))
            receipt = folder / "recovery.json"
            receipt.write_text(json.dumps(final))
            self.assertEqual(proof.recovered_ledger(folder),final)
            for change in (dict(endpoint_sha256="b"*64), dict(transfer_recovered=False), dict(cleanup_error="busy")):
                receipt.write_text(json.dumps(dict(final, **change)))
                self.assertRaises(ValueError,proof.recovered_ledger,folder)

    def test_report_will_not_replace_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "result.json"
            save_or_check(p, {"complete": False})
            save_or_check(p, {"complete": False})
            self.assertRaises(ValueError, save_or_check, p, {"complete": True})
