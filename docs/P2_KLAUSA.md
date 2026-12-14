# P2 | Pemadanan klausa dan konfirmasi putaran 12

## Cakupan hasil

[Laporan interaktif](../../Recast-P2-regresi-11.html) hanya memakai kembali contoh serta jawaban putaran 11. [Paket kasus baru](../../filter_auto/round12_lock.json) dikunci setelah regresi dan sebelum pengujian SEA-LION. Periksa [status proyek](../../RECAST_STATUS.md) untuk perkembangan sesi berikutnya. Jangan menafsirkan angka 59/60 sebagai hasil konfirmasi.

## Konfirmasi pada 60 kasus baru

**Target belum tercapai.** [Laporan interaktif](../../Recast-P2-scoped.html) · [Audit](../../filter_auto/round12_audit.json) · [Diagnosis](../../filter_auto/round12_diagnostics.json) · [Sesi L4](../../filter_auto/round12_session.json)

| Gaya | Modus | CLI utama | Calon putaran 11 | Calon putaran 12 | C diterima oleh P2 |
|---|---|---:|---:|---:|---:|
| Ringan | 8B | 6/20 | 6/20 | 8/20 | 0/20 |
| Luas terstruktur | 8B | 2/20 | 2/20 | 2/20 | 0/20 |
| Bebas | 27B | 0/20 | 0/20 | 0/20 | 0/20 |

Pada 60 kasus fiktif baru, 10 B diterima dan 50 tertahan. H03 dan H20 pulih berkat pemadanan peran dan cakupan dua rujukan. Seluruh 360 arah sah, tanpa asimetri penerimaan. Sebanyak 18 panggilan diulang pada 8B dan 14 pada 27B. Hasil penghitungan lokal cocok dengan sidik keputusan VM untuk kedua model. Satu sesi L4 menjalankan proses selama 1.606 detik dengan estimasi 1,218 unit. Saldo yang sempat terlihat setelah pelepasan adalah 186,91 unit, tanpa sesi aktif. Panel dapat terlambat memperbarui saldo.

SEA-LION mendukung ke-60 B, juga 29 C unik yang keliru, termasuk 11 dari 12 perubahan sitasi. Dari 50 B yang tertahan, 46 sudah memiliki bukti model lengkap. Ke-50 B tetap tertahan dalam simulasi dukungan penuh. Alasan pemeriksaan awal mencakup 25 perbedaan istilah, 10 perubahan klaim, 7 kaitan nilai, 5 bentuk angka dan 3 kaitan sitasi. Alasan pertama belum tentu satu-satunya penyebab. Uji ini menunjukkan keterbatasan aturan pada susunan yang berbeda. Menyetel aturan pada data ini akan mengubah peran data H menjadi regresi.

Jumlah B yang diterima untuk risiko peran, negasi, angka, waktu dan sitasi berturut-turut 4, 0, 1, 2 dan 3 dari 12 per risiko. Pembanding pada jawaban yang sama memisahkan efek perubahan kode dari efek model. Perbedaan gaya dan kesulitan kasus menghalangi perbandingan langsung kemampuan kedua model. Label tetap sementara. Jangan gunakan skor ini untuk memulai pelatihan.

## Hasil pengembangan pada jawaban lama

[Versi terkunci](../../filter_auto/round12_frozen.json) · [Regresi](../../filter_auto/round12_regression.json) · [Rincian tiap kelompok](../../filter_auto/round12_history.json) · [Bukti putaran 11 setelah perombakan](../../filter_auto/round12_g_replay.json)

Kolom sebelumnya mengacu pada kandidat putaran 11, termasuk dua aturan eksperimental. Kolom per gaya mengacu pada kandidat putaran 12 dengan jawaban SEA-LION yang sama. Setiap kelompok berisi 20 kasus. C dihitung sekali jika diterima pada salah satu dari empat perbandingan dengan A atau B. Jangan menggabungkan penyebut antarputaran.

| Putaran | B sebelumnya | B sekarang | Ringan | Luas terstruktur | Bebas | C lolos |
|---|---:|---:|---:|---:|---:|---:|
| 8 | 57 | 57 | 19 | 20 | 18 | 0/60 |
| 9 | 53 | 53 | 20 | 18 | 15 | 0/60 |
| 10 | 59 | 58 | 20 | 20 | 18 | 0/60 |
| 11 | 9 | 59 | 20 | 20 | 19 | 0/60 |

Dari 51 B yang semula tertahan pada putaran 11, 50 diterima setelah perombakan. G43 masih tertahan. Kata *saat* menambahkan hubungan keserentakan yang tidak dinyatakan dalam sumber. Label sementara tetap dipertahankan. Penerimaan per risiko mencapai 11/12 untuk peran, 12/12 untuk negasi, angka, waktu dan sitasi. Pada G52, laporan mempertahankan penanda bukti yang belum lengkap dari model. Pemeriksa lokal membuktikan angka terbilang beserta total dan pasangan kelasnya secara terpisah.

Kasus lama yang tertahan ialah VR04, VB03, VB08, C24, C36, C43, C47, C48, C52, C56, F46, F48 dan G43. F48 kembali tertahan karena *tidak menguji* dan *tidak meneliti* dapat memiliki cakupan berbeda. Delapan variasi kausalitas di uji tambahan juga tertahan karena perbedaan tersebut. Pemeriksa utama yang dipakai CLI pada putaran 10 awal menerima 57 pada data putaran 10 dan 8 pada data putaran 11. Gunakan versi pembanding yang sesuai saat menafsirkan selisih.

Pada empat arsip L4, 1.440 arah diputar ulang tanpa asimetri penerimaan. Simulasi terpisah pada 9.134 arah unik memberi dukungan dan kutipan penuh bahkan untuk kontrol yang keliru. Tidak ada C yang diterima dalam simulasi. Sejumlah kasus dan pasangan muncul di lebih dari satu rangkaian. Jumlah arah sengaja dihitung setelah deduplikasi.

## Bagaimana pemeriksa bekerja

[Pengarah kandidat](../tools/p2_scoped.py) menjalankan pemeriksa utama dahulu. Untuk pasangan yang masih tertahan, diperlukan dukungan dua arah, kecocokan pembacaan kedua teks secara mandiri, dan kutipan yang memuat bukti setiap fakta. Ketidaksepakatan model, salinan, input tidak lengkap dan konflik peran tetap membatasi jalur tambahan. Pemeriksa tidak melihat kode kasus, label atau putusan penelaah. Jalur utama lama tetap memiliki keterbatasannya sendiri.

- [Predikat](../recast/indonesian_predicates.py) mengikat pelaku, verba, sasaran, penerima, modalitas dan konteks. Permintaan melakukan pekerjaan berbeda dari penyelesaian pekerjaan. Penguraian yang tak dikenal hanya dapat dicocokkan bila bagian yang tersisa sama setelah normalisasi terbatas.
- [Hubungan antarklausa](../recast/indonesian_scope.py) memeriksa konteks bersama, urutan, tenggat, atribusi, serta perbedaan antara pengamatan dan pengujian hipotesis. Penggabungan dua sitasi identik memerlukan pelaku, tindakan dan objek yang sama, dua cara yang tetap lengkap dan rujukan yang sama pada kedua bagian.
- [Penyebut](../recast/indonesian_denominators.py) mengaitkan setiap bagian pada total dan kelompok yang tepat. Jumlah dua kelas yang saling melengkapi wajib sama dengan total. Dua jenis keluhan responden dapat tumpang tindih. Jumlah kejadian per wadah tetap dibedakan dari jumlah wadah.
- [Temuan akademik](../recast/indonesian_studies.py) membedakan insidensi, prevalensi, median, rerata, besar perubahan dan nilai akhir serta mempertahankan satuan dan kelompok. [Kontrol](../tests/test_p2_scoped.py) menguji antara lain pertukaran bukti, penghilangan negasi, pertukaran sitasi dan perubahan satuan.

Sebagian pembacaan dirancang dari struktur yang diketahui pada putaran 11. Ketergantungan pada kosakata dan bentuk kalimat dapat membatasi penerapan ke teks baru. Penelaah perlu memperhatikan khususnya G05 tentang kuantitas sebagian, G28 tentang acuan kata ganti, G41 tentang lokasi, G43 tentang keserentakan, dan G54 tentang jumlah teman. Nol C pada sampel tidak menjamin semua perubahan makna akan tertahan.

Rancangan variasi kecil pada teks yang sama mengikuti prinsip pengujian perilaku dalam [CheckList, Ribeiro dkk.](https://aclanthology.org/2020.acl-main.442/). [Uji tambahan](../../filter_auto/round12_stress.py) mengubah satu unsur pada B dan memeriksanya terhadap A maupun B dalam kedua urutan. Seluruh 764 pemeriksaan tertahan pada uji tersendiri. Sebagian mutasi tidak alami sehingga hasil ini hanya menguji perilaku aturan.

## Batas penggunaan

Kandidat tersedia sebagai fungsi `tools.p2_scoped.infer`. [CLI utama](../tools/p2_assess.py) tetap memakai `tools.p2_composed`. Rute ringan dan luas menggunakan SEA-LION 8B Q6_K, sedangkan bebas menggunakan SEA-LION 27B Q4_K_M. Gemma 4 31B tetap kandidat eksperimen. Belum ada keputusan mengenai penggunaan adapter.

Hasil otomatis, penilaian manusia dan izin data dicatat terpisah. Pelatihan korpus pribadi tetap ditunda sampai sasaran P2, telaah independen, validasi pilot, pembanding B0/B1 dan izin penggunaan data terpenuhi. Tidak ada alasan untuk membuka uji akhir pada tahap ini.

## Kasus baru dan keterbatasan label

Setelah permintaan L4 untuk penulis gagal, Qwen3 4B Instruct membuat 60 draf dalam bahasa Indonesia di Colab Tesla T4 menggunakan FP16. Waktu tugas sekitar 295 detik, tarif sesi yang diamati 1,32 unit per jam. Saat sesi dilepas, saldo yang terlihat 187,96 unit, nol sesi aktif dan tarif nol. [Keluaran](../../filter_auto/round12_writer_session.json) mencatat versi model, ringkasan berkas bobot dan sidik draf. Bobot penulis tidak masuk ke dalam paket uji.

[Set baru](../tests/fixtures/p2_scoped60.jsonl) mencakup 20 kasus per kelompok dan empat per risiko, dengan prosa tentang riset dan layanan fiktif. Ke-60 kode dan urutan tetap. Lima draf menghasilkan B dan C identik. Empat keluaran terpotong. Saya menyunting 57 draf termasuk yang tidak memuat risiko yang diminta. Sebagian memerlukan penulisan ulang menyeluruh. Tiga draf tanpa suntingan adalah H01, H11, H21. [Alasan tiap suntingan](../../filter_auto/round12_edits.tsv) tersedia bagi koordinator. Tingkat campur tangan pengembang yang tinggi membatasi independensi label. Dua formulir buta masing-masing berisi 180 pasangan untuk penelaah yang berbeda. Keduanya disiapkan tanpa mengirim atau mengisi jawaban.

Tidak ada duplikat persis atau duplikat setelah penggantian angka dalam perbandingan 180 teks dengan 3.941 teks terdahulu, termasuk mutasi. Perhitungan ini menggunakan normalisasi kapital dan spasi. Kemiripan makna atau struktur yang tersisa masih mungkin terjadi. [Pemeriksaan persiapan](../../filter_auto/round12_ready.py) memverifikasi keluaran penulis, hasil suntingan, label, paket tanpa label, notebook, dan kedua formulir. Gunakan arsip lengkap hanya untuk koordinator.

## Eksperimen luring setelah konfirmasi

[Pengurai tambahan](../recast/indonesian_assertions.py) membaca pernyataan dengan peran dan nilai eksplisit. Ia membedakan pemberi, penerima, isi, sarana, kelompok acuan, perubahan relatif terhadap nilai akhir dan pemilik sitasi. Ia mendukung beberapa bentuk perincian dalam klausa relatif dan pengulangan bagian dari suatu kelompok. [Pemeriksa](../tools/p2_assertions.py) membutuhkan kecocokan setiap pernyataan, dukungan model dua arah dan bukti yang lengkap. Bagian yang tidak dapat diurai gagal melewati jalur tambahan.

Dengan kasus H sebagai data pengembangan, [pemutaran ulang](../../filter_auto/round12_followup.json) menerima 19/60 B, terdiri dari 13 ringan, 4 luas, 2 bebas. Tidak ada C lolos pada 1.800 arah jawaban L4 dari lima arsip maupun 10.266 arah simulasi dukungan penuh. [Uji baru](../tests/test_p2_assertions.py) mengubah misalnya penerima dokumen, satuan waktu, kelengkapan daftar, penyebut, tindakan dan kepemilikan sitasi. Pengujian ini tidak mengukur generalisasi ke sampel baru. Nilai konfirmasi tetap 10/60. Jangan mengaktifkan kandidat sebagai pemeriksa utama.

Bahkan jika penerimaan hanya mensyaratkan dukungan model dan bukti lengkap, hasil pada H menjadi [56/60 B dan 22/60 C](../../filter_auto/round12_evidence_only.json). Prioritaskan pengaitan konteks lintas kalimat yang dapat ditelusuri, serta pengujian perubahan minimal dengan pemilik klaim yang berbeda. Telaah manusia harus memeriksa secara khusus apakah pengalihan bentuk penyerahan dan penerimaan menjamin status pelaksanaan yang sama.
