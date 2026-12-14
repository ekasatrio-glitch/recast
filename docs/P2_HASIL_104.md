# Recast P2 | Hasil 104 probe dan ekstraksi 180 teks H

**15 Desember 2026 WIB · Pengujian selesai · P2 belum lulus · Persetujuan otomatis ditutup**

SEA-LION 27B menyelesaikan seluruh pekerjaan di NVIDIA L4. Dua temuan menentukan keputusan.

1. Ekstraksi menahan semua pasangan yang seharusnya setara. Pada gaya bebas hanya **0/20** yang cocok, sedangkan syarat untuk meneruskan jalur otomatis adalah sedikitnya 10/20.
2. Pada uji pasangan, kandidat 13 meloloskan **satu kontrol negatif unik, R18**, di kedua model. Satu saja sudah melanggar syarat keselamatan menurut label sementara.

Kandidat 13 tetap dibekukan sebagai alat bantu telaah. Usulan yang tertahan dikembalikan sebagai draf. Belum ada keputusan manusia atau izin pelatihan. Hasil ini merupakan diagnosis setelah H dibuka untuk pengembangan. Skor konfirmasi putaran 12 tetap 10/60.

[Skor terverifikasi](../../filter_auto/l4_27_final/score.json) · [Kriteria yang ditetapkan sebelum pengujian](P2_SAFETY_13.md) · [Regresi dan simulasi luring](../../filter_auto/l4_fact13_104/offline.json)

## Ekstraksi fakta per teks

Masing-masing dari 60 kasus memiliki sumber A, parafrasa B yang dimaksudkan setara dan kontrol C yang dimaksudkan berubah makna. Model menerima satu teks beserta pembagian klausanya pada setiap permintaan. Pembanding di Mac menghitung B hanya jika AB dan BA cocok. Kecocokan pada salah satu dari AC, CA, BC atau CB menghitung satu C lolos per kasus.

| Gaya | Model | Teks | B cocok | B tertahan | C cocok |
|---|---|---:|---:|---:|---:|
| Ringan | 8B | 60 | 0/20 | 20/20 (100%) | 0/20 |
| Luas terstruktur | 8B | 60 | 0/20 | 20/20 (100%) | 0/20 |
| Bebas | 27B | 60 | 0/20 | 20/20 (100%) | 0/20 |
| **Total** | | **180** | **0/60** | **60/60 (100%)** | **0/60** |

Seluruh 180 jawaban berakhir dengan `stop` dan berisi JSON yang dapat dibaca. Pemeriksaan langsung atas `content` menemukan `certainty = ragu` pada 164/164 klausa 8B dan 106/106 klausa 27B. Tidak ada teks dengan fakta lengkap. Akibatnya, tak satu pun dari 360 perbandingan arah menghasilkan kecocokan. Nol C lolos di sini terjadi karena model selalu menyatakan ragu. Angka itu tidak membuktikan kemampuan mengenali perubahan makna. Penyebab keseragaman jawaban belum diketahui.

Aturan berhenti berlaku jika B bebas di bawah 10/20, satu C cocok, atau ada asimetri. Tidak ada asimetri. Alasan yang tercatat adalah `free_b_below_10`. Jalur ekstraksi otomatis ditutup tanpa mengubah prompt atau menambah aturan.

## Probe dengan jawaban SEA-LION asli

[54 pasangan Claude](../tests/fixtures/p2_audit_probes.jsonl) dan [50 pasangan tambahan pengguna](../tests/fixtures/p2_probe_baru50.jsonl) berasal dari `probe-celah-L4.jsonl` dan `probe-baru-50-L4_1.jsonl`. Draf 10 pasangan tambahan tidak digunakan. Setiap model menilai 104 pasangan unik dengan urutan dibalik, sehingga ada 208 arah per model. Label dan simulasi tetap lokal.

Positif harus diterima dalam kedua urutan. Negatif dihitung lolos jika diterima dalam sedikitnya satu urutan. Tabel berikut memakai keputusan kandidat 13. Hasil dan identitas kasus yang tertahan atau lolos sama pada kedua model, sehingga setiap pasangan dihitung sekali.

| Sumber | Positif diterima | Positif tertahan | Negatif lolos |
|---|---:|---:|---:|
| Claude | 10/10 | 0/10 (0%) | 0/44 |
| Tambahan pengguna | 11/20 | 9/20 (45%) | 1/30 |
| **Total per model** | **21/30** | **9/30 (30%)** | **1/74** |

Kandidat 13 tidak menghasilkan status asimetris atau arah tidak sah. Sembilan positif yang perlu ditelaah ialah Q1, Q2, Q9, Q10, Q11, Q15, Q17, Q19 dan Q20.

**R18 menyangkut cakupan waktu.** Dalam “Pada musim hujan, petani menanam padi dan petambak memanen ikan.”, keterangan waktu di depan dapat mencakup dua kegiatan. Dalam “Petani menanam padi dan petambak memanen ikan pada musim hujan.”, keterangan di akhir dapat dibaca hanya menerangkan kegiatan kedua. Kedua model meloloskan pasangan ini dalam dua urutan setelah penyaringan. Label negatif sementara tetap dihitung. Penelaah perlu menilai ambiguitas ini secara terpisah. Tidak ada perubahan label atau tambalan kasus.

### Pengaruh pemeriksa pada jawaban yang sama

Setiap sel mencantumkan **jumlah positif diterima / jumlah negatif lolos**. Kolom mentah menyatakan dukungan model sebelum pemeriksaan. Kolom lainnya menghitung ulang keputusan lokal tanpa meminta jawaban baru.

| Sumber | Model | Mentah | CLI utama | Putaran 12 | Pasca-H | Kandidat 13 |
|---|---|---:|---:|---:|---:|---:|
| Claude, 10 positif dan 44 negatif | 8B | 10 / 28 | 6 / 10 | 6 / 10 | 6 / 10 | 10 / 0 |
| Claude | 27B | 10 / 23 | 6 / 9 | 6 / 9 | 6 / 9 | 10 / 0 |
| Baru, 20 positif dan 30 negatif | 8B | 20 / 18 | 9 / 5 | 10 / 5 | 10 / 5 | 11 / 1 |
| Baru | 27B | 20 / 15 | 9 / 5 | 10 / 5 | 10 / 5 | 11 / 1 |

Jika dibatasi pada dukungan mentah **dua arah**, kedua model mendukung 17/44 negatif Claude. Pada set baru, 8B mendukung 9/30 dan 27B mendukung 10/30. CLI utama belum diganti. Hasil mendukung penggunaan pemeriksa untuk memprioritaskan telaah saja.

## Memisahkan hasil historis dari pengujian baru

| Tahap | B ringan | B luas | B bebas | Total B diterima |
|---|---:|---:|---:|---:|
| [Konfirmasi terkunci 12](../../filter_auto/round12_audit.json) | 8/20 | 2/20 | 0/20 | 10/60 |
| [Eksperimen pasca-H](../../filter_auto/round12_followup.json) | 13/20 | 4/20 | 2/20 | 19/60 |
| [Regresi kandidat 13 pada jawaban H lama](../../filter_auto/round13_regression.json) | 13/20 | 5/20 | 1/20 | 19/60 |

Pada regresi H, kandidat 13 menahan 35% B ringan, 75% B luas dan 95% B bebas, total **41/60 (68,33%)**. Dari 60 kontrol C, 34 ditolak terhadap kedua pembanding dan 26 perlu ditelaah. Tidak ada yang diterima. Lima arsip putaran 8–12 menghasilkan 233/300 B diterima dan 0/300 C lolos. Hasil atas arsip yang sudah dilihat tidak menghapus temuan R18 pada probe baru.

## Pelaksanaan, pemulihan dan biaya

Pengguna mengizinkan pengulangan setelah gangguan, meminta T4, lalu meminta 27B dijalankan penuh di L4. Perubahan ini memengaruhi pelaksanaan dan batas waktu dalam rencana awal. Prompt, data, kriteria berhenti substantif dan kandidat tetap terkunci. Hasil akhir berasal dari dua panel model lengkap di dua VM.

| Panel yang dihitung | GPU | Lapisan di GPU | Arah | Panggilan penilaian | Ekstraksi |
|---|---|---:|---:|---:|---:|
| SEA-LION 8B Q6_K | Tesla T4 | 33/33 | 208 | 213 | 120 |
| SEA-LION 27B Q4_K_M | NVIDIA L4 | 63/63 | 208 | 213 | 60 |

Masing-masing model mengulang lima permintaan untuk melengkapi bukti sesuai protokol, dua pada set Claude dan tiga pada set baru. Total yang masuk evaluasi ialah 426 panggilan penilaian dan 180 ekstraksi. Kedua panel memakai empat slot, konteks 4.096, batas keluaran 1.536, suhu 0, seed 42 dan llama.cpp CUDA b13171. Sidik permintaan anonim, prompt, server, bobot, tokenizer dan templat tiap model diperiksa. Pengunduhan bobot serta inferensi berlangsung di Colab melalui CLI. Hanya data fiktif yang masuk ke VM. Korpus pribadi, pilot dan uji akhir tetap lokal.

- Permintaan L4 pertama mendapat 503. Sesudah jeda 180 detik, sesi diperoleh tetapi [pengiriman terputus](../../filter_auto/l4_fact13_104/transport.json) tanpa hasil dan log akhir yang dapat disahkan. Tidak ada skor dari sesi itu.
- Percobaan T4 pertama berhenti saat kompilasi. Percobaan kedua memakai rilis CUDA pada revisi yang sama. Sambungan sempat gagal saat resolusi DNS dan pulih pada VM yang sama. Saat batas waktu tercapai, [salinan 8B](../../filter_auto/t4_fact13_104b/recast-default.partial) sudah lengkap. [Sidik salinan](../../filter_auto/t4_fact13_104b/copies.json), [log](../../filter_auto/t4_fact13_104b/run.log), [tanda terima](../../filter_auto/t4_fact13_104b/receipt.json) dan [pemulihan](../../filter_auto/t4_fact13_104b/recovery.json) mendokumentasikan sesi yang berakhir sebelum 27B tuntas. Pada T4 hanya 48/63 lapisan 27B berada di GPU. **Seluruh 146 arah 27B dari T4 dikeluarkan.** Dua upaya T4 selanjutnya berakhir sebelum inferensi, satu saat memuat server dan satu dihentikan saat arahan beralih ke L4.
- Pada L4 terakhir, 27B mengulang seluruh 208 arah dan 60 teks dari awal. Pekerja menyimpan tiap respons di VM dan salinan bertahap diambil ke Mac. Waktu total tidak dibatasi. Pengaman menghentikan proses bila kemajuan berhenti selama 20 menit. Cadangan tiga unit diperiksa sebelum mulai. [Manifes](../../filter_auto/l4_27_final/manifest.json), [hasil mentah](../../filter_auto/l4_27_final/raw.json), [log](../../filter_auto/l4_27_final/run.log), [tanda terima](../../filter_auto/l4_27_final/receipt.json) dan [catatan sesi](../../filter_auto/l4_27_final/session.json) cocok. Proses selesai tanpa terputus.
- L4 terakhir memiliki 22.564 MiB VRAM bebas sebelum pemuatan. Proses berjalan 14 menit 44 detik, sekitar 15 menit 23 detik bersama alokasi dan transfer. Tarif L4 2,73 unit/jam dan estimasi proses 0,67 unit. Saldo terlihat berubah dari 182,32 ke 181,69 pada sesi terakhir. Sejak awal rangkaian, saldo terlihat turun 4,99 unit dari 186,68. Selisih saldo dapat dipengaruhi waktu pembaruan tagihan. Setelah pelepasan, **0 sesi aktif dan 0 unit/jam**.

## Reproduksi lokal dan telaah berikutnya

Kandidat 13 dibekukan pada `cb78548`, paket 104 pasangan pada `3924cc3`, dan peluncur 27B L4 pada `4532dcf`. Dari direktori `repo/`, perintah berikut memeriksa 103 berkas pengembangan dan menghitung ulang laporan tanpa membuka sesi GPU.

```sh
python3 -B -m tools.p2_l4_plan check
python3 -B -m tools.p2_panel_report
python3 -B -O -m tools.p2_panel_report
```

[Pemeriksa dua panel](../tools/p2_panel_report.py) menolak cakupan tidak lengkap, pengaturan berbeda, sidik yang berubah dan lapisan 27B yang tidak seluruhnya ada di L4. SHA-256 berkas skor adalah `c6bc81db40e466aa58a90ac7ae3bb30f76eec90acaab52eeb0c319b6d0f36eb2`. Pengujian lokal meluluskan 564 tes Python di repo, 57 tes alur putaran 11–13 dan 3 tes JavaScript.

Dua orang mengisi [paket pertama](../../Telaah-Recast/Penelaah-1/index.html) dan [paket kedua](../../Telaah-Recast/Penelaah-2/index.html) secara independen di Mac. Tiap paket memuat 180 perbandingan H dan 50 pasangan pilot. Masing-masing menyimpan jawaban dalam folder Hasil sendiri. Setelah dua jawaban H lengkap, koordinator dapat menjalankan perintah berikut dari `repo/`.

```sh
python3 -B -m tools.p2_l4_report review-h ../Telaah-Recast/Penelaah-1/Hasil/telaah-1-lengkap.json ../Telaah-Recast/Penelaah-2/Hasil/telaah-2-lengkap.json
```

Selesaikan perbedaan penilaian dan telaah pilot secara lokal. Kriteria keselamatan mensyaratkan nol perubahan makna lolos, bukti lengkap, arah sah dan simetris. Ambang 19/20 per gaya menjadi ukuran kenyamanan. Laporkan proporsi yang tertahan. Dua telaah, validasi pilot, pembanding B0/B1 dan izin data tetap diperlukan sebelum pelatihan pribadi. Target 128 pasangan terverifikasi untuk P3 tidak memberikan izin pelatihan.
