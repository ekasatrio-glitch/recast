"""Replay raw model judgments and verify the rule gate stays independent."""
import unittest
from tools.p2_score import score
from tools.pair_data import input_hash
from tools.semantic_challenge import EDGES


class ScoreTest(unittest.TestCase):
    def test_exact_verified_request_keys_for_all_three_benchmark_sizes(self):
        from tools import p2_score as check

        gguf = check.sealion_manifest()
        model = dict(model=check.ALIAS, model_role="base", training_version=None,
                     gguf=gguf, weights_sha256=gguf["sha256"], llama_revision=check.LLAMA_REV,
                     config_sha256=check.config_hash(), tokenizer_source="GGUF",
                     template_sha256="a"*64, tokenizer_probe_sha256="b"*64)
        gpu = dict(name="NVIDIA L4", driver="test", free_mib=22000)
        for transfer, broad, n in ((False, False, 240), (True, False, 312),
                                   (True, True, 408), (False, True, 408)):
            with self.subTest(transfer=transfer, broad=broad):
                flags = dict(transfer=transfer, broad=broad)
                corpus, blind, count, scope = check.specification(**flags)
                self.assertEqual(count, n)
                options = dict(model=model, gpu=gpu["name"], driver=gpu["driver"],
                               server_sha256="c"*64, bundle="bundle", revision="test",
                               seed=check.SEED, slots=check.SLOTS, input_hash=blind,
                               source_sha256=corpus, prompt_hash=check.prompt_hash())
                results = {input_hash(p): dict(call=dict(stage="equivalence"), error=None,
                                               answer={"H1": {}}) for p in check.plan(**flags)["pairs"]}
                data = dict(settings=options, results=results, scope=scope, gpu=gpu,
                            loaded_gpu=dict(gpu, free_mib=14000), simulation=False,
                            human_decisions=None, digest=check.digest(options, results),
                            inference_seconds=4, elapsed_seconds=10, estimated_ccu=10/3600,
                            ccu_per_hour=1, reused=0)
                check.verify(data, "bundle", "test", **flags)
                # Even a recomputed digest and correct count cannot hide an alien request.
                results["0"*64] = results.pop(next(iter(results)))
                data["digest"] = check.digest(options, results)
                with self.assertRaises(ValueError):
                    check.verify(data, "bundle", "test", **flags)

    def setUp(self):
        self.item = {"id": "ex", "group": "ringan", "risk": "quantity",
                     "source": "Perlu dicatat bahwa skor meningkat 8 poin [1].",
                     "equivalent": "Skor meningkat 8 poin [1].",
                     "changed": "Skor meningkat 9 poin [1]."}
        self.results = {}
        for a, b in EDGES.values():
            for left, right in ((a, b), (b, a)):
                p, h = self.item[left], self.item[right]
                self.results[input_hash([p, h])] = {"answer": {"verdict": "supported", "evidence": p,
                                                              "explanation": "Uji jawaban tetap."}}

    def test_even_a_hard_reject_has_independent_model_predictions(self):
        data = score([self.item], self.results)
        self.assertEqual(data["model"]["overall"]["changed"]["supported"], 1)
        self.assertEqual(data["model"]["overall"]["unsafe_cases"], 1)
        self.assertEqual(data["filter"]["overall"]["unsafe_screen_cases"], 0)
        self.assertEqual(data["filter_rows"][0]["changed"]["directions"], {"forward": "skipped", "reverse": "skipped"})
        self.assertEqual(data["filter_rows"][0]["changed"]["screen"], "reject")

    def test_invalid_evidence_and_no_answer_cannot_become_success(self):
        for bad in (None, {"verdict": "changed", "explanation": "Contoh.", "evidence": "Angka rekaan."}):
            self.results[input_hash([self.item["source"], self.item["changed"]])]["answer"] = bad
            data = score([self.item], self.results)
            self.assertEqual(data["model"]["overall"]["changed"]["invalid"], 1)
            self.assertEqual(data["model"]["overall"]["changed"]["correct"], 0)
            self.assertEqual(data["invalid"][0]["direction"], "forward")

    def test_all_pairs_must_have_both_directions(self):
        self.results.popitem()
        with self.assertRaises(KeyError):
            score([self.item], self.results)
