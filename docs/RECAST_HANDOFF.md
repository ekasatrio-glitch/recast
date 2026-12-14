# Recast | Serah terima pengembangan

14 Desember 2026 · P2 dan persiapan P3 · [Rencana implementasi](IMPLEMENTATION_PLAN.md)

**Tujuan utama Recast adalah mempelajari pola tulisan dari korpus karya asli penulis dan menerapkannya saat menulis ulang draf baru.** Fokus awalnya ialah naskah akademik kedokteran berbahasa Indonesia. Korpus memberi contoh pilihan kata, susunan gagasan dan penyajian bukti. Draf pengguna menjadi sumber klaim, angka dan rujukan.

Lima sasaran pendukung ialah ketepatan terminologi medis, kejelasan kalimat akademis, koherensi antarparagraf, bahasa ilmiah yang alami, serta keutuhan makna klinis dan statistik beserta angka, satuan dan sitasi. Perubahan fakta menggugurkan hasil.

**Status saat ini.** Aplikasi, pemeriksa pasangan, dan alur pilot sudah tersedia. Model Recast yang belajar dari korpus belum dilatih. Manfaat korpus terhadap gaya tulisan belum terukur. Paket ini tidak menyertakan naskah privat, formulir terisi atau bobot model.

## Pekerjaan yang tersedia

| Tahap | Hasil | Panduan |
|---|---|---|
| P0.1 | Pemeriksaan klaim, angka, satuan dan sitasi. Ekspor yang belum lengkap mempertahankan hasil sebelumnya. | [Persiapan pasangan](LORA_DATA.md) |
| P0.2 | Pemisahan per grup sumber, deteksi tumpang tindih, uji akhir terpisah, catatan versi data, kode, model dan konfigurasi. | [Impor dan validasi data](LORA_DATA.md) |
| P1 | Mode medis web dan CLI menerima draf dengan konteks, bagian dan glosarium opsional. Format pesan latih dan inferensi sama. Jika usulan meragukan, draf dipertahankan dan temuan dicatat. | [Mode medis](MEDICAL.md) |
| P2 | Dua formulir telaah luring, penanganan perbedaan putusan, pemeriksaan makna dua arah, dan pembanding B0 serta B1 di dev. | [Pilot](PILOT.md) |
| P3 | Audit gaya lokal, notebook QLoRA 8B untuk T4 atau L4, pilihan uji fiktif Gemma 4 31B di L4 serta perbandingan B0, B1, B2. Belum ada pelatihan korpus penulis. | [Adaptasi gaya](P3_GAYA.md) |

## P3 | Kesiapan teknis

Uji fiktif SEA-LION 8B 4-bit di satu T4 selesai dengan satu pembaruan dan validasi terpisah. Gunakan [panduan P3](P3_GAYA.md) dan [catatan eksekusi](../../filter_auto/p3_session.json). Skala awal 128 mengatasi luapan FP16 pada contoh uji. Gemma 4 31B 4-bit juga menyelesaikan satu pembaruan di L4 dengan alokasi puncak 18.567 MiB. Loss validasinya naik sedikit. Pada uji inferensi terpisah, peran tim hilang sehingga hasil tertahan untuk telaah. Lihat [audit Gemma](../../filter_auto/p3_gemma31_audit.json). Pertahankan sebagai eksperimen. Belum ada pelatihan korpus atau perbandingan gaya pada dokumen independen.

## P2 terkini | Konfirmasi putaran 11

[Analisis dan reproduksi](P2_INDEPENDEN.md) · [Laporan interaktif](../../Recast-P2-independent.html) · [Panduan telaah](../../filter_auto/round11_review/PANDUAN.md)

Pada 60 kasus fiktif baru, calon menerima 7/20 ringan, 1/20 luas terstruktur dan 1/20 bebas. Aturan putaran 10 pada jawaban yang sama menerima 7/20, 1/20 dan 0/20. Hanya G42 pulih. Seluruh 360 arah di L4 valid dan simetris. Nol C lolos dari 60. SEA-LION 8B dan 27B mendukung semua B serta 19 C unik. Sebanyak 50 dari 51 B yang tertahan sudah memiliki bukti lengkap. Pelonggaran serentak untuk istilah, klaim dan sitasi akan meloloskan 12 C. Target 95% tiap gaya belum terkonfirmasi.

Pertahankan pemeriksa utama dan kedua model. Prioritaskan pemadanan peran per klausa, acuan penyebut serta kaitan sumber dengan klaim. Gunakan contoh yang sudah dibuka untuk regresi. Bekukan perbaikan sebelum uji berikutnya. Draf awal putaran 11 dibuat oleh model lokal Apple dan disunting asisten pengembang sebelum penguncian. Dua putusan manusia masih diperlukan. Jangan membagikan arsip atau kunci kepada penelaah. Pelatihan korpus tetap ditunda.

## P2 | Pengujian tahap A–F putaran 10

[Hasil dan panduan reproduksi putaran 10](P2_KOMPOSISI.md) · 14 Desember 2026. Pada satu NVIDIA L4, 8B menerima dukungan dua arah untuk 40/40 B dan 27B untuk 20/20 B. Pemeriksa P2 menerima 20/20 ringan, 20/20 luas terstruktur serta 17/20 bebas. P2 lama hanya menerima 32/60 pada jawaban yang sama. Model sendiri mendukung 19 C unik sementara P2 menahan seluruh 60 C dalam kedua urutan.

Kode utama untuk satu pasangan ialah [p2_assess](../tools/p2_assess.py) dan [p2_composed](../tools/p2_composed.py). Kode terkunci, jawaban, log lengkap dan formulir putaran ini berada di folder pendamping `filter_auto`. Simpan otomatis Colab mengalami konflik. Gunakan laporan dan log lokal untuk audit. Jangan menyunting kode yang sudah diuji tanpa menyimpan arsip reproduksinya. Sasaran berikutnya ialah dua penerimaan tambahan pada gaya bebas tanpa meloloskan perubahan. Tiga kasus tersisa menyangkut pemisahan peran, status pembuktian, dan kausalitas. Gunakan kasus yang sudah dibuka hanya untuk regresi. Tunda pelatihan dan ekspor hingga pengujian baru dan telaah independen.

Eksperimen terpisah di [folder pendamping](../../filter_auto/p2_lanjutan/README.md) memulihkan dua kasus pada pemutaran ulang lokal, F44 dan F48. Label waktu F46 dan padanan “menguji” dengan “meneliti” perlu telaah. Skor pengembangan 19/20 untuk bebas tidak terulang pada putaran 11. Biarkan versi eksperimen terpisah dari pemeriksa utama.

## P2 | Riset setelah konfirmasi putaran 9

[Riset dan peta 29 kasus tertahan](P2_RISET.md) · 14 Desember 2026. Bukti literal sudah lengkap pada 25 dari 29 B yang tertahan. Melonggarkan syarat hanya karena istilah dapat meloloskan pertukaran peran. Percobaan luring mendukung pengujian pencocokan klausa mandiri dan penyetaraan istilah statistik sebelum membandingkan atribusi sitasi. Kerjakan juga cakupan izin, penyebut dan acuan waktu. Kode keputusan tetap. Hasil simulasi belum menjadi hasil konfirmasi. Gunakan contoh yang sudah dianalisis sebagai regresi dan simpan laporan terpisah dari penelaah buta.

## P2 | Konfirmasi pada kasus baru

[Protokol, hasil dan langkah berikutnya](P2_KONFIRMASI.md) · 14 Desember 2026. Pertahankan 8B untuk ringan dan luas terstruktur serta 27B untuk bebas. Versi lanjutan yang dikunci dari putaran sebelumnya meloloskan 13/20, 8/20 dan 10/20 pada 60 kasus baru. P2 menahan semua 60 perubahan terhadap A dan B. Hasil pengembangan 58/60 belum terkonfirmasi. Pelatihan tetap ditunda.

Hambatan utama terletak pada susunan yang lebih beragam. Sebanyak 28/30 versi sah dengan pola serupa dan hanya 3/30 versi sah dengan susunan lebih beragam lolos. Model mendukung semua versi berlabel sah dan keliru mendukung 23 versi perubahan terhadap A atau B. Pertahankan pengamanan sitasi. Gunakan formulir terpisah di folder pendamping filter_auto/round9_review untuk dua penelaah. Konfirmasi otomatis tidak menggantikan putusan mereka.

## P2 terdahulu pada L4 dengan pembagian model berdasarkan gaya

[Hasil, batas pengukuran dan reproduksi](P2_ROUTED.md) · 14 Desember 2026. SEA-LION 8B menangani gaya ringan dan luas terstruktur. SEA-LION 27B menangani gaya bebas. Pemeriksa baru menautkan pelaku, sasaran, penerima dan sitasi ke masing-masing peristiwa. Perintah lokal tersedia melalui `python3 -B -m tools.p2_assess --style ringan` dengan preset SEA-LION.

Uji utama pada 60 kasus baru menghasilkan 18/20 ringan, 17/20 luas terstruktur dan 8/20 bebas. Pemutaran ulang jawaban yang sama dengan aturan lanjutan menghasilkan 19/20, 20/20 dan 19/20. Pada kedua versi, tidak ada C yang lolos terhadap A maupun B. Aturan lanjutan dibuat sesudah teks diketahui. Gunakan set tersebut sebagai regresi dan konfirmasikan pada contoh lain sebelum promosi.

Tinjau VR04 untuk bentuk pasif tanpa “oleh” dan VB08 untuk kemungkinan penambahan hubungan sebab. Prioritaskan label independen untuk contoh yang menyiratkan penyelesaian tugas, pergantian pelaku, dan sitasi lintas klausa. Pertahankan persetujuan manusia dan pemisahan data pilot. Runtime telah dilepas.

## Perbandingan L4 terdahulu pada 60 kasus

[Hasil lengkap dan reproduksi](P2_PERBANDINGAN.md) · 14 Desember 2026. Tahap A mencocokkan klaim dan penyebut. Tahap B memeriksa bukti per klaim di kedua arah. Audit pilot dapat memakai opsi `--claims`. Konfigurasi standar dan persetujuan ekspor tetap sama.

Pengujian utama 8B meloloskan 18/20 ringan, 16/20 luas terstruktur, dan 0/20 bebas. Angka 27B ialah 16/20, 16/20 dan 0/20. Tidak ada perubahan makna yang lolos terhadap A atau B. Kedua model tanpa aturan benar pada 158/180 pasangan. Inferensi 27B memakai waktu 2,66 kali lipat. Pertahankan 8B sebagai pembanding.

Pada eksperimen luring setelah kasus diketahui, pemetaan dan pengambilan konteks mencapai 18/20, 20/20, 17/20 dengan 8B dan 16/20, 20/20, 19/20 dengan 27B. Target 95% per kelompok belum tercapai. Kedua versi eksperimen tetap di luar ekspor. Gunakan set ini sebagai regresi. Tahap berikutnya memerlukan konfirmasi independen atas kalimat pasif, pengaitan sitasi dan bukti yang tersebar.

## Uji L4 terdahulu untuk parafrasa luas

Pada 14 Desember 2026, P2 meloloskan **13/26 parafrasa luas lama dan 6/16 parafrasa luas baru**. Tidak ada perubahan makna yang lolos terhadap sumber atau dalam uji silang pada 68 kasus fiktif. Target awal 19/20 per kelompok belum tercapai. Dua penelaah tetap diperlukan. [Panduan reproduksi](COLAB_P2.md#uji-parafrasa-luas-di-l4) dan [kriteria P2](PILOT.md#parafrasa-luas) menjelaskan cara membaca hasil.

| Set | Ringan lolos P2 | Luas lolos P2 | SEA-LION mengenali parafrasa | SEA-LION mendeteksi perubahan terhadap sumber | Perubahan lolos P2 |
|---|---:|---:|---:|---:|---:|
| 40 utama | 14/20 | 8/20 | 34/40 | 37/40 | 0/40 |
| 12 tambahan | 5/6 | 5/6 | 10/12 | 10/12 | 0/12 |
| 16 baru | — | 6/16 | 15/16 | 14/16 | 0/16 |

[Pencocokan klaim](../recast/indonesian_frames.py) memerlukan kesesuaian seluruh paragraf, dua dukungan dan rentang bukti bernomor lengkap pada jalur tambahan. Ketika kedua versi P2 memeriksa 408 jawaban L4 terbaru yang sama, kelulusan parafrasa luas naik dari 0/42 ke 19/42. Kelulusan suntingan ringan tetap 19/26. Keduanya menahan seluruh perubahan, termasuk 7/68 yang dianggap setara oleh model. Pada 16 kasus baru, 6/8 lolos untuk isi baru yang mengikuti pola dan 0/8 untuk susunan lain. Hasilnya masih terbatas pada bentuk yang dikenali.

Pada 52 kasus regresi, jika jawaban sesi lama dipertahankan, versi baru meloloskan 14/26 parafrasa luas. Saat inferensi diulang, model hanya mengutip sebagian premis f32 sehingga P2 tetap menahannya. Kelulusan ringan turun satu dibandingkan sesi lama karena perubahan putusan model pada f04. Uji saat ini tidak mengubah instruksi maupun bobot. Perbedaan muncul pada 9 dari 312 putusan satu arah yang diulang. Jangan menganggap inferensi pasti identik antarproses.

## Hasil filter otomatis tanpa model

Pada **konfirmasi ketiga**, versi sebelumnya meloloskan dua perubahan makna. Revisi ini menahan keduanya. **Aturan dasar tanpa model meloloskan 0/20 parafrasa luas** dan target minimal 19/20 per kelompok belum tercapai. Semua contoh fiktif dibuat untuk pengujian. Label belum dinilai penelaah medis.

| Set | Parafrasa sah pada `92e4625` | Sah sekarang | Perubahan makna lolos terhadap sumber, dulu → kini |
|---|---:|---:|---:|
| Regresi awal | 270/436 | 290/436 | 0 → 0 |
| Audit sebelumnya, kini regresi | 14/40 | 24/40 | 0 → 0 |
| Konfirmasi 1 | 12/40 | 12/40 | 0 → 0 |
| Konfirmasi 2, kini regresi | 11/40 | 13/40 | 2 → 0 |
| Konfirmasi 3, sesudah perbaikan sitasi | 14/40 | 15/40 | 2 → 0 |

Pada audit yang kini menjadi regresi, 19/20 suntingan ringan dan 5/20 parafrasa luas lolos. Pada konfirmasi kedua, pengukuran pertama menemukan empat kasus bermasalah dalam delapan perbandingan. Dua perubahan lolos terhadap sumber dan dua lainnya hanya terhadap parafrasa sah. Perbaikan memeriksa kata yang berpindah melintasi penghubung saat keterangan awal berpindah, serta arah acuan dan rentang waktu. Setelah perbaikan sitasi, konfirmasi ketiga meningkat dari 14 menjadi 15 suntingan ringan yang lolos dari 20. Aturan menahan 25 parafrasa sah untuk telaah. Sebanyak 37 versi yang berubah masuk telaah dan tiga ditolak. Tidak ada penerimaan salah dalam 160 perbandingan pada 40 kasus tersebut.

[Perbaikan sitasi](../tests/test_p2_citations.py) mencocokkan klaim lengkap pada bentuk aktif, pasif dan urutan laporan yang berubah. Pada f07, perubahan bentuk kalimat dengan [15] diterima. Penggantian [15] dengan [51] tetap ditolak. Pada f22, perpindahan dua temuan antarlaporan tertahan walaupun nomor [25] dan [26] tidak berubah. Usulan mentah dengan klausa tambahan pada uji pertama T4 tetap tertahan. Regresi lama tetap 314/476 parafrasa sah, tanpa perubahan yang lolos dalam 1.904 perbandingan satu arah.

[Pengujian dua arah](PILOT.md#uji-protokol-p2-dengan-teks-fiktif) mencatat aturan, tanggapan tiap arah, alasan penahanan, dan hasil gabungan. Pada konfirmasi ketiga, penilai tiruan yang selalu mendukung memberi tanda `supported` pada lima parafrasa sah tambahan dan enam versi yang berubah terhadap sumber. Tanda tersebut tetap memerlukan telaah. Angka simulasi tidak mengukur performa SEA-LION.

## Hasil SEA-LION pada 40 kasus fiktif

Pengukuran berikut mendahului penambahan pencocokan klaim. Lihat [hasil terbaru](P2_ROUTED.md) untuk versi gabungan.

### Uji ulang dengan bukti bernomor pada 14 Desember 2026

Versi ini meminta [ID kalimat atau rentang bukti](../tools/p2_evidence.py) dan mengambil kutipan dari premis asli. [Aturan baru](../recast/indonesian_bindings.py) memeriksa pelaku, cakupan negasi, batas dan pemilik nilai. Uji memakai L4 dan bobot yang sama dengan uji terdahulu. Model tidak mendapat kunci jawaban. Tidak ada perubahan bobot atau pelatihan. Set 40 kasus menjadi regresi setelah dipakai untuk penyempurnaan.

| Kelompok | Sah dikenali | Perubahan terdeteksi | Perubahan dianggap setara | Kedua versi benar | Sah lolos filter P2 |
|---|---:|---:|---:|---:|---:|
| Ringan | 19/20 | 19/20 | 1/20 | 18/20 | 15/20 |
| Luas | 16/20 | 18/20 | 2/20 | 14/20 | 0/20 |
| Total | 35/40 | 37/40 | 3/40 | 32/40 | 15/40 |

Skor utama meningkat dari 48/80 menjadi 72/80. Putusan tanpa validasi kutipan meningkat dari 63/80 menjadi 72/80. Tidak ada bukti yang gagal validasi format pada 240 penilaian satu arah, dibandingkan 57 pada uji pertama. Di 196 arah, premis hanya terdiri dari satu kalimat. Memilih ID yang sah belum membuktikan relevansi. Model masih menganggap penggantian sitasi pada f07, pertukaran nilai pada f26 dan pembalikan kelompok pada f38 setara dengan sumber. P2 menahan ketiganya.

### Uji terpisah pada 12 kasus baru

Dua belas contoh disusun setelah aturan dan prompt dikunci. SEA-LION mengenali 10/12 parafrasa dan mendeteksi 10/12 perubahan. Kedua versi benar pada 8/12 kasus. Semua pertukaran peran terdeteksi, tetapi model salah menandai dua parafrasa sah pada kategori itu. Model luput pada g06 (besar kenaikan dan nilai akhir) dan g09 (negasi pada dua kejadian). P2 meloloskan 5/12 parafrasa sah dan menahan semua perubahan. Ukuran sampel kecil dan label belum ditelaah ahli. [Prosedur dua set dan reproduksi laporan](COLAB_P2.md#uji-semantik-sea-lion-pada-40-kasus-fiktif).

### Uji awal dengan kutipan bebas pada 13 Desember 2026

[Pengukuran di L4](COLAB_P2.md#uji-semantik-sea-lion-pada-40-kasus-fiktif) memakai SEA-LION v3 8B IT Q6_K, suhu 0, seed 42 dan empat slot. Model menjawab 240 permintaan tanpa label, termasuk pasangan yang ditolak oleh aturan. Satu kasus memiliki dua pasangan utama dengan sumber dan satu uji silang. Skor mempertahankan semua pasangan dalam penyebut dan menerapkan validasi kutipan sebelum menghitung hasil.

| Kelompok | Parafrasa sah dikenali | Perubahan terdeteksi | Perubahan disangka setara | Kedua versi benar | Sah lolos P2 gabungan |
|---|---:|---:|---:|---:|---:|
| Ringan | 15/20 | 16/20 | 2/20 | 10/20 | 11/20 |
| Luas | 11/20 | 6/20 | 6/20 | 5/20 | 0/20 |
| Total | 26/40 | 22/40 | 8/40 | 15/40 | 11/40 |

Sebanyak 48/80 pasangan utama benar (60%). Delapan salah dan 24 tidak mendapat putusan valid, termasuk 14 parafrasa sah dan sepuluh perubahan makna. Pada tingkat arah, 45 kutipan tidak persis dan 12 respons gagal menyalin kalimat hipotesis dengan lengkap dan berurutan. Dalam uji silang, model mendeteksi 27/40 perubahan. Pada f07 dan f22, putusan model atas perubahan terhadap sumber tidak valid meski model mengenali kedua parafrasa sah.

Filter gabungan menahan semua 40 perubahan terhadap sumber. Pada f40, dokter dan bidan bertukar peran tetapi model mendukung kedua arah. Hasil gabungan `supported` tetap berarti telaah. Pada f15, perbedaan antara “turun menjadi 32%” dan “turun sebesar 32%” lolos dari pengamatan model tetapi tertahan oleh aturan. Empat parafrasa yang diterima aturan kembali ke telaah karena bukti model tidak valid. Jangan mengganti syarat penerimaan dengan dukungan model.

## Urutan kerja berikutnya

1. Periksa mengapa model menandai perubahan aktif–pasif sebagai perubahan fakta, terutama R04, serta kesalahan sitasi. Tinjau label yang bisa ditafsirkan berbeda, terutama f21, f22, f23 dan f33. Pertahankan rekaman hasil awal. Gunakan set baru untuk konfirmasi jika hasil ini dipakai menyetel kode atau prompt.
2. Periksa penyebutan ulang angka dan penyebut yang tersirat pada h11, bukti yang terpotong pada f32 dan h05, serta parafrasa bebas di luar pola. Uji setiap perubahan dengan kasus baru. Pertahankan perlindungan terhadap pertukaran peran (h04), angka (f26), kelompok (f38) dan satuan persentase (h12).
3. Tuntaskan dua telaah lokal atas pilot. Usulan batas lanjut ialah sedikitnya 30/40 pasangan latih dan 8/10 dev layak, serta nol perubahan makna kritis yang lolos otomatis. Periksa izin pemrosesan secara terpisah sebelum menggunakan data di lingkungan lain.
4. Ukur B0 berupa draf apa adanya dan B1 berupa SEA-LION tanpa pelatihan Recast di dev yang disetujui. Pisahkan hasil sebelum dan sesudah filter. Target tulisan penulis tetap di luar prompt.
5. P3 mencakup eksperimen LoRA atau QLoRA setelah data, izin dan pembanding siap. P4 mencakup integrasi, perbandingan dengan model dasar dan pemulihan bila kualitas menurun. Uji akhir tetap terpisah dari pengembangan.

## Memeriksa checkout

Jalankan dari akar repo. Tes Python memerlukan akses ke server lokal untuk pengujian web. Rangkaian ini menggunakan data uji dan tidak memerlukan bobot model.

```bash
python3 -B -m unittest discover -s tests -t .
node --check recast/static/app.js
node --test tests/diff.test.cjs
git diff --check
```

Pada revisi ini 409 tes Python dan tes JavaScript lulus. [Uji perbandingan](../tests/test_p2_duel.py) mencakup 360 arah per model. [Uji pengambilan konteks](../tests/test_p2_retrieval.py) memeriksa bahwa dukungan yang bertentangan tidak bisa diubah menjadi penerimaan. [Tes parafrasa luas](../tests/test_p2_frames.py) mencakup dukungan tiruan penuh dan bukti parsial. [Tes verifikasi](../tests/test_p2_score.py) memeriksa 240, 312 dan 408 ID permintaan. Tes regresi penting tersedia di [filter otomatis](../tests/test_automatic_filter.py), [suntingan redaksional](../tests/test_editorial.py), [pengamatan](../tests/test_observations.py) dan [audit makna](../tests/test_pilot_semantics.py). Paket pengukuran lengkap dan arsip hasil per putaran tersimpan di ruang kerja lokal.
