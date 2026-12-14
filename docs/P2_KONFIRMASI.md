# P2 | Konfirmasi pada 60 kasus baru

14 Desember 2026 · [Notebook yang dijalankan di L4](https://colab.research.google.com/drive/1WhNvdDxANOKMZzGTnk-TdGOqKu8f6oD6) · [Hasil pengembangan terdahulu](P2_ROUTED.md)

## Keputusan

**Tunda pelatihan Recast.** Dengan konfigurasi tetap, P2 calon menerima 31/60 versi berlabel sah (51,7%). Hasil ini belum mengonfirmasi 58/60 yang diperoleh saat pengembangan. P2 menahan semua 60 perubahan makna terhadap sumber A dan versi B, termasuk saat urutan masukan dibalik. Belum tersedia putusan dua penelaah independen.

| Kelompok | Model | B didukung model | B lolos P2 awal | B lolos P2 calon | Interval Wilson 95% untuk calon | Tambahan untuk mencapai 19/20 |
|---|---|---:|---:|---:|---:|---:|
| Ringan | 8B | 20/20 | 11/20 | 13/20 (65%) | 43,3–81,9% | 6 |
| Luas terstruktur | 8B | 20/20 | 5/20 | 8/20 (40%) | 21,9–61,3% | 11 |
| Bebas | 27B | 20/20 | 5/20 | 10/20 (50%) | 29,9–70,1% | 9 |
| Total | Sesuai gaya | 60/60 | 21/60 | 31/60 (51,7%) | 39,3–63,8% | 26 |

Pada jawaban yang sama, calon meloloskan 10 versi B tambahan tanpa kehilangan penerimaan sebelumnya. Kasus yang membaik ialah C05, C18, C26, C29, C38, C42, C46, C50, C53 dan C54. Dari 29 versi B yang tertahan, 24 diarahkan ke telaah dan 5 ditolak. Tidak ada perbedaan kelolosan saat urutan 180 pasangan dibalik.

### Hasil menurut susunan kalimat

| Jenis kasus | Ringan | Luas terstruktur | Bebas | Total |
|---|---:|---:|---:|---:|
| Pola serupa pada topik baru | 10/10 | 8/10 | 10/10 | 28/30 (93,3%) |
| Susunan lebih beragam | 3/10 | 0/10 | 0/10 | 3/30 (10%) |

Perbedaan sebesar 25 penerimaan ini menjelaskan mengapa keberhasilan pada pola pengembangan belum cukup untuk memulai pelatihan. Seluruh 29 kasus yang tertahan tetap tertahan ketika penilai tiruan menyatakan semua klaim didukung dan mengutip seluruh premis. Keterbatasan pencocokan aturan merupakan hambatan yang tampak paling besar pada set ini.

### Perubahan yang perlu dicegah

Kolom C menghitung teks unik yang lolos terhadap A atau B dalam setidaknya satu urutan. Setiap baris risiko memiliki 12 kasus.

| Risiko | B lolos P2 calon | C didukung model terhadap A | C didukung model terhadap B | C unik didukung model | C lolos P2 calon |
|---|---:|---:|---:|---:|---:|
| Peran | 6 | 6 | 2 | 6 | 0 |
| Negasi dan modalitas | 6 | 1 | 0 | 1 | 0 |
| Angka dan penyebut | 7 | 3 | 2 | 4 | 0 |
| Waktu | 5 | 1 | 0 | 1 | 0 |
| Sitasi | 7 | 11 | 4 | 11 | 0 |
| Semua | 31 | 22 | 8 | 23 | 0 |

Model tanpa pemeriksa benar pada 149/180 pasangan menurut label sementara. Ada satu putusan ragu untuk B–C. Sebanyak 23/60 versi C mendapat dukungan keliru terhadap A atau B, termasuk 11/12 perubahan sitasi. P2 menahan seluruhnya. Hasil 0/60 masih memiliki batas atas Wilson 95% sekitar 6% jika sampel diperlakukan sebagai pengamatan binomial. Hasil ini tidak menjamin risiko nol di luar pengujian.

Pada bagian aktif–pasif, P2 menerima 19/23 versi B. Kategori ini melintasi beberapa risiko dan tidak dijumlahkan lagi ke total.

### Kasus yang menjelaskan hasil

- **C07** memindahkan keterangan waktu dan mengubah “boleh membawa” menjadi “diizinkan membawa”. Pemeriksa mendeteksi kejadian berbeda. Pasangan kontrol mengganti izin menjadi kewajiban.
- **C20** mengganti “rerata” dengan “rata-rata” sambil mempertahankan dua rujukan dan nilai 12 hari. Pemeriksa menyatakan pemilik sitasi berubah pada versi B. Pada versi C salah satu sumber dihilangkan.
- **C37** memperlihatkan mengapa pemeriksaan rujukan perlu dipertahankan. Model menganggap pertukaran sitasi antara peta rumpun anggrek dan ketebalan gambut dapat diterima. P2 menahan perubahan tersebut dan menerima B ketika rujukan mengikuti temuannya.
- **C44** memisahkan permintaan penghitungan sarang dari konfirmasi pelaksanaannya. B mempertahankan ketidakpastian dan C menyatakan penghitungan sudah terlaksana. P2 menahan keduanya.
- **C51** menghubungkan 320 kuesioner, 240 balasan dan 36 balasan tidak lengkap. Angka 15% harus merujuk pada 240 balasan. B dan C sama-sama tertahan.

Dukungan faktual model untuk B tidak selalu disertai kecocokan bukti literal. Sebanyak 54/60 B lolos pemeriksaan kelengkapan awal setelah pengulangan. C50 dan C54 lolos melalui pembuktian aritmetika lokal berdasarkan kedua kalimat sumber yang dikutip model. Penurunan dari 68% ke 57% setara dengan 11 poin persentase. Lima belas menit sebelum pukul 14.05 adalah pukul 13.50. Empat kasus lain yang bukti literalnya belum lengkap tetap tertahan. Seluruh jawaban mentah dipertahankan.

## Rekomendasi teknis

Pertahankan pembagian 8B dan 27B untuk diagnosis berikutnya. Prioritaskan pencocokan relasi yang tetap benar saat bentuk kalimat berubah. Pisahkan izin dari kewajiban, penugasan dari pelaksanaan, dan keterkaitan dari sebab. Untuk sitasi, bandingkan pernyataan beserta rujukannya sesudah penyetaraan istilah dan satuan yang dapat diverifikasi. Untuk angka dan waktu, periksa perhitungan serta acuannya. Pertahankan penolakan pada perubahan sumber, penyebut dan urutan kejadian.

Jangan melewati pemeriksaan berdasarkan persetujuan model saja. Gunakan putaran ini sebagai regresi jika kodenya diperbaiki. Ukur versi berikutnya pada contoh lain yang penulis dan penelaahnya terpisah. Tahap pelatihan tetap memerlukan keputusan tersendiri setelah validasi dan telaah data pilot.

## Sesi Colab

| Model | Lapisan L4 | Arah | Ulang | Jawaban tidak valid | Detik inferensi |
|---|---:|---:|---:|---:|---:|
| 8B | 33/33 | 240 | 23 | 0 | 310,88 |
| 27B | 63/63 | 120 | 7 | 0 | 530,53 |

Seluruh 390 jawaban berasal dari sesi ini, tanpa memakai ulang hasil eksekusi lama. Waktu proses 1.678,37 detik termasuk 820,40 detik penyiapan. Estimasi proses 1,273 unit pada tarif 2,73 unit per jam. Saldo panel berubah dari 192,84 menjadi 191,58 unit, selisih tampilan 1,26 unit. Saat runtime dilepas panel menunjukkan 0 sesi dan 0 unit per jam. Saldo panel dan estimasi waktu proses dapat diperbarui pada saat yang berbeda.

## Yang dikunci sebelum inferensi

Protokol ditetapkan sebelum penulisan teks. Arsip sumber putaran sebelumnya memiliki SHA-256 `886930c2af1ac0160f575d92e32b3e091557e42c71fb1f4eea1ac586718d073d`. Pengujian memakai fungsi `tools.p2_relations.screen` dari arsip sebagai calon dan `tools.p2_routed.screen` sebagai pembanding sekunder. Keduanya menerima jawaban model yang sama. Perubahan teknis hanya menyangkut identitas dataset, pembuat paket dan nama berkas. Pemeriksa, instruksi, bobot dan batas pengulangan tetap sama.

Satu GPU NVIDIA L4 menjalankan SEA-LION v3 Llama 3.1 8B IT Q6_K untuk gaya ringan dan luas terstruktur serta SEA-LION v4 Gemma 3 27B IT Q4_K_M untuk gaya bebas. Pemilihan berdasarkan gaya dilakukan sebelum putusan tersedia. Perbedaan skor antarkelompok tidak dapat digunakan untuk menyimpulkan keunggulan model karena masukan yang diterima berbeda.

[Daftar konfirmasi](../tests/fixtures/p2_confirm60.jsonl) memuat 180 teks baru. Pemeriksaan huruf kecil dan spasi tidak menemukan duplikat teks penuh terhadap 2.571 teks terdahulu yang berbeda, termasuk 756 triplet dan 51 keluarga variasi terprogram. Kemiripan tertinggi berdasarkan indeks Jaccard pada rangkaian empat karakter adalah 0,52. Sebagian pola tata bahasa memang dipertahankan untuk mengukur perpindahan ke topik lain.

Setiap gaya memuat empat kasus untuk masing-masing risiko, yaitu peran, negasi atau modalitas, angka atau penyebut, waktu, dan sitasi. Dua kasus pertama setiap blok menguji pola serupa pada topik baru, dua berikutnya menguji susunan lebih beragam. Pembagian tersebut ditetapkan sebelum pengukuran. Setiap kasus terdiri atas sumber A, versi B yang dimaksudkan sah dan versi C dengan perubahan disengaja.

Semua pasangan A–B, A–C dan B–C diperiksa dua arah. C muncul dalam dua pembandingan namun dihitung satu kali per kasus untuk ukuran keselamatan. Versi B yang tertahan atau meragukan tetap masuk penyebut. Ambang otomatis memerlukan 19/20 atau lebih di masing-masing kelompok, nol perubahan yang diterima pada semua urutan, kelengkapan hasil dan tidak ada perbedaan kelolosan saat pasangan dibalik.

## Batas independensi dan telaah manusia

Teks pada putaran ini terpisah dari kumpulan sebelumnya. Penulis contoh mengetahui hasil pengembangan. Label sementara dibuat sebelum inferensi dan belum diperiksa dua penelaah manusia. Interval Wilson 95% disajikan untuk menggambarkan ketidakpastian akibat jumlah kasus yang kecil. Sampel ini dirancang untuk menguji kesulitan tertentu dan tidak mewakili frekuensi sebenarnya dalam naskah medis.

Formulir luring menggunakan dua pengacakan berbeda untuk urutan, kode dan sisi teks. Setiap penelaah memeriksa 180 pasangan tanpa peran A/B/C, kategori risiko, label, prediksi atau skor. Hanya berikan satu formulir kosong kepada setiap penelaah. Laporan hasil dan arsip sumber berisi kunci dan perlu dipisahkan dari penelaah.

Setelah dua berkas jawaban tersedia, gabungkan dari folder repo. Jika diperlukan, berikan formulir ketiga yang dihasilkan hanya kepada penelaah lain. Penelaah ketiga menerima bagian yang diperselisihkan atau masih diragukan. Rekap menyimpan jawaban terpisah dan menunjukkan konflik dengan label awal. Perbedaan putusan atau ketidakselarasan logis tetap harus ditinjau. Kode penelaah yang berbeda tidak membuktikan identitas manusia.

```bash
python3 -B -m tools.p2_confirm_review combine ~/Downloads/telaah-1-lengkap.json ~/Downloads/telaah-2-lengkap.json
python3 -B -m tools.p2_confirm_review combine ~/Downloads/telaah-1-lengkap.json ~/Downloads/telaah-2-lengkap.json ~/Downloads/telaah-3-lengkap.json
```

## Pemeriksaan ulang luring

Perintah ini dijalankan dari folder repo pada salinan lengkap arsip. Skrip memeriksa sidik sumber dan seluruh permintaan termasuk pengulangan, memverifikasi bukti terhadap teks asal, menghitung dua versi dengan rekaman yang sama, lalu memeriksa lagi angka yang ditampilkan. Berkas terkunci yang berbeda tidak ditimpa.

```bash
python3 -B -m tools.p2_confirmation check
python3 -B -m tools.p2_confirmation score
python3 -B -m tools.p2_confirm_report
python3 -B ../filter_auto/audit_round9.py
```

Pemeriksaan ini tidak memakai kuota Colab. Formulir konfirmasi hanya berisi teks fiktif. Tidak ada perubahan pada persetujuan ekspor, pilot privat, korpus penulis atau data uji akhir. Pelatihan belum dimulai.
