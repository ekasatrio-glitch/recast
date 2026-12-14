"""Local VM contract tests. No subprocess, GPU access, network, or model."""
from contextlib import nullcontext, redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from tools import p2_l4_vm as vm, p2_v2_worker as worker
from tools.colab_routed import payload
from tools.p2_l4_verify import check_copies
from tools.pair_data import input_hash, read_report


def messages(alias, n):
    return {input_hash([alias, j]): payload(alias, "test", {"text": str(j)}, {"type": "object"})
            for j in range(n)}


def identity(alias):
    return dict(alias=alias, slots=4, layers=worker.LAYERS[alias], gpu_loaded={"name": "NVIDIA L4"})


class WorkerTests(unittest.TestCase):
    def test_mac_refused_before_download(self):
        with patch.object(worker.sys, "platform", "darwin"), patch.object(vm, "fetch") as fetch:
            self.assertRaises(RuntimeError, worker.run, "0"*64, 180, 2.73, 3)
            self.assertRaises(RuntimeError, worker.supervise, "0"*64, 180, 2.73, 3)
            fetch.assert_not_called()

    def test_only_planned_requests(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(vm, "ROOT", Path(tmp)):
            batches = {a: messages(a,n) for a,n in worker.COUNTS.items()}
            plan = dict(extraction=batches, prompt="c"*64)

            def save():
                sha = worker.atomic(vm.ROOT / "requests.json", plan)
                worker.atomic(vm.ROOT / "snapshot.json", {"revision":"a"*40, "files":{"requests.json":sha}})

            save()
            self.assertEqual(worker.read_inputs(vm)[1], plan)
            item = next(iter(batches[vm.ALIASES[1]].values()))
            item["model"] = vm.ALIASES[0]
            save()
            self.assertRaises(ValueError, worker.read_inputs, vm)
            item["model"] = vm.ALIASES[1]
            plan["pairs"] = []
            save()
            self.assertRaises(ValueError, worker.read_inputs, vm)

    def test_snapshot_after_every_completion_and_no_retry(self):
        for alias in vm.ALIASES:
            with self.subTest(alias=alias), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                calls, settings = messages(alias, 7), {"prompt": "a"*64}
                reply = dict(model=alias, usage={}, choices=[dict(finish_reason="length", message={"content":"{"})])
                with (patch.object(worker, "BASE", root), patch.object(vm,"api",return_value=reply) as api,
                      patch.object(vm,"serve",return_value=nullcontext(identity(alias))) as serve,
                      redirect_stdout(StringIO())):
                    model = worker.batch(vm, "server", root, alias, calls, settings)
                serve.assert_called_once_with("server", root, alias, 4)
                self.assertEqual(api.call_count, 7)
                self.assertEqual(calls.keys(), model["extractions"].keys())
                self.assertTrue(all(x["finish"] == "length" for x in model["extractions"].values()))
                for n in range(1,8):
                    saved = read_report(root / f"copy-{alias}-{n}.json")
                    self.assertEqual(len(saved["extractions"]), n)
                latest = read_report(root / f"{alias}.json")
                self.assertEqual(latest["count"], 7)
                worker.atomic(root / "copies.json", {alias:latest})
                (root / latest["file"]).rename(root / (alias + ".partial"))
                check_copies(root, dict(settings=settings, models={alias:model}))

    def test_peer_failure_preserves_completed_replies(self):
        alias = vm.ALIASES[0]
        calls = messages(alias, 4)

        def extract(body):
            if body == next(iter(calls.values())):
                raise OSError("socket")
            return dict(model=alias, request_sha256=input_hash([body]))

        with (tempfile.TemporaryDirectory() as tmp, patch.object(worker, "BASE", Path(tmp)),
              patch.object(vm, "extract", side_effect=extract) as submit,
              patch.object(vm, "serve",return_value=nullcontext(identity(alias))),
              redirect_stdout(StringIO())):
            self.assertRaises(OSError, worker.batch, vm, None, Path(tmp), alias, calls, {})
            self.assertEqual(submit.call_count, 4)
            self.assertEqual(read_report(Path(tmp) / (alias + ".json"))["count"], 3)

    def test_no_hybrid_27b(self):
        alias = vm.ALIASES[1]
        info = dict(identity(alias), layers=["48", "63"])
        with patch.object(vm, "serve", return_value=nullcontext(info)), patch.object(vm, "extract") as generate:
            self.assertRaises(RuntimeError, worker.batch, vm, None, None, alias, messages(alias, 1), {})
            generate.assert_not_called()

    def test_health_can_retry_but_generation_cannot(self):
        api = Mock(side_effect=[RuntimeError("loading"), {"status":"ok"}, OSError("socket")])
        call = worker.cold_start(api)
        with patch.object(worker.time, "sleep"):
            self.assertEqual(call("/health")["status"], "ok")
            self.assertRaises(OSError, call, "/v1/chat/completions", {})
        self.assertEqual(api.call_count, 3)

    def test_watch_uses_progress_instead_of_wall_time(self):
        proc = Mock()
        timeout = subprocess.TimeoutExpired("worker", 20)
        proc.wait.side_effect = [timeout, timeout, timeout, 0]
        marker = Mock()
        marker.stat.side_effect = [Mock(st_mtime_ns=k) for k in (1, 2, 3)]
        with patch.object(worker.time, "monotonic", side_effect=[0, 20, 1180, 2340]):
            self.assertEqual(worker.watch(proc, [marker]), 0)
        proc.wait.side_effect = [timeout, timeout]
        with patch.object(worker.time, "monotonic", side_effect=[0, 20, 1220]):
            self.assertRaises(TimeoutError, worker.watch, proc, [])
