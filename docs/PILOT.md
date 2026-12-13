# Pilot korpus Recast

Tujuan pilot adalah memeriksa apakah pasangan draf dan tulisan asli layak dipakai untuk menguji cara penulis menyusun gagasan, menyajikan bukti dan menghubungkan kalimat. Model dasar baru bisa dibandingkan dengan model yang belajar dari korpus setelah tahap pelatihan. Perintah di sini tidak melatih model, mengunduh bobot, atau mengekspor data latih.

## Membaca hasil filter otomatis

Filter bekerja luring. Ia memeriksa angka beserta satuan, arah perubahan, peran kelompok, batas waktu, kepastian dan kaitan sitasi. Saat susunan berubah, ia mencoba menyelaraskan kalimat, perbandingan, laporan dan pengamatan yang memiliki acuan jelas. Penggantian bentuk bilangan seperti “dua pasien” menjadi “2 pasien” tetap melalui pemeriksaan klaim. Teks sumber dan draf disimpan apa adanya.

| Keputusan | Tindakan pada pilot |
|---|---|
| `accept` | Teruskan ke dua penelaah. Filter tidak menemukan perbedaan yang dikenali. |
| `review` | Periksa konteks, siapa yang melakukan tindakan, apa yang dihitung dan siapa yang masuk penyebut. Salinan identik memerlukan persetujuan tersendiri. |
| `reject` | Periksa perbedaan angka, satuan atau sitasi pada sumber dan draf. |
| `incomplete` | Lengkapi data yang hilang atau terpotong sebelum membandingkan ulang. |

Misalnya, “Sebanyak 38% petugas yang bekerja malam melaporkan nyeri” setara dengan “Nyeri dilaporkan oleh 38% petugas yang bekerja malam”. Kalimat “Sebanyak 38% petugas yang melaporkan nyeri bekerja malam” memakai penyebut berbeda. Contoh itu harus tertahan walaupun persentase dan kosakatanya sama.

Uji perubahan aturan dengan membandingkan teks asli dan parafrasa sah dalam kedua arah. Lalu bandingkan masing-masing dengan versi yang mengubah makna dalam kedua arah. Laporkan jumlah kasus berbeda serta jumlah perbandingan. Simpan hasil pertama sebelum memperbaiki kode. Setelah digunakan untuk memperbaiki filter, set tersebut masuk pengujian regresi. Pisahkan hasil ini dari penilaian model dan keputusan manusia.

## Menyiapkan 50 pasangan

Jalankan dari akar repo dengan Python 3.10 atau lebih baru. Simpan berkas di direktori privat. Pastikan penggunaan naskah diizinkan, periksa identitas pribadi dan gunakan satu proses untuk setiap direktori. Kedua cara berikut menghasilkan paket terpisah.

**Jika hanya tersedia pilot lama**, pertahankan 40 label `train` dan 10 label `test` sementara. Gunakan khusus salinan pilot dengan `paragraphs.jsonl` dan `split-report.json` yang memuat `seed_pilot`. Jangan berikan inventaris uji akhir.

```bash
P=../private_p2
python3 -B tools/pilot.py prepare "$P/pilot_50" "$P/penelaahan" --provisional
```

**Jika manifest resmi dan TXT sumber sudah tersedia**, [verifikasi pembagian](LORA_DATA.md) sebelum menjalankan pilot resmi. Verifikasi mencocokkan ID, dokumen, teks, grup dan hash berkas. Hanya dokumen yang terpilih sebagai pilot yang dibaca. Sepuluh label sementara hanya dapat menjadi `dev` sesuai manifest.

```bash
python3 -B tools/lora_data.py manifest "$P/usulan_split.csv" "$P/txt" --pilot "$P/pilot_50/paragraphs.jsonl" --out "$P/inventaris"
python3 -B tools/pilot.py prepare "$P/inventaris" "$P/resmi"
```

`prepare` membutuhkan direktori keluaran kosong. Gunakan `--annotations "$P/pilot-annotations.jsonl"` bila tersedia draf nyata atau keterangan penulis. Setiap baris memerlukan `id` dan `doc` yang cocok dengan sumber. Masukkan draf nyata yang berizin dalam `draft`, nama bagian dalam `section` dan fungsi paragraf dalam `role`. Untuk memakai revisi penyunting, sertakan `editor_target`, `editor_reason` dan `editor_approved` bernilai `true` setelah memperoleh persetujuan. Teks penulis tetap tersimpan sebagai `author_text`. Target yang digunakan tercatat dalam `original` dengan asal `author` atau `editor`.

Jika draf nyata belum tersedia, satu dari lima posisi di setiap bagian menjadi kontrol tanpa perubahan. Sisanya mendapat satu perubahan redaksional terkontrol berupa pembuka atau pengulangan. Semua contoh buatan berlabel `synthetic`, termasuk kontrol. Penelaah menentukan apakah draf memang perlu disunting. Prosedur ini hanya menguji alur dan variasi suntingan terbatas. Manfaat bagi draf nyata belum dapat disimpulkan.

## Telaah lokal

1. Koordinator memeriksa `pilot-report.json` dan `pilot-indicators.jsonl` secara privat. Kolom `cues` menandai kata yang mungkin berkaitan dengan fungsi paragraf. Satu paragraf dapat memiliki beberapa tanda atau tidak memiliki tanda. Penanda ini bukan label bagian naskah. Periksa keterwakilan bagian kembali setelah telaah.
2. Masing-masing penelaah membuka satu berkas `pilot-review-1.html` atau `pilot-review-2.html` secara lokal. Keduanya memuat teks yang sama dalam urutan berbeda dengan hasil filter disembunyikan. Pakai kode penelaah yang berbeda. Halaman bekerja luring. Pilih **Unduh progres** sebelum menutup halaman dan **Buka jawaban** untuk melanjutkan. Simpan semua unduhan secara privat. Jika izin hanya berlaku di satu komputer, lakukan penelaahan bergantian di komputer itu.
3. Utamakan kesesuaian gaya dengan teks penulis. Periksa makna, kelompok, angka, satuan, negasi, kepastian, kausalitas, istilah dan sitasi. Selalu catat bagian, fungsi dan alasan. Tulis “tidak diketahui” jika konteks tidak mencukupi. Persetujuan memerlukan makna utuh, istilah tepat dan tanpa kesalahan kritis. Setujui salinan identik hanya bila sudah baik.
4. Pilih **Unduh hasil akhir**. Letakkan dua hasil di folder privat. Pertahankan templat asli. Gunakan perintah berikut jika masih dalam tahap sementara.

```bash
python3 -B tools/pilot.py review "$P/pilot_50" "$P/penelaahan" "$P/pilot-answer-1.jsonl" "$P/pilot-answer-2.jsonl"
```

Jika muncul `needs_adjudication`, penelaah ketiga mengisi `pilot-review-3.html` untuk kasus yang berbeda. Ulangi perintah dengan tambahan `--adjudication "$P/pilot-answer-3.jsonl"`. Perbedaan alasan bebas saja tidak dianggap sebagai perbedaan putusan.

Untuk menilai pasangan resmi, ganti dua folder pertama menjadi `"$P/inventaris" "$P/resmi"`. Hasil lama dapat dipakai hanya bila semua ID, dokumen, teks, petunjuk dan asal pasangan tetap cocok. Versi berbeda harus ditelaah kembali. Laporan `pilot-score.json` mencatat kesepakatan, jumlah layak per bagian dan asal, serta kasus kritis. Kode penelaah membantu pemeriksaan administrasi. Koordinator tetap perlu memastikan bahwa penelaah benar-benar berbeda dan bekerja independen.

## Filter dan pemeriksaan tambahan

Aturan lokal menilai perubahan bentuk aktif dan pasif, perbandingan, cakupan negasi dan keterkaitan angka dengan pemiliknya. Dua pengamatan mandiri dapat bertukar posisi bila masing-masing terpetakan secara unik dan lolos pemeriksaan ulang. Klaim yang meragukan masuk telaah. Kemiripan karakter hanya informasi tambahan.

Pemeriksaan makna dengan model lokal bersifat opsional dan hanya berjalan pada inventaris resmi jika model yang sesuai sudah tersedia dan penggunaannya diizinkan.

```bash
python3 -B tools/pilot.py semantic "$P/inventaris" "$P/resmi" --model recast-default
```

Dua permintaan terpisah memeriksa apakah setiap teks mendukung seluruh klaim dalam teks lain. Setiap jawaban harus menyertakan alasan dan kutipan persis. `accept` menandai hasil yang juga lolos aturan, `supported` menandai kandidat tambahan dengan dukungan dua arah. Bila bukti tidak lengkap, hasilnya tetap memerlukan telaah. Penolakan angka, satuan dan sitasi serta salinan yang belum disetujui tidak dapat diloloskan lewat jalur ini. Hasil berada di `pilot-semantic.json` dan `pilot-semantic-private.jsonl`. Jawaban model berfungsi sebagai masukan audit dan tidak mengesahkan data. Dua panggilan ke model lokal yang sama dapat mengulang kesalahan yang sama.

## B0 dan B1

Pembanding hanya memakai pasangan dev yang disetujui setelah telaah resmi. Batas awal adalah sedikitnya 30 dari 40 latih, 8 dari 10 dev dan nol kesalahan kritis yang lolos otomatis. Konflik antarbagian dan penolakan keras tidak dapat diabaikan. Pilot sementara selalu tertahan. Periksa juga izin pemakaian, mutu bagian dan sumber draf secara manual sebelum melanjutkan ke tahap lain.

```bash
python3 -B tools/pilot.py baseline "$P/inventaris" "$P/resmi" --out "$P/pembanding"
```

Perintah ini hanya mencatat B0, yaitu draf apa adanya. B1 memakai SEA-LION v3 Llama 3.1 8B IT Q6_K tanpa pelatihan Recast. Jalankan hanya bila bobot lokal tersedia dan router lokal memakai preset yang sama dengan klien. Alias bawaan dalam `config/models.ini` menunjuk model lain. Pemeriksaan nama berkas, peran, alias dan hash membantu pencatatan versi. Pastikan bobot yang benar dimuat ke router.

```bash
RECAST_CONFIG=config/models-colab.ini python3 -B tools/pilot.py baseline "$P/inventaris" "$P/resmi" --out "$P/pembanding" --sea-lion --seed 42
```

Setiap penelaah mengisi salinan `baseline-review-1.jsonl` atau `baseline-review-2.jsonl`. Bandingkan dua keluaran menurut pola tulisan asli dari contoh latih lain yang telah diizinkan. Untuk masing-masing pilihan A dan B, isi `ratings` dengan `meaning` berupa `intact`, `uncertain` atau `changed`, serta `terminology` berupa `correct`, `review` atau `wrong`. Beri skor `clarity` dan `naturalness` dari 1 sampai 5. Biarkan `coherence` bernilai `null` karena tidak ada paragraf tetangga. Isi `choice` dengan `A`, `B`, `tie` atau `both_failed` dan tuliskan `reason`.

```bash
python3 -B tools/pilot.py score "$P/pembanding" "$P/baseline-answer-1.jsonl" "$P/baseline-answer-2.jsonl"
```

Jika ada perbedaan, penelaah ketiga mengisi salinan `baseline-adjudication.jsonl`. Ulangi dengan `--adjudication` dan jalur jawaban ketiga. `baseline-score.json` memisahkan draf yang perlu diedit, asal draf, asal target dan bagian naskah. Preferensi B1 menghitung kemenangan ditambah setengah seri layak, dibagi jumlah draf yang memerlukan suntingan. Kegagalan sistem tetap masuk penyebut. Interval 95% memakai 10.000 pengambilan sampel ulang per grup bila ada sedikitnya dua grup. Ketepatannya terbatas pada pilot kecil.

## Uji offline

```bash
python3 -B -m unittest tests.test_pilot tests.test_pilot_form tests.test_pilot_baseline tests.test_pilot_semantics tests.test_p2_language tests.test_indonesian_units tests.test_automatic_filter tests.test_editorial tests.test_observations
```
