"""Synthetic split leakage checks. No files or model calls."""

import unittest
from unittest.mock import patch

from tools import corpus_overlap as overlap


def row(key, split, text):
    return {"id": key, "split": split, "original": text}


def conflict(key, other, reason):
    return {"id": key, "other_id": other, "reason": reason}


class OverlapTests(unittest.TestCase):
    def test_exact_on_both_sides_and_crosswise_with_unicode_normalization(self):
        for left in ("original", "ai"):
            for right in ("original", "ai"):
                with self.subTest(left=left, right=right):
                    rows = [row("a", "train", "Acuan pertama."), row("b", "dev", "Acuan kedua.")]
                    drafts = {"a": {"ai": "Draf pertama."}, "b": {"ai": "Draf kedua."}}
                    for source, side, text in zip(rows, (left, right), ("Privát １２", " PRIVA\u0301T\t12  ")):
                        target = source if side == "original" else drafts[source["id"]]
                        target[side] = text
                    self.assertEqual(overlap.find_conflicts(rows, drafts), [conflict("a", "b", "exact")])

    def test_priority_deduplication_and_order_independence(self):
        text = " ".join(f"kata{i}" for i in range(25))
        rows = [row("c", "test", text), row("a", "train", text), row("b", "dev", text)]
        drafts = {r["id"]: {"ai": text + " tambahan"} for r in rows}
        expected = [conflict("a", "c", "exact"), conflict("b", "c", "exact"), conflict("a", "b", "exact")]
        self.assertEqual(overlap.find_conflicts(rows, drafts), expected)
        self.assertEqual(overlap.find_conflicts(rows[::-1], drafts), expected)
        self.assertEqual(overlap.find_conflicts([dict(r, split="train") for r in rows], drafts), [])

    def test_shared_twelve_token_span_inside_otherwise_distinct_paragraphs(self):
        shared = "kami mencatat data pada 20 pasien yang telah menjalani pemeriksaan hari pertama"
        rows = [row("a", "dev", "Riwayat singkat."), row("z", "test", "Pada tahap awal " + shared + ".")]
        drafts = {"a": {"ai": "Selanjutnya " + shared.replace("pasien", "pasien,") + " dalam kelompok ini."}}
        self.assertEqual(overlap.find_conflicts(rows, drafts), [conflict("a", "z", "span12")])
        rows[1]["original"] = rows[1]["original"].replace("20", "30")
        self.assertEqual(overlap.find_conflicts(rows, drafts), [])

    def test_near_edit_threshold_and_numeric_precision(self):
        base = "satu dua tiga empat lima enam tujuh delapan sembilan sepuluh"
        rows = [row("t", "train", base), row("v", "dev", "Keterangan berbeda.")]
        for text in (base.replace("lima", "limaA"), base.replace("lima", "kata lima"), base + "!"):
            drafts = {"v": {"ai": text}}
            self.assertEqual(overlap.find_conflicts(rows, drafts), [conflict("t", "v", "near")])
        drafts = {"v": {"ai": base.replace("lima enam", "kata lain")}}
        self.assertEqual(overlap.find_conflicts(rows, drafts), [])
        values = "Data 15 dari 30 orang dengan median 1,5 mg selama 20 hari."
        other = values.replace("15", "19").replace("1,5", "1,8").replace("20", "22")
        self.assertEqual(overlap.find_conflicts([row("x", "train", values), row("y", "test", other)], {}), [])

    def test_heldout_only_detects_cross_boundary_conflicts_including_reused_ids(self):
        rows = [row("a", "train", "Contoh sama."), row("b", "dev", "Contoh sama.")]
        test = [row("a", "test", "Contoh lain."), row("z", "test", "Contoh lain.")]
        drafts = {"b": {"ai": "Teks privat tidak boleh bocor."}}
        key = {"z": {"ai": "teks privat tidak boleh bocor."}}
        result = overlap.compare_heldout(rows, drafts, test, key)
        self.assertEqual(result, [conflict("a", "a", "exact"), conflict("b", "z", "exact")])
        self.assertEqual(overlap.compare_heldout(rows, drafts, [], {}), [])

    def test_invalid_or_duplicate_input_fails_without_disclosing_text(self):
        source = row("p", "train", "privat")
        test = row("q", "test", "privat")
        for args in [([source, source], {}, [test], {}), ([source], {}, [test, test], {}),
                     ([test], {}, [test], {}), ([source], {}, [source], {})]:
            with self.assertRaises(ValueError) as caught:
                overlap.compare_heldout(*args)
            self.assertNotIn("privat", str(caught.exception))
        with self.assertRaises(ValueError):
            overlap.find_conflicts([source, dict(source, split="dev")], {})

    def test_large_disjoint_corpus_uses_candidate_index(self):
        rows = [row(str(i), "train" if i < 1500 else "test",
                    " ".join(f"var{i}kata{j}" for j in range(20))) for i in range(2000)]
        drafts = {"0": {"ai": rows[-1]["original"].replace("kata10", "lain")}}
        with patch.object(overlap, "_near", wraps=overlap._near) as verify:
            self.assertEqual(overlap.find_conflicts(rows, drafts), [conflict("0", "1999", "near")])
            self.assertLess(verify.call_count, 10)
