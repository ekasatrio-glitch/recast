# P2 · Perbandingan SEA-LION 8B dan 27B

14 Desember 2026 · Pengujian teks fiktif berbahasa Indonesia di satu NVIDIA L4.

## Hasil yang menentukan pilihan model

**Pertahankan SEA-LION 8B sebagai pembanding utama.** Keduanya menjawab benar 158 dari 180 pasangan (87,8%) tanpa filter. Inferensi 27B memerlukan waktu 2,66 kali lipat. P2 dengan aturan yang dikunci sebelum penyusunan 60 kasus baru menerima 34/60 versi sah dengan 8B dan 32/60 dengan 27B. Keduanya menahan seluruh perubahan terhadap sumber (0/60 lolos) dan terhadap parafrasa sah (0/60 lolos). Pembalikan urutan teks juga tidak meloloskan perubahan.

| Kelompok | B didukung 8B | B didukung 27B | B lolos P2 + 8B | B lolos P2 + 27B | Batas aturan dengan penilai selalu setuju |
|---|---:|---:|---:|---:|---:|
| Ringan | 18/20 | 16/20 | 18/20 | 16/20 | 20/20 |
| Luas terstruktur | 20/20 | 20/20 | 16/20 | 16/20 | 17/20 |
| Bebas | 19/20 | 20/20 | 0/20 | 0/20 | 0/20 |

Angka nol pada kelompok bebas berasal dari batas pencocokan aturan. Kedua model sama-sama memberi dukungan lengkap dengan bukti yang lolos pemeriksaan otomatis pada 15/20 versi bebas. Pada kelompok ringan, 8B meloloskan R03, R11, dan R20 yang tertahan dengan 27B. Hanya 27B yang meloloskan R02. R04 tertahan pada keduanya. Dalam beberapa jawaban model, alasannya menyebut fakta tetap sama saat kalimat dipasifkan, tetapi putusan akhirnya menyatakan perubahan makna. Putusan tersebut dipertahankan.

**Risiko terbesar ada pada sitasi.** Masing-masing model tanpa P2 mendukung 13/60 perubahan terhadap A, termasuk 8 dari 12 perubahan sitasi. Terhadap B, angkanya 6/60 untuk 8B dan 5/60 untuk 27B. Jika dihitung per teks C unik yang didukung terhadap A atau B, ada 14 kasus pada 8B dan 15 pada 27B. Ketiadaan kelolosan salah pada uji ini tidak menjamin risiko nol di luar sampel.

### Perbaikan yang diuji setelah kasus diketahui

Dua pengujian ulang lokal memakai jawaban model yang sama. Langkah pertama membandingkan hubungan lengkap antarklaim dan memeriksa dukungan yang dipilih model. Langkah kedua menambahkan kutipan dari sumber jika ada kaitan yang dapat dibuktikan dengan pernyataan yang sudah didukung. Bukti tambahan memiliki penanda asal tersendiri dan tidak ditulis ke jawaban model. Ketidaksepakatan model, bukti yang salah sasaran, dan hubungan yang belum bisa dibuktikan tetap ditahan.

| Metode | Ringan | Luas terstruktur | Bebas | Jumlah sah | C lolos vs A | C lolos vs B |
|---|---:|---:|---:|---:|---:|---:|
| Pemetaan, 8B | 18/20 | 18/20 | 13/20 | 49/60 | 0/60 | 0/60 |
| Pemetaan, 27B | 16/20 | 18/20 | 15/20 | 49/60 | 0/60 | 0/60 |
| Pemetaan dan pengambilan konteks, 8B | 18/20 | 20/20 | 17/20 | 55/60 | 0/60 | 0/60 |
| Pemetaan dan pengambilan konteks, 27B | 16/20 | 20/20 | 19/20 | 55/60 | 0/60 | 0/60 |

**Target belum tercapai.** Kedua metode di atas dikembangkan setelah contoh dilihat dan khusus untuk diagnosis. Hasil 19/20 pada 27B belum merupakan konfirmasi independen. U09 dan U12 pulih untuk kedua model setelah konteks penyebut ditautkan. Pada B02, sumber tentang penitipan dan penerimaan tersebar di kalimat pertama dan ketiga. Model 27B mendukung maknanya di kedua arah, sedangkan 8B memberi putusan berbeda. B08 tetap tertahan karena hubungan antara pilihan loket dan kewajiban mendaftar daring belum dipastikan.

Untuk putaran berikutnya, prioritaskan pengujian tersendiri atas perubahan aktif–pasif dengan pelaku dan sasaran yang sama atau tertukar. Pisahkan pertanyaan tentang perubahan bentuk dari pertanyaan tentang perubahan fakta. Pertahankan pengikatan sitasi ke temuan. Bandingkan lagi pada topik dan konstruksi baru yang dilabeli dua penelaah secara terpisah. Uji 27B sebagai penilai kedua untuk hubungan lintas kalimat hanya jika manfaatnya tetap muncul pada data baru. Selama model berbeda pendapat, teruskan ke telaah.

### Waktu dan penggunaan sumber daya

| Model | Lapisan di L4 | Kalibrasi 24 arah | Total inferensi | Ulang | Invalid | Estimasi CCU inferensi | CCU per 100 kasus |
|---|---:|---:|---:|---:|---:|---:|---:|
| 8B | 33/33 | 74,30 dtk | 497,52 dtk | 32 | 0 | 0,377 | 0,629 |
| 27B | 63/63 | 190,47 dtk | 1.321,96 dtk | 29 | 0 | 1,002 | 1,671 |

Total 720 arah dan 61 pengulangan menghasilkan 781 jawaban. Tidak ada checkpoint yang dipakai ulang. Permintaan ulang melengkapi bukti untuk satu arah A–B pada 8B dan nol pada 27B. Pemeriksa mengukurnya dari jawaban positif yang semula kurang lengkap dan akhirnya positif tanpa kekurangan.

Sebelum penilaian pertama, log standar server tidak mencetak jumlah lapisan. Pemeriksa menghentikan proses. Tingkat log dinaikkan ke 4 dan paket diverifikasi ulang pada VM yang sama. Hanya pengaturan log server dan hash manifest yang berbeda. Paket asli beserta sel perbaikan tersimpan dalam notebook eksekusi. Notebook mandiri terbaru langsung memuat perubahan yang sama.

Pada tarif 2,73 CCU/jam, proses utama sesudah perbaikan berjalan 1.897,05 detik dengan estimasi 1,439 CCU. Angka ini mengecualikan kompilasi awal dan waktu VM terhubung di luar proses. Saldo pada panel Colab turun dari 196,22 ke 194,04 CCU, selisih teramati 2,18 CCU. Setelah runtime dilepas, panel menunjukkan 0 sesi aktif dan tarif 0 CCU/jam.

### Pemeriksaan pada data pengembangan lama

Pada simulasi penilai yang selalu setuju, tidak ada kelolosan salah pada 2.544 pengujian arah negatif dari 636 kasus terdahulu. Batas penerimaan yang disimulasikan pada 68 kasus pengembangan ialah 26/26 ringan dan 40/42 luas. Hanya 48 pasangan sah memiliki pembagian klaim yang identik dengan format bukti sebelumnya. Dengan jawaban lama yang sama pada pasangan tersebut, P2 berubah dari 15 menjadi 17 penerimaan pada 20 kasus ringan dan dari 13 menjadi 15 pada 28 kasus luas. Hasil ini tidak mencakup 20 pasangan sisanya.

## Protokol

Pertanyaan utamanya ialah berapa banyak parafrasa sah yang bisa melewati P2 tanpa menerima perubahan makna. Perbandingan ini mengukur penilai semantik. Kemampuan meniru gaya penulis atau mutu model saat menulis ulang memerlukan uji tersendiri.

- **Tahap A.** [Pencocokan klaim](../recast/indonesian_claims.py) menyimpan posisi klausa, pelaku, tindakan, objek, penerima, penyangkalan, waktu dan sitasi. Pencocokan ganda atau rujukan yang belum bisa dibuktikan tetap tertahan. Pengecualian sempit atas `numbers_changed` mengharuskan kelompok induk, subkelompok, penyebut, jumlah dan hasil tetap sama. Status aturan asli di kedua arah selalu disimpan.
- **Tahap B.** [Pemeriksaan bukti](../tools/p2_claims.py) memberi setiap klaim ID tersendiri. Model dapat menunjuk, misalnya, ke P1 dan P3. Tiap kutipan diambil utuh dari teks asli dan disimpan dengan posisi awal dan akhir. Hanya jawaban yang seluruhnya positif tetapi kekurangan bukti yang mendapat satu permintaan ulang. Putusan berubah, ragu atau invalid tidak dipanggil ulang untuk mencari jawaban yang lebih menguntungkan.
- **Jalur penggunaan.** Mode `semantic --claims` untuk audit pilot bersifat opsional. Konfigurasi standar, aturan ekspor, label manusia, korpus asli, data uji privat dan model penulis ulang tetap terpisah. Pengujian ini tidak melakukan pelatihan.
- **Pembanding.** SEA-LION v3 Llama 8B IT Q6_K dan SEA-LION v4 Gemma 27B IT Q4_K_M menggunakan [bobot yang dikunci](../config/colab-models.json), instruksi yang sama, temperatur nol, seed 42, konteks 4.096 dan batas keluaran 1.536 token. Setiap permintaan berisi satu pesan pengguna tanpa riwayat. Templat obrolan dan tokenisasi mengikuti bobot masing-masing. Selisih skor mencerminkan semua perbedaan itu sekaligus.

[Enam puluh kasus baru](../tests/fixtures/p2_comparison60.jsonl) dibagi rata menjadi parafrasa ringan, luas terstruktur, dan bebas. Dalam setiap kelompok terdapat masing-masing empat kasus peran, negasi, angka, waktu dan sitasi. Versi A adalah sumber, B parafrasa sah yang dimaksudkan, dan C perubahan yang disengaja. Label disusun saat pengembangan dan belum diperiksa dua penelaah independen. Sebagian bentuk terstruktur mengikuti keluarga konstruksi yang sudah dikenal. Hasil belum mengukur tingkat keberhasilan pada populasi nyata.

[Notebook](../tools/p2_duel.py) hanya mengirim kode terpilih dan teks fiktif tanpa kunci jawaban, ID kasus, jenis risiko atau hasil aturan. Kedua model menerima urutan pasangan yang sama. Perbandingan A dengan B, A dengan C, serta B dengan C masing-masing dijalankan dua arah, termasuk pasangan yang sudah ditolak aturan. Totalnya 360 penilaian per model, di luar permintaan ulang. Empat triplet dengan panjang berbeda termasuk dalam hitungan tersebut. Sebanyak 24 arah pertama dijalankan satu demi satu sebelum menggunakan beberapa slot. Seluruh lapisan masing-masing model harus masuk GPU. Kedua model dimuat bergantian.

Model dinilai mendukung kesetaraan bila kedua arah memberi dukungan. Satu putusan berubah cukup untuk mendeteksi perbedaan. Putusan ragu dan keluaran invalid tetap dihitung dalam penyebut. Kelulusan P2 juga memerlukan bukti lengkap dan hubungan antarklaim yang cocok. Target sementara adalah minimal 19/20 B pada **setiap** kelompok, dengan nol C yang lolos terhadap A maupun B dalam kedua urutan. Kedua jenis uji negatif memakai 60 teks C yang sama. Hasil 19/20 tidak menjamin tingkat keberhasilan populasi 95%.

## Reproduksi

Dari akar repo, buat paket yang dikunci. Simpan salinan mandiri yang dipakai pada saat pengujian. Untuk replikasi historis, gunakan arsip kode pada saat pengujian.

```bash
python3 -B -m tools.p2_duel
```

Unggah hanya `Recast_P2_duel.ipynb` ke Colab. Pilih L4 dan RAM tinggi. Pastikan nama GPU pada keluaran pemeriksaan benar, kemudian isi kolom anggaran dengan saldo, tarif per jam, dan batas proses dalam unit komputasi. Unduhan kedua bobot menggunakan direktori sementara VM tanpa memasang Drive. Pengatur waktu membatasi proses. VM dapat mengonsumsi kuota selama masih terhubung. Hasil tiap arah disimpan per model untuk pemulihan pada VM yang sama. Cocokkan SHA-256 hasil yang diunduh dengan keluaran terakhir sebelum memutus dan menghapus runtime.

Untuk mengulang laporan dari arsip lokal, ekstrak `filter_auto/round7_final_source.zip` ke direktori baru. Arsip menyertakan kode pengukuran, data fiktif, notebook awal, notebook berjalan, salinan eksekusi, jawaban asli, dan hasil untuk pembandingan. Dari direktori hasil ekstraksi, `python3 -B filter_auto/audit_round7.py` memeriksa ulang laporan tanpa menjalankan notebook. Catatan eksekusi tersimpan terpisah dari notebook mandiri.

Penilaian berikut berjalan luring. Jalankan dari akar repo dengan berkas hasil dan notebook asli di folder induk.

```bash
python3 -B -m tools.p2_duel_score ../Recast-P2-duel.json ../Recast_P2_duel.ipynb ../filter_auto/round7_score.json
python3 -B -m tools.p2_projection ../Recast-P2-duel.json ../Recast_P2_duel.ipynb ../filter_auto/round7_projection.json
python3 -B -m tools.p2_retrieval ../Recast-P2-duel.json ../Recast_P2_duel.ipynb ../filter_auto/round7_retrieval.json
python3 -B -m tools.p2_duel_report ../Recast-P2-duel.json ../Recast_P2_duel.ipynb ../Recast-P2-duel.html
python3 -B -m unittest discover -s tests -t .
```

[Pemeriksa lokal](../tools/p2_duel_score.py) memeriksa arsip, identitas bobot, GPU, jumlah lapisan, parameter, keterkaitan jawaban dengan permintaan, jejak percobaan ulang dan cakupan bukti. Kunci jawaban hanya dipakai di komputer lokal. Estimasi CCU per model memakai lama inferensi termasuk 24 arah pertama. Biaya persiapan bersama disajikan terpisah. Hasil tiap model yang terhenti lalu dilanjutkan perlu dibaca bersama jumlah checkpoint yang dipakai ulang.

## Batas penggunaan

Percobaan tambahan [pemetaan hubungan](../recast/indonesian_projection.py) disusun setelah melihat contoh kasus. Versi ini memeriksa antara lain penerima dan perantara, subjek implisit, cakupan waktu, penyebut bertingkat dan selisih poin persentase yang bisa dihitung. [Pemutaran ulang](../tools/p2_projection.py) mempertahankan putusan mentah setiap model dan menggunakan bukti yang memang dipilih. [Pengambilan konteks](../tools/p2_retrieval.py) mencatat tambahan bukti secara terpisah bersama posisi asli dan jenis hubungan. Kandidat ini hanya tersedia dalam analisis luring. Jangan mengganti keputusan standar dengannya atau mengklaim hasilnya sebagai konfirmasi independen. Keenam puluh kasus tersebut selanjutnya menjadi data regresi.
