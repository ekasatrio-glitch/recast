# Recast P2 | Bukti lintas kalimat dan pengulangan fakta

**15 Desember 2026 WIB · Kedua model selesai di L4 tanpa timeout · Jalur otomatis tetap ditutup**

Pada 120 teks H yang sama, jumlah teks 8B dengan fakta berulang turun dari **17 ke 0** dalam respons mentah. Pemeriksaan bukti juga meluluskan lebih banyak teks. Namun, jumlah parafrasa yang cocok turun dari 6/40 menjadi 2/40. Pertahankan pengaman duplikasi untuk penelitian. Hasil ini belum mendukung pemakaian v3 sebagai pemberi persetujuan otomatis.

Pada 18 kasus baru yang memerlukan bukti lintas kalimat, 8B menghubungkan semua ID yang diminta, sedangkan 27B lebih sering menghasilkan isi fakta yang sesuai acuan. Keduanya masih menyatakan beberapa rujukan ambigu sebagai fakta yang jelas.

[Protokol terkunci](P2_LINKS_V3.md) · [Kontrol lokal](../../filter_auto/l4_links_v3/controls.json) · [Skor per kasus](../../filter_auto/l4_links_v3/score.json) · [Log VM](../../filter_auto/l4_links_v3/run.log) · [Catatan sesi](../../filter_auto/l4_links_v3/session.json)

## Uji pada 36 teks baru yang sama untuk kedua model

[Panel fiktif](../tests/fixtures/p2_cross36.jsonl) berisi 18 kasus dengan hubungan wajib, 10 kasus dengan peristiwa terpisah dan 8 kasus ambigu. Acuan dibuat untuk pengembangan dan belum dinilai dua penelaah. Model menerima satu teks per permintaan. Instruksi, skema, suhu, seed dan isi 36 permintaan sama kecuali identitas model. Acuan, kelas kasus dan penilaian tetap lokal.

| Yang diukur | SEA-LION 8B | SEA-LION 27B |
|---|---:|---:|
| Semua ID sumber tepat pada kasus lintas kalimat | 18/18 | 16/18 |
| Semua fakta dan sumber tepat pada kasus lintas kalimat | **8/18 (44,4%)** | **10/18 (55,6%)** |
| Fakta dan sumber tepat, dua kalimat berdekatan | 5/12 | 5/12 |
| Fakta dan sumber tepat, ada kalimat pengalih | 3/6 | 5/6 |
| Semua ID tepat ketika fakta harus terpisah | 6/10 | 9/10 |
| Semua fakta dan sumber tepat ketika fakta harus terpisah | 3/10 | 3/10 |
| Penggabungan keliru pada kasus terpisah | 3/10 | 0/10 |
| Memilih ragu pada rujukan ambigu | **0/8** | **4/8** |
| Kasus ambigu yang masih lolos pemeriksaan teknis | 4/8 | 3/8 |

Baris rincian tidak dijumlahkan. Skor ketat mencocokkan setiap fakta berikut ID sumbernya, termasuk fakta pengalih. Kesalahan kolom, unsur yang hilang, atau bukti tidak lengkap menggagalkan kecocokan. Satu jawaban ragu dari tiap model pada kelompok peristiwa terpisah tetap masuk penyebut. Pada 8 kasus ambigu, 8B memilih lengkap delapan kali dan 27B empat kali. Pemeriksa lokal hanya menahan sebagian dari jawaban tersebut. Sampelnya kecil sehingga selisih dua kasus belum cukup untuk memilih model final.

### Tiga contoh yang menjelaskan perbedaan skor

- **X01, keterangan waktu.** Kedua model memilih dua sumber yang benar. Keduanya menulis “hari Jumat”, sedangkan acuan berisi “pada hari Jumat”. Perbedaan ringan ini tetap dihitung gagal oleh pembanding ketat.
- **X12, informasi yang hilang.** Kedua model menyatukan kalimat tentang lokakarya dan bulan pelaksanaannya, tetapi menghilangkan “akan”. Pemeriksaan bukti menahannya karena status peristiwa berubah.
- **X08, peristiwa terpecah.** 27B memisahkan kegiatan mengunjungi museum dan keterangan sebelum rapat menjadi dua fakta. Respons itu lolos pemeriksaan bukti dasar, tetapi gagal memenuhi acuan yang mengharuskan satu kegiatan dengan waktu yang terikat padanya.

Tidak ada penyesuaian skor setelah membaca contoh ini.

## Perbaikan pengulangan 8B pada 120 teks H

[Ekstraktor v3](../tools/p2_extraction_v3.py) meminta model memilih status dan jumlah fakta sebelum mengisi daftar. Cabang skema membatasi panjang daftar sesuai angka yang dipilih. Kolom bukti menerima satu gabungan ID berurutan, contohnya `S1+S3`. Pengaman memeriksa seluruh daftar, termasuk salinan yang berjauhan. Ia menahan seluruh teks bila isi fakta dan ID buktinya berulang setelah normalisasi. Menghapus salinan dapat menyamarkan jumlah kejadian. Perbedaan waktu, jumlah, pelaku, tujuan atau sumber dipertahankan.

Sebanyak 12 dari 17 teks berulang di v2 memiliki salinan yang tidak bersebelahan. Sebelum mengalokasikan GPU, pemutaran ulang atas 120 jawaban lama menahan seluruh 17 teks tersebut. Lima di antaranya sebelumnya lolos pemeriksaan bukti. Pada simulasi yang mempertahankan jawaban lama, enam kecocokan parafrasa tetap ada. Itu memisahkan pengaruh pengaman dari perubahan jawaban yang dihasilkan model.

| Metrik pada teks yang sama | V2 asli | V3, inferensi baru |
|---|---:|---:|
| Teks dengan duplikat identik sebelum pemeriksaan | 17/120 (14,2%) | **0/120** |
| Salinan identik berlebih | 75 | **0** |
| Teks mencapai batas delapan fakta | 30 | 0 |
| Total fakta mentah | 415 | 167 |
| Teks berlabel ragu | 0 | 3 |
| Teks lolos pemeriksaan bukti | 42/120 (35%) | 63/120 (52,5%) |
| Parafrasa ringan cocok | 5/20 | 2/20 |
| Parafrasa luas terstruktur cocok | 1/20 | 0/20 |
| Parafrasa tertahan | 34/40 (85%) | 38/40 (95%) |
| Kontrol perubahan makna cocok | 0/40 | 0/40 |
| Kontrol berbeda di empat arah | 7/40 | 11/40 |
| Kontrol masih perlu ditelaah | 33/40 | 29/40 |

Dari 17 teks yang bermasalah sebelumnya, delapan kini lolos pemeriksaan bukti, sembilan tetap tertahan. Tidak ada pengulangan baru pada 103 teks lain. Pada 36 teks bersama juga tidak ada duplikasi identik di kedua model. Temuan berlaku untuk sampel ini.

Penurunan jumlah fakta jauh melebihi 75 salinan berlebih yang diketahui. Berkurangnya jumlah fakta dapat mencerminkan penggabungan rincian yang benar ataupun informasi yang terlewat. Pada 8B, kehilangan angka atau penanda penting sebagai kesalahan pertama naik dari 8 menjadi 21 teks. Dari enam parafrasa yang semula cocok, dua bertahan, tiga tertahan karena bukti dan satu karena perbedaan isi kolom. Tidak ada kecocokan baru. Perubahan prompt dan skema diuji bersama sehingga pengaruh masing-masing belum terisolasi.

Uji H ini hanya memuat 40 kasus ringan dan luas. Tidak ada pengukuran ulang 20 kasus bebas H, keputusan baru atas R18, atau perubahan terhadap konfirmasi putaran 12. Dua telaah manusia, pilot lokal, B0/B1 dan izin data tetap diperlukan.

## Pelaksanaan dan reproduksi

[Komit protokol](P2_LINKS_V3.md) `2f14c5d` dan tag lokal `recast-p2-links-v3` mengunci [paket](../../filter_auto/l4_links_v3/manifest.json). Satu NVIDIA L4 diperoleh pada permintaan pertama dengan 22.564 MiB VRAM bebas. SEA-LION 8B Q6_K menyelesaikan 156 permintaan dengan 33/33 lapisan di GPU. SEA-LION 27B Q4_K_M menyelesaikan 36 permintaan dengan 63/63 lapisan di GPU. Keseluruhan 192 respons berakhir normal. Tidak ada pemotongan, pengulangan eksekusi, atau timeout. Model diunduh dan dijalankan hanya pada VM. Hanya teks fiktif yang diuji.

Proses VM berjalan 365,80 detik termasuk persiapan 133,09 detik. Waktu alokasi sampai pelepasan sekitar 6 menit 45 detik. Tarif L4 2,73 unit/jam dengan estimasi proses 0,28 unit. Saldo yang terlihat 181,37 sebelum dan 181,30 sesudah sesi. Perbedaan pembaruan saldo dan waktu proses membuat selisih saldo kurang tepat sebagai ukuran biaya. Pemeriksaan CLI terakhir mengonfirmasi nol sesi dan nol unit/jam.

[Hasil mentah](../../filter_auto/l4_links_v3/raw.json) dan log cocok dengan [tanda terima](../../filter_auto/l4_links_v3/receipt.json). [Salinan bertahap](../../filter_auto/l4_links_v3/copies.json) sesuai dengan hasil akhir. SHA-256 skor adalah `2e4f9bee6bb3b16e3487a04e8c021e3935f9034d9b6b781ce8b65eab27de3cb2`. Penghitungan biasa dan Python teroptimisasi identik. Sebanyak 608 tes Python di repo, 57 tes alur Recast dan tiga tes JavaScript lulus.

Dari folder utama, ulangi pemeriksaan tanpa membuka GPU.

```sh
shasum -a 256 -c filter_auto/l4_links_v3/final.sha256
(cd repo && python3 -B -m tools.p2_v3_experiment control)
(cd repo && python3 -B -m tools.p2_v3_experiment report)
```

**Keputusan.** Pertahankan v3 sebagai eksperimen terpisah. Sebelum mempertimbangkan penggunaan lebih luas, periksa khususnya kegagalan mengakui rujukan ambigu, hilangnya modalitas dan empat kecocokan B yang hilang. Persetujuan otomatis tetap ditutup.
