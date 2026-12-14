# P2 | Rencana parafrasa bebas dan evaluasi model

14 Desember 2026 · Rencana awal · [Hasil 60 kasus dan perbandingan 8B dengan 27B](P2_PERBANDINGAN.md) · [Dasar rencana](RECAST_HANDOFF.md#uji-l4-terdahulu-untuk-parafrasa-luas)

**Pertahankan SEA-LION v3 8B sebagai pembanding. Perbaiki cara P2 mencocokkan klaim lebih dahulu.** Uji model yang lebih besar sebagai penilai kedua setelah aturan mampu meneruskan parafrasa yang benar. Keputusan ini menyangkut pemeriksaan makna. Kualitas model sebagai penulis ulang dan kemiripan dengan gaya penulis memerlukan pengujian tersendiri.

## Apa yang membatasi kelulusan

Pengukuran memakai 68 kasus fiktif dan 408 permintaan L4 yang telah selesai. Setiap kasus memuat sumber A, parafrasa sah B dan versi C yang sengaja berubah makna. Filter hanya meloloskan status `accept`. Seluruh hasil tetap perlu persetujuan manusia.

| Kelompok | Dukungan SEA-LION untuk B | B lolos P2 | Simulasi bukti lengkap¹ | Batas P2 saat ini² | Jumlah minimal untuk 95% |
|---|---:|---:|---:|---:|---:|
| Ringan | 23/26 | 19/26 | 19/26 | 21/26 | 25/26 |
| Luas | 36/42 | 19/42 | 21/42 | 22/42 | 40/42 |
| Di dalam kelompok luas, susunan bebas baru | 8/8 | 0/8 | 0/8 | 0/8 | 8/8 |

¹ Putusan model dipertahankan. ID bukti pada salinan lokal diganti dengan rentang yang memuat seluruh premis. Ini menguji dampak cakupan bukti, tanpa membuktikan relevansinya.

² Semua klaim di kedua arah diberi dukungan dan rentang lengkap secara simulasi. Dengan teks, kode dan skema saat ini, inilah kondisi paling menguntungkan untuk lolos. Angka ini hanya berlaku pada set tersebut. Belum ada pengukuran model 27B.

Dari 30 parafrasa sah yang tertahan, 25 masih tertahan pada simulasi kedua. Untuk mencapai target pada set ini, sedikitnya 18 kasus luas dan 4 kasus ringan memerlukan perubahan cara P2 memeriksa klaim. Di sisi lain, dukungan model saat ini baru 36/42 dan 23/26. Selama dukungan dua arah tetap disyaratkan, memperbaiki aturan saja juga belum cukup.

- **Cakupan bukti.** f32 dan h05 lolos saat rentang dilengkapi tanpa mengubah putusan. Pada h05, sumber memisahkan nomor kursi yang benar dan kode gerbong yang keliru. Kutipan kalimat kedua saja hanya membuktikan satu klaim.
- **Putusan model.** f04 dan g01 sudah lolos aturan awal, lalu tertahan saat model menilai bentuk pasif. Pada h13, model keliru membaca pengecualian data dan hanya memilih sebagian premis.
- **Risiko jika seluruh dukungan dianggap aman.** Model menganggap 7/68 perubahan utama setara, termasuk 2/8 kasus susunan bebas baru. Pada h04, pengusul dan pengambil keputusan tertukar. Pada h12, poin persentase berubah menjadi persen. P2 menahan semua perubahan terhadap A dan B. Kedua pengujian menggunakan kembali 68 teks C yang sama.

## Urutan pengembangan

| Tahap | Perubahan dan contoh pengujian | Syarat melanjutkan |
|---|---|---|
| 1. Pecah dan cocokkan klaim | Pisahkan pernyataan yang bisa dinilai sendiri. Simpan posisi teks, pelaku, tindakan, objek, penerima, waktu, kelompok, negasi, kepastian dan sitasi yang terkait. Izinkan satu kalimat memuat beberapa klaim dan sebaliknya. Uji pelaku tersirat, urutan klausa terbalik, dan tindakan yang memiliki pelaku berbeda. | Setiap klaim punya pasangan dalam kedua arah. Tambahan, penghilangan, pertukaran peran atau rujukan ambigu tetap ditahan. Uji pasangan setara dan perubahan minimal pada f01, f05, f12, h03, h04 dan h16. |
| 2. Bedakan nilai dan penyebutan ulang | Pada h11, ikat 80 ke undangan, 60 ke balasan dari 80 undangan, dan 15 ke penolakan dari 60 balasan. “Seluruh balasan itu” boleh menunjuk kembali ke 60 hanya jika jenis, kelompok dan waktunya cocok serta hanya ada satu acuan. | Pertahankan penolakan nilai, satuan dan penyebut yang benar-benar berubah. Uji 15 dari 80, jumlah yang sama pada kelompok lain, penolakan menjadi persetujuan, serta dua kelompok balasan yang sama-sama mungkin dirujuk. |
| 3. Buktikan tiap klaim | Buat daftar klaim dengan ID. Minta ID bukti per klaim, termasuk beberapa bagian terpisah. Ambil setiap kutipan asli beserta posisi karakternya. Jika buktinya sebagian, lakukan paling banyak satu permintaan ulang untuk klaim yang hilang dan catat kedua jawaban. | Cakupan unsur klaim diperiksa secara lokal. Bukti tidak relevan, klaim tanpa bukti atau putusan yang bertentangan tetap memerlukan telaah. Sertakan kasus tiga kalimat dengan bukti pada kalimat pertama dan ketiga serta pengalih pada kalimat kedua. |
| 4. Bandingkan penilai | Jalankan semua penilai pada pasangan yang sama dengan instruksi dan kontrak bukti baru yang dibekukan. Ukur juga aturan baru dengan penilai tiruan yang selalu setuju. | Hentikan promosi versi yang meloloskan satu perubahan makna. Periksa hasil per kelompok dan per risiko. Simpan putusan, biaya dan kasus yang membaik atau memburuk. |

Di [pemeriksa pasangan](../recast/pair_checks.py), h11 terhenti pada `numbers_changed` sebelum ada pemanggilan model di jalur pilot. Buat pemeriksaan khusus pengulangan angka sebelum keputusan itu, dalam tahap percobaan P2 yang terpisah. Pertahankan teks asli dan catat hasil aturan semula. Jangan mengganti hitungan kemunculan dengan himpunan angka unik. Jika hubungan penyebut belum dapat dibuktikan, keputusan semula berlaku.

Gunakan [pencocokan klaim](../recast/indonesian_frames.py) untuk bentuk yang sudah teruji. Tambahkan pencocokan per klaim yang bisa dipakai lintas topik. [Kontrak bukti](../tools/p2_evidence.py) dan [keputusan gabungan](../tools/pilot_semantics.py) harus membedakan bukti lengkap, bukti tidak cukup, dan konflik fakta. Pertahankan aturan ekspor dan dua penelaah.

## Pilihan model untuk Colab L4

| Penilai | Peran yang diusulkan | Persiapan |
|---|---|---|
| Llama SEA-LION v3 8B IT Q6_K | Kontrol untuk menilai dampak aturan serta instruksi baru | Identitas model dan bobot sudah terkunci. Ulangi pada format baru. |
| [Gemma SEA-LION v4 27B IT](https://docs.sea-lion.ai/models/sea-lion-v4) | Kandidat utama untuk memeriksa peran, pengecualian dan bukti lintas kalimat | Alias `recast-sealion27` sudah ada. [Berkas Q4_K_M](https://huggingface.co/aisingapore/Gemma-SEA-LION-v4-27B-IT-GGUF/blob/main/Gemma-SEA-LION-v4-27B-IT-Q4_K_M.gguf) berukuran 16,5 GB. |
| [Qwen3 14B](https://huggingface.co/Qwen/Qwen3-14B-GGUF) | Kandidat di luar SEA-LION bila 27B tidak muat, terlalu mahal, atau gagal pada kasus yang sama | [Berkas Q4_K_M](https://huggingface.co/Qwen/Qwen3-14B-GGUF/tree/main) berukuran 9 GB. Uji mode tanpa penalaran tambahan dan validitas keluaran JSON. |

AI Singapore menyebut inferensi bahasa dan parafrasa sebagai kegunaan 27B. [SEA-HELM](https://docs.sea-lion.ai/benchmarks/sea-helm) mengukur penalaran, termasuk IndoNLI. Pengujian Recast juga menuntut bukti per klaim, pengikatan angka dan keputusan dua arah. Selisih skor 8B dan 27B akan mencerminkan perubahan keluarga dasar, pelatihan dan kuantisasi sekaligus.

**Uji kelayakan lebih dulu.** [Daftar model](../config/colab-models.json) memuat 27B, tetapi [pengunduh](../tools/colab_setup.py), [pemeriksaan runtime](../tools/colab_smoke.py) dan [verifikasi skor](../tools/p2_score.py) masih mengunci 8B. Tetapkan revisi dan SHA-256 per model, periksa ruang disk sesuai ukuran aktual, verifikasi templat, tokenisasi dan model yang menjawab. Pisahkan hasil serta checkpoint tiap model.

Pada sesi L4 terakhir tersedia 22.564 MiB VRAM bebas sebelum pemuatan. Ukuran berkas saja belum memastikan model beserta cache dan ruang kerja akan muat. Muat satu model bergantian. Mulai dengan satu slot dan konteks 4.096 token per permintaan, termasuk keluaran. Uji empat triplet fiktif dengan panjang berbeda (24 arah) sebelum menambah slot. Hentikan jika model terpotong, gagal dimuat penuh di GPU, atau skema bukti gagal. Jangan mengganti GPU secara diam-diam.

## Desain uji dan keputusan

1. **Regresi lokal.** Pertahankan 68 kasus sebagai data pengembangan. Uji ulang dengan 408 jawaban lama sejauh formatnya sesuai. Periksa pula 636 kasus tiruan yang ada dengan penilai selalu setuju, termasuk pemeriksaan negatif dua arah. Koleksi ini mencakup 68 kasus tersebut. Perbaiki aturan dahulu jika batas optimistis masih di bawah 95% pada tiap kelompok.
2. **Pisahkan efek aturan, bukti dan model.** Bandingkan aturan lama dan baru dengan jawaban 8B lama yang sama. Uji 8B dengan format bukti baru. Bandingkan 8B dan 27B dengan format baru yang sama. Semua penilai menerima teks mentah tanpa ID kasus, label, atau putusan aturan. Simpan hasil pertama dan hasil setelah permintaan ulang secara terpisah. Bila kontrak berbeda, jangan mengisi bukti lama secara otomatis dalam evaluasi utama.
3. **Konfirmasi terpisah.** Setelah kode, model, instruksi dan kebijakan penggunaan penilai kedua dibekukan, gunakan 60 triplet fiktif baru. Siapkan 20 ringan, 20 luas dengan struktur yang dikenal dan 20 luas dengan susunan bebas. Gunakan sumber, topik dan struktur yang berbeda dari data pengembangan. Seimbangkan peran, negasi, angka, waktu dan sitasi. Minta dua penelaah memeriksa label secara independen sebelum melihat hasil. Selesaikan perbedaan pendapat terlebih dahulu. Setelah hasil dipakai menyetel sistem, pindahkan set itu ke regresi.
4. **Syarat awal.** P2 harus meloloskan minimal 19/20 versi sah di setiap kelompok dan nol perubahan terhadap A maupun B. Hasil ragu, gagal validasi dan telaah tetap di penyebut. Hitung pertukaran peran, negasi, angka, satuan, kepastian dan sitasi secara terpisah. Laporkan ketepatan model mentah, kelengkapan dan relevansi bukti, kelulusan P2, kasus yang berubah, waktu dan CCU per 100 kasus. Ulangi kasus yang hasilnya tidak konsisten pada data pengembangan. Angka 19/20 adalah syarat awal, belum membuktikan tingkat keberhasilan 95% pada penggunaan nyata.
5. **Keputusan adopsi.** Pertahankan 8B bila memenuhi syarat dengan biaya lebih rendah. Jika manfaat 27B terkonsentrasi pada klaim rumit, uji alur 8B lalu 27B hanya untuk bukti belum lengkap atau tafsir yang meragukan. Konflik angka atau fakta yang terbukti dan pertentangan antarpenilai tetap masuk telaah. Gunakan 27B sebagai penilai utama hanya bila ada keunggulan konsisten pada kelompok terlemah, tanpa tambahan kelolosan salah. Konfirmasikan pada set baru yang lebih besar sebelum penggunaan rutin, misalnya 100 kasus per kelompok. Jika keduanya gagal, pertahankan telaah dan perbaiki penyebab kegagalan.

Untuk 60 triplet, satu penilai memerlukan 360 penilaian satu arah sebelum percobaan ulang. Uji sebelumnya memakai 480,49 detik untuk 408 arah pada 8B. Dengan laju dan tarif lama yang sama, 360 arah setara sekitar 0,32 CCU untuk inferensi saja. Persiapan, unduhan, perubahan panjang jawaban dan percobaan ulang dapat mengubah total. Ukur kebutuhan 27B dari uji 24 arah, lalu perbarui estimasi sebelum memperbesar uji. Jangan gunakan naskah privat atau uji akhir Recast di Colab.

## Reproduksi diagnosis

Dari folder kerja yang memuat `repo/`, jalankan `python3 -B filter_auto/diagnose_p2_limits.py`. Skrip memverifikasi ulang skor dari notebook dan hasil asli sebelum membangun dua simulasi di memori. Hasil tersimpan di `filter_auto/round6_p2_limits.json`. Tidak ada pemanggilan model, penggunaan kuota, perubahan filter produksi, atau perubahan keputusan manusia pada tahap perencanaan ini.
