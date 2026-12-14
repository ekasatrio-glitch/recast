"""Only invented text and stubbed judgements. No local router or weights needed."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from recast.llm import Cancelled, ModelError
from recast.pair_checks import assess_pair
from tools.pair_data import input_hash, jsonl, load
from tools.pair_export import publish
from tools.pilot_semantics import audit, screen

SOURCE = "Penulis menghimpun informasi tentang jumlah kunjungan."
CANDIDATE = "Penulis mengumpulkan data mengenai jumlah kunjungan."


def supported(premise, hypothesis):
    return {"verdict": "supported", "evidence": premise, "explanation": "Penulis dan objek pencatatan sama."}


class PilotScreenTests(unittest.TestCase):
    def test_one_way_or_invented_evidence_is_not_enough(self):
        yes = supported(SOURCE, CANDIDATE)
        back = supported(CANDIDATE, SOURCE)
        judge = Mock(side_effect=[yes, back])
        result = screen(SOURCE, CANDIDATE, judge)
        self.assertEqual(result["screen"], "supported")
        self.assertEqual(result["rule"], "review")
        self.assertEqual([c.args for c in judge.call_args_list], [(SOURCE, CANDIDATE), (CANDIDATE, SOURCE)])
        for invalid in (yes, dict(back, verdict="uncertain"), dict(back, verdict="changed"),
                        dict(back, evidence="data"), dict(back, evidence="kutipan palsu"),
                        dict(back, explanation=" "), dict(back, extra=True), ModelError("failed")):
            self.assertEqual(screen(SOURCE, CANDIDATE, Mock(side_effect=[yes, invalid]))["screen"], "review")
        with self.assertRaises(Cancelled):
            screen(SOURCE, CANDIDATE, Mock(side_effect=Cancelled("cancelled")))

    def test_rejection_copy_and_missing_text_are_never_promoted(self):
        judge = Mock(side_effect=supported)
        for text, status in ((SOURCE, "review"), ("", "incomplete"),
                             (CANDIDATE + " Ada 7 data.", "reject"), (CANDIDATE + " [1].", "reject")):
            self.assertEqual(screen(SOURCE, text, judge)["screen"], status)
        judge.assert_not_called()

    def test_optional_second_opinion_can_veto_a_rule_pass(self):
        source = "Petugas menyalin catatan pasien."
        draft = "Catatan pasien disalin oleh petugas."
        self.assertEqual(screen(source, draft, supported)["screen"], "accept")
        uncertain = lambda a, b: dict(supported(a, b), verdict="uncertain")
        self.assertEqual(screen(source, draft, uncertain)["screen"], "review")

    def test_swapping_comparands_with_a_long_common_prefix_needs_review(self):
        a = "Rerata waktu tunggu pasien klinik utara lebih lama daripada rerata waktu tunggu pasien klinik selatan."
        b = a.replace("utara", "*").replace("selatan", "utara").replace("*", "selatan")
        self.assertEqual(assess_pair(a, b).status, "review")
        self.assertEqual(assess_pair(b, a).status, "review")

    def test_reordered_observations_and_their_owners(self):
        a = "Rerata usia pada kelompok A 25 tahun. Rerata usia pada kelompok B 48 tahun."
        b = "Rerata usia pada kelompok B 48 tahun. Rerata usia pada kelompok A 25 tahun."
        self.assertEqual(assess_pair(a, b).reason, "independent_observations")
        self.assertNotEqual(assess_pair(a, b.replace("48", "25", 1)).status, "accept")
        self.assertNotEqual(assess_pair(a, b.replace("B", "A").replace("A 25", "B 25")).status, "accept")

    def test_audit_has_a_separate_private_output_and_blocks_legacy_labels(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            pairs = [dict(id=str(i), split="train" if i < 40 else "dev", original=SOURCE,
                          draft=CANDIDATE, pair_hash=str(i)) for i in range(50)]
            info = {"pairs_hash": input_hash(pairs), "provisional": True, "manifest_hash": "a"*64}
            model = Mock()
            model.medical_identity.return_value = {"weights_sha256": "b"*64}
            model.complete.return_value = {"H1": {"verdict": "supported", "evidence_id": "P1",
                                                  "explanation": "Penulis dan objek pencatatan sama."}}
            publish(directory, {"pilot-report.json": jsonl([info]), "pilot-pairs.jsonl": jsonl(pairs)})
            with self.assertRaises(ValueError):
                audit(directory, model=model)
            model.complete.assert_not_called()
            info["provisional"] = False
            publish(directory, {"pilot-report.json": jsonl([info])})
            self.assertEqual(audit(directory, model=model)["checks"], {"supported": 50})
            rows = load(directory / "pilot-semantic-private.jsonl")
            self.assertEqual(len(rows), 50)
            self.assertEqual([c["checks"][0]["evidence"] for c in rows[0]["checks"]], [SOURCE, CANDIDATE])
            self.assertFalse((directory / "pilot-score.json").exists())
            self.assertNotIn(SOURCE, (directory / "pilot-semantic.json").read_text())
