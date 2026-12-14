# Riset P2 Recast | Menjaga makna ketika bentuk kalimat berubah

14 Desember 2026 · Kajian terarah dan percobaan luring · [Konfirmasi L4](P2_KONFIRMASI.md) · [Perbandingan model pada masukan yang sama](P2_PERBANDINGAN.md)

## Keputusan

**Prioritaskan pencocokan klausa, peran, dan cakupan sitasi.** Pertahankan SEA-LION 8B untuk ringan dan luas terstruktur, 27B untuk bebas. Uji penyebut dan waktu sejak awal karena keduanya ikut menentukan apakah gaya bebas bisa mencapai target. Pelatihan Recast masih ditunda.

Skor konfirmasi tetap **31/60 (51,7%)**. Angka ini mengukur berapa banyak parafrasa yang dimaksudkan sah diterima oleh seluruh P2. Semua 60 mendapat dukungan model dua arah. Sebanyak 25 dari 29 yang tertahan bahkan sudah memiliki bukti literal lengkap menurut pemeriksa awal. Semua 29 tetap tertahan ketika penilai tiruan menyetujui setiap klaim dan mengutip seluruh premis. Dalam pengujian ini hambatan terbesar adalah cara aturan membuktikan bahwa dua susunan menyatakan fakta yang sama.

**Temuan yang bisa langsung dipakai.** Pada dua klausa mandiri, memeriksa tiap klausa dan mewajibkan pasangan yang unik memulihkan 6 dari 6 kegagalan simulasi. Pada dua pengukuran bersitasi, menyetarakan satu istilah statistik sebelum memasangkan rujukan memulihkan 12 dari 12. Keduanya percobaan kecil yang dibuat setelah kegagalan diketahui. Belum ada perbaikan yang diterapkan ke P2 dan belum ada angka konfirmasi baru.

Laporan ini memuat kunci dan dugaan penyebab kesalahan. Pisahkan dari kedua penelaah sampai penilaian buta selesai. Label A, B, C masih sementara. A adalah sumber, B parafrasa yang dimaksudkan sah dan C teks yang sengaja diubah.

## 1. Berapa banyak yang harus diperbaiki

| Gaya | Lolos | Pola serupa | Susunan beragam | Tertahan dengan bukti literal lengkap | Tertahan dengan bukti literal kurang | Tambahan untuk 19/20 |
|---|---:|---:|---:|---:|---:|---:|
| Ringan | 13/20 | 10/10 | 3/10 | 7 | 0 | 6 |
| Luas terstruktur | 8/20 | 8/10 | 0/10 | 11 | 1 | 11 |
| Bebas | 10/20 | 10/10 | 0/10 | 7 | 3 | 9 |
| Total | 31/60 | 28/30 | 3/30 | 25 | 4 | 26 |

Angka tambahan mengandaikan 31 penerimaan saat ini bertahan. Mencapai 57/60 secara agregat masih bisa menyembunyikan kegagalan satu kelompok. Dengan 10 pola serupa dan 10 susunan beragam per gaya, sekurangnya 9 dari 10 susunan beragam harus lolos pada setiap gaya. Kelompok luas juga perlu memulihkan minimal satu pola serupa.

**Implikasi untuk gaya bebas.** Bahkan jika ketujuh B yang tertahan dengan bukti lengkap pulih, hasilnya baru 17/20. Sedikitnya dua dari C51, C52 dan C56 perlu pembuktian tambahan jika label tetap. Inilah alasan penanganan angka dan waktu harus dikerjakan bersama perbaikan bahasa. Jangan memaksa penafsiran yang meragukan demi mencukupi kuota penerimaan.

[Pengembangan sebelumnya](P2_ROUTED.md) mencapai 58/60 seusai melihat contoh. Ketika aturan yang sama dikunci untuk teks baru, selisih paling jelas muncul antara 28/30 dan 3/30 di atas. Kompleksitas, pilihan kata dan susunan ikut berubah. Selisih itu sendiri belum mengisolasi penyebabnya.

## 2. Apa yang terjadi jika syarat dipermudah

Perhitungan ulang memakai keluaran dari satu sesi L4 yang sama. Hanya baris pertama yang menggambarkan kebijakan yang dikonfirmasi. Kolom terakhir menghitung satu C sekali walaupun lolos terhadap A dan B. Semua putusan model di bawah memerlukan dukungan dua arah.

| Kebijakan yang diperiksa | Ringan | Luas | Bebas | B lolos | C vs A | C vs B | C unik lolos |
|---|---:|---:|---:|---:|---:|---:|---:|
| P2 terkunci | 13 | 8 | 10 | 31 | 0 | 0 | **0** |
| P2 ditambah kasus ragu karena istilah | 17 | 15 | 12 | 44 | 2 | 0 | **2** |
| P2 ditambah semua kasus ragu yang memenuhi syarat di bawah | 17 | 19 | 17 | 53 | 6 | 1 | **7** |
| Dukungan model dan bukti literal lengkap saja | 20 | 19 | 15 | 54 | 13 | 6 | **14** |
| Dukungan model saja | 20 | 20 | 20 | 60 | 22 | 8 | **23** |
| P2 dengan penilai tiruan yang selalu setuju | 13 | 8 | 10 | 31 | 0 | 0 | **0** |

Setiap kolom gaya memiliki 20 kasus. Dua simulasi pelonggaran mempertahankan seluruh kasus yang sudah lolos. Tambahan mensyaratkan dukungan model dan bukti literal lengkap, status `review` pada kedua urutan dan aturan dasar dua arah, `basis=rules` serta tidak ada putusan dari pembanding peristiwa. Versi terbatas mensyaratkan `terms_changed` dua arah. Dua kebijakan berbasis model saja dihitung dari awal. Keduanya mengabaikan pembuktian lokal P2.

- **Pelonggaran istilah** meloloskan pertukaran peran pada C21 dan C24. Pelonggaran lebih luas juga meloloskan C08, C32, C34, C50 dan C59. Pada C50, perubahan dari poin persentase menjadi persen hanya lolos terhadap B. Menguji A–C saja menyembunyikan kegagalan ini.
- **Kelengkapan bukti** berarti pemeriksa awal tidak mencatat bagian yang hilang. Kutipan bisa berbicara tentang dua pihak yang benar tetapi keliru membuktikan siapa melakukan apa. Pada C21, model menunjuk kalimat sumber yang sama untuk versi benar dan versi dengan hakim serta saksi tertukar.
- **Kecocokan kata** juga tidak cukup. Dengan indeks Jaccard atas himpunan token `\w+` setelah penyeragaman kapital, 32 C sama miripnya dengan A seperti B, dan 5 C lebih mirip. Di antara kasus ragu yang memenuhi syarat, skor negatif terbesar 8/9 pada B–C di C50. Tidak ada tambahan B dengan skor di atasnya. Satu ambang global yang menerima pasangan berdasarkan tingginya kemiripan ini tidak bisa menambah B sambil mempertahankan nol C pada set tersebut. Percobaan ini hanya menguji kemiripan kata.
- **Ukuran model** belum menjelaskan selisih. Dalam [uji berpasangan sebelumnya](P2_PERBANDINGAN.md), kedua model benar pada 158/180 pasangan dengan masukan sebanding dan inferensi 27B perlu 2,66 kali waktu 8B. Uji terbaru memberi kedua model kelompok berbeda. Alasan memakai 27B untuk bebas saat ini adalah menjaga konfigurasi pembanding tetap, sambil mengukur apakah ekstraksi per klaim bisa ditingkatkan.

## 3. Percobaan terkontrol yang baru

Seluruh percobaan di bagian ini menjalankan kode dari arsip yang sama dengan konfirmasi. Penilai tiruan memberi dukungan penuh dan menunjuk seluruh premis. Tidak ada permintaan ke SEA-LION, pelatihan atau akses ke korpus. Desain ini menguji aturan ketika penilai tidak memberikan perlindungan. Ketersediaan bukti yang tepat pada model sebenarnya perlu diuji lagi.

### Susunan kalimat dan izin

Dua belas kata kerja dipakai ulang pada sepuluh bentuk dengan pelaku dan sasaran tetap. Setiap versi B mempunyai kontrol pertukaran peran. Ada 12 kontrol tambahan yang menukar sitasi dan 24 yang mengganti izin menjadi kewajiban. Setiap perubahan diuji terhadap A dan B dalam dua urutan. Total 120 B, 156 kontrol dan 864 pemeriksaan pasangan berurutan. Teks bertemplat ini saling bergantung.

| Perubahan | B lolos dalam dua urutan | Apa yang terisolasi |
|---|---:|---|
| Pasif dengan “oleh” | 12/12 | Bentuk dasar |
| Pasif tanpa “oleh” | 9/12 | Tiga kata kerja di luar dua tabel bentuk tertahan |
| Tempat dipindah ke depan | 12/12 | Keterangan tempat utuh |
| Waktu dipindah ke depan | 12/12 | Keterangan waktu utuh |
| Satu sitasi tetap pada klaim | 12/12 | Rujukan tunggal |
| Negasi “tidak” tetap | 12/12 | Cakupan satu predikat |
| Waktu dipindah, “boleh” tetap | 12/12 | Pelaku tetap dalam kalimat aktif |
| Waktu dipindah, “boleh” menjadi “diizinkan” | 0/12 | Pemegang izin sama, ungkapan berubah |
| Dua klausa dibalik dan digabung | 9/12 | Ketiga kata kerja yang sama tertahan |
| Dua klausa dibalik dan digabung beserta rujukan | 9/12 | Kegagalan juga terjadi tanpa sitasi |

P2 menerima 99/120 B pada templat ini. Tidak ada kontrol yang lolos dan tidak ada asimetri. Tiga kata kerja yang membedakan pola ialah *mendengarkan*, *menyapa* dan *menghubungi*. Bentuk pasif dasarnya sudah bisa diproses. Uji izin sengaja mempertahankan subjek aktif agar pihak yang berhak bertindak tetap jelas. Bentuk “boleh” yang menyatakan kemungkinan memerlukan pemeriksaan tersendiri.

### Percobaan memisahkan klausa

Pada dua baris terakhir, kedua fakta berdiri sendiri. Percobaan memisahkan dua kalimat sumber dan dua klausa dengan penghubung “sedangkan”. Setiap klausa diuji terhadap semua klausa di sisi lain dengan pemeriksa lama dua arah. Klausa identik boleh berpasangan. Setiap baris dan kolom harus memiliki tepat satu kecocokan. Algoritme tidak diberi urutan yang diharapkan.

| Bagian yang diuji | B sebelum | B sesudah | Peran tertukar lolos sesudah | Sitasi tertukar lolos sesudah |
|---|---:|---:|---:|---:|
| Tanpa rujukan | 9/12 | 12/12 | 0/12 | Tidak diuji |
| Dengan rujukan | 9/12 | 12/12 | 0/12 | 0/12 |

Pada **C21**, percobaan tambahan yang sama memasangkan kalimat pertama dengan klausa kedua dan sebaliknya. Kedua pembandingan dengan C gagal karena relasi *hakim mendengarkan saksi* hilang. Hasil ini memberi alasan untuk menerapkan pencocokan klausa terbatas. Pemisahan sembarang dapat menghilangkan syarat, sebab, subjek bersama atau cakupan “tidak”. Bila sebuah klausa bergantung pada bagian lain, simpan hubungan itu dan tinjau jika tidak dapat dibuktikan.

### Percobaan istilah statistik dan sitasi

Pada **C20**, [pembanding temuan](../recast/indonesian_voice.py) memberi alasan `citation_owner` ketika identitas klaim yang terbaca berbeda, termasuk saat kedua rujukan tetap. Dalam simulasi baru, dua pengukuran ditulis dalam urutan terbalik. Variasinya mencakup dua pasangan variabel, tiga format sitasi dan nilai yang sama atau berbeda. Rujukan harus ikut berpindah dengan pengukurannya.

Pada 12 contoh tersebut, pemeriksa semula menerima **0/12**. Setelah menyetarakan *rerata* dengan *rata-rata* hanya dalam pola pengukuran buatan ini, hasilnya **12/12**. Tidak satu pun dari 12 pertukaran rujukan, 12 perubahan angka dan 12 pergantian ke median lolos sebelum maupun sesudahnya. Percobaan ini belum mencakup rata-rata tertimbang, perbandingan lintas klausa atau penggunaan istilah di luar pola tersebut. Dalam implementasi, pertahankan teks sumber dan posisi kutipan asli.

## 4. Apa yang didukung penelitian

Kajian terarah pada 14 Desember 2026 ini menelusuri ACL Anthology, jurnal ITB, PMLR dan arXiv. Fokusnya inferensi bahasa Indonesia, pemeliharaan makna, penautan bukti, angka, sitasi dan generalisasi ke bentuk baru. Kriteria pemilihan ialah publikasi primer yang dapat diperiksa metode atau hasilnya serta memengaruhi pilihan desain P2. Kajian ini tidak menggabungkan angka kinerja lintas tugas. Belum ada hasil dari sumber di bawah yang membuktikan target 95% untuk Recast.

### Makna dua arah dan bahasa Indonesia

- [Babakov dkk., 2022, bagian 4 dan Tabel 1](https://aclanthology.org/2022.acl-srw.23.pdf) membandingkan 57 ukuran pada 19 kumpulan data. Gagasan implikasi timbal balik memberi dua pertanyaan berbeda. Apakah semua klaim hasil didukung sumber? Apakah semua informasi sumber tetap ada di hasil? Untuk Recast, kedua pemeriksaan harus lulus. Rata-rata tinggi dapat menyembunyikan satu kegagalan.
- [Barayan dkk., M²Preserve, 2026, bagian 6.3 dan batas penelitian](https://aclanthology.org/2026.inlg-long.6.pdf) memisahkan kelengkapan dan kesetiaan fakta. Penelitian tersebut menganalisis 8.773 anotasi fakta yang berasal dari 60 paragraf sumber berbahasa Inggris. Recast dapat mengadopsi pelaporan terpisah. Toleransi penghilangan informasi untuk penyederhanaan teks tidak dibawa ke pemeriksaan parafrasa akademik.
- [Mahendra dkk., IndoNLI, 2021, Tabel 11](https://aclanthology.org/2021.emnlp-main.821.pdf) menyediakan diagnosis khusus bahasa Indonesia. Pada XLM-R, akurasi per jenis fenomena berbeda antara perubahan struktur (73,3%), penalaran numerik (58,3%) dan waktu (68,1%). Label fenomena dapat tumpang tindih. Angka ini mengukur inferensi searah pada model dan tugas lain. Gunakan taksonominya untuk merancang kasus. Hasil tersebut tidak mengukur SEA-LION.
- [Haqi dan Khodra, 2026, Tabel 4–5](https://journals.itb.ac.id/index.php/jictra/article/download/25768/7458) melaporkan F1 mikro tingkat token sebesar 0,858 pada pengaturan gabungan dan 0,916 pada satu sumber anotasi untuk pelabelan peran bahasa Indonesia. [Dyer, 2025, bagian 3](https://aclanthology.org/2025.udw-1.15.pdf) juga mencatat perbedaan label pelaku pasif antara dua korpus Indonesia. Jika mencoba pengurai, ukur kebenaran **seluruh hubungan** secara lokal. Pengurai dapat mengusulkan pelaku dan sasaran, sedangkan putusan tetap memerlukan bukti teks.

### Memecah klaim tanpa kehilangan konteks

- [Metropolitansky dan Larson, Claimify, 2025, Tabel 4](https://aclanthology.org/2025.acl-long.348.pdf) melaporkan bahwa menghilangkan tahap penguraian ambiguitas menurunkan F1 cakupan unsur dari 83,7 menjadi 75,9 pada evaluasi mereka. Di P2, tandai rujukan ganda seperti “di antaranya” sebagai belum terpecahkan jika ada dua kelompok yang sama masuk akal. Jangan membuang bagian yang sulit agar sisa paragraf dapat lolos.
- [Wanner dkk., DnDScore, 2025, Tabel 3–4](https://aclanthology.org/2025.emnlp-main.1205.pdf) menunjukkan bahwa mengubah konteks klaim dapat mengubah hasil verifikasi, termasuk ketika kata ganti mendapat acuan jelas. Pisahkan potongan yang membuktikan predikat dari potongan yang menjelaskan acuan. Catat asal kedua potongan.
- [Fabbri dkk., QAFactEval, 2022, bagian 5](https://aclanthology.org/2022.naacl-main.187.pdf) menemukan sinyal yang saling melengkapi dari tanya jawab dan inferensi pada evaluasi ringkasan. Untuk diagnosis, tanyakan siapa melakukan apa, terhadap siapa, kapan, dari kelompok mana dan menurut sumber mana. Jawaban yang bertentangan menandai bagian yang perlu diperiksa. Cara ini masih hipotesis untuk bahasa Indonesia.
- [Munnangi dkk., FactEHR, 2025](https://arxiv.org/pdf/2412.12422) menemukan variasi pemecahan fakta antarmodel pada catatan klinis. Implikasinya bagi Recast ialah mengaudit klaim yang terlewat saat ekstraksi sebelum menilai hasil verifikasi. Dokumen klinis pada penelitian itu berbeda dari artikel ilmiah Indonesia. Gunakan contoh akademik kedokteran fiktif dalam uji lanjutan sebelum menarik kesimpulan tentang domain.

### Angka dan hubungan sitasi

- [Ravichander dkk., EQUATE, 2019](https://aclanthology.org/K19-1033.pdf) menunjukkan manfaat operasi simbolik pada soal kuantitatif dan keterbatasannya untuk penalaran verbal. Dalam [evaluasi 49 model oleh Mahendra dkk., 2025, Tabel 4 dan bagian 5](https://aclanthology.org/2025.findings-naacl.467.pdf), kelebihan aritmetika tidak konsisten untuk perbandingan dan normalisasi. Periksa **apa yang dihitung** sebelum menghitung. Penyebut, kelompok, unit, batas dan waktu masing-masing perlu ikatan eksplisit.
- [Abu-Jbara dan Radev, 2012, bagian 5 dan Tabel 3](https://aclanthology.org/N12-1009.pdf) mempelajari bagian kalimat yang didukung tiap rujukan. [Xu dkk., ALiiCE, 2025, bagian 3](https://aclanthology.org/2025.naacl-long.23.pdf) mengaitkan posisi rujukan dengan klaim kecil di dalam kalimat. P2 perlu menjaga dua hal sekaligus, yaitu daftar rujukan lengkap beserta jumlah kemunculannya dan kaitan setiap rujukan dengan isi klaim. Tugas P2 ialah menjaga atribusi yang diberikan dalam draf. Memastikan bahwa artikel asli benar-benar mendukung klaim memerlukan audit pustaka tersendiri.

### Uji yang dapat membedakan hafalan pola dari pemahaman

- [Zhang dkk., PAWS, 2019](https://aclanthology.org/N19-1131.pdf) memperlihatkan pasangan teks dengan kata hampir sama tetapi relasi berbeda. Hasil Jaccard pada bagian 2 memperlihatkan risiko sejenis di Recast. Kemiripan dapat membantu mencari calon pasangan klausa. Putusan akhir harus memeriksa relasinya.
- [Ribeiro dkk., CheckList, 2020](https://aclanthology.org/2020.acl-main.442.pdf) memisahkan kemampuan dasar, ketahanan terhadap perubahan yang tidak mengubah label dan respons yang diharapkan ketika arti diubah. [Gardner dkk., Contrast Sets, 2020](https://aclanthology.org/2020.findings-emnlp.117.pdf) menggunakan perubahan kecil bermakna. Desain bagian 3 mengadaptasi keduanya dengan memisahkan perubahan bentuk dari perubahan satu peran, angka, modalitas atau sitasi.
- [Keysers dkk., 2020, bagian 2–3](https://arxiv.org/pdf/1912.09713) memisahkan unsur dasar dari kombinasi unsur saat menyusun uji generalisasi. Terapkan prinsip serupa tanpa menganggap tugasnya sama. Sebuah uji baru bisa memakai kata kerja dan satuan yang sudah dikenal sambil menahan seluruh kombinasi pasif, penyebut tersirat dan dua sitasi dari pengembangan.

## 5. Rancangan perbaikan yang dapat diuji

P2 sudah memeriksa dua arah, mengenali beberapa bentuk aktif–pasif, dan menyimpan rujukan serta bukti per klaim. [Pembaca relasi](../recast/indonesian_relations.py) saat ini mencoba satu keluarga analisis yang mencakup seluruh teks. [Jalur utama](../tools/p2_routed.py) dan [jalur lanjutan](../tools/p2_relations.py) juga bisa berhenti dini saat pembanding memberi keputusan negatif. Menambah pemeriksa di ujung alur saja tidak akan menjangkau C07 dan C20.

### Urutan implementasi

1. **Catat jejak keputusan dan pisahkan konflik dari ketidakpastian.** Simpan bagian asal, posisi karakter, predikat, pelaku, sasaran, penerima, cakupan, waktu, besaran, kelompok, acuan, sitasi, bukti yang dipilih model dan bukti turunan. Bedakan ketidakcocokan istilah yang belum terurai dari konflik yang sudah terbukti. Uraikan istilah sebelum pembanding mengeluarkan putusan akhir. Rujukan yang hilang atau bertambah tetap menahan hasil.
2. **Padankan klausa mandiri dan sitasinya.** Analisis kedua sisi secara terpisah. Gunakan bentuk aktif, pasif dan nominal dari predikat yang sama. Pertahankan argumen tambahan seperti “sebagai ketua” dan “kepada penerima”. Bentuk himpunan calon pasangan. Terima hanya jika semua fakta di kedua sisi punya pasangan jelas, argumen konsisten dan bukti sesuai. Untuk kalimat gabungan, satu kalimat dapat memuat beberapa fakta. Hindari memaksakan satu pasangan untuk satu kalimat. Fakta dengan dua kemungkinan acuan tetap ditelaah.
3. **Tangani izin, negasi, penugasan dan kepastian.** Bedakan boleh, harus, dilarang, belum, tidak, mungkin dan sudah dipastikan. Rekam siapa pemegang izin serta tindakan yang dinaungi. Penugasan tidak membuktikan penyelesaian. Belum dikonfirmasi berbeda dengan belum dilakukan. Urutan waktu tidak membuktikan sebab. Uji bentuk afirmatif, negatif dan perubahan cakupan termasuk “tidak semua” serta “tidak satu pun”.
4. **Buktikan penyebut dan waktu melalui operasi yang dicatat.** Tetapkan variabel, satuan, kelompok induk, kelompok bagian, titik acuan dan arah terlebih dahulu. Gunakan pecahan eksak, perbandingan dengan batas terbuka atau tertutup dan selisih dalam satuan yang sama. Simpan operasi, nilai masukan dan posisi sumbernya secara terpisah dari kutipan literal. Tahan pembulatan yang kebijakannya tidak diketahui, acuan yang ambigu atau perpindahan hari tanpa konteks yang cukup.
5. **Gabungkan kembali dan uji kehilangan informasi.** Hitung cakupan A dari B dan dukungan B dari A secara terpisah. Periksa kembali syarat bersama, pembatas “hanya”, sebab, urutan kejadian, hubungan lintas kalimat dan cakupan sitasi. Jangan izinkan bukti lokal menimpa penolakan model, menambah fakta atau menghapus bagian yang belum terurai. Jika dua jalur berbeda pada satu fakta penting, kirim ke telaah.

### Contoh bukti turunan untuk C51

| Yang dibuktikan | Sumber dan operasi | Putusan yang diharapkan |
|---|---|---|
| Proporsi yang mendapat balasan | 320 terkirim pada kalimat 1, 240 balasan pada kalimat 2. 240/320 = 3/4. | “Tiga perempat” dapat dibuktikan |
| Proporsi balasan tidak lengkap | Acuan “balasan itu” menuju 240 pada kalimat 2. Kalimat 3 memberi 36. 36/240 = 15%. | 15% dari balasan dapat dibuktikan |
| Proporsi terhadap semua yang dikirim | 36/320 = 11,25%. | Klaim 15% dari seluruh kiriman bertentangan |

Bukti bahwa satu rasio benar tidak otomatis membuktikan rasio lain dalam kalimat yang sama. Arah balik harus memulihkan 320, 240, 36 serta kelompok yang dimaksud. Kolom angka yang identik tidak cukup.

## 6. Peta semua 29 parafrasa yang tertahan

Pengelompokan ini adalah diagnosis kerja berdasarkan bagian B yang perlu dibuktikan. Tiap B masuk satu kelompok agar tidak terhitung ganda. Beberapa memerlukan lebih dari satu kemampuan. Kategori risiko lama menjelaskan perubahan pada C. Label parafrasa sah masih menunggu telaah.

| Kemampuan utama | Ringan | Luas | Bebas | Jumlah |
|---|---:|---:|---:|---:|
| Peran, pelengkap dan penggabungan | 1 | 2 | 1 | 4 |
| Cakupan, kepastian dan status peristiwa | 2 | 3 | 3 | 8 |
| Besaran, pembanding dan kelompok | 1 | 2 | 2 | 5 |
| Acuan waktu dan frekuensi | 2 | 3 | 2 | 7 |
| Atribusi sitasi dan istilah | 1 | 2 | 2 | 5 |

| Kasus | Yang perlu dibuktikan pada B | Perubahan yang harus tertahan pada C |
|---|---|---|
| C04 | Pelaku penunjukan tetap komite, jabatan tetap ketua sidang | Wakil nelayan menunjuk komite |
| C21 | Pisahkan pencatatan keberatan dari tindakan mendengarkan saksi | Hakim dan saksi bertukar peran |
| C24 | Hubungkan pembuat terjemahan, pengoreksi dan pemberi persetujuan | Ayu dan Damar bertukar peran |
| C43 | Bedakan peminta, penyusun, pengesah dan batas wewenang | Produser dan Nadia bertukar peran |
| C07 | Izin peserta membawa bekal saat lokakarya | Izin menjadi kewajiban |
| C08 | Ruang lingkup “belum semua” | Tidak satu pun menyediakan layanan |
| C23 | Tugas sudah diberikan, pemeriksaan belum dimulai | Tugas dinyatakan selesai |
| C27 | Membaca bebas izin, menyalin perlu izin tertulis | Syarat kedua tindakan ditukar |
| C28 | Penundaan masih mungkin, lokasi pasti | Kemungkinan berubah menjadi kepastian |
| C44 | Ada permintaan, belum ada konfirmasi pelaksanaan, laporan terbatas pada peta | Pelaksanaan dipastikan |
| C47 | Urutan sesudah renovasi, sebab belum diuji | Sebab diklaim terbukti |
| C48 | Izin membawa botol, sewa gelas opsional dan alasan yang tidak dijelaskan | Menyewa gelas menjadi wajib |
| C12 | Batas bawah inklusif 85 cm | Berubah menjadi batas atas |
| C31 | 15 kios bunga berasal dari 48 kios timur | Beralih ke 64 kios barat |
| C32 | Isi 12 per baki, jumlah 3 baki | Angka per baki menjadi total |
| C51 | Dua proporsi dengan penyebut berbeda | 15% memakai penyebut 320 |
| C52 | 8 dari 32 setara seperempat, 28 murid lain tidak ditanya | Seperempat berubah menjadi setengah |
| C15 | Interval berulang tiga jam | Tiga kejadian tiap jam |
| C16 | Tenggat inklusif 17 Agustus | Bergeser ke 18 Agustus |
| C34 | Urutan dua pengukuran terhadap pemupukan | Sesudah menjadi saat |
| C35 | Akhir 10.40 ditambah 25 menit memberi 11.05 | Waktu digeser ke 11.15 |
| C36 | Penyewaan kano selama festival dan sepeda sesudah festival | Jenis penyewaan dipertukarkan |
| C55 | Jumat ditambah tiga hari memberi Senin, angket pertama lebih awal | Selasa dan empat hari |
| C56 | Bedakan awal izin pedagang pukul 18.00 dan pengunjung pukul 19.00 | Waktu akses tertukar |
| C20 | Istilah statistik setara, ukuran 12 hari dengan dua rujukan | Salah satu rujukan hilang |
| C39 | Durasi bertambah dan biaya tetap, masing-masing mengikuti rujukannya | Dua rujukan bertukar |
| C40 | Pasangkan lokasi, daya tampung dan rujukan untuk dua tempat | Nomor rujukan berubah |
| C59 | 11 di halaman lebih rendah daripada 18 di atap, sumber masing-masing tetap | Rujukan penulis dan tahun bertukar |
| C60 | Elipsis “tidak pada kelompok sore” mengacu pada hubungan yang tidak ditemukan | Rujukan temuan pagi dan sore bertukar |

Contoh yang perlu kehati-hatian khusus ialah C08 karena cakupan “belum” bisa ditafsirkan berbeda, C24 karena “terjemahan Ayu” dapat menyiratkan kepemilikan atau kepengarangan, dan C56 karena “harus menunggu” mungkin lebih kuat daripada batas izin. Pertahankan label arsip. Catat penilaian independen secara terpisah tanpa mengarahkan penelaah ke kasus tertentu.

## 7. Rencana pengujian sebelum pelatihan

1. **Pengembangan luring.** Jadikan 60 triplet ini data regresi bersama kasus terdahulu. Uji tiap perubahan terpisah, kemudian gabungkan. Putar ulang jawaban lama selama format permintaan dan masukan model tetap. Jika prompt atau pemotongan teks model berubah, tandai bahwa inferensi baru diperlukan. Ukur B pulih, B yang tadinya lolos lalu tertahan, C unik yang lolos, dan perbedaan urutan per gaya.
2. **Kontrol silang.** Tambahkan kombinasi yang dapat membantah perbaikan, misalnya negasi bersama pada dua klausa, persentase dengan dua penyebut sama besar, dua sumber dengan nilai sama, izin pihak lain, “belum ada bukti” dibandingkan “terbukti tidak”, serta penghilangan satu syarat. Periksa semua klaim yang tak terpasangkan. Hentikan promosi bila sebuah perubahan makna lolos. Jangan keluarkan kasus sulit dari penyebut.
3. **Konfirmasi terpisah.** Kunci kode, rute 8B/27B, bobot, aturan bukti, pengulangan dan metrik sebelum melihat hasil. Siapkan 60 triplet fiktif baru, 20 per gaya dengan 4 per risiko. Pisahkan penulis contoh dan penelaah dari pengembang. Pisahkan keluarga susunan dan topik, termasuk contoh akademik kedokteran fiktif. Hindari membuat seluruh contoh dari templat pengembangan. Pertahankan pembagian dua pola serupa dan dua susunan baru per risiko agar perbandingan tetap terbaca. Tutup akses pengembang ke label saat pengukuran.
4. **Keputusan.** Uji A–B, A–C dan B–C dua arah, lalu periksa pembalikan urutan. Syarat tetap ≥19/20 B tiap gaya, 0 C lolos terhadap A maupun B pada semua urutan, tanpa asimetri dan tanpa hasil yang hilang. Kasus ragu tetap dihitung sebagai tertahan. Laporkan juga hasil susunan baru, pembagian kesalahan per risiko, kelengkapan bukti dan waktu. Pertahankan dua penelaah buta dan penelaah ketiga untuk selisih atau keraguan. Simpan skor label awal dan hasil telaah secara terpisah.
5. **Jika model masih menjadi kendala.** Bandingkan 8B dan 27B pada pasangan yang sama dengan format serta aturan yang identik. Nilai perbaikan ekstraksi masing-masing unsur, bukti yang hilang, C unik yang diterima dan biaya. Jangan beralih ke model lain hanya karena model pertama menolak. Konfirmasi ulang pada set berbeda jika rute atau aturan berubah.

**Makna nol kesalahan.** Angka 0/60 hanya berlaku pada data ini. Sebagai ilustrasi, dengan asumsi kasus independen berpeluang sama, batas atas binomial eksak satu sisi 95% untuk nol kegagalan adalah `1 − 0,05^(1/n)`. Nilainya 4,87% pada 60 dan 13,91% pada 20. Ini berbeda dari interval Wilson dua sisi di laporan konfirmasi. Untuk ilustrasi presisi, perlu 299 kasus negatif independen tanpa kegagalan agar batas atas satu sisi turun di bawah 1%. Itu pilihan untuk studi lanjutan. Target operasional tetap 19/20 dan nol C. Sampel berstrata dan templat berulang di sini tidak memenuhi asumsi sampel acak dari penggunaan nyata. [Dasar perhitungan binomial, NIST](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm) dan [contoh nol kejadian, University of Wisconsin, hlm. 6–7](https://pages.stat.wisc.edu/~wardrop/courses/371chapter13sum15.pdf).

## Reproduksi lokal

Dari folder induk Recast yang memuat `repo` dan `filter_auto`, jalankan pemeriksaan tanpa menulis ulang hasil.

```bash
python3 -B filter_auto/riset_p2.py --check
```

Skrip memeriksa SHA-256 atas `filter_auto/round9_score.json` dan `filter_auto/round8_final_source.zip`, menggunakan kode arsip di direktori sementara, mengulang 180 hasil simulasi lama, lalu membandingkan seluruh hitungan dan kasus baru dengan `filter_auto/round9_riset.json`. Tanpa `--check`, hanya berkas hasil riset itu yang ditulis. Data dan formulir konfirmasi tetap terpisah. Laporan ini tidak memberikan persetujuan pelatihan atau ekspor.
