"""Offline import and pilot run with an entirely synthetic, full-size inventory."""

from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
import csv
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import answer_key, lora_data
from tools.corpus_overlap import find_conflicts


# Documents, groups, paragraphs, words and pilot selections per partition.
SIZES = {"train": (102, 84, 1815, 113613, 40),
         "dev": (10, 10, 192, 12510, 10),
         "test": (15, 14, 266, 15952, 0)}

# Separate topics prevent shared spans across splits. The optional adjective
# distributes the remainder of each word budget without cutting any sentences.
TEXT = {
    "train": (
        "Tim mencatat suhu udara saat kunjungan {n} di stasiun {d}. Pengamat membandingkan catatan pagi "
        "dengan catatan sore dari alat yang sama. Seluruh pengukuran dicatat dalam formulir harian. "
        "Peneliti memeriksa kelengkapan tanggal dan jam sebelum menyusun tabel bulanan. Salinan formulir "
        "disimpan dalam arsip {extra}untuk memudahkan penelusuran apabila ditemukan selisih antara angka "
        "dalam tabel dan nilai yang tertulis pada lembar pengamatan yang diisi oleh petugas lapangan."
    ),
    "dev": (
        "Petugas perpustakaan menghitung buku saat pemeriksaan {n} di rak {d}. Setiap eksemplar memiliki "
        "kode yang terhubung dengan katalog. Petugas menandai judul yang belum kembali lalu memeriksa status "
        "peminjaman pada sistem. Daftar {extra}ini membantu pustakawan melacak buku yang sedang berada di "
        "ruang baca atau dipinjam anggota. Laporan mingguan memisahkan koleksi yang tersedia dari koleksi "
        "yang memerlukan perbaikan sebelum dapat dipinjam kembali oleh anggota yang memiliki kartu perpustakaan aktif."
    ),
    "test": (
        "Siswa mengukur panjang daun saat pengamatan {n} di kebun {d}. Mereka menggunakan penggaris dan "
        "memilih daun dari bagian tengah batang. Guru menyimpan hasil pengukuran dalam buku catatan kelas. "
        "Pada akhir kegiatan setiap kelompok membuat gambar tanaman serta menuliskan warna dan bentuk daun. "
        "Gambar {extra}tersebut memudahkan siswa mengenali tanaman yang sudah mereka amati pada hari sebelumnya "
        "dan membandingkannya dengan jenis tanaman lain."
    ),
}


def write_inventory(root):
    corpus, plan, pilot = root / "txt", root / "plan.csv", root / "legacy.jsonl"
    corpus.mkdir()
    selections = []
    with plan.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(("doc_id", "file_code", "group_id", "split", "paragraphs", "words",
                         "pilot_paragraph_id", "sha256_txt"))
        for split, (docs, groups, total, budget, pilots) in SIZES.items():
            base, extra = divmod(budget, total)
            for d in range(docs):
                doc = f"{split}_{d}"
                numbers = range(d, total, docs)
                paragraphs = [TEXT[split].format(d=d, n=n, extra="khusus " if n < extra else "") for n in numbers]
                data = "\n\n".join(paragraphs).encode()
                (corpus / f"{doc}.txt").write_bytes(data)
                pilot_id = ""
                if d < pilots:
                    selected = paragraphs[d % len(paragraphs)]
                    pilot_id = "p" + hashlib.sha256(selected.lower().encode()).hexdigest()[:12]
                    selections.append({"id": pilot_id, "doc": doc, "original": selected,
                                       "split": "test" if split == "dev" else split})
                writer.writerow((doc, doc, f"{split}_group{d % groups}", split, len(paragraphs),
                                 sum(base + (n < extra) for n in numbers), pilot_id, hashlib.sha256(data).hexdigest()))
    pilot.write_text(lora_data.jsonl(selections[::-1]), encoding="utf-8")
    return plan, corpus, pilot


class SyntheticClient:
    def complete(self, system, data, schema, stage, **options):
        return {"text": data["paragraph"].replace(" saat ", " pada saat ")}


class ManifestScaleTest(unittest.TestCase):
    def run_cli(self, *args, expected=0):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            code = lora_data.main(list(map(str, args)))
        self.assertEqual(code, expected, (out.getvalue() + err.getvalue())[-500:])

    def test_full_inventory_and_legacy_pilot_through_cli(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan, corpus, pilot = write_inventory(root)
            full, job = root / "full", root / "pilot"
            self.run_cli("manifest", plan, corpus, "--out", full, "--include-test")
            rows = lora_data.load(full / "paragraphs.jsonl")
            self.assertEqual(len({r["doc"] for r in rows}), 127)
            self.assertEqual(len({r["group_id"] for r in rows}), 108)
            self.assertEqual(len({r["id"] for r in rows}), 2273)
            self.assertEqual(sum(r["words"] for r in rows), 142075)
            self.assertEqual(find_conflicts(rows, {}), [])
            for split, (docs, groups, paragraphs, words, _) in SIZES.items():
                part = [r for r in rows if r["split"] == split]
                self.assertEqual((len({r["doc"] for r in part}), len({r["group_id"] for r in part}),
                                  len(part), sum(r["words"] for r in part)), (docs, groups, paragraphs, words))

            legacy = lora_data.load(pilot)
            self.assertEqual(Counter(r["split"] for r in legacy), {"train": 40, "test": 10})
            self.run_cli("manifest", plan, corpus, "--out", job, "--pilot", pilot)
            subset = lora_data.load(job / "paragraphs.jsonl")
            self.assertEqual(Counter(r["split"] for r in subset), {"train": 40, "dev": 10})
            expected = {r["id"] for r in legacy}
            self.assertEqual(subset, [r for r in rows if r["id"] in expected])
            with patch("recast.llm.LocalModel", return_value=SyntheticClient()):
                self.run_cli("paraphrase", job)
            self.run_cli("build", job)
            report = json.loads((job / "build-report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["counts"], {"accept": 50, "review": 0, "reject": 0, "incomplete": 0})
            for split in ("train", "dev"):
                exported = lora_data.load(job / f"{split}.jsonl")
                self.assertEqual([r["id"] for r in exported], [r["id"] for r in subset if r["split"] == split])
            self.assertFalse((job / "kunci.jsonl").exists())

    def test_separate_full_jobs_resume_then_build_without_access_to_test(self):
        with TemporaryDirectory() as tmp, patch("recast.llm.LocalModel", return_value=SyntheticClient()):
            root = Path(tmp)
            plan, corpus, _ = write_inventory(root)
            main, test = root / "main", root / "isolated"
            self.run_cli("manifest", plan, corpus, "--out", main)
            self.run_cli("manifest", plan, corpus, "--out", test, "--test-only")
            self.run_cli("paraphrase", main, "--limit", "12", expected=1)
            self.assertEqual(len(lora_data.load(main / "ai.jsonl")), 12)
            partial = (main / "ai.jsonl").read_bytes()
            self.run_cli("paraphrase", main, "--seed", "43", expected=1)
            self.assertEqual((main / "ai.jsonl").read_bytes(), partial)
            self.run_cli("paraphrase", main)
            self.assertTrue((main / "ai.jsonl").read_bytes().startswith(partial))
            self.run_cli("paraphrase", test)
            self.run_cli("build", test)
            self.run_cli("check-overlap", main, test)
            test.rename(root / "offline")
            corpus.rename(root / "offline-txt")
            self.run_cli("build", main)
            report = json.loads((main / "build-report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["heldout_check"], "external")
            self.assertEqual(report["overlaps"], {})
            self.assertFalse((main / "kunci.jsonl").exists())
            sets = [lora_data.load(main / "train.jsonl"), answer_key.load(main / "dev.jsonl"),
                    answer_key.load(root / "offline" / "kunci.jsonl")]
            self.assertEqual([len(part) for part in sets], [1815, 192, 266])
            self.assertEqual(len({r["id"] for part in sets for r in part}), 2273)
