"""Synthetic scope and attachment checks for reordered Indonesian claims."""

import unittest

from recast.indonesian_units import independent_units
from recast.pair_checks import _screen


def check(a, b):
    return a == b or _screen(a, b, lambda status, reason: status) == "accept"


class IndependentUnits(unittest.TestCase):
    def test_movable_complete_claims(self):
        for first, second in [
            ("Pada kelompok A, rerata usia adalah 41 tahun, sedangkan pada kelompok B, rerata usia 36 tahun.",
             "Rerata usia pada kelompok B sebesar 36 tahun. Rata-rata usia pada kelompok A 41 tahun."),
            ("Tari dkk. [3] melaporkan 7 kasus. Agus dkk. [9] melaporkan 5 kasus.",
             "Agus dkk. [9] melaporkan 5 kasus, sedangkan Tari dkk. [3] melaporkan 7 kasus."),
            ("Sensitivitas instrumen 81,2%. Spesifisitas 95%. Median usia 56 tahun.",
             "Median usia 56 tahun. Sensitivitas instrumen sebesar 81.2 %. Spesifisitas 95%."),
            ("Lina mencatat 12 kejadian dan Budi mencatat 15 kejadian.",
             "Budi mencatat 15 kejadian. Lina mencatat 12 kejadian."),
        ]:
            with self.subTest(first=first):
                self.assertTrue(independent_units(first, second, check))
                self.assertTrue(independent_units(second, first, check))

    def test_whole_claims_only(self):
        a = "Rerata usia pada kelompok A 41 tahun."
        b = "Rerata usia pada kelompok B 36 tahun."
        for first, second in [
            (a, a), (a + " " + b, a + " " + b), (a + " " + b, b), (a + " " + b, b + " " + b),
            (a + " " + b + " " + a, b + " " + a + " " + a),
            (a + " " + b, b.replace("36", "41") + " " + a.replace("41", "36")),
            (a + " " + b, b.replace("tahun", "bulan") + " " + a),
            ("Nina [2] melaporkan nyeri. Rian [4] melaporkan demam.",
             "Rian [2] melaporkan demam. Nina [4] melaporkan nyeri."),
            ("Lina mencatat 9 kejadian. Budi mencatat 7 kejadian.",
             "Budi mencatat 9 kejadian. Lina mencatat 7 kejadian."),
            ("Lina mencatat 9 kejadian. Budi mencatat 7 kejadian.",
             "Budi mencatat 7 kejadian. Lina mencatat 9 kejadian baru."),
        ]:
            with self.subTest(second=second):
                self.assertFalse(independent_units(first, second, lambda *_: True))

    def test_abstain_on_dependencies_and_scope(self):
        a = "Kelompok C mencatat 3 kasus."
        for b in [
            "Kelompok tersebut mencatat 7 kasus.", "Mereka mencatat 2 kasus.",
            "Jika diperlukan, kelompok D menerima 5 berkas.", "Akibatnya kelompok D mencatat 7 kasus.",
            "Sebelum penilaian, kelompok D mencatat 7 kasus.", "Kelompok D tidak menerima 3 berkas.",
            "Kelompok D mencatat 3 kasus lebih banyak.", "Kelompok D menerima ≥ 5 berkas.",
            "4 mengalami batuk.", "Kelompok C mencatat 2 kasus.", "Mencatat 7 kasus.", "Kelompok D menerima 3 berkas dan mencatat 2 kasus.",
            "Pada kelompok D, 7 kasus.", "Kelompok D mencatat 3 kasus [4] dan 2 kasus [6].",
        ]:
            with self.subTest(other=b):
                self.assertFalse(independent_units(a + " " + b, b + " " + a, check))

    def test_unclear_citation_scope(self):
        first = "Rerata usia 19 tahun dan median berat 54 kg [3]."
        second = "Median berat 54 kg [3]. Rerata usia 19 tahun."
        self.assertFalse(independent_units(first, second, check))

    def test_caller_has_veto(self):
        self.assertFalse(independent_units("Median usia 20 tahun. Median berat 40 kg.",
                                           "Median berat 40 kg. Median usia 20 tahun.",
                                           lambda *_: False))
