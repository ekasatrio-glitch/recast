# Recast P2 | Hasil ekstraksi fakta v2 di L4

**15 Desember 2026 WIB · Selesai tanpa timeout · Persetujuan otomatis tetap ditutup**

Kedua SEA-LION menghasilkan 180 respons lengkap secara teknis, masing-masing satu per teks. Semua respons memilih label `lengkap`. Hanya **58/180 teks (32,22%)** lolos pemeriksaan bukti. Dari 60 parafrasa B, enam cocok dalam kedua urutan. Gaya bebas tetap **0/20**, di bawah syarat 10/20. Tidak ada kontrol C yang cocok. Sebanyak 51 dari 60 kontrol masih memerlukan telaah.

[Protokol sebelum eksekusi](P2_EXTRACTION_V2.md) · [Kontrol lokal](../../filter_auto/l4_extraction_v2/controls.json) · [Skor terkunci](../../filter_auto/l4_extraction_v2/score.json) · [Diagnosis setelah eksekusi](../../filter_auto/l4_extraction_v2/diagnosis.json)

## Apa yang diuji

[Ekstraksi v2](../tools/p2_extraction_v2.py) menjelaskan kapan memilih `lengkap` dan `ragu` dengan contoh untuk keduanya. Satu potongan teks boleh mendukung beberapa fakta. Satu fakta boleh menyebut beberapa ID sumber. Kode mengambil kutipan dan posisi aslinya dari teks. Pembanding memeriksa representasi peristiwa yang memuat pelaku, tindakan, sasaran, pihak lain, modalitas, jumlah, penyebut, lingkup serta sitasi. Perubahan susunan kalimat atau jumlah potongan tidak langsung menggagalkan perbandingan.

Sebelum alokasi GPU, [pengujian lokal](../tests/test_p2_extraction_v2.py) memakai jawaban acuan sintetis. Pada lima konstruksi dengan variasi nama, 60/60 B cocok, 60/60 C dibedakan terhadap kedua pembanding, dan semua 360 arah simetris. Ada kontrol khusus untuk kalimat aktif dan pasif, fakta gabungan, pemecahan fakta, pertukaran peran, kutipan hilang, pewatas, penyebut, waktu dan keluaran ragu. Hasil ini memastikan fungsi bekerja pada contoh acuan saja. Kemampuan menjangkau 10/20 gaya bebas H belum terbukti.

Komit lokal `e4207c0` dengan tag `recast-p2-extraction-v2` mengunci [paket](../../filter_auto/l4_extraction_v2/manifest.json), pembanding dan [penghitungan](../tools/p2_v2_score.py). Sesuai rute sebelumnya, 8B mendapat 120 teks ringan dan luas, 27B mendapat 60 teks bebas. Data yang diuji merupakan kasus fiktif H yang telah dibuka untuk pengembangan. Tidak ada pelatihan, data pilot, korpus pribadi, uji akhir atau penilaian ulang probe NLI dalam sesi ini.

## Hasil pengujian model

A adalah teks sumber, B adalah parafrasa yang dimaksudkan setara, dan C adalah kontrol yang dimaksudkan mengalami perubahan makna. Semua label kasus masih menunggu telaah manusia. Kecocokan B memerlukan AB dan BA. Setiap kecocokan AC, CA, BC atau CB menghitung satu C lolos per kasus.

| Gaya | Model | Teks lolos pemeriksaan | B cocok | B tertahan | C cocok | C berbeda di empat arah | C perlu telaah |
|---|---|---:|---:|---:|---:|---:|---:|
| Ringan | 8B | 25/60 | 5/20 | 15/20 (75%) | 0/20 | 5 | 15 |
| Luas terstruktur | 8B | 17/60 | 1/20 | 19/20 (95%) | 0/20 | 2 | 18 |
| Bebas | 27B | 16/60 | 0/20 | 20/20 (100%) | 0/20 | 2 | 18 |
| **Total** | | **58/180** | **6/60** | **54/60 (90%)** | **0/60** | **9** | **51** |

Kedua urutan menghasilkan status yang sama. Dari 54 B yang tertahan, 29 gagal pemeriksaan pada kedua teks dan 18 pada satu teks. Tiga pasangan memiliki jumlah fakta berbeda. Empat pasangan sisanya memiliki jumlah fakta sama tetapi isi kolom yang dibandingkan berbeda. Pada gaya bebas sendiri, hanya dua pasangan memiliki bukti yang lolos di kedua sisi. Keduanya menghasilkan perbedaan pada pelaku, predikat, sasaran dan pihak lain. Perbedaan keluaran pemeriksa belum membuktikan bahwa makna sumber benar-benar berubah.

### Di mana 122 teks tertahan

Setiap teks dihitung satu kali menurut kesalahan pertama. Pemeriksa ini terbatas pada pengikatan bukti dan kosakata yang dikenal. Predikat yang tidak dapat dihubungkan bisa muncul karena perubahan bentuk atau padanan kata yang belum dikenali.

| Hambatan | 8B | 27B | Total |
|---|---:|---:|---:|
| Predikat tidak terhubung dengan sumber | 33 | 16 | 49 |
| Pelaku, sasaran, mitra atau penyebut tidak terhubung | 14 | 17 | 31 |
| Angka atau penanda penting ditambahkan | 16 | 1 | 17 |
| Angka atau penanda penting hilang | 8 | 6 | 14 |
| Peristiwa tidak tercakup | 3 | 2 | 5 |
| Pewatas tidak terhubung | 2 | 2 | 4 |
| Sitasi hilang atau salah kolom | 2 | 0 | 2 |
| **Total** | **78** | **44** | **122** |

### Apa yang berubah dari v1

Pada [pengujian v1](P2_HASIL_104.md), seluruh 270 klausa di 180 teks berlabel `ragu`. V2 memberi satu label per teks dan semua 180 teks berlabel `lengkap`. Label itu tetap tidak memilah kualitas bukti. V1 menghasilkan nol teks yang lolos dan nol B cocok. V2 menghasilkan 58 teks yang lolos dan enam B cocok. Prompt, representasi, pembanding dan GPU untuk 8B berubah bersama. Hasil ini tidak mengisolasi pengaruh masing-masing perubahan dan tidak cukup untuk menentukan model yang lebih baik.

- **Beberapa fakta dari satu potongan.** Pada 38 teks yang lolos pemeriksaan, setidaknya satu ID sumber dipakai oleh beberapa fakta, terdiri dari 28 teks 8B dan 10 teks 27B. Angka ini mencakup pengulangan.
- **Satu fakta dari beberapa potongan.** Ada 24 teks 8B dan 34 teks 27B yang memiliki lebih dari satu potongan. Tidak ada fakta mentah yang memakai lebih dari satu ID sumber. Contoh acuan lokal berhasil, namun penggunaan kemampuan itu oleh model belum teramati. Tidak semua 58 teks tentu memerlukannya.
- **Pengulangan.** Dari 120 teks 8B, sebanyak 30 mencapai batas delapan fakta. Terdapat 75 salinan identik berlebih pada 17 teks. Semua 17 mencapai batas tersebut. Pada 27B tidak ada duplikasi identik dan jumlah tertinggi lima fakta. Seluruh jawaban berakhir dengan `stop`. Batas delapan entri berbeda dari pemotongan akibat batas token.

[Analisis terpisah](../../filter_auto/round13_v2_diagnosis.py) menemukan lima teks dengan 26 salinan berlebih masih lolos pemeriksaan bukti. Ketika semua teks yang memuat duplikasi ditahan, 53 teks tersisa dan enam B tetap cocok. Kontrol C yang berbeda di empat arah turun dari sembilan menjadi delapan, 52 perlu telaah dan nol cocok. Ini pemeriksaan tambahan setelah melihat hasil. Skor terkunci tidak berubah.

## Eksekusi dan pemeriksaan

- Satu NVIDIA L4 berhasil dialokasikan pada percobaan pertama, dengan 22.564 MiB VRAM bebas. SEA-LION 8B Q6_K memakai 33/33 lapisan GPU dan 27B Q4_K_M memakai 63/63, masing-masing empat slot. Pemuatan model bergantian, pengunduhan bobot dan inferensi berlangsung di VM.
- [Pekerja](../tools/p2_v2_worker.py) menyimpan setiap respons di VM. [Pemantau](../tools/p2_v2_delivery.py) mengambil salinan bertahap dan mencocokkannya dengan hasil akhir. Tidak ada batas waktu total selama pekerjaan maju. Pengaman macet 20 menit tidak terpicu. Semua 180 respons memiliki JSON yang terbaca, tanpa pengulangan permintaan. Waktu proses 604,92 detik termasuk persiapan 133,61 detik. Waktu keseluruhan 687,95 detik, sekitar 11 menit 28 detik.
- Tarif L4 2,73 unit/jam. Estimasi untuk proses VM 0,46 unit. Saldo terlihat 181,69 sebelum dan 181,37 setelah sesi. Waktu pembaruan saldo dapat berbeda dari catatan proses. [Sesi](../../filter_auto/l4_extraction_v2/session.json) dilepas setelah sidik hasil dan log cocok. Pemeriksaan CLI sesudah pelepasan mengonfirmasi **nol sesi aktif dan nol unit/jam**.
- [Hasil mentah](../../filter_auto/l4_extraction_v2/raw.json), [log VM](../../filter_auto/l4_extraction_v2/run.log), [salinan bertahap](../../filter_auto/l4_extraction_v2/copies.json) dan [tanda terima](../../filter_auto/l4_extraction_v2/receipt.json) tersimpan di Mac. SHA-256 skor adalah `cfa92a0ca52685f52abbab37f7c6f8eff3af73387574946ad623d6685c4b36ea`.
- Sebanyak 591 tes Python di repo, 57 tes alur Recast dan tiga tes JavaScript lulus. Sebanyak 27 tes khusus v2 juga lulus dengan optimisasi Python. Penghitungan ulang skor biasa dan teroptimisasi identik. Skor v1 tetap sama.

Reproduksi luring dari folder utama proyek dapat dilakukan dengan perintah berikut.

```sh
shasum -a 256 -c filter_auto/l4_extraction_v2/final.sha256
(cd repo && python3 -B -m tools.p2_v2_experiment report)
python3 -B filter_auto/round13_v2_diagnosis.py | cmp - filter_auto/l4_extraction_v2/diagnosis.json
```

## Keputusan

P2 belum lulus. Jalur otomatis tetap ditutup sesuai aturan B bebas kurang dari 10/20. Enam kecocokan adalah hasil diagnosis dan belum disetujui untuk pelatihan. Kandidat 13, konfirmasi putaran 12 dan catatan R18 tetap utuh. Dua telaah independen serta pilot lokal, pembanding B0/B1 dan izin penggunaan data tetap diperlukan.

Jika penelitian diteruskan, prioritaskan pengujian kecil dengan rujukan lintas kalimat yang wajib disambungkan, kasus ambigu yang wajib ditahan, dan duplikasi yang dapat dideteksi sebelum membandingkan makna. Ukur kemampuan mengenali bukti yang benar dan salah sebelum mengandalkan label model.
