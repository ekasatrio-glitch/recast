from copy import deepcopy
import unittest

from recast.medical_review import review_document


def paragraph(n, source, output=None, section="Hasil"):
    return {"id": f"b{n:05d}", "source": source, "output": source if output is None else output,
            "section": section}


class DocumentReviewTests(unittest.TestCase):
    def test_existing_abbreviation_conflict_across_sections_is_a_located_warning(self):
        rows = [paragraph(2, "Acute kidney injury (AKI) dinilai pada awal studi.", section="Metode"),
                paragraph(5, "AKI (angka kematian ibu) dilaporkan terpisah.")]
        before = deepcopy(rows)
        findings = review_document(rows, {})
        self.assertEqual(rows, before)
        self.assertEqual(len(findings), 1)
        f = findings[0]
        self.assertEqual((f["block_id"], f["related_block_id"]), ("b00005", "b00002"))
        self.assertEqual((f["type"], f["severity"]), ("abbreviation_conflict", "warning"))
        self.assertIn("AKI", f["explanation"])
        self.assertIn(f["source_excerpt"], rows[1]["source"])
        self.assertIn(f["output_excerpt"], rows[1]["output"])

    def test_repeated_definitions_and_bare_abbreviations_do_not_require_expansion(self):
        rows = [paragraph(1, "Kami menilai *acute kidney injury* (AKI) saat masuk."),
                paragraph(3, "AKI (Acute Kidney Injury) juga dicatat saat kontrol."),
                paragraph(4, "Median lama rawat di ICU adalah 7 hari (IQR 4–10).")]
        self.assertEqual(review_document(rows, {"AKI": "acute kidney injury"}), [])

    def test_new_definition_conflict_identifies_rewritten_block(self):
        rows = [paragraph(1, "Cedera ginjal akut (CGA) merupakan luaran penelitian."),
                paragraph(4, "CGA dilaporkan terpisah.", "Cedera ginjal awal (CGA) dilaporkan terpisah.")]
        finding, = review_document(rows, {})
        self.assertEqual((finding["block_id"], finding["severity"]), ("b00004", "error"))
        self.assertEqual(finding["related_block_id"], "b00001")

    def test_a_defined_term_is_not_replaced_with_another_acronym_later(self):
        rows = [paragraph(2, "Cedera ginjal akut (CGA) dicatat.", section="Metode"),
                paragraph(3, "Dua pasien mengalami CGA.", "Dua pasien mengalami CGK.")]
        self.assertTrue(any(f["type"] == "abbreviation_conflict" and f["severity"] == "error"
                            for f in review_document(rows, {})))

    def test_glossary_disagreement_is_an_error_only_when_new(self):
        text = "Acute kidney injury (AKI) dicatat sejak awal."
        changed = "Acute kidney impairment (AKI) dicatat sejak awal."
        for mapping in ({"AKI": "acute kidney injury"}, {"acute kidney injury": "AKI"}):
            for source, expected in ((text, "error"), (changed, "warning")):
                findings = review_document([paragraph(3, source, changed)], mapping)
                self.assertEqual([f["severity"] for f in findings if f["type"] == "glossary_conflict"], [expected])

    def test_glossary_only_uses_explicit_whole_terms(self):
        mapping = {"AKI": "acute kidney injury", "lama rawat": "durasi rawat"}
        rows = [paragraph(1, "Lama rawat dilaporkan.", "Durasi rawat dilaporkan."),
                paragraph(2, "Kaki kiri diperiksa.", "Tim memeriksa kaki kiri.")]
        self.assertEqual(review_document(rows, mapping), [])
        finding, = review_document([paragraph(3, "AKI dicatat.", "Gangguan ginjal dicatat.")], mapping)
        self.assertEqual((finding["type"], finding["severity"]), ("glossary_conflict", "error"))

    def test_ambiguous_group_in_draft_is_not_silently_resolved(self):
        prior = paragraph(1, "Kelompok A dan B menjalani evaluasi.")
        unclear = "Kelompok ini diperiksa kembali."
        f, = review_document([prior, paragraph(3, unclear)], {})
        self.assertEqual((f["type"], f["severity"]), ("group_reference", "warning"))
        self.assertEqual(f["related_block_id"], prior["id"])
        findings = review_document([prior, paragraph(3, unclear, "Kelompok A diperiksa kembali.")], {})
        self.assertTrue(any(f["type"] == "group_focus" and f["severity"] == "error" for f in findings))

    def test_new_ambiguous_reference_and_broadened_population_are_errors(self):
        prior = paragraph(1, "Peneliti membandingkan kelompok intervensi dan kelompok kontrol.")
        for output, kind in (("Kelompok ini diperiksa.", "group_reference"), ("Seluruh pasien diperiksa.", "group_focus")):
            rows = [prior, paragraph(2, "Kelompok kontrol diperiksa.", output)]
            self.assertTrue(any(f["type"] == kind and f["severity"] == "error" for f in review_document(rows, {})))

    def test_valid_reference_uses_context_in_same_section_only(self):
        prior = paragraph(1, "Kelompok kontrol diminta kembali.")
        same = paragraph(2, "Kelompok ini diperiksa keesokan harinya.")
        self.assertEqual(review_document([prior, same], {}), [])
        self.assertEqual(review_document([prior, dict(same, output="Kelompok kontrol diperiksa keesokan harinya.")], {}), [])
        for rows in ([same], [prior, dict(same, section="Pembahasan")]):
            f, = review_document(rows, {})
            self.assertEqual((f["type"], f["severity"]), ("group_reference", "warning"))
            self.assertNotIn("related_block_id", f)

    def test_lost_antecedent_flags_previous_block_not_unchanged_sentence(self):
        rows = [paragraph(1, "Sebanyak 20 peserta hadir.", "Pertemuan berlangsung kemarin."),
                paragraph(2, "Mereka mengisi formulir.")]
        f, = review_document(rows, {})
        self.assertEqual((f["block_id"], f["related_block_id"], f["severity"]), ("b00001", "b00002", "error"))

    def test_unresolved_draft_reference_never_blames_an_unchanged_block(self):
        rows = [paragraph(1, "Kelompok A dan B hadir.", "Kegiatan dilakukan kemarin."),
                paragraph(2, "Temuan ini dilaporkan pada kelompok tersebut.")]
        findings = review_document(rows, {})
        self.assertTrue(any(f["block_id"] == "b00002" and f["severity"] == "warning" for f in findings))
        self.assertFalse(any(f["block_id"] == "b00002" and f["severity"] == "error" for f in findings))

    def test_opening_reference_to_missing_prior_claim(self):
        claim = "Temuan ini masih memerlukan konfirmasi."
        for source, severity in ((claim, "warning"), ("Konfirmasi masih diperlukan.", "error")):
            finding, = review_document([paragraph(2, source, claim)], {})
            self.assertEqual(finding["severity"], severity)

    def test_unambiguous_single_group_and_explicit_long_form_are_allowed(self):
        rows = [paragraph(1, "Cedera ginjal akut (CGA) dipantau pada 1 kelompok."),
                paragraph(2, "Pasien kelompok ini mengalami CGA.", "Pasien kelompok ini mengalami cedera ginjal akut.")]
        self.assertEqual(review_document(rows, {}), [])

    def test_new_and_dropped_transitions_and_direction_of_time(self):
        prior = paragraph(1, "Data awal tersedia.")
        claim = "Pengukuran diulang."
        for source, output in ((claim, "Oleh karena itu, pengukuran diulang."),
                               ("Namun, pengukuran diulang.", claim),
                               ("Setelah itu, pengukuran diulang.", "Sebelumnya, pengukuran diulang.")):
            with self.subTest(source=source):
                f, = review_document([prior, paragraph(3, source, output)], {})
                self.assertEqual((f["type"], f["severity"], f["related_block_id"]), ("transition", "error", prior["id"]))
        equivalent = paragraph(3, "Namun, pengukuran diulang.", "Akan tetapi, pengukuran diulang.")
        self.assertEqual(review_document([prior, equivalent], {}), [])
        f, = review_document([prior, paragraph(4, claim, "Selain itu, pengukuran diulang.")], {})
        self.assertEqual(f["severity"], "warning")
