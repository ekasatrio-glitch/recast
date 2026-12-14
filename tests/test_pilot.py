"""Offline pilot workflow using only synthetic documents and review answers."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from recast.evaluation import words
from tests.test_manifest_scale import write_inventory
from tests.test_pilot_baseline import FakeBase
from tools import pilot
from tools.corpus_manifest import import_manifest
from tools.pair_data import index_rows, load, read_report, save


def report(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")


class PilotTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as tmp:
            plan, corpus, legacy = write_inventory(Path(tmp))
            cls.old_rows = [dict(r, words=len(words(r["original"]))) for r in load(legacy)]
            save(legacy, cls.old_rows)
            cls.rows, cls.manifest = import_manifest(plan, corpus, pilot=legacy)
        cls.old_report = {"documents": 50, "test_documents": 10, "seed_pilot": 4013}

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.old, self.source = self.root / "legacy", self.root / "verified"
        self.job, self.out = self.root / "pilot", self.root / "baseline"
        self.notes = self.root / "annotations.jsonl"
        for path, rows, info in ((self.old, self.old_rows, self.old_report),
                                 (self.source, self.rows, self.manifest)):
            save(path / "paragraphs.jsonl", rows)
            report(path / "split-report.json", info)
        model = patch.object(pilot, "LocalModel", side_effect=AssertionError("Unexpected model call"))
        model.start()
        self.addCleanup(model.stop)

    def cli(self, *args, expected=0):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            code = pilot.main(list(map(str, args)))
        self.assertEqual(code, expected, err.getvalue())
        for private in (str(self.root), self.rows[0]["id"], self.rows[0]["doc"], "Tim mencatat", "Petugas perpustakaan"):
            self.assertNotIn(private, out.getvalue() + err.getvalue())
        if not expected:
            return json.loads(out.getvalue())
        self.assertTrue(err.getvalue())

    def ballot(self, number, changes=None, *, reviewer=None):
        rows = load(self.job / f"pilot-review-{number}.jsonl")
        for r in rows:
            r.update(reviewer=reviewer or f"Kode {number}", section="Metode", role="Pengumpulan data",
                     meaning="intact", terminology="correct", needs_edit=r["draft"] != r["original"],
                     critical=False, approve=True, reason=f"Pembacaan {number} selesai.")
            r.update((changes or {}).get(r["id"], {}))
        path = self.root / f"answers-{number}.jsonl"
        save(path, rows[::-1])
        return path

    def blocked(self):
        with self.assertRaises(ValueError):
            pilot.baseline(self.source, self.job, self.out, sea_lion=True)
        self.assertFalse(self.out.exists())

    def test_provisional_inventory_guards(self):
        with self.assertRaises(ValueError):
            pilot.prepare(self.old, self.job)
        with self.assertRaises(ValueError):
            pilot.prepare(self.source, self.job, provisional=True)
        path = self.old / "split-report.json"
        for change in ({"documents": 49}, {"test_documents": 11}, {"seed_pilot": True}, {"pilot": True}):
            report(path, dict(self.old_report, **change))
            with self.subTest(change=change), self.assertRaises(ValueError):
                pilot.prepare(self.old, self.job, provisional=True)
        path.unlink()
        with self.assertRaises(ValueError):
            pilot.prepare(self.old, self.job, provisional=True)
        report(path, self.old_report)
        first, *rest = self.old_rows
        for change in ({"words": 0}, {"id": "p000000000000"}, {"original": "Teks diganti."},
                       {"doc": rest[0]["doc"]}, {"split": "dev"}):
            save(self.old / "paragraphs.jsonl", [dict(first, **change), *rest])
            with self.subTest(change=change), self.assertRaises(ValueError):
                pilot.prepare(self.old, self.job, provisional=True)
        self.assertFalse(self.job.exists())

    def test_cli_legacy_reviews_transfer_only_for_identical_pairs_and_b0_uses_approved_dev(self):
        old = self.cli("prepare", self.old, self.job, "--provisional")
        self.assertEqual(old["split"], {"train": 40, "test": 10})
        pairs = index_rows(load(self.job / "pilot-pairs.jsonl"))
        self.assertEqual(sum(p["draft"] == p["original"] for p in pairs.values()), 10)
        self.assertTrue(all(p["draft_origin"] == "synthetic" for p in pairs.values()))
        a, b = [load(self.job / f"pilot-review-{n}.jsonl") for n in (1, 2)]
        self.assertNotEqual([r["id"] for r in a], [r["id"] for r in b])
        for packet in (a, b):
            self.assertEqual(index_rows(packet).keys(), pairs.keys())
            self.assertTrue(all(not {"split", "doc", "group_id", "draft_kind", "filter"} & r.keys()
                                and r["approve"] is None for r in packet))
        veto = next(p["id"] for p in pairs.values() if p["split"] == "test")
        first, second = (self.ballot(n, {veto: {"approve": False}}) for n in (1, 2))
        provisional = self.cli("review", self.old, self.job, first, second)
        self.assertEqual(provisional["status"], "provisional_reviewed")
        self.assertFalse(provisional["eligible_for_baseline"])
        self.cli("baseline", self.old, self.job, "--out", self.out, expected=2)
        self.assertFalse(self.out.exists())

        verified = self.root / "new"
        new = self.cli("prepare", self.source, verified)
        self.assertEqual(new["split"], {"train": 40, "dev": 10})
        self.assertEqual({p["id"]: p["pair_hash"] for p in load(verified / "pilot-pairs.jsonl")},
                         {key: p["pair_hash"] for key, p in pairs.items()})
        self.cli("baseline", self.source, verified, "--out", self.out, expected=2)
        reviewed = self.cli("review", self.source, verified, first, second)
        self.assertEqual(reviewed["agreements"], 50)
        self.assertTrue(reviewed["eligible_for_baseline"])
        self.cli("baseline", self.old, verified, "--out", self.out, expected=2)
        run = self.cli("baseline", self.source, verified, "--out", self.out, "--seed", 19)
        self.assertEqual(run["b1_status"], "not_run")
        self.assertEqual(run["expected"], 9)
        actual = load(self.out / "baseline-private.jsonl")
        self.assertEqual({r["id"]: r["b0"] for r in actual},
                         {k: p["draft"] for k, p in pairs.items() if p["split"] == "test" and k != veto})
        self.assertEqual(read_report(self.out / "baseline-report.json")["seed"], 19)
        self.assertFalse(any((verified / name).exists() for name in ("train.jsonl", "dev.jsonl", "kunci.jsonl")))
        with self.assertRaises(ValueError):
            pilot.prepare(self.source, verified)

    def test_b1_requires_exact_sealion_file_and_hash_before_inference(self):
        pilot.prepare(self.source, self.job)
        pilot.review(self.source, self.job, self.ballot(1), self.ballot(2))
        pin = pilot.sealion_manifest()
        args = ("baseline", self.source, self.job, "--out", self.out, "--sea-lion")
        model = FakeBase()
        model.model = "recast-default"
        with patch.object(pilot, "LocalModel", return_value=model):
            for name, digest in (("other.gguf", pin["sha256"]), (pin["file"], None), (pin["file"], "a"*64)):
                with self.subTest(name=name, digest=digest):
                    model.generation_settings = Mock(return_value={"model": f"models/{name}"})
                    model.medical_identity = Mock(return_value={"weights_sha256": digest})
                    self.cli(*args, expected=2)
                    self.assertFalse(model.seen)
                    self.assertFalse(self.out.exists())

            model.generation_settings = Mock(return_value={"model": "models/" + pin["file"]})
            model.medical_identity = Mock(return_value={"weights_sha256": pin["sha256"]})
            result = self.cli(*args)
        self.assertTrue(result["simulation"])
        self.assertEqual(result["b1_status"], "complete")
        self.assertEqual(result["expected"], 10)
        self.assertTrue(model.seen)

    def test_two_independent_complete_reviews_with_immutable_text(self):
        pilot.prepare(self.source, self.job)
        first, second = self.ballot(1), self.ballot(2)
        valid = load(first)
        copy = next(r for r in valid if r["original"] == r["draft"])
        rest = [r for r in valid if r != copy]
        for change in ({"draft": "Lain."}, {"original": "Lain."}, {"author_text": "Lain."},
                       {"section_hint": "Lain"}, {"role_hint": "Lain"}, {"pair_hash": "x"},
                       {"packet": "2"}, {"extra": 1}, {"reviewer": "Kode lain"}, {"role": " "},
                       {"reason": ""}, {"section": "a\nb"}, {"approve": 1}, {"needs_edit": True},
                       {"meaning": "changed"}, {"terminology": "review"}, {"approve": False, "critical": True}):
            save(first, [dict(copy, **change), *rest])
            with self.subTest(change=change), self.assertRaises(ValueError):
                pilot.review(self.source, self.job, first, second)
        for rows in (rest, [copy, *valid], [dict(copy, id="unknown"), *rest]):
            save(first, rows)
            with self.assertRaises(ValueError):
                pilot.review(self.source, self.job, first, second)
        with self.assertRaises(ValueError):
            pilot.review(self.source, self.job, self.ballot(1, reviewer=" KODE   2 "), second)
        self.assertFalse((self.job / "pilot-score.json").exists())

    def test_new_dispute_invalidates_previous_decisions_until_independent_adjudication(self):
        pilot.prepare(self.source, self.job)
        first, second = self.ballot(1), self.ballot(2)
        ready = pilot.review(self.source, self.job, first, second)
        self.assertTrue(ready["eligible_for_baseline"])
        key, other = (r["id"] for r in self.rows[:2])
        second = self.ballot(2, {key: {"role": "Tujuan"}, other: {"section": " metode  "}})
        pending = pilot.review(self.source, self.job, first, second)
        self.assertEqual(pending["status"], "needs_adjudication")
        self.assertFalse(pending["eligible_for_baseline"])
        self.assertEqual(load(self.job / "pilot-decisions.jsonl"), [])
        self.assertEqual([r["id"] for r in load(self.job / "pilot-review-3.jsonl")], [key])
        self.blocked()
        for code in ("kode 1", "Kode 2"):
            with self.assertRaises(ValueError):
                pilot.review(self.source, self.job, first, second, adjudication=self.ballot(3, reviewer=code))
        third = self.ballot(3, {key: {"role": "Tujuan", "approve": False}})
        final = pilot.review(self.source, self.job, first, second, adjudication=third)
        self.assertEqual(len(final["reviews"]), 3)
        self.assertEqual(final["by_role"]["tujuan"]["eligible"], 0)
        self.assertTrue(final["eligible_for_baseline"])

    def test_minima_are_inclusive_and_a_changed_approval_flag_cannot_bypass_them(self):
        pilot.prepare(self.source, self.job)
        for train, dev, ready in ((29, 10, False), (40, 7, False), (30, 8, True)):
            with self.subTest(train=train, dev=dev):
                votes = {}
                for split, limit in (("train", train), ("dev", dev)):
                    part = [r for r in self.rows if r["split"] == split]
                    votes.update({r["id"]: {"approve": False} for r in part[limit:]})
                result = pilot.review(self.source, self.job, self.ballot(1, votes), self.ballot(2, votes))
                self.assertEqual(result["eligible_for_baseline"], ready)
                self.assertEqual(result["by_split"]["train"]["eligible"], train)
                self.assertEqual(result["by_split"]["dev"]["eligible"], dev)
                if not ready:
                    self.blocked()
                    report(self.job / "pilot-score.json", dict(result, eligible_for_baseline=True))
                    self.blocked()
        self.assertEqual(pilot.baseline(self.source, self.job, self.out)["expected"], 8)

    def test_critical_automatic_pass_still_vetoes_baseline_after_adjudication(self):
        row = self.rows[0]
        save(self.notes, [{"id": row["id"], "doc": row["doc"],
                           "draft": row["original"].replace(" saat ", " pada saat ")}])
        pilot.prepare(self.source, self.job, annotations=self.notes)
        first = self.ballot(1, {row["id"]: {"critical": True, "approve": False, "meaning": "changed"}})
        second = self.ballot(2)
        pilot.review(self.source, self.job, first, second)
        result = pilot.review(self.source, self.job, first, second, adjudication=self.ballot(3))
        self.assertEqual(result["critical_auto"], 1)
        self.assertFalse(result["eligible_for_baseline"])
        self.blocked()
        report(self.job / "pilot-score.json", dict(result, eligible_for_baseline=True))
        self.blocked()

    def test_real_drafts_and_approved_editorial_changes_keep_provenance(self):
        src = self.rows[0]
        key, text = src["id"], src["original"]
        base = {"id": key, "doc": src["doc"]}
        edited = dict(base, editor_target=text.replace(" saat ", " ketika "), editor_reason="Pilihan kata.",
                      editor_approved=True, section="Metode", role="Pengukuran")
        for bad in (dict(base, editor_approved=True), dict(edited, editor_approved=1),
                    dict(edited, editor_approved=False), dict(edited, editor_reason=" "),
                    dict(edited, editor_target=text), dict(base, doc="wrong"), dict(base, id="unknown"),
                    dict(base, draft="Terpotong…"), dict(base, draft="A.\n\nB."), dict(base, original="Baru.")):
            save(self.notes, [bad])
            with self.subTest(fields=bad.keys()), self.assertRaises(ValueError):
                pilot.prepare(self.source, self.job, annotations=self.notes)
        draft = text.replace(" saat ", " pada saat ")
        save(self.notes, [dict(edited, draft=draft)])
        self.cli("prepare", self.source, self.job, "--annotations", self.notes)
        pair = index_rows(load(self.job / "pilot-pairs.jsonl"))[key]
        self.assertEqual((pair["draft"], pair["draft_origin"]), (draft, "real"))
        self.assertEqual((pair["author_text"], pair["original"]), (text, edited["editor_target"]))
        self.assertEqual((pair["target_origin"], pair["editor_reason"]), ("editor", edited["editor_reason"]))
        self.assertEqual((pair["section_hint"], pair["role_hint"]), ("Metode", "Pengukuran"))
        first, second = self.ballot(1), self.ballot(2)
        result = pilot.review(self.source, self.job, first, second)
        self.assertEqual(result["by_target"]["editor"]["total"], 1)
        self.assertEqual(result["by_draft"]["real"]["total"], 1)
        save(self.notes, [dict(edited, draft=draft, editor_reason="Alasan berbeda.")])
        other = self.root / "revision"
        pilot.prepare(self.source, other, annotations=self.notes)
        with self.assertRaises(ValueError):
            pilot.review(self.source, other, first, second)

    def test_human_approval_cannot_override_changed_numbers_or_cross_split_overlap(self):
        one, two = self.rows[:2]
        dev = next(r for r in self.rows if r["split"] == "dev")
        changed = one["original"] + " Ada 987 pengamatan."
        copied = " ".join(dev["original"].split()[11:26])
        save(self.notes, [
            {"id": one["id"], "doc": one["doc"], "draft": changed, "editor_target": changed,
             "editor_approved": True, "editor_reason": "Pengamatan tambahan."},
            {"id": two["id"], "doc": two["doc"], "draft": two["original"] + " " + copied + "."},
        ])
        pilot.prepare(self.source, self.job, annotations=self.notes)
        pilot.review(self.source, self.job, self.ballot(1), self.ballot(2))
        decisions = index_rows(load(self.job / "pilot-decisions.jsonl"))
        self.assertEqual(decisions[one["id"]]["filter"], "reject")
        self.assertFalse(decisions[one["id"]]["eligible"])
        self.assertTrue(decisions[two["id"]]["overlap"])
        self.assertFalse(decisions[two["id"]]["eligible"])
        self.assertTrue(decisions[dev["id"]]["eligible"])

    def test_baseline_refuses_stale_inventory_pairs_and_decisions(self):
        pilot.prepare(self.source, self.job)
        first, second = self.ballot(1), self.ballot(2)
        pilot.review(self.source, self.job, first, second)
        for path in (self.source / "paragraphs.jsonl", self.job / "pilot-pairs.jsonl",
                     self.job / "pilot-decisions.jsonl"):
            with self.subTest(path=path.name):
                original = path.read_bytes()
                rows = load(path)
                rows[0]["original"] += " Perubahan."
                save(path, rows)
                self.blocked()
                if path.name != "pilot-decisions.jsonl":
                    with self.assertRaises(ValueError):
                        pilot.review(self.source, self.job, first, second)
                path.write_bytes(original)
