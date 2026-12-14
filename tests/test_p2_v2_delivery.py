"""Mocked local tests. Never allocate a VM, resolve hosts, or contact the CLI."""
from contextlib import ExitStack
import gzip
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from tools import p2_v2_delivery as delivery
from tools.p2_l4_verify import check_receipt

cli = delivery.cli
sha = delivery._sha


class DeliveryTests(TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.folder = Path(stack.enter_context(TemporaryDirectory()))
        self.revision = "a" * 40
        (self.folder / "blind.zip").write_bytes(b"mock bundle")
        delivery._save(self.folder / "manifest.json",
                       dict(bundle=sha(b"mock bundle"), revision=self.revision))
        self.record, _ = delivery.payload(self.folder)
        self.alias = "recast-p2-" + "b" * 24
        self.endpoint = "mock-unique-endpoint"
        self.current = {}
        self.moves = []
        self.reply = b'{"result":true}'
        self.log = b"DEBUG\r\n"
        receipt = {k: self.record[k] for k in ("worker", "bundle", "server_installer")}
        receipt.update(success=True, raw_sha256=sha(self.reply), run_log_sha256=sha(self.log))
        self.remote = {"done.json": json.dumps(receipt).encode(), "p2-run.log.gz":gzip.compress(self.log),
                       "p2-results.json.gz": gzip.compress(self.reply)}
        self.guard = stack.enter_context(patch.object(delivery, "tolerate_dns", side_effect=lambda fn, denied:fn))
        stack.enter_context(patch.object(delivery, "git", side_effect=lambda *a: self.revision if a[0]=="rev-parse" else ""))
        stack.enter_context(patch.object(cli.secrets, "token_hex", return_value="b" * 24))
        self.sleep = stack.enter_context(patch.object(delivery.time, "sleep"))
        self.client = stack.enter_context(patch.object(cli, "command", side_effect=self.command))

    def command(self, op, *args, **kwargs):
        self.moves.append(op)
        if op == "status":
            return "[colab] No active sessions."
        if op == "usage":
            return ("Current balance: 18.53 compute units\nUsage rate: "
                    + ("2.73" if self.current else "0.0") + "/hr\nActive assignments: " + str(len(self.current)))
        if op == "new":
            self.assertEqual(args, ("-s", self.alias, "--gpu", "L4"))
            self.current[self.endpoint] = (self.alias, "L4")
            return ""
        if op == "sessions":
            if not self.current:
                return "[colab] No active sessions found on server."
            return "\n".join(f"[{a}] {ep} | Hardware: {gpu} | Shape: default | Variant: GPU"
                             for ep,(a,gpu) in self.current.items())
        if op == "stop":
            self.assertEqual(args, ("-s", self.endpoint))
            self.assertIn("config", kwargs)
            del self.current[self.endpoint]
            return ""
        if op == "exec":
            script = args[-1].read_text()
            if "RECAST_GPU" in script:
                return "RECAST_GPU NVIDIA L4, 23034, 22560"
            self.assertIn("start_new_session=True", script)
            self.assertTrue((self.folder/"active.json").is_file())
            return "RECAST_STARTED 300"
        if op == "upload":
            self.assertEqual(args[-1], "/content/" + args[-2].name)
            return ""
        if op == "ls":
            return "\n".join(self.remote)
        if op == "download":
            args[-1].write_bytes(self.remote[Path(args[-2]).name])
            return ""
        self.fail("Unexpected command")

    def test_one_launch_lost_ack_and_interrupted_download(self):
        events = []
        def broken(op, *args, **kwargs):
            value = self.command(op, *args, **kwargs)
            if op == "exec" and "RECAST_STARTED" in value:
                events.append("lost")
                raise subprocess.TimeoutExpired("exec", 90)
            if op == "download" and events == ["lost"]:
                events.append("retry")
                raise OSError()
            return value
        self.client.side_effect = broken
        record = delivery.run(self.folder, self.revision)
        self.assertEqual(events, ["lost", "retry"])
        self.assertEqual(self.moves.count("exec"), 2)  # one preflight, one worker
        self.assertEqual(self.moves.count("new"), 1)
        self.assertEqual(self.moves.count("stop"), 1)
        self.assertEqual((self.folder/"run.log").read_bytes(), self.log)
        self.assertEqual((self.folder/"raw.json").read_bytes(), self.reply)
        self.assertNotIn(self.endpoint, json.dumps(record))
        self.assertNotIn(self.alias, json.dumps(record))
        check_receipt(record, delivery.read_report(self.folder/"receipt.json"), self.record, delivery.START)
        self.assertRaises(FileExistsError, delivery.run, self.folder, self.revision)
        self.assertRaises(ValueError, delivery.resume, self.folder)

    def active(self):
        self.record.update(alias_sha256=sha(self.alias.encode()), endpoint_sha256=sha(self.endpoint.encode()),
                           success=False, active=dict(balance=10.0, hourly=2.73, active=1),
                           launch_time=delivery.time.time(), start_time=delivery.time.time())
        self.record["launch_sha256"] = sha(delivery._launch_code(self.record))
        delivery._save(self.folder/"active.json", self.record)
        self.current[self.endpoint] = (self.alias, "L4")

    def test_resume_same_session_never_calls_new_upload_or_exec(self):
        self.active()
        record = delivery.resume(self.folder)
        self.assertTrue(record["success"])
        self.assertTrue(record["transfer_recovered"])
        self.assertFalse({"new", "upload", "exec"}.intersection(self.moves))
        self.assertEqual(self.moves.count("stop"), 1)

    def test_reject_lookalike_without_touching_it(self):
        self.active()
        self.current["other"] = self.current.pop(self.endpoint)
        self.assertRaises(ValueError, delivery.resume, self.folder)
        self.assertEqual(self.moves, ["sessions"])
        self.current[self.endpoint] = ("different", "L4")
        self.assertRaises(ValueError, delivery.resume, self.folder)
        self.assertEqual(self.moves, ["sessions","sessions"])

    def test_bad_sha_is_not_counted(self):
        self.active()
        self.remote["p2-results.json.gz"] = gzip.compress(b"changed")
        self.remote["p2-results.json"] = b"changed"
        self.assertRaises(ValueError, delivery.resume, self.folder)
        self.assertFalse((self.folder/"receipt.json").exists())
        self.assertFalse((self.folder/"raw.json").exists())
        self.assertFalse(delivery.read_report(self.folder/"session.json")["success"])

    def test_refusal_or_capacity(self):
        for err in [cli.Capacity, cli.Refused]:
            def decline(op, *args, **kwargs):
                if op == "new":
                    self.moves.append(op)
                    raise err()
                return self.command(op, *args, **kwargs)
            self.client.side_effect = decline
            self.assertRaises(err, delivery.run, self.folder, self.revision)
            self.assertEqual(self.moves.count("new"), 2 if err == cli.Capacity else 1)
            if err == cli.Capacity:
                self.sleep.assert_called_once_with(180)
            self.moves.clear()
            (self.folder/"session.json").unlink()

    def test_copy_ranges_and_digest(self):
        m = Mock()
        for alias, maximum in delivery.COUNTS.items():
            for n in [0, 1, maximum, maximum+1]:
                item = self.folder / f"copy-{alias}-{n}.json"
                item.write_bytes(b"snapshot")
                mark = self.folder / (alias+".json")
                delivery._save(mark, dict(count=n,sha=sha(b"snapshot"),file=item.name))
                m.side_effect = lambda name:self.folder/name
                if 1 <= n <= maximum:
                    delivery._copy(m, alias, {}, self.folder)
                    self.assertEqual((self.folder/(alias+".partial")).read_bytes(), b"snapshot")
                else:
                    self.assertRaises(ValueError, delivery._copy,m,alias,{},self.folder)
