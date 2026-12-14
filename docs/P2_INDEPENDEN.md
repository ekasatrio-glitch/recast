# Recast P2 | Konfirmasi otomatis putaran 11

14 Desember 2026 · [Bukti per kasus](../../Recast-P2-independent.html) · [Protokol](../../filter_auto/round11_protocol.md) · [Audit](../../filter_auto/round11_audit.json) · [Putaran 10](P2_KOMPOSISI.md)

**Pertahankan 8B dan 27B untuk evaluasi. Tunda pemakaian calon di aplikasi dan pelatihan pada korpus penulis.** Dari 60 parafrasa baru yang diberi label setara, 9 lolos (15%). Ketiga kelompok berada di bawah 19/20. Tidak satu pun dari 60 kontrol perubahan makna diterima. Angka 19/20 bebas pada pemutaran ulang lama belum terkonfirmasi. Dua penelaah manusia masih diperlukan untuk memeriksa label.

| Kelompok | Model | Dukungan model A–B | Aturan putaran 10 pada teks baru | Calon pada teks baru | Wilson 95% calon | C lolos |
|---|---|---:|---:|---:|---:|---:|
| Ringan | 8B | 20/20 | 7/20 | 7/20 (35%) | 18,1–56,7% | 0/20 |
| Luas terstruktur | 8B | 20/20 | 1/20 | 1/20 (5%) | 0,9–23,6% | 0/20 |
| Bebas | 27B | 20/20 | 0/20 | 1/20 (5%) | 0,9–23,6% | 0/20 |
| Semua | 8B dan 27B | 60/60 | 8/60 | 9/60 (15%) | 8,1–26,1% | 0/60 |

Hanya **G42** berpindah dari tertahan menjadi diterima. P2 mengaitkan permintaan ketua panitia dengan penyusunan laporan oleh Ratna. Pemeriksaan rujukan oleh Arman dan persetujuan oleh Nisa dikenali sebagai dua tindakan terpisah. Pemadanan peran tambahan digunakan pada 1 dari 180 pasangan. Tidak ada pasangan yang mengaktifkan pemadanan kausalitas baru, sehingga ketepatannya belum bisa dinilai dari sampel ini.

Sebanyak 360 arah valid, tanpa asimetri. Aturan pembanding juga menahan seluruh C. Untuk 0/60 C yang lolos, rentang Wilson 95% adalah 0–6,0%. Model saja mendukung 19 C unik terhadap A atau B, termasuk 10 dari 12 perubahan sitasi dan 6 dari 12 perubahan peran. Temuan ini mendukung penggunaan pemeriksaan tambahan setelah putusan model.

### Mengapa 51 parafrasa tertahan

Sebanyak 48 masuk telaah dan 3 ditolak. Bukti lengkap tersedia pada 50 dari 51. Pada G52, satu arah masih kekurangan bukti. Ketika bukti dan dukungan disimulasikan lengkap, seluruh 51 tetap tertahan. Dengan demikian, memperbesar model pemeriksa saja tidak akan menyelesaikan hambatan yang terukur di sini.

| Alasan awal menurut aturan | B tertahan | Contoh dan masalah yang perlu diuji |
|---|---:|---|
| Perubahan istilah | 26 | G03 mengubah “membantu” menjadi “dibantu”. C juga menggunakan bentuk pasif, tetapi membalik pihak yang membantu. |
| Perubahan klaim | 12 | G46 memindahkan peristiwa penataan ulang ke awal kalimat dan mempertahankan pelaku yang tidak menguji sebab akibat. Bentuk peristiwa tersebut belum dikenali oleh pemadanan tambahan. |
| Kaitan sumber dan klaim | 10 | G38 membalik urutan dua pernyataan. B membawa masing-masing sitasi ke klaimnya, sedangkan C menukarnya. |
| Perubahan banyaknya angka | 2 | G51 mengulang total 26 peserta. G52 menulis angka 8 sebagai “delapan”. Periksa pula pembagian subkelompok dan acuan “sisanya”. |
| Perubahan banyaknya rujukan | 1 | G37 menggabungkan dua klaim bersumber [14] dengan satu sitasi. Lingkup rujukan setelah penggabungan perlu diperiksa. |

Kelompok pola umum menerima 4/30 B dan kelompok variasi menerima 5/30. Pada bagian aktif–pasif yang ditandai sebelum penilaian, 3/29 B lolos. Hasil B menurut risiko ialah 1/12 peran, 1/12 negasi atau modalitas, 2/12 angka, 4/12 waktu dan 1/12 sitasi. Kategori ditetapkan berdasarkan perubahan di C. Alasan aturan pada B dapat berbeda.

### Analisis setelah hasil dibuka

[Kode diagnosis](../../filter_auto/round11_diagnostics.py) · [Hitungan dan ID per kasus](../../filter_auto/round11_diagnostics.json)

Dengan calon yang sama, pembuktian melalui penggabungan klausa menerima 25 B lama dan hanya 1 B baru. Pemadanan aktif–pasif melalui jalur `voice_bound` menerima 15 B lama dan 1 B baru. Kedua sampel sama-sama memiliki 33 kasus dengan jumlah kalimat B lebih sedikit daripada A. Median panjang A bertambah dari 10 menjadi 13,5 kata. Median kemiripan Jaccard himpunan kata A dan B justru naik dari 0,534 menjadi 0,645. Perbedaan tersebut menunjukkan pentingnya menguji cakupan struktur. Perbandingan dua sampel tidak mengisolasi satu penyebab.

Simulasi deskriptif berikut menghitung dampak menerima juga pasangan yang ditahan untuk telaah dalam dua urutan karena relasi belum terurai, dengan dukungan model dua arah, bukti lengkap dan alasan awal sama. Setiap baris memakai keluaran tersimpan yang sama. Tidak ada aturan produksi atau skor uji yang diubah.

| Syarat yang dilonggarkan dalam simulasi | B diterima | C unik diterima |
|---|---:|---:|
| Tanpa pelonggaran | 9/60 | 0/60 |
| Istilah saja | 35/60 | 7/60 |
| Klaim saja | 21/60 | 2/60 |
| Kaitan sitasi saja | 19/60 | 3/60 |
| Ketiganya | 57/60 | 12/60 |

Angka agregat terakhir mencapai 95% dengan 20/20 ringan, 19/20 luas dan 18/20 bebas. Pelonggaran itu akan meloloskan pertukaran peran, status permintaan yang berubah menjadi pelaksanaan, negasi, jumlah, tenggat dan atribusi rujukan yang salah.

### Prioritas lanjutan

1. Cocokkan pelaku, tindakan, objek dan status per klausa pada konstruksi aktif, pasif, koordinasi dan nominalisasi. Gunakan G01, G03, G21, G23 dan G44 sebagai regresi berpasangan dengan kontrol pertukaran pelaku atau perubahan status.
2. Pertahankan tautan rujukan ke setiap klaim saat klausa dipindahkan. Uji penggabungan [14] pada G37 dan pertukaran dua rujukan pada G38–G40. Tangani pengulangan penyebut serta padanan angka dan kata tanpa membenarkan perpindahan jumlah antarkelompok.
3. Uji batas antara observasi, pengujian hipotesis dan pembuktian kausalitas secara terpisah. Minta penelaah memeriksa kemungkinan penambahan informasi, misalnya penanda keserentakan “saat” pada G43. Label lama tetap utuh.
4. Setelah perbaikan, jadikan putaran 11 sebagai regresi. Minta penyusun lain membuat data baru langsung dalam bahasa Indonesia, pisahkan pembuat kasus dan pemeriksa, lalu kunci label sebelum inferensi. Tambahkan naskah fiktif akademik sesuai sasaran Recast. Pertahankan batas per kelompok dan larangan menerima C.

## Ruang lingkup konfirmasi

Pengujian ini memisahkan data baru dari data pengembangan dan menyamakan jawaban model untuk kedua pemeriksa. Penilaian manusianya masih terbuka. Versi utama di [p2_composed](../tools/p2_composed.py) menjadi pembanding. [Calon](../../filter_auto/p2_lanjutan/relasi.py) menambahkan hubungan antara peminta, pelaksana, tindakan dan pemeriksa, serta penautan pernyataan tentang pengujian sebab akibat ke perubahan yang diamati. CLI utama tetap menggunakan aturan putaran 10.

**Dari mana angka 17 dan 19 berasal.** Pada putaran 10, pemeriksa utama meloloskan 17 dari 20 B bebas. Setelah kasus dibuka, calon memulihkan F44 dan F48 pada jawaban yang sama. Angka 19/20 tersebut mengukur kecocokan pada data pengembangan. F46 tetap tertahan karena lingkup waktu. Pergeseran dari “tidak menguji” ke “tidak meneliti” pada F48 juga membutuhkan pertimbangan manusia.

### Data dan independensi

1. Sebelum penyusunan kasus, [daftar terkunci](../../filter_auto/round11_frozen.json) mencatat sidik 90 berkas, termasuk kode, protokol, instruksi penilaian, rute dan kontrol. Paket lama telah diperiksa ulang. Semua penghitungan berikut menggunakan versi tersebut.
2. Model lokal Apple `SystemLanguageModel.default` membuat draf dalam 60 sesi terpisah tanpa akses ke pemeriksa atau hasil uji. [Instruksi penulis](../../filter_auto/round11_writer.swift) menyebut topik, bentuk, risiko dan sejumlah konstruksi khusus. Model pada Mac ini belum mendukung penyusunan dalam bahasa Indonesia. Asisten pengembang menerjemahkan draf berbahasa Inggris, memperbaiki kasus dan menetapkan label sementara sebelum inferensi. Sebagian memerlukan penulisan ulang substantif, misalnya ketika kontrol belum berbeda makna. [Catatan per kasus](../../filter_auto/round11_authorship.json) menyimpan alasan tiap suntingan dan sidik draf. Keterlibatan pengembang membatasi independensi label.
3. [Enam puluh triplet](../tests/fixtures/p2_independent60.jsonl) memuat 180 teks fiktif. Tidak ada teks yang sama dengan 3.587 teks terdahulu, termasuk setelah angka disamarkan. Median kemiripan Jaccard terdekat berdasarkan potongan empat karakter sebesar 0,143 dan tertinggi 0,406. [Pemeriksaan kebaruan](../../filter_auto/round11_novelty.json) tidak menyingkirkan kemiripan pola. Topik sehari-hari menguji pemindahan aturan ke teks lain. Kemampuan menyunting naskah medis lengkap belum diukur.
4. Tiap kelompok memuat empat kasus per risiko dengan dua pola umum dan dua variasi. Teks, label, pasangan tanpa label, instruksi, paket dan [notebook](../../Recast_P2_independent.ipynb) dikunci [sebelum pengujian](../../filter_auto/round11_lock.json). SEA-LION hanya menilai pasangan teks. Semua kasus tetap masuk penyebut.

### Cara membaca skor

- A adalah sumber. B dimaksudkan mempertahankan makna. C memuat perubahan. Tiap triplet menghasilkan A–B, A–C, B–C dan ketiga urutan balik. Dukungan dua arah, bukti dan pemeriksaan lokal menentukan penerimaan. C dihitung sekali jika salah satu dari empat urutan yang melibatkannya lolos.
- Ambang per gaya adalah minimal 19 B dari 20, nol C lolos untuk keseluruhan sampel, 360 arah valid dan putusan konsisten saat urutan dibalik. Rentang Wilson 95% menggambarkan ketidakpastian pada sampel kecil yang dipilih dengan sengaja. Angka ini tidak menjamin kinerja populasi.
- SEA-LION 8B Q6_K menerima 240 arah ringan dan luas terstruktur. SEA-LION 27B Q4_K_M menerima 120 arah bebas. Kedua model menghadapi kasus yang berbeda. Skor antargaya tidak bisa dipakai untuk menentukan model yang lebih unggul.
- Regresi sebelum inferensi meliputi 8.066 arah dengan dukungan dan bukti simulasi penuh, kemudian tiga pemutaran ulang masing-masing 360 arah tersimpan. Kandidat menerima 57/60, 53/60 dan 59/60 B pada putaran 8, 9 dan 10. Semua kontrol perubahan tertahan, tanpa asimetri. Regresi dan data baru dilaporkan terpisah karena sebagian data lama berulang.

## Telaah dua orang

[Petunjuk](../../filter_auto/round11_review/PANDUAN.md) memisahkan paket [pertama](../../filter_auto/round11_review/telaah-1.html) dan [kedua](../../filter_auto/round11_review/telaah-2.html). Masing-masing memuat 180 perbandingan dengan urutan dan sisi yang diacak. Berikan hanya satu HTML kepada tiap penelaah. Arsip reproduksi, kunci, label dan laporan ini untuk koordinator. Tidak ada formulir yang dikirim kepada pihak luar.

Pencarian lokal mencocokkan sidik isi untuk membedakan putaran 9, 10 dan 11 sekalipun nama berkas diubah. Hasil lama tidak dapat menggantikan penilaian terhadap kasus baru. Formulir menyimpan pekerjaan ketika penelaah mengunduh draf atau hasil lengkap. Jangan menutup formulir yang berisi pekerjaan tanpa mengunduhnya terlebih dahulu.

Pada 14 Desember pukul 14.00 WIB, tidak ditemukan berkas yang cocok di folder lokal yang dapat diperiksa, termasuk iCloud lokal dan arsip ZIP terbaru. Pencarian nama berkas di Google Drive dan lampiran di Gmail juga tidak menemukan jawaban. Penyedia OneDrive tidak merespons dan macOS menolak akses ke Tong Sampah. Pemeriksaan berkas tidak mencakup isian yang belum diunduh dari formulir terbuka. Hasil tersebut tidak memastikan bahwa penelaah belum mengerjakan tugas.

Setelah menerima jawaban, jalankan dari folder utama proyek dengan lokasi sebenarnya. Perintah `compare` menjalankan penggabungan dan mencocokkan putusan dengan hasil terkunci. Gunakan `combine` bila hanya memerlukan rekap.

```sh
python3 -B filter_auto/temukan_telaah.py "$HOME/Downloads"
python3 -B filter_auto/round11_review.py compare /privat/putaran11/telaah-1-lengkap.json /privat/putaran11/telaah-2-lengkap.json
```

Perselisihan atau keraguan menghasilkan paket untuk orang ketiga. Setelah paket itu selesai, sertakan berkas jawabannya sebagai argumen ketiga. Periksa ketidakkonsistenan antarpasangan, setiap perbedaan label dan kasus berbeda makna yang diterima P2. Kode yang berbeda belum membuktikan independensi orangnya. Jangan mengubah hasil terkunci atau memberi izin pelatihan dari rekap.

## Reproduksi luring

[Jawaban L4](../../Recast-P2-independent.json) · [Log VM](../../filter_auto/round11_run.log) · [Catatan sesi](../../filter_auto/round11_session.json) · [Skor calon](../../filter_auto/round11_score.json) · [Pembanding](../../filter_auto/round11_baseline.json) · [Arsip lokal untuk koordinator](../../filter_auto/round11_independent.zip)

Setelah uji Gemma, kernel dimulai ulang pada satu NVIDIA L4 di Colab. Tersedia 22.564 MiB dari total 23.034 MiB. Lingkungan sementara menjalankan sel notebook terverifikasi tanpa memasang Drive. SEA-LION 8B menggunakan 33/33 lapisan GPU dengan 15 panggilan ulang dalam 280,13 detik. SEA-LION 27B menggunakan 63/63 lapisan GPU dengan 5 panggilan ulang dalam 461,46 detik. Total 380 panggilan untuk 360 arah, tanpa melanjutkan jawaban lama.

Proses P2 termasuk persiapan membutuhkan 1.751 detik. Estimasi pada tarif 2,73 unit per jam sebesar 1,328 unit. Panel menampilkan 189,42 unit saat uji P2 dimulai dan 188,05 saat runtime dilepas, dengan 0 sesi aktif dan tarif 0. Panel dapat terlambat diperbarui. Sidik jawaban dan log dicocokkan sebelum runtime dilepas.

Dari folder utama proyek, cocokkan sidik arsip. Setelah mengekstrak arsip ke folder baru, jalankan tiga perintah terakhir dari akar hasil ekstraksi. Pemeriksaan ini tidak menghubungi Colab.

```sh
shasum -a 256 -c filter_auto/round11_final.sha256
shasum -a 256 -c checksums.sha256
python3 -B filter_auto/round11_archive.py verify
python3 -B filter_auto/test_round11_workflow.py
```

Pengujian mencocokkan ulang paket, hasil regresi, sidik keputusan dari VM, tiap rentang bukti dan hitungan kedua pemeriksa. Ia juga memeriksa integritas dua formulir dan laporan. Arsip tidak memuat bobot model, naskah pengguna atau tanggapan penelaah. Hasil uji teknis Gemma tersedia di [panduan P3](P3_GAYA.md) secara terpisah.
