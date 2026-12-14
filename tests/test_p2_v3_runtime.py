"""Offline only. Synthetic requests and simulated transfers with no DNS or model."""
from contextlib import ExitStack
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tests import test_p2_v2_delivery as fixtures
from tools import p2_l4_vm as vm, p2_v2_delivery as old, p2_v2_worker as base
from tools import p2_v3_runtime as rt
from tools.colab_routed import payload
from tools.p2_l4_verify import check_receipt
from tools.pair_data import input_hash, read_report


class CrossRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.folder = Path(self.stack.enter_context(TemporaryDirectory()))

    def test_shared_plan_and_negative_controls(self):
        a, b = vm.ALIASES
        batches = {alias: {input_hash([str(j)]): payload(alias, "test", {"text": str(j)}, {"type":"object"})
                           for j in range(n)} for alias,n in rt.COUNTS.items()}
        key = next(iter(batches[b]))
        def read(rows):
            plan = dict(extraction=rows, prompt="a"*64)
            digest = base.atomic(self.folder/"requests.json", plan)
            base.atomic(self.folder/"snapshot.json", {"revision":"b"*40,"files":{"requests.json":digest}})
            with patch.object(vm,"ROOT",self.folder):
                return rt.read_inputs(vm)[1]["extraction"]
        self.assertEqual(read(batches), batches)
        for field, change in (("temperature", 1), ("messages", [{"role":"user","content":"changed"}]),
                              ("extra", True), ("model", a)):
            wrong = deepcopy(batches)
            wrong[b][key][field] = change
            self.assertRaises(ValueError, read, wrong)
        wrong = deepcopy(batches)
        wrong[b][input_hash(["other"])] = wrong[b].pop(key)
        self.assertRaises(ValueError, read, wrong)
        del wrong[b][input_hash(["other"])]
        self.assertRaises(ValueError, read, wrong)

    def test_determinism_and_integrity(self):
        for field in ("_WORKER", "_DELIVERY"):
            file = self.folder / "modified.py"
            file.write_bytes(getattr(rt, field).read_bytes() + b"\n")
            with patch.object(rt, field, file):
                self.assertRaises(ValueError, rt.worker_bytes if field=="_WORKER" else rt._transport)
        self.assertEqual(rt.worker_bytes(), rt.worker_bytes())
        self.assertEqual(base.COUNTS, dict(zip(vm.ALIASES,(120,60))))
        self.assertEqual(old.COUNTS, base.COUNTS)
        self.assertEqual(old.WORKER, rt._WORKER)
        self.assertEqual(rt._transport().START, rt.START)

    def test_copy_boundaries(self):
        module = rt._transport()
        for alias, n in zip(vm.ALIASES, (156,36), strict=True):
            for i in (n,n+1):
                name = f"copy-{alias}-{i}.json"
                digest = base.atomic(self.folder/name, {"mock":True})
                base.atomic(self.folder/(alias+".json"), dict(count=i, file=name, sha=digest))
                args = (lambda item:self.folder/item, alias, {}, self.folder)
                if i == n:
                    module._copy(*args)
                    self.assertEqual(args[2][alias]["count"], n)
                else:
                    self.assertRaises(ValueError, module._copy, *args)

    def _offline_delivery(self):
        # Borrow the v2 in-memory CLI. It mocks DNS, shell, secrets, clock and git.
        fixture = fixtures.DeliveryTests()
        self.stack.callback(fixture.doCleanups)
        fixture.setUp()
        module = rt._transport()
        module.tolerate_dns = old.tolerate_dns
        module.git = old.git
        self.stack.enter_context(patch.object(rt, "_transport", return_value=module))
        fixture.record, files = rt.payload(fixture.folder)
        self.assertEqual(files["p2_l4_capture.py"], rt.worker_bytes())
        self.assertEqual(fixture.record["worker"], sha256(rt.worker_bytes()).hexdigest())
        self.assertEqual(fixture.record["text_counts"], rt.COUNTS)
        receipt = json.loads(fixture.remote["done.json"])
        receipt["worker"] = fixture.record["worker"]
        fixture.remote["done.json"] = json.dumps(receipt).encode()
        return fixture

    def test_lost_ack_and_reconnect_without_relaunch(self):
        f = self._offline_delivery()
        drops = []
        def flaky(op, *args, **kwargs):
            result = f.command(op,*args,**kwargs)
            if op == "exec" and "RECAST_STARTED" in result:
                drops.append("launch")
                raise subprocess.TimeoutExpired("exec",90)
            if op == "download" and len(drops) == 1:
                drops.append("download")
                raise OSError()
            return result
        f.client.side_effect = flaky
        ledger = rt.run(f.folder,f.revision)
        self.assertEqual(drops, ["launch","download"])
        self.assertEqual((f.moves.count("new"), f.moves.count("exec"), f.moves.count("stop")), (1,2,1))
        check_receipt(ledger,read_report(f.folder/"receipt.json"),f.record,rt.START)
        self.assertRaises(FileExistsError, rt.run, f.folder, f.revision)
        self.assertEqual(old.COUNTS, base.COUNTS)

    def test_resume_only_same_endpoint(self):
        f = self._offline_delivery()
        f.active()
        f.current["foreign"] = f.current.pop(f.endpoint)
        self.assertRaises(ValueError, rt.resume, f.folder)
        self.assertEqual(f.moves, ["sessions"])
        f.current[f.endpoint] = f.current.pop("foreign")
        self.assertTrue(rt.resume(f.folder)["transfer_recovered"])
        self.assertFalse({"new","exec","upload"}.intersection(f.moves))
        self.assertEqual(f.moves.count("stop"),1)
