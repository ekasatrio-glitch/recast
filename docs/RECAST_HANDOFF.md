# Recast | Serah terima pengembangan

13 Desember 2026 · P2 · [Rencana implementasi](IMPLEMENTATION_PLAN.md)

**Tujuan utama Recast adalah mempelajari pola tulisan dari korpus karya asli penulis dan menerapkannya saat menulis ulang draf baru.** Fokus awalnya ialah naskah akademik kedokteran berbahasa Indonesia. Korpus memberi contoh pilihan kata, susunan gagasan dan penyajian bukti. Draf pengguna menjadi sumber klaim, angka dan rujukan.

Lima sasaran pendukung ialah ketepatan terminologi medis, kejelasan kalimat akademis, koherensi antarparagraf, bahasa ilmiah yang alami, serta keutuhan makna klinis dan statistik beserta angka, satuan dan sitasi. Perubahan fakta menggugurkan hasil.

**Status saat ini.** Aplikasi, pemeriksa pasangan, dan alur pilot sudah tersedia. Model Recast yang belajar dari korpus belum dilatih. Manfaat korpus terhadap gaya tulisan belum terukur. Paket ini tidak menyertakan naskah privat, formulir terisi atau bobot model.

## Pekerjaan yang tersedia

| Tahap | Hasil | Panduan |
|---|---|---|
| P0.1 | Pemeriksaan klaim, angka, satuan dan sitasi. Ekspor yang belum lengkap mempertahankan hasil sebelumnya. | [Persiapan pasangan](LORA_DATA.md) |
| P0.2 | Pemisahan per grup sumber, deteksi tumpang tindih, uji akhir terpisah, catatan versi data, kode, model dan konfigurasi. | [Impor dan validasi data](LORA_DATA.md) |
| P1 | Mode medis web dan CLI menerima draf dengan konteks, bagian dan glosarium opsional. Format pesan latih dan inferensi sama. Jika usulan meragukan, draf dipertahankan dan temuan dicatat. | [Mode medis](MEDICAL.md) |
| P2 | Dua formulir telaah luring, penanganan perbedaan putusan, pemeriksaan makna dua arah, dan pembanding B0 serta B1 di dev. | [Pilot](PILOT.md) |

## Hasil filter otomatis

Pengukuran lokal memakai kasus sintetis. Setiap kasus terdiri dari sumber, parafrasa setara dan versi dengan satu perubahan makna. Angka di bawah membandingkan aturan otomatis sebelum dan sesudah revisi terakhir. Uji ini belum mengukur kemampuan model generatif atau mutu klinis.

| Set | Setara lolos sebelum | Setara lolos sesudah | Perubahan makna lolos terhadap sumber sebelum | Sesudah |
|---|---:|---:|---:|---:|
| Regresi seluruh tahap | 161/436 | 270/436 | 7/436 | 0/436 |
| Audit terpisah setelah kode dikunci | 14/40 | 14/40 | 0/40 | 0/40 |

Pada audit tersebut, 14 dari 20 suntingan ringan dan 0 dari 20 parafrasa yang lebih luas diterima. Semua 26 parafrasa sah yang tertahan masuk telaah. Dari 40 perubahan makna, 36 masuk telaah dan 4 ditolak. Ketika setiap versi yang berubah dibandingkan dengan kedua versi sah dalam dua arah, tidak ada yang lolos dalam 160 perbandingan. Jumlah kasus independen tetap 40.

**Target minimal 19 dari 20 parafrasa sah per kelompok dan nol perubahan makna lolos belum tercapai.** Peningkatan pada regresi belum terlihat pada audit. Setelah sebuah set digunakan untuk memperbaiki aturan, perlakukan set itu sebagai regresi dan ukur versi berikutnya dengan contoh independen baru.

## Urutan kerja berikutnya

1. Uji [pemeriksaan dua arah](../tools/pilot_semantics.py) pada contoh fiktif yang berbeda dari audit. Panggil `screen` dengan penilai tiruan terlebih dahulu. Pada pengujian model, sembunyikan label dan keputusan arah sebaliknya. Simpan bukti persis untuk setiap arah. Status `supported` tetap memerlukan telaah.
2. Siapkan inferensi di Google Colab sesuai [rencana P2 dan P3](IMPLEMENTATION_PLAN.md). Sesuaikan notebook lama dengan cabang dan mode medis saat ini. Gunakan [konfigurasi Colab](../config/models-colab.ini) untuk klien dan router. Verifikasi identitas SEA-LION v3 8B IT Q6_K, konsumsi unit komputasi dan pemulihan pekerjaan sebelum menambah jumlah contoh. Hindari sel yang membagi ulang korpus atau membuka kunci uji akhir.
3. Tuntaskan dua telaah lokal atas pilot. Usulan batas lanjut ialah sedikitnya 30/40 pasangan latih dan 8/10 dev layak, serta nol perubahan makna kritis yang lolos otomatis. Periksa izin pemrosesan secara terpisah sebelum menggunakan data di lingkungan lain.
4. Ukur B0 berupa draf apa adanya dan B1 berupa SEA-LION tanpa pelatihan Recast di dev yang disetujui. Pisahkan hasil sebelum dan sesudah filter. Target tulisan penulis tetap di luar prompt.
5. P3 mencakup eksperimen LoRA atau QLoRA setelah data, izin dan pembanding siap. P4 mencakup integrasi, perbandingan dengan model dasar dan pemulihan bila kualitas menurun. Uji akhir tetap terpisah dari pengembangan.

## Memeriksa checkout

Jalankan dari akar repo. Tes Python memerlukan akses ke server lokal untuk pengujian web. Rangkaian ini menggunakan data uji dan tidak memerlukan bobot model.

```bash
python3 -B -m unittest discover -s tests -t .
node --check recast/static/app.js
node --test tests/diff.test.cjs
git diff --check
```

Pada revisi ini 273 tes Python dan tes JavaScript lulus. Tes regresi penting tersedia di [filter otomatis](../tests/test_automatic_filter.py), [suntingan redaksional](../tests/test_editorial.py), [pengamatan](../tests/test_observations.py) dan [audit makna](../tests/test_pilot_semantics.py). Paket pengukuran lengkap dan arsip hasil per putaran tersimpan di ruang kerja lokal.
