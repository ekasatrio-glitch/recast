"""Check Colab setup with no network, model, compiler or GPU."""

from concurrent.futures import Future
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch

from tools import colab_smoke as probe


class ParallelSetupTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_build_concurrency_uses_affinity_quota_and_memory(self):
        mem = self.root / "meminfo"
        quota = self.root / "cpu.max"
        with patch.object(probe.os, "sched_getaffinity", return_value=set(range(8)), create=True):
            mem.write_text(f"MemAvailable:   {51 * 1024**2} kB\n")
            quota.write_text("max 100000\n")
            self.assertEqual(probe.build_jobs(self.root, mem), 8)
            quota.write_text("300000 100000\n")
            self.assertEqual(probe.build_jobs(self.root, mem), 3)
            quota.write_text("max 100000\n")
            (self.root / "memory.max").write_text(str(12 * 1024**3))
            (self.root / "memory.current").write_text(str(2 * 1024**3))
            self.assertEqual(probe.build_jobs(self.root, mem), 4)
            mem.write_text(f"MemAvailable:   {6 * 1024**2} kB\n")
            self.assertEqual(probe.build_jobs(self.root, mem), 2)
            quota.write_text("50000 100000\n")
            self.assertEqual(probe.build_jobs(self.root, mem), 1)

    def test_unavailable_limits_keep_a_bounded_job_count(self):
        with (patch.object(probe.os, "sched_getaffinity", side_effect=OSError, create=True),
              patch.object(probe.os, "cpu_count", return_value=16)):
            self.assertEqual(probe.build_jobs(self.root, self.root / "missing"), 4)

    def test_download_overlaps_build_and_server_keeps_process_group(self):
        started = Event()
        building = Event()
        work = self.root / "runtime"

        def download(folder, preset):
            started.set()
            self.assertTrue(building.wait(timeout=5))
            self.assertEqual(folder, probe.ROOT / "models")
            preset.write_text("verified")

        with (patch.object(probe, "prepare_sealion", side_effect=download),
              patch.object(probe, "build_jobs", return_value=8),
              patch.object(subprocess, "run"),
              patch.object(subprocess, "check_output", side_effect=[probe.LLAMA_REV, ""]),
              patch.object(subprocess, "Popen") as launch):
            process = launch.return_value.__enter__.return_value

            def begin_build():
                self.assertTrue(started.wait(timeout=5))
                building.set()
                return process

            launch.return_value.__enter__.side_effect = begin_build
            process.wait.return_value = 0
            server, preset = probe.prepare_runtime(work)
            self.assertEqual(server, work / "build/bin/llama-server")
            self.assertEqual(preset, work / "sealion.ini")
            self.assertEqual(preset.read_text(), "verified")
            launch.assert_called_once_with(["cmake", "--build", str(work / "build"),
                                            "--target", "llama-server", "-j", "8"])

    def test_failed_verification_stops_running_build(self):
        failed = Future()
        failed.set_exception(ValueError("invalid weights"))
        with (patch.object(subprocess, "run"),
              patch.object(subprocess, "check_output", side_effect=[probe.LLAMA_REV, ""]),
              patch.object(subprocess, "Popen") as launch):
            process = launch.return_value.__enter__.return_value
            process.poll.return_value = None
            with self.assertRaisesRegex(ValueError, "invalid weights"):
                probe.build_server(self.root, download=failed)
            process.kill.assert_called_once()

    def test_failed_build_does_not_return_a_server(self):
        with (patch.object(probe, "prepare_sealion"),
              patch.object(subprocess, "run"),
              patch.object(subprocess, "check_output", side_effect=[probe.LLAMA_REV, ""]),
              patch.object(subprocess, "Popen") as launch):
            process = launch.return_value.__enter__.return_value
            process.poll.return_value = process.wait.return_value = process.returncode = 2
            with self.assertRaises(subprocess.CalledProcessError):
                probe.prepare_runtime(self.root)
            process.kill.assert_not_called()
