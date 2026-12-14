"""Exercise the Colab probe offline, including the real medical pipeline."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from recast.llm import LocalModel, ModelMismatch, RouterError
from recast.medical_messages import paragraph_input
from tools import colab_smoke as probe
from tools.pair_data import read_report


class FictionalClient:
    def __init__(self, *, interrupt=None, invalid=False):
        self.calls, self.inputs = [], []
        self.interrupt, self.invalid = interrupt, invalid

    def complete(self, system, data, schema, stage, *, seed, **options):
        self.inputs.append((stage, data))
        if stage == self.interrupt:
            raise RouterError("Synthetic interruption")
        self.calls.append({"stage": stage, "seed": seed, "usage": {"completion_tokens": 7}})
        if stage == "medical":
            body = data["target"].removeprefix("Perlu dicatat bahwa ")
            return body[0].upper() + body[1:]
        if stage == "verify":
            block, = data["blocks"]
            return {"claims": [{"block_id": block["block_id"], "text": block["source"]}], "findings": []}
        if stage == "equivalence":
            return {"H1": {"verdict": "supported", "explanation": "Kelompok dan hari sama.",
                           "evidence_id": "P9" if self.invalid else "P1"}}
        raise AssertionError(stage)


class SmokeTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.progress = self.root / "progress.json"
        self.entry = probe.sealion_manifest()
        self.identity = {"model": probe.ALIAS, "model_role": "base", "training_version": None,
                         "weights_sha256": self.entry["sha256"], "config_sha256": "a" * 64}
        self.runtime = {"gpu": "fictional", "bundle": "b" * 64}

    def test_medical_rewrite_then_independent_directions(self):
        client = FictionalClient()
        report = probe.smoke(self.root, client, self.identity, self.runtime)
        case = probe.SMOKE_CASE
        a, b = case["source"], case["equivalent"]
        self.assertEqual(report["status"], "complete")
        self.assertIsNone(report["human_decisions"])
        self.assertEqual(report["reused"], 0)
        self.assertEqual(client.inputs[0], ("medical", paragraph_input(a, section="Hasil")))
        self.assertEqual(client.inputs[2:], [
            ("equivalence", {"premise": {"P1": a}, "hypothesis": {"H1": b}}),
            ("equivalence", {"premise": {"P1": b}, "hypothesis": {"H1": a}}),
        ])
        self.assertEqual({call["seed"] for call in client.calls}, {probe.SEED})
        medical, semantic = report["rows"]
        self.assertEqual(medical["calls"], client.calls[:2])
        self.assertEqual(semantic["calls"], client.calls[2:])
        self.assertEqual(medical["result"]["raw"], [b])
        self.assertEqual(medical["result"]["outcome"], "edited")
        self.assertEqual(medical["result"]["b1"], b)
        self.assertEqual(semantic["result"]["directions"], {"forward": "supported", "reverse": "supported"})
        self.assertEqual(read_report(self.progress)["rows"], report["rows"])

    def test_resume_reuses_only_completed_stages(self):
        with self.assertRaises(RuntimeError):
            probe.smoke(self.root, FictionalClient(interrupt="medical"), self.identity, self.runtime)
        self.assertFalse(self.progress.exists())
        with self.assertRaises(RouterError):
            probe.smoke(self.root, FictionalClient(interrupt="equivalence"), self.identity, self.runtime)
        saved = read_report(self.progress)
        self.assertEqual([row["stage"] for row in saved["rows"]], ["medical"])
        client = FictionalClient()
        result = probe.smoke(self.root, client, self.identity, self.runtime)
        self.assertEqual(result["reused"], 1)
        self.assertEqual(result["rows"][0], saved["rows"][0])
        self.assertEqual([stage for stage, _ in client.inputs], ["equivalence", "equivalence"])
        unused = FictionalClient()
        again = probe.smoke(self.root, unused, self.identity, self.runtime)
        self.assertEqual(again["reused"], 2)
        self.assertEqual(again["rows"], result["rows"])
        self.assertFalse(unused.inputs)

    def test_reject_changed_model_runtime_and_tampered_output(self):
        probe.smoke(self.root, FictionalClient(), self.identity, self.runtime)
        client = FictionalClient()
        for identity, runtime in ((dict(self.identity, weights_sha256="0" * 64), self.runtime),
                                  (self.identity, dict(self.runtime, gpu="other"))):
            with self.assertRaises(ValueError):
                probe.smoke(self.root, client, identity, runtime)
        saved = read_report(self.progress)
        saved["rows"][0]["result"]["b1"] = "Teks yang diubah."
        self.progress.write_text(json.dumps(saved), encoding="utf-8")
        with self.assertRaises(ValueError):
            probe.smoke(self.root, client, self.identity, self.runtime)
        self.assertFalse(client.inputs)

    def test_invented_evidence_is_not_a_successful_smoke(self):
        report = probe.smoke(self.root, FictionalClient(invalid=True), self.identity, self.runtime)
        self.assertEqual(report["status"], "invalid_evidence")
        self.assertEqual(report["rows"][1]["result"]["screen"], "review")

    def test_control_support_does_not_clear_the_sealion_citation_rewrite(self):
        # Replay the synthetic proposal from the first T4 run without a model.
        proposal = ("Pada hari ketiga, rerata waktu tunggu kelompok B tercatat sebesar 17 menit, "
                    "seperti yang dilaporkan dalam referensi [4].")

        class CitationClient(FictionalClient):
            def complete(self, system, data, schema, stage, **options):
                result = super().complete(system, data, schema, stage, **options)
                return proposal if stage == "medical" else result

        client = CitationClient()
        report = probe.smoke(self.root, client, self.identity, self.runtime)
        rewrite, audit = [row["result"] for row in report["rows"]]
        self.assertEqual(rewrite["outcome"], "source_retained")
        self.assertEqual(rewrite["retention_reasons"], ["citation_binding"])
        self.assertEqual(rewrite["b1"], probe.SMOKE_CASE["source"])
        self.assertIn(proposal, rewrite["raw"])
        self.assertEqual(audit["directions"], {"forward": "supported", "reverse": "supported"})
        control = probe.SMOKE_CASE["equivalent"]
        self.assertEqual([d["hypothesis"]["H1"] for stage, d in client.inputs if stage == "equivalence"],
                         [control, probe.SMOKE_CASE["source"]])
        self.assertEqual(report["status"], "complete")
        self.assertIsNone(report["human_decisions"])

    def test_budget_is_bounded_and_finite(self):
        self.assertEqual(probe.budget_seconds(5, 2, 0.5), 900)
        for bad in (None, False, True, "1", -1, 0, float("inf"), float("nan")):
            for args in ((bad, 1, 1), (1, bad, 1), (1, 1, bad)):
                with self.subTest(args=args), self.assertRaises(ValueError):
                    probe.budget_seconds(*args)
        for args in ((1, 1, 2), (1, 3601, 1)):
            with self.assertRaises(ValueError):
                probe.budget_seconds(*args)

    def test_wrong_or_missing_router_alias_is_fatal_even_for_base_model(self):
        client = object.__new__(probe.ColabModel)
        for reply in ({}, {"model": "other"}):
            with patch.object(LocalModel, "request", return_value=reply), self.assertRaises(ModelMismatch):
                client.request("/v1/chat/completions", {})

    def test_verify_model_checks_identity_before_probing_router(self):
        for replacement in ({"model": "other"}, {"model_role": "recast"},
                            {"training_version": "other"}, {"weights_sha256": "1" * 64}):
            client = Mock()
            client.medical_identity.return_value = {**self.identity, **replacement}
            with self.assertRaises(ModelMismatch):
                probe.verify_model(client)
            client.request.assert_not_called()

    def test_verify_actual_template_and_token_roundtrip(self):
        props = {"model_path": "models/" + self.entry["file"], "chat_template": "fictional"}
        sample = "Rerata waktu tunggu 7,5 menit [4]."
        responses = {
            "/props?model=" + probe.ALIAS: props,
            "/apply-template": {"prompt": "Periksa naskah. " + sample + " assistant"},
            "/tokenize": {"tokens": [1, 2, 3]},
            "/detokenize": {"content": sample},
        }
        client = Mock()
        client.medical_identity.return_value = self.identity
        client.request.side_effect = lambda path, *args: responses[path]
        identity = probe.verify_model(client)
        self.assertEqual(identity["template_sha256"], hashlib.sha256(b"fictional").hexdigest())
        self.assertEqual(identity["llama_revision"], probe.LLAMA_REV)
        for route, change in (("/props?model=" + probe.ALIAS, {"model_path": "other.gguf"}),
                              ("/props?model=" + probe.ALIAS, {"chat_template": " "}),
                              ("/apply-template", {"prompt": sample}),
                              ("/tokenize", {"tokens": []}),
                              ("/detokenize", {"content": "Rerata waktu tunggu 75 menit [4]."})):
            with self.subTest(route=route), patch.dict(responses[route], change), self.assertRaises(ModelMismatch):
                probe.verify_model(client)

    def test_complete_offline_run_records_cost_and_measured_memory(self):
        from contextlib import nullcontext
        import sys
        from types import SimpleNamespace

        binary = self.root / "stub-server"
        binary.write_bytes(b"simulation")
        hardware = dict(name="test", total_mib=24576, free_mib=24000, driver="driver")
        with (patch.dict(sys.modules, {"huggingface_hub": SimpleNamespace(__version__="fake")}),
              patch.object(probe.shutil, "which", return_value="test"),
              patch.object(probe.shutil, "disk_usage", return_value=SimpleNamespace(free=40 * 1024**3)),
              patch.object(probe, "gpu", side_effect=[hardware, dict(hardware, free_mib=13000)]),
              patch.object(probe, "build_server", return_value=binary),
              patch.object(probe, "prepare_sealion"),
              patch.object(probe, "router", return_value=nullcontext(FictionalClient())),
              patch.object(probe, "verify_model", return_value=self.identity),
              patch("builtins.print")):
            probe.run(self.root, self.runtime["bundle"], 50, 2.5, 1)
        report = read_report(self.root / "result.json")
        self.assertEqual(report["status"], "complete")
        self.assertEqual(report["loaded_gpu"]["free_mib"], 13000)
        self.assertEqual(report["starting_balance"], 50)
        self.assertAlmostEqual(report["estimated_ccu"], report["elapsed_seconds"] * 2.5 / 3600, places=5)
        self.assertNotIn("observed_balance_delta", report)
