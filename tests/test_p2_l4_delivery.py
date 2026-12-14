"""Test interrupted I/O and staged receipt validation without Colab or any model."""
import gzip
import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from tools.p2_l4_capture import capture
from tools.p2_l4_delivery import ALIASES, receive, validate_copy
from tools.pair_data import read_report


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


class Client:
    class Refused(RuntimeError):
        pass

    def __init__(self, files):
        self.files = files
        self.reads = []

    def command(self, action, *args, **kwargs):
        if action == "ls":
            return "\n".join(self.files)
        if action != "download":
            raise AssertionError("No VM allowed")
        name = Path(args[-2]).name
        self.reads.append(name)
        args[-1].write_bytes(self.files[name])

    @staticmethod
    def _checked(path, expected):
        if sha(path.read_bytes()) != expected:
            raise ValueError("SHA")
        return path.read_bytes()


class DeliveryTests(unittest.TestCase):
    def test_snapshots_do_not_change_original_values_or_call_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            alias = ALIASES[0]
            model = dict(results={"direction": 1})
            vm = SimpleNamespace(collect=Mock(return_value=model), extract=Mock(side_effect=lambda req:req))
            base = vm.extract
            capture(vm, root)
            self.assertIs(vm.collect(None, [], alias, {}, {}), model)
            path = root / (alias+".json")
            self.assertEqual(read_report(path)["count"], 0)
            for i in range(21):
                item = dict(request_sha256=sha(str(i).encode()),model=alias)
                self.assertIs(vm.extract(item), item)
            self.assertEqual(base.call_count, 21)
            mark = read_report(path)
            self.assertEqual(mark["count"], 20)
            copy = root / validate_copy(mark, alias)
            self.assertEqual(sha(copy.read_bytes()), mark["sha"])
            self.assertEqual(len(read_report(copy)["extractions"]), 20)
            self.assertEqual(read_report(copy)["model"], model)
            self.assertRaises(ValueError, validate_copy, dict(mark,file="../record"),alias)

    def files(self):
        record = dict(bundle="b"*64,worker="w"*64,server_installer="i"*64)
        data, log = b'{"experiment":1}', b"test\r\n"
        done = dict(record, success=True, raw_sha256=sha(data), run_log_sha256=sha(log))
        return record, {"done.json":json.dumps(done).encode(), "p2-run.log.gz":gzip.compress(log),
                        "p2-results.json.gz":gzip.compress(data), "p2-run.log":b"normalized"}

    def test_finished_job_retrieves_raw_then_log_with_original_bytes(self):
        record, files = self.files()
        with tempfile.TemporaryDirectory() as tmp:
            client = Client(files)
            receive(client, "test", Path(tmp), record, 10)
            self.assertEqual(client.reads, ["done.json", "p2-results.json.gz", "p2-run.log.gz"])
            self.assertEqual((Path(tmp)/"run.log").read_bytes(), b"test\r\n")
            self.assertEqual(sha((Path(tmp)/"raw.json").read_bytes()), record["raw_sha256"])

    def test_bad_log_does_not_erase_verified_raw_or_create_receipt(self):
        record, files = self.files()
        files["p2-run.log.gz"] = gzip.compress(b"wrong")
        with tempfile.TemporaryDirectory() as tmp:
            self.assertRaises(ValueError, receive, Client(files), "test", Path(tmp), record, 10)
            self.assertTrue((Path(tmp)/"raw.json").exists())
            self.assertFalse((Path(tmp)/"receipt.json").exists())

    def test_disconnect_does_not_restart_the_job(self):
        record, files = self.files()
        client = Client(files)
        command = client.command
        with patch.object(client, "command", side_effect=[RuntimeError("disconnect"), *["\n".join(files)]]) as first:
            def resume(seconds):
                client.command = command
            with patch("tools.p2_l4_delivery.time.sleep", side_effect=resume), tempfile.TemporaryDirectory() as tmp:
                receive(client, "test", Path(tmp), record, 10)
                self.assertTrue((Path(tmp)/"raw.json").exists())
                self.assertEqual(first.call_count, 1)

    def test_access_refusal_stops_immediately(self):
        client = Client({})
        client.command = Mock(side_effect=Client.Refused())
        self.assertRaises(Client.Refused, receive, client, "test", None, {}, 10)
        self.assertEqual(client.command.call_count, 1)
