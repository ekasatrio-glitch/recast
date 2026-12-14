"""Do not substitute partial T4 27B records for the final full-offload L4 panel."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from tools import p2_panel_report as panel
from tools.pair_data import input_hash


class PanelTests(TestCase):
    def setUp(self):
        self.aliases = (panel.SMALL,panel.LARGE)
        self.pair = ["A","B"]
        self.requests = dict(pairs=[self.pair],extraction={a:{a:{}} for a in self.aliases})
        self.models = [dict(settings=dict(blind=input_hash([self.requests]), prompt="fixed",bundle=alias),
                            identity=dict(alias=alias), results={input_hash(self.pair):{}},
                            extractions={alias:{}}, decoded={alias:None}) for alias in self.aliases]

    def test_only_bundle_may_differ(self):
        with patch.object(panel,"metrics",return_value="ok") as calculate:
            self.assertEqual(panel.combine(*self.models,self.requests),"ok")
            self.assertIs(calculate.call_args.args[0][panel.LARGE],self.models[1])
            for field in ("prompt","blind","server_sha256","seed"):
                models = deepcopy(self.models)
                models[1]["settings"][field] = "changed"
                self.assertRaises(ValueError,panel.combine,*models,self.requests)
            self.assertEqual(calculate.call_count,1)

    def test_missing_or_misrouted_replies_block_joint_score(self):
        for field in ("results","extractions","decoded"):
            for index in range(2):
                models = deepcopy(self.models)
                models[index][field] = {}
                self.assertRaises(ValueError,panel.combine,*models,self.requests)
        self.assertRaises(ValueError,panel.combine,*self.models[::-1],self.requests)

    def test_l4_cannot_claim_hybrid_model_as_full_offload(self):
        alias=panel.LARGE
        gpu=dict(name="NVIDIA L4",driver="test",total_mib=23034,free_mib=22000)
        identity=dict(alias=alias,gguf=panel.proof.sealion_manifest(alias),slots=4,layers=["63","63"],
                      template_sha256="a"*64,tokenizer_sha256="b"*64,gpu_loaded=dict(gpu,free_mib=1000),
                      flags=["--n-gpu-layers","99","--parallel","4","--ctx-size",str(panel.proof.CONTEXT*4)])
        model=dict(resumed=0,identity=identity,results={},extractions={},results_sha256=input_hash([{}]),
                   extractions_sha256=input_hash([{}]))
        self.assertEqual(panel.proof._model(alias,model,gpu,{},{}),{})
        identity["layers"]=["48","63"]
        self.assertRaises(ValueError,panel.proof._model,alias,model,gpu,{},{})
