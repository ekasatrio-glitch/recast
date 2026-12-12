from pathlib import Path
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from recast.cli import main
from recast.documents import DOCUMENT_SEPARATOR, DocumentError, build_corpus
from recast.pipeline import samples
from .helpers import docx_bytes

LONG = "Kalimat ini cukup panjang untuk dianggap sebagai prosa yang mewakili gaya menulis penulis. "


class CorpusTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
        return path

    def test_folder_is_combined_recursively_with_document_boundaries(self):
        self.write("gaya/tugas1.txt", "Tugas satu. " + LONG * 3)
        self.write("gaya/artikel/artikel.md", "Artikel dua. " + LONG * 3)
        self.write("gaya/tesis.docx", docx_bytes(["Tesis tiga. " + LONG * 3]))
        self.write("gaya/.tersembunyi.txt", "Jangan dipakai.")
        self.write("gaya/catatan.xlsx", "tidak didukung")
        corpus = build_corpus([self.root / "gaya"])
        self.assertEqual(sorted(corpus.used), ["artikel.md", "tesis.docx", "tugas1.txt"])
        self.assertEqual(corpus.text.count(DOCUMENT_SEPARATOR), 2)
        self.assertNotIn("Jangan dipakai", corpus.text)

    def test_unreadable_files_are_skipped_and_reported(self):
        self.write("gaya/baik.txt", LONG * 3)
        self.write("gaya/rusak.docx", b"bukan zip")
        corpus = build_corpus([self.root / "gaya"])
        self.assertEqual(corpus.used, ["baik.txt"])
        self.assertEqual(corpus.skipped[0][0], "rusak.docx")

    def test_empty_folder_is_an_error(self):
        (self.root / "kosong").mkdir()
        with self.assertRaises(DocumentError):
            build_corpus([self.root / "kosong"])

    def test_samples_draw_from_every_document(self):
        documents = [(f"Dokumen{i} " + LONG) * 20 for i in range(5)]
        documents[0] = "\n\n".join(f"Tesis paragraf {j}. " + LONG * 5 for j in range(60))
        chosen = samples(DOCUMENT_SEPARATOR.join(documents), 8)
        self.assertEqual(len(chosen), 8)
        for i in range(1, 5):
            self.assertTrue(any(f"Dokumen{i} " in piece for piece in chosen), i)

    def test_samples_skip_headings_and_bibliography(self):
        text = "\n\n".join(["BAB I PENDAHULUAN", LONG * 2, "1. Singer M, Deutschman CS, et al. The Third International Consensus Definitions for Sepsis. JAMA. 2016;315(8):801-10. doi:10.1001/jama.2016.0287", LONG * 2])
        chosen = samples(text, 8)
        self.assertEqual(len(chosen), 2)
        self.assertFalse(any("BAB I" in piece or "doi" in piece for piece in chosen))

    def test_cli_corpus_and_rewrite_accept_folders(self):
        self.write("gaya/a.txt", LONG * 3)
        self.write("gaya/b.txt", LONG * 4)
        output = self.root / "gabungan.txt"
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(["corpus", str(self.root / "gaya"), "--output", str(output)])
        self.assertEqual(code, 0, err.getvalue())
        self.assertEqual(json.loads(out.getvalue())["files_used"], 2)
        self.assertIn("\f", output.read_text(encoding="utf-8"))
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main(["corpus", str(self.root / "gaya"), "--output", str(output)]), 1)  # never overwrite


if __name__ == "__main__":
    unittest.main()
