"""Offline tests for disjoint, immutable T4 batches."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

from tools.p2_t4_series import append, LARGE, SMALL
from tools.p2_t4_subset import configure, next_selection, runner
from tools.pair_data import input_hash


class T4Series(TestCase):
    def setUp(self):
        self.pairs = [[str(i),str(i+1)] for i in range(5)]
        self.keys = [input_hash(p) for p in self.pairs]
        self.plan = dict(pairs=self.pairs,extraction={LARGE:{input_hash([s]):s for s in "abc"}})
        self.texts = list(self.plan["extraction"][LARGE])

    def test_selection_retains_order_and_prioritizes_unseen_texts(self):
        selection = next_selection(self.plan,self.keys[:3],self.texts[:2])
        self.assertEqual(selection,dict(pairs=[],texts=self.texts[2:]))
        self.assertEqual(next_selection(self.plan,self.keys[:2],self.texts,pair_limit=2),
                         dict(pairs=self.keys[2:4],texts=[]))
        self.assertEqual(next_selection(self.plan,self.keys,self.texts),dict(pairs=[],texts=[]))
        self.assertRaises(ValueError,next_selection,self.plan,["unknown"],[])
        self.assertRaises(ValueError,runner,dict(pairs=[],texts=[]))
        self.assertRaises(ValueError,runner,dict(pairs=self.keys*2,texts=[]))
        self.assertEqual(runner(selection),runner(selection))

    def test_worker_does_not_modify_prompt_or_call_small_model(self):
        for selection in (dict(pairs=self.keys[2:],texts=[]),dict(pairs=[],texts=self.texts)):
            vm = SimpleNamespace(ALIASES=(SMALL,LARGE),run_batch=Mock(return_value="original"))
            original = vm.run_batch
            configure(vm,selection)
            settings = {"prompt":"fixed"}
            self.assertIsNone(vm.run_batch(None,None,SMALL,self.plan,settings))
            original.assert_not_called()
            self.assertEqual(vm.run_batch(None,None,LARGE,self.plan,settings),"original")
            self.assertEqual(original.call_count,1)
            selected = original.call_args.args[3]
            self.assertIs(original.call_args.args[4],settings)
            self.assertEqual([input_hash(p) for p in selected["pairs"]],selection["pairs"])
            for k in selection["texts"]:
                self.assertIs(selected["extraction"][LARGE][k],self.plan["extraction"][LARGE][k])

    def test_reject_unknown_or_reordered_pairs(self):
        for keys in (self.keys[::-1],["f"*64]):
            vm = SimpleNamespace(ALIASES=(SMALL,LARGE),run_batch=Mock())
            configure(vm,dict(pairs=keys,texts=[]))
            self.assertRaises(ValueError,vm.run_batch,None,None,LARGE,self.plan,{})

    def test_duplicate_cannot_replace_first_record(self):
        target = dict(results={"p":1},extractions={"t":2},decoded={"t":3})
        self.assertRaises(ValueError,append,target,dict(results={"q":5},extractions={"t":7}),{"t":7})
        self.assertNotIn("q",target["results"])
        self.assertRaises(ValueError,append,target,dict(results={},extractions={"x":5}),{})
        append(target,dict(results={"q":5},extractions={"x":6}),{"x":None})
        self.assertEqual(target["results"],{"p":1,"q":5})
        self.assertIsNone(target["decoded"]["x"])
