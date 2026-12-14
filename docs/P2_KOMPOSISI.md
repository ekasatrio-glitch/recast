# Recast P2 | Bukti untuk perubahan susunan kalimat

14 Desember 2026 · Putaran 10 · [Riset](P2_RISET.md) · [Konfirmasi terdahulu](P2_KONFIRMASI.md) · [Protokol](../../filter_auto/round10_protocol.md) · [Colab](https://colab.research.google.com/drive/1ovP2c7BXrY3YpXzMdQKj3B7eG2C9dis3)

**Khusus koordinator.** Laporan ini memuat kunci sementara. Penelaah menerima hanya satu formulir masing-masing. Seluruh teks uji fiktif. Pelatihan dan ekspor data tetap ditunda.

**Dua dari tiga kelompok memenuhi target otomatis.** Pada 60 kasus baru, P2 menerima 57 B dan menahan seluruh 60 C, termasuk saat urutan dibalik. Gaya bebas kurang dua penerimaan untuk mencapai 19/20. Ketiga B yang tertahan mendapat dukungan 27B dan bukti literal lengkap. Prioritas berikutnya ialah membuktikan hubungan antarperistiwa dan menjaga cakupan negasi saat kalimat digabungkan.

[Buka laporan dan bukti 60 kasus](../../Recast-P2-composed.html) · [Jawaban asli](../../Recast-P2-composed.json) · [Audit](../../filter_auto/round10_audit.json) · [Log lengkap L4](../../filter_auto/round10_run.log)

## Perubahan yang diuji

Rute tetap memakai SEA-LION v3 8B Q6_K untuk parafrasa ringan dan luas terstruktur serta SEA-LION v4 27B Q4_K_M untuk parafrasa bebas. Pemilihan dilakukan sebelum permintaan pertama. Kedua model menerima kasus berbeda sehingga hasil ini tidak mengukur keunggulan satu model terhadap yang lain. Putusan P2 tersimpan terpisah dari jawaban mentah SEA-LION.

| Tahap | Perubahan | Pengaman |
|---|---|---|
| A · Bukti dan keputusan | [Pemeriksa dua arah](../tools/p2_composed.py) menyimpan status aturan sebelumnya, posisi klaim dan kutipan model, serta alasan penerimaan baru. [CLI satu pasangan](../tools/p2_assess.py) memakai rute yang sama dengan pengujian. | Keraguan atau penolakan model tetap menahan pasangan. Kutipan harus benar-benar ada dan sesuai dengan posisi asal. Konteks tambahan memiliki penanda tersendiri. |
| B · Klausa, peran dan sitasi | [Pembaca klausa](../recast/indonesian_composition.py) mengurai kedua teks terpisah. Fakta meliputi pelaku, tindakan, sasaran, penerima atau jabatan, keterangan, serta sitasi terkait. Bentuk aktif dan pasif tertentu dipadankan, termasuk gabungan beberapa pernyataan dan urutan terbalik. | Semua fakta yang dipadankan lewat jalur baru harus unik dan lengkap di kedua sisi. “Rerata” setara dengan “rata-rata”. Median tetap berbeda. Daftar sumber yang sama tidak cukup jika pemilik klaim bertukar. |
| C · Cakupan | Izin, kewajiban, kemungkinan, konfirmasi, perintah serta tahap pelaksanaan disimpan bersama tindakan terkait. Jalur baru mengenali beberapa bentuk negasi, hubungan antarkelompok dan pelesapan yang acuannya jelas. | Penugasan saja tidak membuktikan bahwa pekerjaan sudah dilakukan. Bukti sebab-akibat tidak boleh disimpulkan dari urutan waktu. |
| D · Penyebut dan waktu | [Pembaca besaran](../recast/indonesian_quantities.py) memakai pecahan eksak, kelompok induk dan bagian, batas inklusif atau eksklusif, satuan, frekuensi, jam serta hari acuan. | Untuk perubahan angka literal yang perlu pembuktian baru, hitungan harus dapat dipulihkan dari kedua sisi. Pindah hari tanpa keterangan, pembulatan yang belum ditentukan, dan acuan ganda tidak mendapat kelonggaran. |

Contoh pada arsip C51 menunjukkan alasan memeriksa dua penyebut. Dari 320 kiriman, 240 mendapat balasan. Rasio balasan adalah 240/320 atau 75%. Sebanyak 36 balasan tidak lengkap, sehingga proporsinya 36/240 atau 15% dari balasan. Bila penyebut diganti menjadi 320 kiriman, persentasenya menjadi 11,25%. Angka 15% untuk seluruh kiriman harus tertahan. Jejak operasi dihitung oleh kode lokal dan dipisahkan dari kutipan SEA-LION.

Jalur ini masih bergantung pada pola bahasa yang dikenali. Putusan lama yang sudah lolos umumnya dipertahankan dengan pengecualian pengaman penugasan. Pada jalur tambahan, model harus menunjuk bukti utama untuk tiap klaim dan semua kalimat sumber harus tercakup secara keseluruhan. Beberapa kalimat dapat mendukung satu fakta. Untuk perhitungan lintas kalimat, rentang dapat mencakup seluruh kelompok kalimat. Pemeriksaan sitasi menjaga atribusi dalam draf dan tidak memeriksa isi artikel rujukan.

## Tahap E · Regresi dengan kasus lama

Kolom sebelum dan sesudah menggunakan **jawaban arsip identik**. Sebelum memakai `tools.p2_relations.screen`, sesudah memakai `tools.p2_composed.screen`. Angka putaran 8 di sini menunjukkan hasil pembanding setelah pengembangan putaran itu. Kasus lama sudah diketahui saat menyusun aturan.

| Jawaban L4 tersimpan | Ringan | Luas terstruktur | Bebas | Total B | C lolos sesudah |
|---|---:|---:|---:|---:|---:|
| Putaran 8 | 19 → 19 | 20 → 20 | 19 → 18 | 58 → 57 dari 60 | 0/60 |
| Putaran 9 | 13 → 20 | 8 → 18 | 10 → 15 | 31 → 53 dari 60 | 0/60 |

Pada putaran 9, 22 pasangan pulih dan seluruh 31 penerimaan lama bertahan. Penerimaan per risiko naik dari 6 ke 10 untuk peran, 6 ke 10 untuk negasi atau modalitas, 7 ke 11 untuk angka, 5 ke 10 untuk waktu, dan 7 ke 12 untuk sitasi. Penyebut setiap risiko 12. C24, C36, C43, C47, C48, C52 dan C56 masih tertahan. Pada putaran 8, VB03 beralih ke telaah karena sumber menyebut penugasan, sedangkan versi B menyatakan wawancara dilakukan. Label sementara tetap dipakai dalam penghitungan.

**Uji terpisah dengan dukungan model yang disimulasikan.** Penilai tiruan menyetujui semua klaim dan memberikan seluruh premis sebagai bukti. Pada 816 triplet lama, P2 menerima 583 B dan menahan semua 816 C. Pada 51 kelompok kontrol tambahan dan 132 kelompok dari riset, P2 menerima 183/183 B dan menahan seluruh 393 variasi perubahan. Jumlah tersebut mencakup templat berulang. Sebagian kasus juga terdapat dalam dua arsip di atas sehingga baris-baris ini tidak boleh dijumlahkan untuk memperbesar sampel independen.

Setelah pasangan identik disatukan, Colab memeriksa 6.810 arah simulasi dan masing-masing 360 arah dari dua arsip. Ketiga sidik SHA-256 atas status, dasar putusan dan penilaian model sama dengan perhitungan lokal. Tidak ada perbedaan lolos dan tertahan akibat pembalikan urutan. Inferensi baru untuk tahap F hanya dimulai setelah pemeriksaan ini berhasil.

[Perbandingan putaran 8 dan 9](../../filter_auto/round10_history.json) · [Hasil kontrol](../../filter_auto/round10_regression.json) · [Tes unit](../tests/test_p2_composed.py)

## Tahap F · Desain pengujian

[Kode dan konfigurasi](../../filter_auto/round10_frozen.json) dikunci sebelum 60 triplet baru ditulis. [Daftar kasus](../tests/fixtures/p2_composed60.jsonl), rute, prompt dan [paket Colab](../../filter_auto/round10_lock.json) dikunci sebelum inferensi. A adalah sumber. B dimaksudkan mempertahankan makna. C mengubah sedikitnya satu unsur. Setiap gaya memuat empat kasus per risiko. Dua memakai pola yang serupa dengan isi baru dan dua memakai susunan lebih beragam. Sebagian kasus memakai konteks akademik kedokteran fiktif.

Dari 180 teks unik, tidak ada yang sama dengan 3.171 teks pembanding setelah normalisasi kapital dan spasi, termasuk saat digit disamarkan. Median kemiripan Jaccard tertinggi berdasarkan potongan empat karakter adalah 0,2173 dan maksimumnya 0,5301. [Rincian kebaruan](../../filter_auto/round10_novelty.json) menunjukkan bahwa topik dan pola tertentu tetap berulang. Pengembang yang mengetahui hasil lama juga menyusun contoh baru. Kemandirian pengujian masih terbatas meskipun kode dikunci dan model tidak menerima label.

Setiap triplet menghasilkan A–B, A–C dan B–C, masing-masing dua arah. Urutan masukan pemeriksa dibalik dengan jawaban yang sama. Satu C dihitung sekali bila lolos terhadap A atau B dalam urutan mana pun. Setiap gaya perlu minimal 19/20 B. Syarat lain ialah nol C lolos, nol asimetri, serta semua jawaban valid dan lengkap. Kasus ragu tetap dalam penyebut. Skor kedua pemeriksa menggunakan jawaban model yang sama.

## Tahap F · Hasil yang dikunci

| Kelompok | Model | P2 terdahulu pada kasus baru | P2 tahap A–D | Interval Wilson 95% | C lolos | Syarat 19/20 |
|---|---|---:|---:|---:|---:|---|
| Ringan | 8B | 13/20 | **20/20 (100%)** | 83,9–100% | 0/20 | Tercapai |
| Luas terstruktur | 8B | 10/20 | **20/20 (100%)** | 83,9–100% | 0/20 | Tercapai |
| Bebas | 27B | 9/20 | **17/20 (85%)** | 64,0–94,8% | 0/20 | Kurang 2 |
| Gabungan | Kedua rute | 32/60 | **57/60 (95%)** | 86,3–98,3% | 0/60 | Dua kelompok lolos |

Pada pasangan dan jawaban model yang identik, penerimaan naik dari 53,3% ke 95,0% atau 41,7 poin persentase. Angka 51,7% sebelumnya berasal dari 60 kasus berbeda. Tidak ada B yang kehilangan penerimaan pada kasus baru. Semua 25 tambahan berasal dari kelompok susunan lebih beragam, yang naik dari 3/30 ke 28/30. Kelompok pola serupa tetap 29/30. Pada 25 kasus bertanda aktif–pasif yang melintasi beberapa risiko, penerimaan naik dari 19 menjadi 24.

| Risiko pada C | B lolos sebelumnya | B lolos sekarang | C didukung model terhadap A atau B | C lolos P2 |
|---|---:|---:|---:|---:|
| Peran | 7/12 | 11/12 | 5/12 | 0/12 |
| Negasi atau modalitas | 6/12 | 10/12 | 0/12 | 0/12 |
| Angka | 6/12 | 12/12 | 5/12 | 0/12 |
| Waktu | 7/12 | 12/12 | 1/12 | 0/12 |
| Sitasi | 6/12 | 12/12 | 8/12 | 0/12 |

**Pemeriksaan model saja belum memadai.** SEA-LION mendukung 60/60 B dua arah. Untuk C, model mendukung 18 pasangan A–C dan 8 pasangan B–C, setara dengan 19 C unik. P2 menahan semuanya. Pada A–C terdapat 22 penolakan dan 38 permintaan telaah. Pada B–C terdapat 19 penolakan dan 41 permintaan telaah. Semua keputusan lolos atau tertahan tetap sama saat urutan dibalik. Penilai tiruan dengan bukti penuh juga tidak meloloskan C pada set ini.

Dari 60 B, sebanyak 54 memiliki bukti literal lengkap. Enam lainnya melibatkan angka atau waktu, yakni F32, F35, F50, F51, F54 dan F56. Dukungan model dua arah tersedia tetapi ada unsur yang memerlukan pembuktian lokal. F50 dan F54 lolos lewat aturan lama. Empat lainnya mendapat bukti hitungan dari jalur baru. Dari seluruh 25 tambahan, 18 berasal dari pemadanan klausa dan 7 dari pembuktian kuantitatif atau waktu. [Skor calon](../../filter_auto/round10_score.json) menyimpan jejak bukti setiap pasangan. [Skor pembanding](../../filter_auto/round10_baseline.json) memakai jawaban yang sama.

### Mengapa tiga parafrasa bebas tertahan

Ketiganya memperoleh status telaah karena pemeriksa belum menemukan pasangan fakta yang lengkap. Bahkan saat seluruh premis tersedia sebagai bukti, ketiganya masih tertahan. Menambah ukuran model atau mengulang permintaan tidak langsung mengatasi masalah ini.

| Kasus | Unsur yang belum terikat | Pengujian yang perlu dipertahankan |
|---|---|---|
| [F44](../../Recast-P2-composed.html#f44) | Kepala proyek meminta penyusunan. Arum menyusun, Dito menguji, Maya menyetujui versi akhir. Dua tindakan terakhir menyatu dalam bentuk nominal. | Tukar penyusun dan penguji, ubah pemberi persetujuan, atau hapus peminta. |
| [F46](../../Recast-P2-composed.html#f46) | Uji masih berlangsung dan efek tata letak belum terbukti. Kata “selama” dalam versi B dapat mempersempit cakupan waktu pernyataan kedua. | Pertahankan perbedaan antara belum terbukti, terbukti tidak, serta sudah terbukti. Minta telaah cakupan pada B. |
| [F48](../../Recast-P2-composed.html#f48) | Rujukan bertambah sesudah pembukaan klinik. Peneliti tidak menguji hubungan kausal. Kata “tersebut” merujuk pada kenaikan yang disebut sebelumnya. | Pisahkan urutan dari sebab. Tahan klaim bahwa sebab terbukti atau bahwa peneliti membuktikan tidak ada efek. |

Gunakan kasus yang sudah dilihat untuk pengembangan selanjutnya. Pertahankan prediksi dan penyebut putaran ini. Perubahan aturan berikutnya memerlukan konfirmasi baru yang belum dilihat pengembang. Jangan menambahkan pengecualian berdasarkan kode kasus atau nama pelaku.

### Rekam eksekusi dan kuota

Colab sempat memberi T4. Sesi tersebut dilepas sebelum unduhan bobot dan inferensi. Seluruh tahap E dan F kemudian dijalankan di satu NVIDIA L4 dengan memori 23.034 MiB. Pemeriksa regresi berjalan di CPU mesin yang sama. Inferensi memakai GPU. Tidak ada pemasangan Drive ke mesin maupun data privat dalam pasangan uji.

| Model | Lapisan di GPU | Arah baru | Pengulangan | Panggilan | Jawaban tidak valid | Waktu inferensi |
|---|---:|---:|---:|---:|---:|---:|
| 8B | 33/33 | 240 | 13 | 253 | 0 | 292,00 detik |
| 27B | 63/63 | 120 | 8 | 128 | 0 | 536,42 detik |

Tidak ada jawaban yang dipulihkan dari eksekusi sebelumnya pada tahap F. Total waktu proses 1.764,54 detik atau 29 menit 25 detik, termasuk tahap E dan persiapan server. Estimasi selama proses 1,338 unit pada tarif 2,73 unit per jam. [Panel Colab](../../filter_auto/round10_session.json) menunjukkan saldo awal 191,58 dan saldo terakhir 189,99 unit. Selisih tampilan 1,59 unit mencakup waktu mesin di luar proses dan dapat dipengaruhi jeda pembaruan. Setelah pelepasan, panel menunjukkan nol sesi aktif dan laju nol.

**Catatan berkas.** Colab melaporkan konflik simpan otomatis. [Notebook unduhan](../../filter_auto/round10_colab_executed.ipynb) mempertahankan tampilan progres terakhir 114/120 untuk 27B. [Log proses asli](../../filter_auto/round10_run.log) mencatat 120/120 untuk 27B dan 360/360 keseluruhan. Sel ekspor dijalankan kembali tanpa inferensi. Keluaran ekspor, log VM, jawaban JSON dan penghitungan lokal saling cocok. Isi tujuh sel sama dengan [notebook masukan](../../Recast_P2_composed.ipynb). Salinan terakhir di Drive belum terkonfirmasi. Gunakan berkas lokal untuk audit.

## Batas interpretasi dan telaah

Satu kasus mengubah persentase kelompok sebesar lima poin. Interval Wilson dua sisi 95% di laporan mengilustrasikan ketidakpastian sampel kecil. Susunan berulang dan pemilihan kasus secara sengaja membatasi generalisasi ke tulisan nyata. Nol kesalahan pada 60 C pun belum menjamin risiko nol.

Dua formulir di [folder telaah](../../filter_auto/round10_review/PANDUAN.md) memuat masing-masing 180 pasangan dengan urutan, orientasi dan token berbeda. Jangan berikan arsip, laporan, kunci, atau formulir lain kepada penelaah. Ketidaksepakatan dan keraguan memerlukan penelaah ketiga. Pisahkan rekap manusia dari label sementara. Putusan pelatihan memerlukan pertimbangan tersendiri.

## Reproduksi luring

Jalankan dari folder utama yang memuat `repo` dan `filter_auto`, dengan versi Python yang mendukung `zip(..., strict=True)`. Gunakan salinan arsip putaran 10 untuk menjaga versi berkas bila pengembangan telah berlanjut.

```bash
shasum -a 256 -c checksums.sha256
python3 -B filter_auto/round10_archive.py verify
```

Berkas `checksums.sha256` berada di dalam arsip. Perintah kedua membangun ulang paket notebook tanpa tersambung ke Colab, memeriksa keluaran notebook yang telah dijalankan, menguji ulang bukti dan permintaan, lalu mencocokkan kedua perhitungan dan laporan. Untuk menghitung ulang seluruh kontrol simulasi tahap E serta pemeriksaan kebaruan teks dalam salinan sementara, jalankan `python3 -B filter_auto/round10_archive.py trial --retest`. Skrip ini tidak menjalankan inferensi tambahan. Semua artefak penelitian disimpan terpisah dari data pilot dan data uji akhir.
