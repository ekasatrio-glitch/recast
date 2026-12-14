# Inferensi P2 di Google Colab

**[Konfirmasi pada 60 kasus baru](P2_KONFIRMASI.md)** menggunakan satu L4 pada 14 Desember 2026. Seluruh 360 arah dan 30 pengulangan sudah diverifikasi. Model 8B dan 27B tetap dipilih berdasarkan gaya. P2 calon menerima 31/60 parafrasa berlabel sah dan 0/60 perubahan. Runtime telah dilepas.

**[Uji pengembangan aktif–pasif dan sitasi](P2_ROUTED.md)** selesai pada 14 Desember 2026. Satu L4 menjalankan 240 arah dengan 8B dan 120 arah dengan 27B. Semua jawaban tersimpan dan runtime telah dilepas. Skor uji utama dan pemutaran ulang aturan lanjutan dilaporkan terpisah.

**[Perbandingan 8B dan 27B di L4 pada 60 kasus baru](P2_PERBANDINGAN.md)** selesai dengan 720 penilaian utama. Prosedur di bawah ini untuk pengujian terdahulu.

**[Uji ulang L4](RECAST_HANDOFF.md#uji-l4-terdahulu-untuk-parafrasa-luas) selesai pada 14 Desember 2026 untuk 52 kasus regresi dan 16 kasus parafrasa luas baru.** Uji pertama di T4 dan pengukuran awal 40 kasus di L4 dilakukan pada 13 Desember 2026. Pilot, korpus dan uji akhir tidak termasuk dalam paket. Setiap pengujian tambahan memerlukan izin sesuai cakupannya.

## Uji semantik SEA-LION pada 40 kasus fiktif

Set konfirmasi 3 kini menjadi regresi karena telah dipakai untuk penyempurnaan. Set ini memuat 20 suntingan ringan dan 20 parafrasa luas. Setiap kasus membandingkan sumber dengan parafrasa sah dan dengan teks yang berubah maknanya. Perbandingan silang antara kedua versi memakai kembali teks yang sama. Tiga pasangan per kasus menghasilkan 120 pasangan dan 240 penilaian satu arah. Model menilai semuanya, termasuk pasangan yang ditolak aturan.

Dengan `--transfer`, satu sesi L4 juga menilai [12 kasus fiktif baru](../tests/fixtures/p2_transfer.jsonl). Setiap kategori memuat dua suntingan ringan dan dua parafrasa luas. Ketiga kategori ialah pertukaran peran, perpindahan negasi, dan perubahan angka. Hasilnya dilaporkan terpisah dari 40 kasus. Paket gabungan berisi 312 permintaan satu arah. Model hanya menerima kalimat bernomor dari dua teks pada setiap permintaan.

## Uji parafrasa luas di L4

Opsi `--broad` menyertakan kembali 40 kasus utama dan 12 tambahan, lalu menambah [16 kasus parafrasa luas](../tests/fixtures/p2_broad.jsonl). Semua contoh adalah rekaan. Set baru memuat empat kasus per kategori, yaitu peran, negasi, angka dan cakupan. Pada setiap kategori, dua kasus mengikuti pola yang ditangani dengan isi berbeda dan dua menggunakan susunan lain. [Pembagian pola](../tests/fixtures/p2_broad_groups.json) hanya dipakai dalam laporan lokal. Seluruh 68 kasus menghasilkan 204 pasangan dan 408 permintaan satu arah.

Uji terakhir memakai [notebook 68 kasus](https://colab.research.google.com/drive/1d503LYueZf-fIirqBzg5sjxeRp5V5fU2). Inferensi berlangsung 480,49 detik. Total penyiapan dan inferensi 1.301,32 detik dengan perkiraan 0,9868 CCU. Sesi telah diputus. Saldo terakhir yang ditampilkan Colab 196,22 CCU.

### Persiapan dan eksekusi

Dari akar repo, buat [notebook mandiri](../notebooks/recast_p2_40.ipynb) dengan nama berkas baru.

```bash
python3 -B -m tools.colab_bundle --benchmark --broad ../Recast_P2_broad.ipynb
```

Untuk hanya mengulang 40 kasus, hilangkan `--broad`. Untuk mengulang 52 kasus, ganti dengan `--transfer`. Kedua mode lama menghasilkan `Recast-P2-indexed.json`. Paket gabungan memeriksa identitas NVIDIA L4 sebelum mengunduh model. [Pembuat daftar permintaan](../tools/p2_blind.py) memeriksa SHA-256 set dan mengurutkan pasangan berdasarkan hash. Unggah hanya notebook hasil perintah tersebut. Label, kunci jawaban dan putusan aturan tetap di Mac. Pertahankan salinan notebook asli dan kode yang dipakai untuk verifikasi.

1. Periksa saldo dan tarif pada **Resources**. Pastikan keluaran `nvidia-smi` terbaru menyebut NVIDIA L4. Colab dapat mengalihkan permintaan ke T4. Bila dialihkan, batalkan sel anggaran sebelum mengunduh bobot dan putuskan sesi itu. Jalankan kedua sel pemeriksaan paket dan lihat GPU yang dialokasikan. [Proses uji](../tools/colab_benchmark.py) memerlukan minimal 10 GiB VRAM bebas dan 12 GiB ruang disk kosong.
2. Untuk eksekusi yang diizinkan, masukkan `MULAI saldo tarif batas` dengan angka positif dalam CCU, CCU/jam dan CCU. Tekan Enter tanpa isian untuk batal. Batas waktu grup proses ialah `floor(3600 × batas / tarif)` detik. VM dapat terus memakai kuota setelah proses berhenti.
3. [Penyiapan](../tools/colab_smoke.py) mengunduh dan memeriksa GGUF sambil mengompilasi CUDA sesuai jatah CPU dan RAM. Empat slot berbagi konteks 16.384 token. Setiap arah memakai percakapan baru. Bila terputus, periksa proses lama dan sisa anggaran sebelum melanjutkan di VM yang sama. `.runtime/predictions.json` menyimpan setiap arah yang selesai.
4. Untuk pengujian 68 kasus, unduh `Recast-P2-broad.json` melalui sel terakhir. Cocokkan SHA-256 di Mac dengan keluaran sel. Setelah berkas terverifikasi, pilih **Runtime → Disconnect and delete runtime**. Putuskan juga VM bila uji dibatalkan.

### Verifikasi dan skor di Mac

```bash
shasum -a 256 ~/Downloads/Recast-P2-broad.json
python3 -B -m tools.p2_score ~/Downloads/Recast-P2-broad.json ../Recast_P2_broad.ipynb ../Recast-P2-broad-skor.json
python3 -B -m tools.p2_report ~/Downloads/Recast-P2-broad.json ../Recast_P2_broad.ipynb ../Recast-P2-broad.html
```

[Penilai lokal](../tools/p2_score.py) memeriksa paket, kode, prompt, identitas model, kelengkapan jawaban dan bukti kutipan tanpa memanggil GPU. Pada [skor model](../tools/semantic_metrics.py), dua arah `supported` mendukung kesetaraan. Satu arah `changed` cukup untuk mendeteksi perubahan. Sisanya tetap masuk penyebut sebagai `invalid` atau `uncertain`. Metrik `both_correct` mensyaratkan kedua perbandingan dengan sumber benar pada kasus yang sama. Lihat `cross` secara terpisah. Bagian `filter` memutar ulang jawaban melalui aturan Recast. Status `supported` pada filter masih memerlukan telaah manusia.

Jika tersedia, tambahkan `--previous /lokasi/skor-lama.json /lokasi/hasil-lama.json` pada perintah laporan. Untuk 68 kasus, gunakan hasil terdahulu pada 52 kasus dengan bobot dan instruksi model yang sama. Pembanding memakai keputusan lama yang tersimpan. Laporan juga menampilkan simulasi terpisah saat aturan baru menerima masukan berupa jawaban model lama. Pertahankan hasil pengukuran terdahulu sebagai pembanding utama. Untuk mereproduksi skor terdahulu, gunakan versi kode dan notebook saat pengukuran terdahulu.

Saat uji pertama 68 kasus, satu pemeriksaan daftar ID di Mac masih memilih daftar 312 permintaan. Versi ini meneruskan pilihan `broad` ke pemeriksaan tersebut dan memverifikasi seluruh 408 ID. Pengecekan tidak mengubah paket, aturan, isi pasangan atau jawaban. Tes `python3 -B -m unittest tests.test_p2_score` juga menolak penggantian satu ID walaupun jumlahnya benar.

Bagian utama JSON berisi 40 kasus. Kunci `transfer` berisi 12 kasus tambahan bila dipilih. Kunci `broad` berisi 16 kasus baru bila dipilih. Periksa `filter_rows` untuk melihat keputusan awal, kecocokan klaim (`alignment`) dan hasil akhir P2 (`screen`). `usage` dan waktu pada ekspor mentah mencakup seluruh permintaan dalam sesi tersebut. Berkas JSON mentah menyimpan ID bukti dan putusan tiap kalimat. [Pemilih bukti](../tools/p2_evidence.py) memeriksa ID terhadap arah yang tepat sebelum mengambil isi kutipan asli.

[Laporan HTML](../tools/p2_report.py) memeriksa ulang data asli dan dapat dibuka luring. Cari satu kasus atau tampilkan perubahan yang keliru dianggap setara. Di bagian diagnosis, hitungan tambahan hanya memeriksa struktur dan jumlah putusan untuk melihat dampak kegagalan kutipan. Gunakan skor utama dengan validasi bukti untuk mengambil keputusan. Kedua perintah memerlukan nama keluaran yang belum ada.

## Hasil pertama

Pada Tesla T4, llama.cpp berhasil dikompilasi dengan CUDA. SEA-LION v3 8B IT Q6_K lolos verifikasi SHA-256, templat dan tokenisasi. VRAM bebas turun dari 14.913 menjadi 6.834 MiB. Penyiapan dan pengujian memerlukan 1.532,199 detik. Penulisan ulang dan audit sendiri memerlukan 9,673 detik. Pengunduhan model berlangsung bersamaan dengan kompilasi dan sebagian objek server dikompilasi paralel di terminal VM. Waktu penyiapan ini dapat berbeda jika hanya memakai sel bawaan.

Kedua upaya penulisan ulang menghasilkan usulan yang sama. Tambahan “seperti yang dilaporkan dalam referensi [4]” memicu `citation_binding`. Mode medis mempertahankan draf. Audit dua arah atas pasangan kontrol yang hanya menghapus pembuka memberi `supported` pada kedua arah. Kedua kutipan cocok dengan premis, tetapi tidak memuat hari pengamatan. Status `complete` menyatakan bahwa proses selesai. Status tersebut tidak mengesahkan usulan atau membuktikan mutu klinis. [Tes regresi luring](../tests/test_colab_smoke.py) menjaga pemisahan kedua hasil.

## Siapkan notebook satu paragraf di Mac

Dari akar checkout yang telah ditinjau, jalankan perintah berikut.

```bash
python3 -B -m tools.colab_smoke
python3 -B -m tools.colab_bundle ../Recast_P2_Colab.ipynb
```

Perintah pertama menyimulasikan pemeriksaan makna dengan penilai tiruan. Perintah kedua membuat notebook mandiri baru. Pilih nama keluaran baru untuk versi berikutnya agar berkas sebelumnya tetap utuh. [Templat](../notebooks/recast_colab.ipynb) di repo belum memuat kode terkompresi. [Pembuat paket](../tools/colab_bundle.py) hanya mengambil berkas pada daftar eksplisit, termasuk contoh pengembangan fiktif. Tiga set konfirmasi tetap di Mac. Notebook mencatat commit dasar, SHA-256 paket, dan hash per berkas sehingga perubahan lokal juga teridentifikasi. Paket dapat dijalankan tanpa menerbitkan perubahan ke GitHub atau memberi akses ke Drive.

## Periksa anggaran dan jalankan satu contoh

1. Setelah mendapat izin, buka [Colab](https://colab.research.google.com/) pada akun yang benar dan unggah **hanya notebook mandiri** melalui **File → Upload notebook**. Mulai dengan CPU. Sel pertama menampilkan identitas kode dan simulasi. Jika semua sel dijalankan tanpa perubahan, unduhan bobot dan inferensi tetap nonaktif.
2. [Google One](https://support.google.com/googleone/answer/14534406?hl=id) mencantumkan 200 CCU bagi pelanggan Google AI Pro yang memenuhi syarat. Saldo, jenis GPU dan laju pada panel Colab menentukan anggaran percobaan. [Ketersediaan dan durasi runtime dapat berubah](https://research.google.com/colaboratory/faq.html). Jangan mengasumsikan saldo 200 atau laju tertentu.
3. Setelah pengunduhan, pemakaian kuota dan inferensi diizinkan, pilih satu GPU di **Runtime → Change runtime type**. Jalankan ulang sel pertama. Penggunaan GPU dapat dimulai sejak koneksi. Catat saldo dan laju aktual. Isi `SALDO_AWAL`, `CCU_PER_JAM` dan `BATAS_CCU` dengan angka positif. Sisakan cadangan untuk waktu di luar sel. Aktifkan `IZIN_UNDUH_DAN_INFERENSI` untuk satu percobaan. Jangan simpan salinan notebook yang masih aktif untuk sesi berikutnya.
4. Sel 3 membatasi durasi grup proses hingga `floor(3600 × BATAS_CCU / CCU_PER_JAM)` detik. Waktu ini mencakup kompilasi, unduhan, pemeriksaan dan inferensi. **Batas ini tidak memutus VM dan tidak membatasi tagihan akun.** Pantau panel selama proses. Setelah sel mulai, izin di memori kembali nonaktif. Kembalikan juga izin pada teks sel 2 ke `False` tanpa menjalankan ulang sel tersebut, lalu simpan notebook. Sel 3 menampilkan baris kemajuan setiap 30 detik. Bila gagal, periksa `build-run.log` di direktori paket dan `.runtime/router.log` jika tersedia.
5. Sel 4 mencatat selisih saldo bila `SALDO_AKHIR` sudah tersedia. Jika belum, nilainya tetap kosong. Unduh `Recast-P2-hasil.json`, periksa berkas di Mac, lalu pilih **Runtime → Disconnect and delete runtime**. Putuskan juga runtime jika percobaan batal atau gagal.

## Hal yang diuji

- Notebook memerlukan satu GPU dengan sedikitnya 10 GiB VRAM bebas dan 12 GiB ruang disk kosong sebagai batas awal percobaan. Uji pertama menggunakan mesin yang melampaui keduanya. [llama.cpp](https://github.com/ggml-org/llama.cpp/commit/88405c1afe4557e6e90e078650d94d61a3a568aa) dikompilasi dengan CUDA. VM memerlukan Git, CMake, nvcc dan paket Python `huggingface_hub`.
- [Konfigurasi Colab](../config/models-colab.ini) dipangkas ke satu alias untuk klien dan [router llama.cpp](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) di `127.0.0.1:8017`. Alias `recast-default` pada preset lokal menunjuk ke model lain. [Manifest](../config/colab-models.json) mengunci nama, revisi dan SHA-256 [GGUF Q6_K dari AI Singapore](https://huggingface.co/aisingapore/Llama-SEA-LION-v3-8B-IT-GGUF/blob/main/Llama-SEA-LION-v3-8B-IT-Q6_K.gguf). Cache juga diperiksa. Klien memeriksa peran dasar, alias, lokasi GGUF, templat percakapan, tokenisasi bolak-balik dan perubahan VRAM bebas setelah pemuatan. Hash uji tokenizer mengidentifikasi keluaran untuk satu teks. Identitas seluruh tokenizer tertanam dicakup oleh hash GGUF.
- [Uji inferensi](../tools/colab_smoke.py) menggunakan seed 42 dan mode medis dengan satu draf fiktif berisi waktu, kelompok, nilai, satuan dan sitasi. Hanya draf dan konteks bagian yang masuk ke permintaan penulisan ulang. Usulan mentah serta keluaran akhir disimpan. Audit terpisah memeriksa satu pasangan fiktif tetap dari draf itu dalam dua permintaan. Pasangan tetap membuat jalur ini tetap teruji saat penulis ulang menyalin draf. Hasilnya tidak menilai mutu usulan model.
- Checkpoint terikat pada ID, data, kode, model, konfigurasi, prompt, seed dan perangkat. Setelah interupsi, pastikan proses sebelumnya berhenti dan periksa sisa anggaran. Jika masih termasuk dalam izin, isi kembali sel 2 lalu jalankan sel 3 pada VM yang sama untuk memakai tahap yang telah selesai. Satu arah audit yang terputus menyebabkan seluruh tahap audit diulang. Hasil `invalid_evidence` tersimpan untuk inspeksi. Untuk percobaan baru gunakan sesi baru. Berkas hilang saat VM dihapus.
- `estimated_ccu` memperkirakan biaya proses lengkap. `estimated_ccu_per_example` memakai durasi penulisan ulang dan audit tanpa penyiapan. `observed_balance_delta` mengikuti selisih saldo yang dicatat dan dapat mencakup waktu tunggu atau aktivitas lain. Periksa juga `reused`, jumlah panggilan, token, latensi, keputusan aturan, kedua kutipan dan alasan. Jangan memperbesar jumlah contoh secara otomatis.

Uji ini belum mengukur B1 resmi, kemampuan meniru gaya atau mutu klinis. Lihat [persyaratan pilot](PILOT.md) sebelum mempertimbangkan data dev. Notebook lama persiapan LoRA telah diarsipkan sebagai teks karena mengambil cabang lain dan membagi ulang korpus.
