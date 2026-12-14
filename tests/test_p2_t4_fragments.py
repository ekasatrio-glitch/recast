"""Synthetic files in a temporary directory. No session, GPU or network calls."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import p2_direction, p2_extraction, p2_t4_fragments as parts
from tools.colab_routed import payload
from tools.pair_data import input_hash


SMALL, LARGE = parts.ALIASES


def _identity(alias):
    slots, layers, requested = ((4, ["33", "33"], "99") if alias == SMALL else (2, ["48", "63"], "48"))
    template, tokenizer = parts._FINGERPRINTS[alias]
    return dict(alias=alias, slots=slots, layers=layers, gguf=parts.proof.sealion_manifest(alias),
                gpu_loaded=dict(name="Tesla T4", total_mib=15360, free_mib=1200, driver="580.82.07"),
                template_sha256=template, tokenizer_sha256=tokenizer,
                flags=["--host", "127.0.0.1", "--port", str(parts.PORT), "--offline", "--no-webui",
                       "--no-ui-mcp-proxy", "--verbosity", "4", "--jinja", "--reasoning", "off",
                       "--n-gpu-layers", requested, "--flash-attn", "on", "--ctx-size", str(slots*4096),
                       "--parallel", str(slots), "--batch-size", "512", "--ubatch-size", "128", "--timeout", "600"])


def _call(body):
    return dict(model=body["model"], request_sha256=input_hash([body]), finish="stop", seconds=0.1,
                usage=dict(prompt_tokens=28, completion_tokens=9, total_tokens=37, prompt_tokens_details=dict(cached_tokens=0)))


def _record(alias, pair):
    calls = []

    def reply(prompt, data, schema):
        calls.append(_call(payload(alias, prompt, data, schema)))
        return {k: dict(verdict="SESUAI", explanation="Contoh uji.", evidence_id="P1") for k in data["claims"]}

    return dict(calls=calls, replies=p2_direction.request(*pair, reply), error=None)


class FragmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pairs, batches = [], {}
        for n in range(104):
            a, b = f"Penulis X{n} hadir.", f"Penulis X{n} datang."
            pairs.extend([[a, b], [b, a]])
        for alias, count in ((SMALL, 120), (LARGE, 60)):
            batches[alias] = {}
            for n in range(count):
                text = f"Penulis Z{n+count} hadir."
                batches[alias][input_hash([text])] = payload(alias, p2_extraction.PROMPT, *p2_extraction.contract(text))
        cls.requests = dict(pairs=pairs, extraction=batches, prompt=p2_direction.fingerprint(),
                            extraction_prompt=p2_extraction.fingerprint())
        cls.manifest = dict(diagnostic_only=True, automatic_training=False, resumed_allowed=False,
                            max_process_ccu=3.0, directions_per_model=208, text_counts={SMALL:120, LARGE:60},
                            prompt=cls.requests["prompt"], extraction_prompt=cls.requests["extraction_prompt"],
                            bundle="a"*64, revision="b"*40, blind=input_hash([cls.requests]))
        cls.settings, cls.pairs = parts._plan(cls.manifest, cls.requests)
        cls.records = {k: _record(SMALL, pair) for k, pair in cls.pairs.items()}

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.index = {}

    def directions(self, alias=SMALL):
        identity = _identity(alias)
        part = dict(alias=alias, partial=True, settings=self.settings.copy(), identity=identity, rows={})
        lock = input_hash([self.settings, {k:v for k,v in identity.items() if k != "gpu_loaded"}])
        for k in reversed(list(self.pairs)[:6]):
            record = _record(alias, self.pairs[k])
            part["rows"][k] = dict(lock=lock, key=k, record=record, digest=input_hash([record]))
        return part

    def snapshot(self, count):
        model = dict(identity=_identity(SMALL), results=deepcopy(self.records), resumed=0,
                     results_sha256=input_hash([self.records]), pilot_seconds=0.8, inference_seconds=11.0)
        outputs = {}
        for body in list(self.requests["extraction"][SMALL].values())[::-1][:count]:
            response = dict(_call(body), content='{"K1":{}}')
            outputs[response["request_sha256"]] = response
        return dict(alias=SMALL, settings=self.settings.copy(), partial=True, model=model, extractions=outputs)

    def save(self, part):
        kind = "rows" if "rows" in part else "extractions"
        stem = ("directions-" if kind == "rows" else "") + part["alias"]
        filename = stem if kind == "rows" else "copy-" + stem
        count = len(part[kind])
        data = json.dumps(part, ensure_ascii=False).encode()
        (self.folder / (stem + ".partial")).write_bytes(data)
        self.index[stem] = dict(count=count, file=f"{filename}-{count}.json", sha=hashlib.sha256(data).hexdigest())
        (self.folder / "copies.json").write_text(json.dumps(self.index))

    def read(self):
        return parts.read_parts(self.folder, self.manifest, self.requests)

    def test_partial_and_full_snapshots_keep_original_keys_order_and_truncations(self):
        self.save(self.directions(LARGE))
        self.save(self.directions())
        result = self.read()
        self.assertFalse(result[LARGE]["directions_complete"])
        self.assertEqual(len(result[SMALL]["results"]), 6)
        self.assertEqual(result[LARGE]["extractions"], {})
        self.save(self.snapshot(0))
        self.assertTrue(self.read()[SMALL]["directions_complete"])
        partial = self.snapshot(20)
        next(iter(partial["extractions"].values()))["finish"] = "length"
        self.save(partial)
        small = self.read()[SMALL]
        self.assertEqual(list(small["results"]), list(self.records))
        keys = list(self.requests["extraction"][SMALL])[::-1][:20]
        self.assertEqual(list(small["extractions"]), keys)
        self.assertIsNone(small["decoded"][keys[0]])
        self.assertEqual(small["decoded"][keys[1]], {"K1": {}})
        self.assertFalse(small["complete"])
        self.save(self.snapshot(120))
        self.assertTrue(self.read()[SMALL]["complete"])

    def test_cannot_override_a_different_but_individually_valid_copy(self):
        self.save(self.snapshot(20))
        part = self.directions()
        row = next(iter(part["rows"].values()))
        row["record"]["calls"][0]["seconds"] = 2.5
        row["digest"] = input_hash([row["record"]])
        self.save(part)
        self.assertRaisesRegex(ValueError, "bertentangan", self.read)

    def test_reject_rehashed_bad_lock_digest_model_timing_payload_or_usage(self):
        for field in ("lock", "digest", "key", "request_sha256", "usage", "seconds"):
            with self.subTest(field=field):
                part = self.directions()
                row = next(iter(part["rows"].values()))
                if field in ("lock", "digest", "key"):
                    row[field] = "a"*64
                else:
                    call = row["record"]["calls"][0]
                    if field == "usage":
                        call["usage"]["total_tokens"] += 1
                    else:
                        call[field] = -0.1 if field == "seconds" else "f"*64
                    row["digest"] = input_hash([row["record"]])
                self.save(part)
                self.assertRaises(ValueError, self.read)

    def test_reject_simulated_changed_runtime_and_invalid_snapshots(self):
        for field in ("simulated", "version", "server", "layer", "tokenizer", "gpu", "resumed",
                      "missing_direction", "model_hash", "extraction_model", "extraction_hash"):
            with self.subTest(field=field):
                part = self.snapshot(20)
                model = part["model"]
                identity = model["identity"]
                extraction = next(iter(part["extractions"].values()))
                if field == "simulated":
                    part["simulated"] = True
                elif field == "version":
                    part["settings"]["revision"] = "d"*40
                elif field == "server":
                    part["settings"]["server_sha256"] = "e"*64
                elif field == "layer":
                    identity["layers"][0] = "32"
                elif field == "tokenizer":
                    identity["tokenizer_sha256"] = "f"*64
                elif field == "gpu":
                    identity["gpu_loaded"]["name"] = "NVIDIA L4"
                elif field == "resumed":
                    model["resumed"] = 1
                elif field == "missing_direction":
                    model["results"].popitem()
                    model["results_sha256"] = input_hash([model["results"]])
                elif field == "model_hash":
                    model["results_sha256"] = "f"*64
                elif field == "extraction_model":
                    extraction["model"] = LARGE
                else:
                    extraction["request_sha256"] = "a"*64
                self.save(part)
                self.assertRaises(ValueError, self.read)

    def test_bad_index_or_overwritten_file_is_not_progress(self):
        self.save(self.snapshot(1))
        self.assertRaises(ValueError, self.read)
        self.save(self.directions())
        (self.folder / (SMALL + ".partial")).write_bytes(b"{}")
        self.assertRaises(ValueError, self.read)
        self.save(self.snapshot(0))
        (self.folder / (SMALL + ".partial")).write_bytes(b"{}")
        self.assertRaises(ValueError, self.read)
        self.save(self.snapshot(0))
        self.index[SMALL]["file"] = "../other.json"
        (self.folder / "copies.json").write_text(json.dumps(self.index))
        self.assertRaises(ValueError, self.read)
