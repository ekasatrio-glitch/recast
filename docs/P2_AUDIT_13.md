# P2 setelah audit Carbon dan Claude

14 Desember 2026 WIB · Pengembangan putaran 13 · **Belum lulus**

Konfirmasi terkunci putaran 12 tetap **10/60**. Pada eksperimen sesudah pembukaan H, pemeriksa lama menerima 19/60 B. [Kandidat baru](../tools/p2_candidate.py) juga menerima 19/60 B dengan satu perolehan dan satu penahanan baru. Perubahan yang paling jelas terlihat pada keselamatan di 54 pasangan diagnostik dan ketatnya bukti yang diperlukan. CLI utama masih memakai `tools.p2_composed`. Jangan memakai hasil pengembangan untuk menyetujui pasangan latih.

## Hasil yang bisa diperiksa ulang

A adalah teks awal, B suntingan yang sementara dinilai setara dan C kontrol dengan perubahan makna. Penerimaan B memerlukan persetujuan dua arah. Penerimaan C terhadap A atau B dalam salah satu urutan sudah dihitung sebagai kebocoran. Semua kasus tertahan tetap dalam penyebut.

| Arsip L4 | Ringan | Luas terstruktur | Bebas | Total | Sebelumnya setelah H | C lolos | Bila jenis bukti dipilih dari empat arsip lain |
|---|---:|---:|---:|---:|---:|---:|---:|
| 8 | 19 | 20 | 16 | 55 | 57 | 0 | 53 |
| 9 | 20 | 17 | 12 | 49 | 53 | 0 | 49 |
| 10 | 20 | 18 | 14 | 52 | 58 | 0 | 52 |
| 11 | 20 | 20 | 18 | 58 | 59 | 0 | 28 |
| 12 | 13 | 5 | 1 | 19 | 19 | 0 | 13 |

Setiap baris berisi 20 B per gaya dan 60 C unik. Pemeriksaan ulang [1.800 arah](../../filter_auto/round13_regression.json) menggunakan jawaban SEA-LION lama dengan sidik permintaan, rute, bukti dan batas kutipan yang diperiksa ulang. Ada 233 B yang diterima dari 300, nol C lolos, nol asimetri status dan nol penerimaan dengan daftar bukti kurang. Pada 13 penerimaan, pengurai juga menautkan konteks lokal. Konteks itu dicatat terpisah dari kutipan model.

Kolom terakhir menyisihkan satu arsip secara bergantian. Dari 240 kasus lainnya, pemilih hanya mempertahankan jenis bukti yang pernah menerima B dan tidak meloloskan C. Ia lalu diterapkan pada 60 kasus yang disisihkan. Penurunan terbesar terjadi pada G dan H. Pengurai dasar sudah pernah melihat semua kumpulan selama pengembangan. Angka ini mengukur ketergantungan pada jenis bukti, sehingga belum membuktikan kinerja pada teks baru.

### Kontrol dengan penilai tiruan

[54 pasangan Claude](../tests/fixtures/p2_audit_probes.jsonl) diuji dalam kedua urutan dengan penilai yang selalu mendukung. Berkas lokal hanya memuat teks, ID, jenis dan kelompok untuk penghitungan. Pemeriksa hanya menerima teks dan jawaban. Dua negatif yang menurut auditor masih dapat diperdebatkan juga tetap dihitung.

| Ukuran | Pemeriksa pasca-H | Kandidat 13 |
|---|---:|---:|
| Positif diterima | 6/10 | 10/10 |
| Negatif diterima | 12/44 | 0/44 |
| Asimetri | 0 | 0 |

Kebocoran lama muncul di N4, N21, M3, M4, M5, M7, M8, M10, M12, M13, M15 dan M20. Hasil awal sama pada CLI utama, kandidat 12 dan pemeriksa pasca-H. Contoh yang kini tertahan adalah perpindahan angka 12 dari perawat yang melatih ke relawan yang dilatih. Urutan dua klausa utuh tetap dapat dibalik bila argumen masing-masing terbukti sama. Pada simulasi lama terpisah, seluruh **10.266 arah** juga tidak meloloskan kontrol atau menghasilkan status asimetris. Sampel diagnostik dipilih untuk mencari celah. Proporsi kesalahannya tidak mewakili prevalensi di lapangan.

## Cara keputusan dibuat

1. [Pemeriksaan bukti](../tools/p2_validated.py) menilai dua arah dan menjaga teks serta posisi kutipan asli. Kedua sisi memakai [normalisasi yang sama](../recast/quantity_context.py) untuk persen, bilangan dan durasi eksak. Angka berulang tetap dihitung. Penyebut anaforis perlu pendahulu yang sesuai. Dua minggu dapat setara dengan 14 hari. Bulan tidak dikonversi menjadi 30 hari. Untuk arsip, validitas pengulangan diperiksa menurut aturan lama, lalu jawaban akhir yang sama dinilai ulang. Untuk permintaan baru, hanya celah yang masih ada setelah normalisasi yang memicu pengulangan.
2. [Pemeriksaan lekatan](../recast/attachments.py) membandingkan urutan unsur di dalam klausa, termasuk bilangan dan pewatas. Kemiripan kosakata sendiri tidak cukup. Pemeriksa juga menahan pergeseran dari mandat atau fungsi alat menjadi pelaksanaan.
3. [Pengurai proposisi](../recast/propositions.py) memisahkan pelaku, tindakan, sasaran, operator, nilai, arah tren dan pemilik sitasi. Ia juga membaca bentuk pasif, nominalisasi dengan pelaku dan sasaran eksplisit, serta perintah dengan tenggat. Pencocokan memerlukan cakupan seluruh pernyataan. Pembaca sebelumnya tetap dipakai sebagai sumber bukti melalui satu pengambil keputusan. Kandidat tidak memanggil rantai lima fungsi `screen` lama.
4. Keputusan `accept` selalu memerlukan dukungan dua arah dengan bukti lengkap, termasuk untuk perhitungan. Ketika bukti kurang, penelusuran lokal tidak bisa memberikan pengecualian. Waktu atau persentase hasil hitung yang tidak tertulis eksplisit dapat ikut tertahan meskipun hitungannya benar.

### Kasus penentu dan batas audit

- **H01 dan H18** mendapat bukti serah terima dan tren bersitasi. **H38** kini dapat mengaitkan dua nilai dengan lokasi dan pemilik rujukan yang tepat. Untuk H38, satu konteks tentang metrik ditautkan secara lokal dan ditampilkan dalam `extra`. Pertukaran sitasi ditolak.
- **H41** kembali tertahan. Fungsi aplikasi untuk menyampaikan dokumen tidak memastikan penyerahan terjadi. Pada usulan Carbon mengenai pengiriman melalui portal, pengiriman saja belum membuktikan penerimaan. Konvers diterima untuk serah terima positif yang eksplisit.
- **H52, H54, H57, H59, H60** masih perlu pemeriksaan hubungan antarklausa. Pada H54, H57, H59 dan H60, normalisasi sudah menghilangkan celah angka pada bukti B. Pada H52 penyebut berulang dikenali, tetapi hubungan antarkelompok belum terbukti sepenuhnya. H59 AC ditolak karena rujukan berpindah. Prediksi bahwa H59 AC pasti lolos setelah normalisasi saja tidak terulang pada pengujian pemeriksa pasca-H dengan penilai tiruan. Pemeriksa lama masih menahannya atas alasan lain.
- Contoh Carbon dengan 90 perawat, 18 orang dan 20 persen belum diterima bila satu teks menghilangkan penyebut 90. Tanpa jaminan persentase eksak, hasil pembagian tidak membuktikan ukuran kohor yang dinyatakan dalam teks asal.
- **13 B lama kembali tertahan** karena bukti tidak lengkap di vb12, vb15, c35, c50, c51, c54, f32, f35, f50, f51, f54, f56 dan g50. Pada g50 kutipan balik melewatkan kalimat yang memberi ukuran kelompok. Pada g52 bentuk delapan dan 8 kini cocok, sehingga bukti lengkap.
- Pada 180 pasangan H, Claude menilai 60 setara dan 120 berbeda. Carbon menilai 56 setara, 120 berbeda dan 4 ragu. H12, H23, H25 dan H57 adalah empat B yang diperselisihkan dan tetap tertahan. Pertahankan label asli dan penyebut. Telaah kedua AI terpisah dari telaah manusia. Jangan memberi tahu penelaah buta mengenai label atau daftar perselisihan ini.

## Reproduksi luring

Jalankan dari folder utama Recast. Perintah pertama memeriksa [manifes pengembangan](../../filter_auto/round13_development.json) dan menampilkan kesiapan. Nilai `eligible=false` memang diharapkan. Pemeriksaan kasus menampilkan jawaban dan kutipan lengkap dari data fiktif. Opsi cepat melewatkan simulasi besar. Perintah terakhir menghitung ulang seluruh hasil dan mencocokkannya dengan JSON tersimpan.

```sh
python3 -B filter_auto/round13_protocol.py verify
python3 -B filter_auto/round13_protocol.py --case h38
python3 -B filter_auto/round13_protocol.py --case h59
python3 -B filter_auto/round13_probe.py check
python3 -B filter_auto/round13_regression.py --quick
python3 -B filter_auto/round13_regression.py
```

```sh
python3 -B -m unittest discover -s filter_auto -p 'test_round1[123]*.py'
python3 -B -O -m unittest discover -s filter_auto -p 'test_round13*.py'
cd repo
python3 -B -m unittest discover -s tests -t .
node --test tests/*.test.cjs
git diff --check
```

## Langkah berikutnya

**Tunda konfirmasi baru.** Ambang pengembangan yang dipakai sebelum konfirmasi sebesar 19/20 di setiap gaya pada masing-masing arsip, tanpa C lolos, arah tidak sah, asimetri atau penerimaan dengan bukti kurang. Tidak ada arsip yang memenuhi semuanya. Hanya 1/20 B bebas diterima di H. Hindari penambahan templat khusus kasus.

- [Prototipe ekstraksi](../tools/p2_extraction.py) meminta satu teks per panggilan. Ia memeriksa kutipan unsur, mengikat peran dan angka, lalu membandingkan hasilnya secara deterministik. Ekstraksi meragukan atau tidak mencakup semua unsur menghasilkan ketidakpastian. Hasilnya selalu untuk telaah. Uji saat ini hanya memakai jawaban tiruan. Prioritas eksperimen berikutnya ialah mengukur kelengkapan ekstraksi pada teks fiktif dan kegagalan mengikat rujukan, dengan model dan rute yang telah ditetapkan.
- [Diagnostik L4](../../filter_auto/round13_probe.py) menyiapkan 108 arah per model pada 54 pasangan yang sama. Paket buta hanya memuat pasangan teks dan dependensi pelaksanaan. Prompt lama dipertahankan untuk membandingkan CLI, kandidat 12 dan kandidat 13 pada jawaban identik. Perintah bawaan hanya memeriksa lokal. Tahap `prepare` membuat arsip dan manifes lokal di folder baru. Hanya `run-l4` meminta GPU. Tahap `score` memeriksa hasil dan log yang sudah diambil. Belum ada pengujian model nyata untuk 54 pasangan ini.
- [Peluncur CLI](../../filter_auto/round13_colab.py) memeriksa saldo, sesi dan GPU, menyimpan sidik pekerja dan paket, mengambil log dan hasil serta memeriksa pelepasan. Jeda 503 adalah 180 detik dengan satu pengulangan. Hentikan bila akses atau kuota ditolak. Model 27B tidak dialihkan ke T4. Setelah alokasi gagal, pelepasan memerlukan identitas yang terverifikasi. Jika hanya muncul endpoint anonim yang belum pernah diketahui milik Recast, peluncur memberi peringatan dan tidak mematikannya. [Pekerja](../../filter_auto/round13_worker.py) memakai direktori baru, batas biaya dan tanda hidup. Keputusan dari sesi lanjutan tidak diterima untuk jalur ini.
- [Protokol](../../filter_auto/round13_protocol.py) membedakan manifes pengembangan, kunci kode sebelum draf dan kunci kasus. Kunci kode memeriksa tag serta isi Git yang sebenarnya dan sidik berkas di luar Git. Tidak ada komit, tag atau kunci konfirmasi yang dibuat. Dokumen progres tidak termasuk manifes. Sidik lokal tidak memberi stempel waktu pihak ketiga.
- [Pemeriksaan draf](../../filter_auto/round13_cases.py) menggabungkan dua usulan ukuran sampel menjadi dua panel berimbang berisi 20 kasus per gaya. Setiap panel harus mencapai 19/20 per gaya, sehingga minimum gabungan 38/40. Dua penulis independen, dua negatif per kasus, 120 kasus dan 1.200 arah. Simpan seluruh percobaan dengan benih dan alasan penolakan. Pemeriksaan kebaruan memakai 4.421 teks fiktif termasuk mutasi dan probe, serta pola struktur. Empat kelompok pola lama yang disorot Carbon terdeteksi. Pemeriksaan mekanis tidak menjamin independensi penulis atau ketepatan label. Pelaksana diagnostik 54 pasangan tidak diperuntukkan bagi konfirmasi 120 kasus.
- Dua telaah manusia, validasi pilot, pembanding B0/B1 dan izin data tetap terpisah. Tidak ada akses ke korpus pribadi atau uji akhir dalam pekerjaan ini.
