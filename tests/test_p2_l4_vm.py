"""One-shot L4 runner tests without weights, subprocesses or a connection."""
from contextlib import nullcontext
import unittest
from unittest.mock import patch
from pathlib import Path
from tools import p2_l4_vm as vm


class RuntimeTests(unittest.TestCase):
    def test_mac_stops_before_access_to_any_input(self):
        with patch.object(vm, "ROOT", Path("/tmp/local")), patch.object(vm, "fetch") as fetch:
            with self.assertRaises(RuntimeError):
                vm.run("0"*64, 8, 2.73, 3)
            fetch.assert_not_called()

    def test_same_server_for_both_tasks_no_extraction_retry(self):
        alias = vm.ALIASES[0]
        plan = dict(pairs=[["a","b"],["b","a"]],
                    extraction={alias:{"key":dict(model=alias)}})
        fake = dict(model=alias,usage={},choices=[dict(finish_reason="length",message={"content":"{"})])
        with (patch.object(vm,"serve",return_value=nullcontext({"layers":[33,33]})) as serve,
              patch.object(vm,"collect",return_value={"results":{}}) as collect,
              patch.object(vm,"api",return_value=fake) as api):
            result = vm.run_batch(None, Path("/tmp"), alias, plan, {})
        serve.assert_called_once()
        collect.assert_called_once()
        api.assert_called_once()
        self.assertEqual(result["extractions"]["key"]["finish"],"length")
        self.assertEqual(len(result["extractions"]),1)

    def test_mismatched_alias_rejected(self):
        with patch.object(vm,"api",return_value=dict(model="wrong",choices=[{}])):
            with self.assertRaises(ValueError):
                vm.extract({"model":"required"})
