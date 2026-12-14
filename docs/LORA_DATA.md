# Menyiapkan pasangan latih untuk Recast

Tujuan pelatihan adalah agar Recast mempelajari cara penulis menyusun gagasan dan menyajikan bukti. **Masukan** berupa draf. **Target** berupa paragraf asli penulis yang isinya setara dan sudah ditelaah. Draf sintetis dapat dipakai untuk menguji alur bila versi awal naskah tidak tersedia. Semua klaim dalam hasil penulisan ulang harus dapat ditelusuri ke draf.

Perintah di bawah hanya menyiapkan data. [Panduan P3](P3_GAYA.md) menjelaskan audit pasangan, uji fiktif QLoRA, dan perbandingan dengan model dasar. Pelatihan korpus penulis menunggu konfirmasi P2, telaah manusia dan izin data. Untuk mengukur manfaat korpus, bandingkan model hasil pelatihan dengan model dasar yang menerima instruksi dan konteks sama pada dokumen baru.

Untuk menyiapkan 50 pasangan, dua formulir penelaah dan pembanding, gunakan [panduan pilot P2](PILOT.md). Pilot lama dapat ditelaah dengan label asli selama manifest belum tersedia.

## Uji tanpa model

Jalankan dari akar repo dengan Python 3.10 atau lebih baru. Tes memakai contoh fiktif, model tiruan, dan direktori sementara.

```bash
python3 -B -m unittest tests.test_pair_checks tests.test_indonesian_pairs tests.test_lora_data tests.test_pair_build tests.test_draft_generation tests.test_pair_export tests.test_corpus_paths tests.test_evaluation
python3 -B -m unittest tests.test_corpus_manifest tests.test_corpus_overlap tests.test_data_workflow tests.test_manifest_scale tests.test_generation_provenance
```

## Pilot dengan pembagian yang sudah disetujui

Simpan semua teks, draf, laporan, dan bobot di luar repo. Gunakan hanya tulisan yang diizinkan untuk tujuan tersebut. Periksa identitas, mutu ekstraksi dan asal tulisan sebelum membuat pasangan. Kode dokumen tidak menjamin anonimitas. Gunakan satu proses untuk setiap folder kerja.

Gunakan `manifest` untuk mengimpor pembagian yang telah ditetapkan. Siapkan folder keluaran baru atau kosong. CSV berformat UTF-8 memuat delapan kolom berikut.

```csv
doc_id,file_code,group_id,split,paragraphs,words,pilot_paragraph_id,sha256_txt
```

Setiap baris mewakili satu dokumen. Gunakan kode berkas tanpa jalur, dengan atau tanpa akhiran `.txt`. Setiap grup hanya boleh muncul pada satu bagian. Pemeriksa membaca metadata semua bagian dan membuka hanya TXT yang dipilih. SHA-256 dihitung atas bita asli berkas. Pemisahan paragraf mengikuti `split_paragraphs` dan jumlah kata mengikuti `words`. ID paragraf terdiri atas huruf `p` dan 12 digit pertama SHA-256 teks berhuruf kecil dengan spasi yang dirapikan.

```bash
python3 tools/lora_data.py manifest /lokasi/usulan_split.csv /lokasi/txt --pilot /lokasi/pilot_50/paragraphs.jsonl --out /lokasi/pekerjaan
python3 tools/lora_data.py paraphrase /lokasi/pekerjaan --model recast-default --seed 42
python3 tools/lora_data.py build /lokasi/pekerjaan
python3 tools/lora_data.py sample /lokasi/pekerjaan --count 20
```

Untuk pilot, cocokkan seluruh `pilot_paragraph_id` yang terisi dengan ID, dokumen dan teks dalam JSONL pilot. Label lama `test` hanya dipetakan ke `dev` bila manifest menempatkan pasangan itu di `dev`. TXT uji akhir boleh tidak tersedia. Periksa jumlah hasil impor pada `split-report.json`. Bagian `manifest_totals` merangkum seluruh rencana, termasuk dokumen yang tidak dibuka.

`paraphrase` membutuhkan router model lokal. Draf disimpan bertahap dalam `ai.jsonl`. Opsi `--limit` membatasi jumlah panggilan dan mengambil giliran dari setiap bagian yang ada. Kode keluar nonnol berarti pekerjaan belum lengkap atau terjadi galat. Jalankan kembali dengan data dan konfigurasi yang sama untuk melanjutkan. Baris terakhir yang terputus dapat dipulihkan. Kerusakan di tengah berkas menghentikan proses.

## Memisahkan uji akhir

Tanpa opsi tambahan, `manifest` memilih seluruh `train` dan `dev`. Pilot sudah termasuk di dalamnya. Bila manifest mencadangkan `test`, ekspor penuh menunggu laporan pemeriksaan lintas bagian. Pilot dapat diekspor sebelum pemeriksaan tersebut.

```bash
python3 tools/lora_data.py manifest /lokasi/usulan_split.csv /lokasi/txt --out /lokasi/pengembangan
python3 tools/lora_data.py paraphrase /lokasi/pengembangan --model recast-default --seed 42
```

Setelah aturan evaluasi dan kandidat dibekukan, jalankan langkah berikut di lingkungan pemeriksa yang berwenang mengakses data uji. Gunakan salinan pekerjaan pengembangan yang sama persis dan versi kode yang sama. Batasi akses ke folder uji melalui izin sistem operasi.

```bash
python3 tools/lora_data.py manifest /lokasi/usulan_split.csv /lokasi/txt-uji --test-only --out /lokasi/uji
python3 tools/lora_data.py paraphrase /lokasi/uji --model recast-default --seed 42
python3 tools/lora_data.py check-overlap /lokasi/pengembangan /lokasi/uji
python3 tools/lora_data.py build /lokasi/uji
```

Kembalikan hanya `overlap-report.json` ke folder pengembangan. Laporan ini berisi ID pengembangan yang terdampak, alasan, dan hash pemeriksaan. Jalankan `python3 tools/lora_data.py build /lokasi/pengembangan` tanpa folder uji. Perubahan sumber, draf pengembangan, atau kode pemeriksa membatalkan laporan. Jika isi folder uji berubah, pemeriksa harus mengulang perbandingan. Hash mendeteksi perubahan isi dan tidak membuktikan identitas pengirim.

Untuk simulasi yang mengizinkan akses ke semua bagian, `--include-test` mengimpor ketiganya sekaligus. Pilih hanya satu dari `--pilot`, `--test-only`, atau `--include-test`. Gunakan `split` hanya untuk korpus baru tanpa manifest. Contohnya `python3 tools/lora_data.py split /lokasi/korpus-baru --out /lokasi/baru`. Opsi `--force` mencadangkan draf, catatan generasi, dan posisi lanjutan yang ada, lalu mengosongkan berkas aktif. Pembagian manifest dilindungi dari `split --force`.

## Isi ekspor dan versi generasi

Setiap baris sumber memuat `id`, `doc`, `split`, dan `original`. Draf pasangannya memuat `id`, `style`, dan `ai`. Gunakan satu ID unik per pasangan. Perintah `build` memeriksa ID, pembagian, versi, duplikasi, dan isi pasangan. Setiap ID mendapat satu status. Hanya pasangan berstatus `accept` yang masuk ke hasil. Perintah `sample` memeriksa kesesuaian ekspor dan menampilkan teks asli beserta draf ke layar. Gunakan hanya di lingkungan privat.

| Label sumber | Hasil | Format |
|---|---|---|
| `train` | `train.jsonl` | Pesan sistem, draf pengguna, tulisan asli penulis |
| `dev` | `dev.jsonl` | Kunci untuk pengembangan |
| `test` | `kunci.jsonl` | Kunci untuk `tools/answer_key.py` |

Sejak P1, pesan pengguna pada `train.jsonl` berupa JSON terserialisasi dengan kunci `target` untuk draf dan `context` untuk bagian naskah, glosarium serta draf sebelum dan sesudahnya. Pesan asisten tetap memuat teks asli penulis secara utuh. Keduanya memakai [pembuat pesan yang sama](../recast/medical_messages.py) dengan [mode medis](MEDICAL.md). Alat lama yang membaca draf mentah dari `messages[1].content` perlu mengambil `json.loads(content)["target"]`. Ekspor ulang data yang disetujui sebelum memakainya untuk format baru.

Impor manifest mencatat indeks paragraf `position` dari dokumen asli. Konteks hanya boleh memuat draf latih berstatus `accept` pada posisi persis sebelum atau sesudahnya dalam dokumen yang sama. Posisi kosong, celah nomor, atau pasangan yang dikeluarkan menghasilkan konteks kosong di sisi tersebut. Untuk masukan manual, `section` dan `glossary` dapat disediakan pada baris sumber. Kedua kolom ini opsional.

Gunakan daftar `files` pada `build-report.json` dari ekspor yang berhasil. Berkas milik bagian yang tidak diminta dibiarkan utuh. Fungsi Python lama `build(rows, ai_rows)` tetap mengembalikan tiga nilai untuk latih dan uji. Untuk data yang memuat `dev`, gunakan CLI atau `prepare_pairs(rows, ai_rows, TRAIN_SYSTEM)`.

Catatan `generation.json` mengikat draf pada data, manifest, commit Git bila tersedia, hash kode termasuk filter, prompt, skema, konfigurasi, seed, router, dan model. Gunakan `--revision` untuk mencatat tag atau commit model. Tanpa opsi ini, revisi memakai hash bobot GGUF lokal. Tokenizer dan templat mengikuti hash GGUF bila tertanam, atau hash pengganti dalam preset. Setiap upaya melanjutkan generasi menghitung ulang SHA-256 isi bobot. Pastikan router memuat berkas yang ditetapkan. Pemeriksa tidak menginspeksi memori router dan seed tidak menjamin keluaran identik di semua perangkat.

Gunakan folder baru jika konfigurasi berubah. Pemeriksaan `build` atas draf yang sudah dibuat dapat dilakukan tanpa model. Berkas lama tanpa penanda versi dan tanpa catatan generasi dapat diperiksa sebagai satu kumpulan manual. Asal generasinya tidak dapat diverifikasi.

### Duplikasi lintas bagian

Pemeriksa membandingkan teks asli dan draf di kedua sisi, termasuk draf terhadap teks asli. Prioritas perlindungan dimulai dari `test`, lalu `dev`, lalu `train`. Hanya pasangan dengan prioritas lebih rendah yang disisihkan.

| Kode | Pemicu | Hasil |
|---|---|---|
| `exact` | Hash sama setelah normalisasi Unicode NFKC, kapitalisasi dan spasi, atau ID sama pada dua pekerjaan | Ditolak |
| `span12` | Setidaknya 12 token berurutan sama | Ditolak |
| `near` | Kedua teks minimal 10 token dan jarak edit token maksimal 10% dari teks yang lebih panjang | Ditinjau dan ditahan |

`overlaps` mencatat alasan terkuat setiap ID. `heldout_check` menunjukkan pemeriksaan terpisah (`external`), pemeriksaan gabungan (`internal`), pemeriksaan yang masih ditunggu (`pending`), atau pemeriksaan terhadap uji akhir yang tidak dijalankan (`not_run`). Keputusan penelaah tentang kesetaraan makna tidak dapat membatalkan konflik pembagian. Selesaikan konflik pada sumber atau draf, lalu periksa kembali.

## Membaca hasil pemeriksaan

| Status | Arti | Tindakan |
|---|---|---|
| `accept` | Pemeriksaan tidak menemukan perbedaan yang ditandai, atau penelaah menyetujui pasangan. | Periksa sampel dan mutu target. |
| `review` | Ada perubahan istilah, pelaku, hubungan antarklaim, atau susunan yang belum dapat dipastikan. Salinan identik juga masuk ke sini. | Bandingkan kedua teks dan konteks aslinya. |
| `reject` | Ada perbedaan angka, satuan, batas, atau sitasi yang terdeteksi. | Perbaiki atau buat ulang draf. |
| `incomplete` | Draf belum ada, gagal, kosong, terpotong, atau metadatanya belum lengkap. | Lengkapi pekerjaan sebelum ekspor. |

Skor chrF menunjukkan kemiripan teks. Suntingan kecil dapat diterima. Pemeriksaan berbasis aturan bisa melewatkan perubahan makna dan menahan parafrasa yang sah, terutama pada perubahan kosakata. Telaah klinis dan statistik tetap diperlukan.

Secara bawaan `build` berjalan tanpa model. Untuk menilai ulang variasi redaksi tertentu pada data latih dan pengembangan di lingkungan yang diizinkan, gunakan `python3 tools/lora_data.py build /lokasi/pekerjaan --semantic-model recast-default`. Opsi ini mengirim kedua teks ke router lokal. Model harus mendukung setiap kalimat dengan kutipan tepat dari pasangannya dalam dua arah. Hanya variasi kosakata yang dikenali dan tetap lolos pemeriksaan unsur lain yang dapat dipertimbangkan. Alasan `bidirectional_evidence` membedakan persetujuan tersebut dari putusan penelaah. `semantic_model` mencatat identitas pemeriksa. Periksa ulang hasilnya secara manual. Putusan penelaah, data uji akhir, konflik pembagian, salinan identik dan hasil gagal tidak dapat diloloskan melalui opsi ini.

### Mencatat putusan penelaah

Baca `decisions` dalam laporan. Cocokkan ID dengan kedua teks sumber. Setelah menilai pasangan, salin ID dan nilai `pair_hash` yang sesuai ke satu baris di berkas privat terpisah, misalnya `reviews.jsonl`. Ganti nilai contoh berikut dengan nilai laporan.

```json
{"id":"p1","pair_hash":"salin-hash-pasangan-dari-laporan","decision":"accept"}
```

```bash
python3 tools/lora_data.py build /lokasi/pekerjaan --reviews /lokasi/reviews.jsonl
```

Putusan `accept` hanya berlaku untuk status `review`. Putusan `reject` dapat membatalkan persetujuan otomatis atau menolak pasangan yang perlu ditinjau. Hasil `incomplete` dan `reject` dari pemeriksa harus diperbaiki terlebih dahulu. Jika isi draf, sumber, atau metadata pasangan berubah, tinjau ulang pasangan tersebut. Hash mengikat putusan ke versi data, tanpa memverifikasi identitas penelaah. Sertakan berkas putusan pada setiap ekspor yang membutuhkannya.

## Jika pekerjaan terhenti

Ekspor ditahan jika ada ID yang belum selesai atau salah satu bagian yang diminta tidak punya pasangan layak. Periksa `build-incomplete.json` untuk percobaan tersebut. Jika validasi masukan gagal sebelum penilaian, lihat pesan galat. Laporan keberhasilan dan ekspor lama dipertahankan.

Program menyiapkan seluruh berkas sebelum mengganti hasil satu per satu. Tunggu sampai perintah selesai sebelum membaca hasil. Setelah interupsi, jalankan ulang perintah agar jurnal lokal dipulihkan. Gunakan sistem berkas lokal yang mendukung penguncian dan penggantian nama berkas. Pemulihan setelah kerusakan media penyimpanan belum diuji.

Sel persiapan LoRA lama diarsipkan sebagai teks karena mengambil cabang lain dan membagi ulang data. Gunakan CLI dari checkout ini untuk validasi lokal. [Notebook P2](COLAB_P2.md) hanya menguji inferensi fiktif.
