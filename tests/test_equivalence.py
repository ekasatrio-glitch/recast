"""Offline tests for constrained evidence-based review, including untrustworthy votes."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from recast.equivalence import confirm_wording
from recast.llm import ModelError, RouterError
from recast.pair_checks import assess_pair
from recast.pipeline import Pipeline
from recast.storage import Store
from tools import lora_data
from tools.pair_data import prepare_pairs
from .test_medical import MedicalModel

SOURCE = "Peneliti menghimpun data dari rekam medis."
REWRITE = "Peneliti mengumpulkan data dari rekam medis."


class Reviewer(MedicalModel):
    def __init__(self, mutate=None, **options):
        super().__init__(lambda _: REWRITE, **options)
        self.mutate = mutate
        self.history = []

    def medical_identity(self):
        return {"model": self.model, "model_role": "base", "training_version": None, "weights_sha256": "a"*64}

    def complete(self, system, data, schema, stage, **kwargs):
        if stage != "equivalence":
            return super().complete(system, data, schema, stage, **kwargs)
        self.calls.append({"stage": stage})
        self.history.append(data)
        checks = [{"id": target["id"], "verdict": "supported", "evidence": [data["premise"]],
                   "explanation": "Pelaku, kegiatan dan sumber data sama."} for target in data["hypotheses"]]
        if self.mutate and len(self.history) == 2:
            self.mutate(checks)
        return {"checks": checks}


class EquivalenceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.rows = [{"id": "p", "doc": "d", "original": SOURCE, "split": "train"}]
        self.drafts = [{"id": "p", "style": "formal", "ai": REWRITE}]

    def test_two_way_evidence_for_contextual_lexical_changes(self):
        for source, draft in [
            (SOURCE, REWRITE),
            ("Seluruh data disajikan dalam tabel.", "Seluruh data ditampilkan dalam tabel."),
            ("Kajian ini mengevaluasi nyeri.", "Penelitian ini mengevaluasi nyeri."),
            ("Peneliti menyajikan hasil analisis dalam sebuah tabel.",
             "Hasil analisis ditampilkan dalam tabel oleh peneliti."),
            ("Pencatatan jumlah kunjungan dilakukan oleh dua peneliti.",
             "Dua peneliti mendokumentasikan jumlah kunjungan."),
        ]:
            self.assertEqual(assess_pair(source, draft).status, "review")
            model = Reviewer()
            self.assertTrue(confirm_wording(model, source, draft))
            self.assertEqual([c["premise"] for c in model.history], [source, draft])
            self.assertEqual([c["hypotheses"][0]["text"] for c in model.history], [draft, source])

    def test_blind_yes_cannot_override_anchors_copies_or_unexplained_clinical_changes(self):
        model = Reviewer()
        for src, out in [
            (SOURCE, SOURCE), (SOURCE, ""), (SOURCE, REWRITE + "…"),
            (SOURCE, REWRITE.replace("rekam medis", "wawancara")),
            (SOURCE, REWRITE.replace("Peneliti", "Pasien")),
            (SOURCE, REWRITE.replace("mengumpulkan", "tidak mengumpulkan")),
            (SOURCE, REWRITE.replace("mengumpulkan", "mungkin mengumpulkan")),
            (SOURCE + " Data pasien sepsis.", REWRITE + " Data pasien pneumonia."),
            (SOURCE.replace("data", "10 data"), REWRITE.replace("data", "11 data")),
            (SOURCE.replace("data", "data kelompok A"), REWRITE.replace("data", "data kelompok B")),
            (SOURCE.replace(".", " [5]."), REWRITE.replace(".", " [6].")),
            (SOURCE.replace("data", "data sebelum terapi"), REWRITE.replace("data", "data setelah terapi")),
            ("Dokter menghimpun data dari peneliti.", "Peneliti mengumpulkan data dari dokter."),
            ("Pencatatan jumlah kunjungan dilakukan oleh dua peneliti.",
             "Dua perawat mendokumentasikan jumlah kunjungan."),
            ("Kadar albumin disajikan dalam mg/L.", "Kadar albumin ditampilkan dalam mg/dL."),
            ("Dosis 1 mg disajikan dalam tabel.", "Dosis 1 g ditampilkan dalam tabel."),
            ("Jadwal pemberian ampisilin disajikan dalam tabel.", "Jadwal pemberian amoksisilin ditampilkan dalam tabel."),
        ]:
            with self.subTest(src=src, out=out):
                self.assertFalse(confirm_wording(model, src, out))
        self.assertFalse(model.calls)

    def test_incomplete_or_unanchored_reverse_evidence_never_passes(self):
        def interrupted(checks):
            raise ModelError("raw server fragment")
        for change in [lambda cs: cs[0].update(verdict="uncertain"),
                       lambda cs: cs[0].update(verdict="changed"),
                       lambda cs: cs[0].update(evidence=["Kutipan tidak ada."]),
                       lambda cs: cs[0].update(evidence=[]),
                       lambda cs: cs[0].update(explanation=""),
                       lambda cs: cs[0].update(id="99"),
                       lambda cs: cs.pop(), interrupted]:
            model = Reviewer(change)
            self.assertFalse(confirm_wording(model, SOURCE + " Data dicatat.", REWRITE + " Data dicatat."))
            self.assertEqual(len(model.history), 2)

    def test_medical_path_still_requires_normal_claim_verification(self):
        store = Store(self.root / "jobs")
        for flagged in (False, True):
            job = store.create("draft.txt", SOURCE.encode(), mode="medical")
            model = Reviewer(findings=flagged)
            run = Pipeline(store, job["id"], model).rewrite(repairs=0)
            self.assertEqual([c["stage"] for c in model.calls], ["medical", "equivalence", "equivalence", "verify"])
            self.assertEqual(store.public(job["id"])["output_text"], SOURCE if flagged else REWRITE)
            self.assertEqual(list(run["report"]["edit_basis"].values()), [] if flagged else ["bidirectional_evidence"])

    def test_training_decision_is_explicit_optional_and_never_overrides_review_or_split(self):
        _, report = prepare_pairs(self.rows, self.drafts, "system")
        self.assertFalse(report["ready"])
        review = {"id": "p", "pair_hash": report["decisions"]["p"]["pair_hash"], "decision": "reject"}
        model = Reviewer()
        for options in ({"reviews": [review]}, {"heldout": [{"id": "p", "reason": "near"}]}):
            _, result = prepare_pairs(self.rows, self.drafts, "system", semantic_model=model, **options)
            self.assertFalse(result["ready"])
        _, test = prepare_pairs([dict(self.rows[0], split="test")], self.drafts, "system", semantic_model=model)
        self.assertFalse(test["ready"])
        self.assertFalse(model.calls)
        _, report = prepare_pairs(self.rows, self.drafts, "system", semantic_model=model)
        self.assertTrue(report["ready"])
        self.assertEqual(report["decisions"]["p"]["reason"], "bidirectional_evidence")
        self.assertEqual(report["decisions"]["p"]["auto_reason"], "terms_changed")
        self.assertNotIn("rekam medis", json.dumps(report))

    def test_cli_unavailable_router_preserves_export_without_showing_model_error(self):
        lora_data.save(self.root / "paragraphs.jsonl", self.rows)
        lora_data.save(self.root / "ai.jsonl", self.drafts)
        args = ["build", str(self.root), "--semantic-model", "recast-default"]
        def unavailable(checks):
            raise RouterError("private server response")
        console = io.StringIO()
        with redirect_stdout(console), redirect_stderr(console):
            with patch("recast.llm.LocalModel", return_value=Reviewer()):
                self.assertEqual(lora_data.main(args), 0)
            exported = self.root / "train.jsonl"
            old = exported.read_bytes()
            meta = json.loads((self.root / "build-report.json").read_text())
            self.assertEqual(meta["semantic_model"]["model"], "recast-default")
            with patch("recast.llm.LocalModel", return_value=Reviewer(unavailable)):
                self.assertEqual(lora_data.main(args), 1)
            self.assertEqual(old, exported.read_bytes())
        self.assertNotIn("private", console.getvalue())
