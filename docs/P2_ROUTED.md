# P2 | Kalimat aktif–pasif dan sitasi

14 Desember 2026 · [Notebook yang dijalankan di Colab](https://colab.research.google.com/drive/1tDGVuq6Y3UrP0GQjofiK6IIl08YJEiz1) · [Versi terdahulu](P2_PERBANDINGAN.md)

## Hasil dan keputusan

**Uji utama meloloskan 43 dari 60 parafrasa sah. Perbaikan lanjutan meloloskan 58 dari 60 dengan jawaban SEA-LION yang sama.** Kedua versi menahan semua perubahan makna yang disengaja. Hanya perbaikan lanjutan mencapai ambang 95% pada ketiga kelompok. Pertahankan versi tersebut sebagai calon untuk konfirmasi independen sebelum mengubah alur pilot.

| Kelompok | Model | Model mendukung B | Uji utama P2 | P2 lanjutan | C lolos terhadap A atau B, kedua versi |
|---|---|---:|---:|---:|---:|
| Ringan | 8B | 19/20 | 18/20 (90%) | **19/20 (95%)** | 0/20 |
| Luas terstruktur | 8B | 20/20 | 17/20 (85%) | **20/20 (100%)** | 0/20 |
| Bebas | 27B | 20/20 | 8/20 (40%) | **19/20 (95%)** | 0/20 |
| Keseluruhan | Sesuai gaya | 59/60 | 43/60 (71,7%) | **58/60 (96,7%)** | 0/60 |

Sebanyak 16 dari 17 parafrasa sah yang tertahan dalam uji utama sudah didukung model. Perbaikan lanjutan memulihkan 15 di antaranya dengan memeriksa peristiwa, cakupan negasi, rujukan, penyebut, waktu dan hubungan antarpernyataan. Sebelas dari 15 tambahan itu berada di kelompok bebas. Tidak ada jawaban model yang diganti. Empat kutipan lokal ditambahkan pada dua kasus, VB03 dan VB11. Putusan lolos atau tertahan sama pada seluruh 180 pasangan jika urutan masukan dibalik.

### Aktif–pasif dan sitasi

- Pada 40 kasus yang sekurangnya satu klausanya berpindah antara bentuk aktif dan pasif, model mendukung 39, P2 utama menerima 33, dan P2 lanjutan menerima 39. Penghitungan ini mengecualikan kalimat yang hanya beralih ke bentuk nomina.
- Pada 12 kasus khusus perubahan sitasi, versi sah lolos 11/12 pada uji utama dan 12/12 pada versi lanjutan. **Model sendiri salah mendukung 8/12 perubahan sitasi terhadap sumber.** P2 menahan semuanya. Di antara 19 kasus yang memuat sitasi di sumber, termasuk yang menguji risiko lain, kelulusan versi sah berubah dari 17/19 menjadi 18/19. Kategori aktif–pasif dan sitasi saling beririsan.
- Contoh VL18 memuat pupuk yang disalurkan koperasi dan bibit vanili yang dirawat petani. P2 menerima urutan terbalik dengan pasangan penulis dan tahun yang tepat. Ketika rujukan Jatmika dan Laras dipertukarkan, P2 menahan versi tersebut meskipun model mendukungnya.

### Risiko menurut jenis perubahan

Angka model menghitung dukungan dua arah tanpa aturan. C merupakan versi yang berubah makna sehingga angka yang diharapkan pada kolom C adalah nol.

| Risiko | B lolos P2 lanjutan | Model mendukung C terhadap A | Model mendukung C terhadap B | C lolos P2 utama maupun lanjutan |
|---|---:|---:|---:|---:|
| Peran | 11/12 | 4/12 | 1/12 | 0/12 |
| Negasi | 11/12 | 1/12 | 0/12 | 0/12 |
| Angka | 12/12 | 1/12 | 1/12 | 0/12 |
| Waktu | 12/12 | 1/12 | 1/12 | 0/12 |
| Sitasi | 12/12 | 8/12 | 3/12 | 0/12 |
| Semua | 58/60 | 15/60 | 6/60 | 0/60 |

Model tanpa P2 benar pada 158/180 pasangan. Sebanyak 16 dari 60 teks C unik mendapat dukungan keliru terhadap A atau B. Perbandingan terhadap A dan B sebagian mengenai kasus yang sama.

### Dua kasus yang masih tertahan

**VR04, 8B.** “Atlet junior mewawancarai pelatih tamu [201].” berpadanan dengan “Pelatih tamu diwawancarai atlet junior [201].” Pada arah balik, model menganggap pergantian subjek gramatikal mengubah fakta. P2 tetap meminta telaah. Uji lanjutan perlu membandingkan bentuk pasif dengan dan tanpa kata “oleh” sambil menjaga pelaku, sasaran dan nomor sitasi.

**VB08, 27B.** Versi B menghubungkan dua aturan penyewaan sepeda dengan kata “karena”. Sumber hanya menyatakan dua aturan itu secara terpisah. Model mendukung kedua arah, tetapi pemeriksa belum dapat membuktikan hubungan sebab. Label B yang semula dimaksudkan sah tetap masuk penyebut. Hubungan tersebut layak dinilai ulang secara independen. Kasus penugasan seperti VB03 juga perlu diperiksa untuk membedakan tugas yang diberikan dari tindakan yang sudah dilakukan.

### Pemakaian L4

| Model | Lapisan GPU | Arah | Permintaan ulang | Jawaban tidak valid | Waktu inferensi | Estimasi unit |
|---|---:|---:|---:|---:|---:|---:|
| 8B | 33/33 | 240 | 17 | 0 | 306,92 detik | 0,233 |
| 27B | 63/63 | 120 | 6 | 0 | 536,69 detik | 0,407 |

Satu L4 menjalankan kedua model bergantian dengan empat slot. Enam arah pertama tiap model dinilai berurutan. Semua 383 permintaan dijalankan dalam sesi ini tanpa memuat ulang hasil lama. Persiapan memerlukan 824,47 detik. Proses utama berlangsung 1.684,02 detik termasuk persiapan. Pada tarif yang ditampilkan sebesar 2,73 unit komputasi per jam, perkiraan pemakaian selama proses adalah 1,277 unit.

Panel Google AI Pro menunjukkan 194,04 unit sebelum mulai dan 192,84 unit setelah penghentian runtime, dengan selisih tampilan 1,20 unit. Saldo yang ditampilkan dapat diperbarui terpisah dari pencatat waktu proses. Angka tersebut belum merupakan tagihan final. Panel terakhir menunjukkan 0 sesi aktif dan 0 unit per jam.

## Cara kerja P2

Gaya penulisan ditentukan sebelum penilaian. Jalur ringan dan luas terstruktur memakai SEA-LION v3 Llama 3.1 8B IT Q6_K. Jalur bebas memakai SEA-LION v4 Gemma 3 27B IT Q4_K_M. Penolakan tidak memicu pergantian model. Masing-masing model mendapat kelompok berbeda sehingga selisih kelulusan antarkelompok tidak mengukur keunggulan satu model atas yang lain.

1. [Pemeriksa kalimat](../recast/indonesian_voice.py) mengikat pelaku, tindakan, sasaran, penerima, modalitas, keterangan dan sitasi pada kejadian yang sama. Bentuk pasif dengan atau tanpa “oleh” dapat dibandingkan dengan bentuk aktif. Pemeriksa menahan pertukaran pelaku atau penerima serta perubahan atribusi sitasi, termasuk ketika seluruh nomor masih ada. Penafsiran yang tidak lengkap tidak cukup untuk membuktikan kesetaraan.
2. [Penilaian SEA-LION](../tools/p2_direction.py) membandingkan premis dan klaim dalam dua arah. Model menerima teks, nomor kalimat dan penanda sitasi literal. Hanya jawaban positif yang buktinya kurang lengkap yang dapat memicu satu permintaan ulang. ID bukti, alasan serta putusan asli disimpan. Putusan ragu, bertentangan, atau tidak valid tidak dapat meloloskan pasangan.
3. [Pemeriksa gabungan](../tools/p2_routed.py) mencocokkan kutipan dengan kalimat dan klaim yang relevan. Untuk konstruksi lama, pemetaan klaim serta penambahan konteks terverifikasi tetap tersedia. Bukti lokal dicatat terpisah dari kutipan yang dipilih model. Hasil lolos berfungsi sebagai saringan untuk telaah. Pengujian ini tidak mengubah ekspor, pelatihan, atau putusan manusia.

## Desain uji

[Enam puluh kasus fiktif](../tests/fixtures/p2_routed60.jsonl) memuat 180 teks unik setelah normalisasi huruf dan spasi. Tidak ada kecocokan teks penuh dengan 696 kasus sebelumnya. Sejumlah pola tata bahasa sama dengan set pengembangan. A adalah sumber, B adalah parafrasa yang dimaksudkan sah saat penyusunan, dan C merupakan versi yang sengaja diubah. Setiap kelompok memuat empat kasus untuk masing-masing risiko peran, negasi, angka, waktu dan sitasi.

- Pengukuran utama memakai aturan dan instruksi yang dikunci sebelum penyusunan teks. Kunci jawaban berada di komputer lokal. Colab menerima pasangan tanpa kode kasus, label benar atau salah, status pemeriksa, maupun dokumen pilot.
- Semua pasangan A–B, A–C dan B–C dinilai dua arah, termasuk pasangan yang sudah tertahan aturan. Ada 180 pasangan dan 360 arah, terdiri dari 240 arah untuk 8B serta 120 untuk 27B. Pemeriksaan B–C memakai kembali 60 versi C. Pembalikan urutan saat memutar ulang putusan tidak menambah jumlah sampel.
- Ambang kelulusan adalah 19/20 atau lebih untuk B di setiap kelompok. Jika ada satu C yang lolos dalam urutan mana pun, syarat keamanan gagal. Telaah, penolakan dan keluaran tidak valid semuanya dihitung sebagai tertahan. Aturan waktu tunggu, penggunaan GPU dan pengulangan identik untuk kedua model.
- Label disusun untuk pengembangan dan belum dikonfirmasi dua penelaah independen. Dengan 20 contoh per kelompok, setiap keputusan setara lima poin persentase. Ketiadaan kesalahan dalam sampel terbatas belum memastikan keamanan pada naskah medis.
- [Aturan lanjutan](../recast/indonesian_relations.py) dibuat sesudah teks baru diketahui. [Pemutaran ulang](../tools/p2_route_replay.py) memeriksa bahwa identitas, putusan, dan jawaban model tetap sama. Hasil ini bersifat eksploratif dan set tersebut selanjutnya menjadi data regresi.

## Pemeriksaan terpisah tanpa GPU

Dengan penilai tiruan yang selalu setuju, aturan utama menahan semua 2.784 arah negatif dari 696 kasus sebelumnya. Pada 60 kasus baru, kondisi yang sama menghasilkan 19/20 ringan, 17/20 luas terstruktur dan 8/20 bebas. Versi lanjutan menghasilkan 20/20, 20/20 dan 19/20 serta menahan semua 3.024 arah negatif dari gabungan 756 kasus. Pada 51 pasangan sah tambahan yang dihasilkan secara terprogram, aturan utama menerima 50 dan lanjutan 51 dalam kedua urutan. Keduanya menahan 804 arah negatif tambahan. Semua angka bagian ini berasal dari simulasi lokal.

## Menjalankan pemeriksaan lokal

Dari direktori repo, dengan router llama.cpp lokal dan preset `config/models-colab.ini` serta bobot yang sesuai, gunakan satu objek JSON per pemanggilan. Konfigurasi standar di Mac dapat mengarahkan alias yang sama ke bobot lain. Pemeriksaan akan berhenti jika SHA-256 berbeda.

```bash
printf '%s\n' '{"source":"Penyelia memeriksa peta [8].","candidate":"Peta diperiksa oleh penyelia [8]."}' | RECAST_CONFIG=config/models-colab.ini python3 -B -m tools.p2_assess --style ringan
```

Pilihan gaya ialah `ringan`, `luas`, dan `bebas`. Perintah ini menggunakan versi utama. Jalur eksperimen hanya tersedia lewat pemutaran ulang. Tidak diperlukan akun, GPU atau bobot untuk memeriksa ulang hasil tersimpan di bawah ini.

## Reproduksi luring

Jalankan dari direktori repo dengan berkas pendamping pada direktori induk. Arsip sumber menyertakan salinan kode yang dipakai. Mengubah berkas yang sudah dikunci akan menghentikan verifikasi.

```bash
python3 -B -m tools.p2_route_score ../Recast-P2-routed.json ../Recast_P2_routed.ipynb ../filter_auto/round8_score.json
python3 -B -m tools.p2_route_replay ../Recast-P2-routed.json ../Recast_P2_routed.ipynb ../filter_auto/round8_relations.json
python3 -B -m tools.p2_route_report ../Recast-P2-routed.json ../Recast_P2_routed.ipynb ../Recast-P2-routed.html
python3 -B ../filter_auto/audit_round8.py
```

Untuk membuat ulang paket inferensi di checkout Git, gunakan `python3 -B -m tools.p2_route_bundle`. [Notebook Colab](https://colab.research.google.com/drive/1tDGVuq6Y3UrP0GQjofiK6IIl08YJEiz1) memakai satu NVIDIA L4 tanpa pemasangan Drive. Pengujian baru akan menggunakan kuota.
