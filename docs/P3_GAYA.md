# Recast P3 | Belajar gaya penulis dengan QLoRA

14 Desember 2026 · [Notebook mandiri](../notebooks/recast_p3_qlora.ipynb) · [Persiapan pasangan](LORA_DATA.md) · [Hasil P2](P2_INDEPENDEN.md)

Gunakan SEA-LION 8B untuk percobaan pertama. Pertahankan pemeriksa P2 8B dan 27B secara terpisah dengan bobot tetap. Pertanyaan utamanya ialah apakah adapter membuat draf lebih mirip tulisan penulis tanpa mengubah isi. Uji satu langkah hanya membuktikan bahwa perangkat dan kode berfungsi.

## Bukti pelaksanaan 14 Desember 2026

[Hasil satu langkah](../../filter_auto/p3_sealion8_probe.json) · [Arsip dari Colab](../../filter_auto/p3_sealion8_probe.zip) · [Catatan dan sidik berkas](../../filter_auto/p3_session.json) · [Pemeriksaan lokal](../../filter_auto/p3_style_checks.json)

Pada sesi sementara Colab T4, kode pemeriksaan dan pemuatan model dari notebook memuat empat bagian bobot SEA-LION 8B. Percobaan pertama menemukan sepuluh tensor gradien yang tidak berhingga pada FP16. Proses berhenti sebelum pembaruan. Selanjutnya, skrip revisi memeriksa 64 matriks LoRA B yang masih nol dan memakai bobot yang sudah termuat. Skala awal 128 berhasil pada langkah pertama. Bila terjadi luapan, kode menghapus gradien, membagi skala dengan empat dan mengulang seluruh batch maksimal enam kali. Bila tetap gagal, proses berhenti. Uji CPU terpisah memicu luapan secara sengaja dan memverifikasi satu pembaruan setelah skala turun dari 128 menjadi 32.

| Ukuran | Hasil |
|---|---|
| Data | 1 pasangan fiktif untuk latihan dan 1 pasangan berbeda untuk validasi |
| Parameter LoRA yang dilatih | 3.407.872 |
| Loss validasi sebelum dan sesudah | 0,84488 dan 0,81144 |
| Puncak alokasi GPU PyTorch sejak awal percobaan ulang | 9.182 MiB |
| Waktu langkah uji beserta validasi dan penyimpanan, di luar instalasi serta pemuatan model | 3,113 detik |
| Saldo yang ditampilkan sebelum dan setelah sesi | 189,99 dan 189,85 unit |
| Sesi aktif setelah penghentian | 0 |

Saldo panel dapat terlambat diperbarui. Hasil ini hanya menguji eksekusi pada paragraf pendek. Kode pelatihan dan ekspor yang berhasil telah dimasukkan ke notebook. Pengujian T4 dilakukan dalam dua langkah pada satu sesi. Uji CPU dengan model kecil berbobot acak memeriksa muat ulang adapter dari disk. Pada kedua model besar, uji lokal memeriksa templat dan batas token menggunakan berkas tokenizer.

## Gemma 4 31B pada satu NVIDIA L4

[Arsip asli](../../filter_auto/p3_gemma31_probe.zip) · [Hasil QLoRA](../../filter_auto/p3_gemma31_probe.json) · [Suntingan lengkap](../../filter_auto/p3_gemma31_inference.json) · [Audit](../../filter_auto/p3_gemma31_audit.json)

**Layak secara teknis untuk uji pendek. Pertahankan sebagai kandidat eksperimen.** Tiga alokasi awal diganti Colab dengan T4 dan dilepas tanpa pemuatan 31B. Pada alokasi L4, pemeriksaan perangkat menunjukkan 22.564 MiB bebas dari 23.034 MiB. Sesi menggunakan Unsloth 2026.12.8, Transformers 5.18.0, PyTorch 2.14.1+cu130, BF16 dan bobot 4-bit. Unsloth menggunakan perhatian PyTorch dan melaporkan pemindahan sebagian gradien untuk menghemat memori. Parameter model terdeteksi pada CUDA. Tidak ada pemasangan Drive.

| Pengukuran | Hasil |
|---|---|
| Panjang pasangan fiktif latih dan validasi | 252 dan 254 token termasuk instruksi |
| Jumlah pembaruan dan parameter LoRA yang dilatih | 1 pembaruan, 5.478.400 parameter |
| Loss pada satu pasangan validasi | 2,34593 sebelum dan 2,34739 sesudah |
| Puncak alokasi dan reservasi PyTorch pada probe | 18.567 MiB dan 18.840 MiB |
| Durasi probe setelah pemuatan model | 126,013 detik termasuk kompilasi yang terjadi dalam proses |
| Inferensi dasar pada satu paragraf lain | 270 token masukan, 39 token keluaran, 19,666 detik, puncak 18.866 MiB |

Loss validasi naik sekitar 0,00146. Pengamatan tunggal ini tidak cukup untuk menyimpulkan manfaat atau penurunan mutu. Jangan membandingkan nilai loss absolut dengan SEA-LION karena pembagian token berbeda. Batas 512 token merupakan konfigurasi. Kemampuan melatih pada panjang penuh, penggunaan memori berulang dan ketahanan pada dokumen nyata belum terukur.

Pada uji suntingan terpisah dengan adapter dimatikan, Gemma mempertahankan 17 dari 40, rujukan [6] dan [9], serta negasi. Namun, “Tim tidak menilai apakah …” berubah menjadi “Penilaian mengenai … tidak dilakukan”. Teks baru menghilangkan pelaku dan berpotensi memperluas pernyataan. Perlindungan angka dan format lolos. Pemeriksa aturan menetapkan telaah, termasuk pada simulasi ketika bukti model diasumsikan lengkap. Contoh ini terpisah dari 60 kasus P2. Tidak ada klaim bahwa SEA-LION memeriksa suntingan Gemma tersebut.

Untuk mengulang, gunakan `gemma31` dan `probe` pada sesi L4 kosong. Keberhasilan proses harus diperiksa melalui berkas hasil, sekalipun loss naik. [Sel inferensi](../../filter_auto/gemma31_inference.py) dijalankan setelah probe di kernel yang sama. Unduh hasilnya sebelum mengakhiri sesi. Seluruh data di sini fiktif. Dari folder utama proyek, `python3 -B filter_auto/gemma31_audit.py` memeriksa arsip, konfigurasi, sidik skrip, token akhir dan pemeriksaan lokal.

## Dari tulisan asli ke tugas menyunting

[Flavio Copes](https://flaviocopes.com/train-lora-writing-style/) membandingkan tulisan lama dengan tulisan berbantuan AI, membuat pasangan draf dan tulisan asli, lalu menilai hasil penyuntingan. Berikut penerapannya pada naskah akademik Indonesia.

1. Pilih versi naskah yang dipastikan ditulis sendiri dan diizinkan untuk tujuan ini. Catat asal dan riwayat revisi. Tahun terbit saja tidak membuktikan kepengarangan. Pisahkan karya bersama, suntingan pihak lain, dan keluaran AI yang meragukan.
2. Kelompokkan naskah, versi revisi dan turunan yang berkerabat sebelum membagi data. Gunakan `train` untuk pembaruan, `dev` untuk pemilihan checkpoint, dan simpan uji akhir terpisah. Kunci uji akhir tidak masuk notebook.
3. Pasangkan draf awal yang setara dengan paragraf asli. Bila draf asli tidak tersedia, gunakan variasi sintetis Recast yang sudah ada, yaitu formal, klise, panjang, atau ringkas. Catat asalnya. Pertahankan paragraf asli persis sebagai jawaban. Singkirkan pasangan yang menambah fakta, menghapus batasan, atau menukar pelaku. Jangan memperbaiki target agar sesuai dengan draf yang keliru.
4. Ukur dulu selisih gaya antara draf dan tulisan asli. Audit menghitung persentase paragraf satu kalimat dan minimal tiga kalimat, median dan simpangan baku panjang kalimat, kata pembuka, perkiraan pasif berawalan di-, serta frasa klise per 1.000 kata. Bandingkan bagian dan jenis naskah sepadan. Profil ini bersifat deskriptif. Perkiraan pasif dapat salah dan angka dari blog berbahasa Inggris tidak menjadi sasaran Recast.
5. Latih penyunting hanya pada prosa. Instruksi, judul bagian, glosarium, draf serta konteks tetangga mengikuti format inferensi medis. Konteks berasal dari draf yang diterima dan benar-benar bersebelahan. Label instruksi dan masukan diisi `-100`. Hanya jawaban beserta penanda akhir yang dihitung dalam loss. Bila batas token tidak cocok atau pasangan terlalu panjang, proses berhenti tanpa memangkas jawaban.
6. Tinjau perubahan secara berdampingan. Periksa kembali seluruh angka, negasi, hubungan sebab-akibat, cakupan sitasi dan peran. Judul, daftar, tabel, blok kode dan paragraf ganda tidak menjadi contoh prosa. Pemeriksaan konservatif juga membandingkan elemen Markdown, LaTeX dan fakta yang dikenali. Pemeriksa otomatis dapat melewatkan perubahan makna.

## Profil satu GPU

| Model | GPU | Presisi komputasi | Rank dan alpha | Batas total token | Memori bebas minimum | Mode |
|---|---|---|---|---:|---:|---|
| SEA-LION 8B | T4 | FP16 | 8 dan 16 | 1.024 | 12.500 MiB | probe, fit |
| SEA-LION 8B | L4 | BF16 | 16 dan 32 | 1.536 | 16.000 MiB | probe, fit |
| Gemma 4 31B | L4 | BF16 | 4 dan 8 | 512 | 21.000 MiB | probe fiktif |

Batas memori merupakan pemeriksaan awal. Panjang urutan, versi CUDA, alokasi sementara dan paket lain menentukan apakah eksekusi muat. Matikan sesi lama setelah mengamankan hasil. Pilih GPU secara eksplisit. Semua profil membatasi satu GPU, satu pasangan per microbatch, dan adapter pada `q_proj` serta `v_proj`. SEA-LION memakai NF4 4-bit dengan kuantisasi ganda. Untuk `fit`, nilai awal eksperimen ialah dua epoch, akumulasi delapan pasangan, AdamW dengan laju belajar 0,00003, pemotongan norma gradien pada 1,0 dan seed 42. Loss ditimbang menurut jumlah token jawaban. Konfigurasi T4 dan L4 berbeda sehingga pengukuran keduanya belum mengisolasi dampak GPU.

[Google Gemma 4 31B IT](https://huggingface.co/google/gemma-4-31B-it) merupakan kandidat penyunting tambahan. [Panduan Unsloth](https://unsloth.ai/docs/models/gemma-4/train) menyebut kebutuhan sekitar 22 GB untuk QLoRA 31B dalam konfigurasinya. Percobaan menggunakan [versi 4-bit Unsloth](https://huggingface.co/unsloth/gemma-4-31B-it-unsloth-bnb-4bit) dan hanya memperbarui bagian bahasa. Belum ada bukti 31B lebih baik untuk bahasa Indonesia atau lebih aman daripada 8B. Ukur pada panjang paragraf yang mewakili korpus sebelum mempertimbangkan pelatihan. Jika Colab memberikan GPU pengganti, pemeriksaan perangkat menolak menjalankan 31B di luar L4.

## Menjalankan uji fiktif

1. Di Colab, buka notebook mandiri pada sesi baru. Pilih T4 atau L4 di menu **Runtime → Change runtime type**. Periksa **Resources** untuk saldo dan tarif. Mesin tersambung dapat memakai kuota selama menunggu.
2. Jalankan semua sel dengan `MODE = "periksa"` untuk membaca GPU. Mode awal ini tidak memasang paket atau mengambil bobot. Untuk percobaan, pilih `MODEL = "sealion8"` dan `MODE = "probe"`. Jalankan kembali dari awal dan ketik `MULAI` saat diminta. Gunakan sesi baru jika mengganti keluarga model.
3. Probe memakai satu pasangan fiktif untuk latihan dan satu pasangan lain untuk validasi. Mesin memeriksa keberadaan lapisan 4-bit, gradien, perubahan parameter dan pemulihan checkpoint. ZIP probe hanya memuat `result.json`. Parameter hasil satu langkah tidak dibagikan.
4. Dari akar repo, cocokkan ZIP dengan SHA-256 yang dicetak oleh Colab menggunakan perintah berikut. Verifikasi memeriksa identitas data fiktif, profil GPU, langkah dan loss. Setelah hasil aman, pilih **Runtime → Disconnect and delete runtime** untuk sesi ini. Jangan mengandalkan akhir eksekusi sel untuk menghentikan biaya.

```sh
python3 -B -m tools.style_lora verify-probe /lokal/Recast-sealion8-probe.zip --sha256 "$SIDIK_ZIP"
```

## Setelah konfirmasi P2 dan izin data

Pada [putaran 11](P2_INDEPENDEN.md), calon menerima 7/20 ringan, 1/20 luas terstruktur dan 1/20 bebas. Tidak ada dari 60 kontrol perubahan makna yang lolos. Skor bebas 17/20 pada putaran 10 dan 19/20 pada pemutaran ulang pengembangan tidak terulang di sampel baru. Tunggu uji baru yang memenuhi 95% per kelompok tanpa kebocoran perubahan makna, telaah dua penelaah independen, izin penggunaan data dan pembanding sebelum menjalankan `fit` pada korpus penulis.

Dari akar repo, gunakan folder pengembangan hasil [build](LORA_DATA.md). Audit bersifat lokal. Periksa ringkasan tiap bagian, distribusi variasi, status pilot, asal data dan sidik laporan.

```sh
python3 -B -m tools.style_lora audit /lokal/kerja
```

Setelah persetujuan untuk versi tersebut, gunakan `report_sha256` yang ditelaah. Sidik memastikan versi cocok. Persetujuan dan keabsahan sumber harus diverifikasi secara terpisah. Perintah berikut menulis satu file baru dengan izin 0600 di luar repo.

```sh
python3 -B -m tools.style_lora prepare /lokal/kerja \
  --approved-report "$SIDIK_LAPORAN" --out /privat/pasangan.json
```

Paket hanya mencakup train dan dev yang diterima beserta identitas tersamar. **Teks, glosarium dan konteks tetap privat.** Periksa izin unggah ke Colab dan hilangkan data pasien sebelum menyiapkan pasangan. Jangan mengunggah sumber mentah, laporan internal atau data uji akhir. Notebook tidak memasang Drive.

Pada sesi baru pilih `sealion8` dan `fit`. Salin `job_sha256` yang dicetak oleh `prepare` ke `PAKET_SHA256`. Setelah verifikasi di Colab, masukkan `MULAI` lalu `SETUJU` hanya untuk paket yang telah diizinkan. Pilih berkas JSON tersebut. ZIP hasil memuat prediksi dev dan adapter PEFT. Simpan secara privat. Gunakan sidik ZIP yang dicetak oleh Colab. Perintah ini memeriksa isi arsip, konfigurasi dan sidik adapter di memori tanpa mengekstrak berkas atau menjalankan model.

```sh
python3 -B -m tools.style_lora compare /lokal/kerja /privat/Recast-sealion8-fit.zip --sha256 "$SIDIK_ZIP"
```

## Menilai manfaat gaya

- **B0** memakai draf tanpa perubahan. **B1** menggunakan model dasar dengan adapter mati. **B2** mengaktifkan checkpoint dengan loss dev terendah. B1 dan B2 menerima instruksi, konteks, batas generasi dan urutan contoh yang sama.
- Tinjau hasil mentah dan hasil setelah pengembalian ke draf. Hitung keluaran kosong, terpotong, tanpa perubahan, gagal proteksi dan memerlukan telaah. Perbandingan lokal menggunakan `assess_pair` dua arah terhadap draf dan acuan. Jalankan juga pemeriksaan P2 lengkap pada kandidat sebelum menerimanya. Metrik dev tidak mengaktifkan adapter.
- Hentikan kandidat jika loss validasi tidak membaik, makna berubah, atau keunggulan gaya hanya timbul karena pengembalian ke draf. Periksa risiko hafalan. Nilai keluaran dengan identitas model disamarkan dan urutan diacak pada dokumen independen. Ukur kesetiaan isi dan kemiripan gaya secara terpisah. Gunakan data uji akhir sekali setelah konfigurasi dikunci.
- Adapter PEFT memerlukan model dasar dan revisi yang cocok. Integrasi ke aplikasi lokal, konversi GGUF atau MLX serta uji kesetaraan setelah konversi masih menjadi pekerjaan P4.

## Reproduksi

Lihat [resep GPU](../tools/style_recipe.py), [audit dan perbandingan](../tools/style_lora.py), [pembuat notebook](../tools/style_notebook.py), serta [uji CPU dengan bobot acak](../tools/style_smoke.py). Unit test standar hanya memerlukan Python. Uji CPU tambahan memerlukan PyTorch, Transformers, PEFT dan tokenizers di lingkungan terpisah.

```sh
python3 -B -m unittest tests.test_style_lora
python3 -B -m tools.style_notebook
python3 -B -m tools.style_smoke
```

Rujukan teknis mencakup [SEA-LION 8B](https://huggingface.co/aisingapore/Llama-SEA-LION-v3-8B-IT), [kuantisasi PEFT](https://huggingface.co/docs/peft/en/developer_guides/quantization) dan [templat percakapan Transformers](https://huggingface.co/docs/transformers/en/chat_templating).
