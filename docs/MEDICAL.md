# Menulis ulang naskah medis dengan Recast

Masukkan draf berbahasa Indonesia. Recast membaca tiap paragraf bersama konteksnya dan menghasilkan naskah serta laporan pemeriksaan terpisah. Anda tidak perlu menyiapkan contoh gaya. Pada tahap P1, model yang tersedia melalui preset bawaan berperan sebagai pembanding. Model yang belajar dari korpus penulis perlu dilatih, diekspor, dan didaftarkan secara terpisah.

## Menggunakan aplikasi lokal

Setelah [router dan aplikasi](../README.md#run-the-app) berjalan, buka [Recast lokal](http://127.0.0.1:8020). Pilih **Naskah medis**, tempelkan draf atau buka berkas TXT, Markdown, atau LaTeX. Gunakan baris kosong untuk memisahkan paragraf.

1. Isi **Bagian naskah** bila diperlukan, misalnya `Hasil`. Judul bagian yang dikenali di dalam naskah akan menjadi konteks untuk paragraf berikutnya.
2. Masukkan **Glosarium medis** bila ada, satu pasangan per baris. Contohnya `AKI = acute kidney injury`. Recast tidak mengganti semua kemunculan istilah secara otomatis.
3. Pilih model lokal. Periksa apakah yang dipilih model dasar atau kandidat Recast beserta versi pelatihannya.
4. Pilih **Tulis ulang naskah**. Bandingkan draf dan hasil, lalu buka catatan pemeriksaan per paragraf. **Unduh naskah** menyimpan teks. **Unduh laporan JSON** menyimpan catatan pemeriksaan.

Pilihan **Profil gaya** dan **Referensi langsung** tetap tersedia jika Anda ingin menyertakan contoh tulisan.

## Menggunakan terminal

Jalankan dari akar checkout dengan router lokal aktif. Sesuaikan lokasi berkas. Pilih nama keluaran baru dengan ekstensi yang sesuai dengan draf.

```sh
python3 -m recast rewrite --source /lokasi/draf.txt --output /lokasi/hasil.txt
```

Untuk memberikan konteks, siapkan glosarium UTF-8 dalam format JSON, misalnya `{"AKI":"acute kidney injury","ICU":"intensive care unit"}`.

```sh
python3 -m recast rewrite --mode medical --source /lokasi/draf.md --section Metode --glossary /lokasi/istilah.json --model recast-default --output /lokasi/hasil.md
python3 -m recast rewrite --resume ID_PEKERJAAN --output /lokasi/lanjutan.md
```

Tanpa `--reference`, CLI memilih `medical`. Dengan `--reference`, CLI memilih `profile` kecuali Anda menentukan `--mode direct`. Untuk mengubah model, draf, glosarium atau bagian naskah, mulai pekerjaan baru. Kode keluar 0 berarti tidak ada temuan otomatis, 2 berarti berkas hasil tersedia dengan catatan tinjauan, dan 1 berarti pemrosesan gagal atau dibatalkan.

## Membaca hasil

| Status paragraf di `report.json` | Arti |
|---|---|
| `edited` | Usulan perubahan lolos pemeriksaan format, pasangan makna, verifikasi model dan pemeriksaan naskah. |
| `kept` | Model mempertahankan teks. Pemeriksaan sederhana tidak menemukan pembuka atau pengulangan yang ditandai. |
| `unchanged_needs_edit` | Model menyalin draf yang mungkin masih mengandung pembuka berlebih atau kata berulang. |
| `source_retained` | Usulan gagal diperiksa atau menimbulkan konflik. Paragraf sumber dikembalikan. |

Status `kept` dan `unchanged_needs_edit` merupakan perkiraan. Keluaran identik tidak memicu percobaan ulang. Periksa `findings`, `block_id`, dan bila tersedia `related_block_id` untuk mencari lokasi definisi atau rujukan yang bertentangan. `block_mapping` memuat teks awal dan hasil untuk setiap ID. Tinjau juga angka beserta pemilik nilai, sitasi dan kepastian klaim. Pemeriksaan otomatis bisa melewatkan perubahan makna atau menahan parafrasa sah.

Jika perbedaan makna masih meragukan, buka catatan **Dikembalikan ke draf awal**. Untuk usulan yang lolos pemeriksaan format tetapi masih perlu tinjauan isi, laporan menyertakan teks awal dan usulan dalam `source_excerpt` dan `output_excerpt`. Kode `proposal_reason` menjelaskan alasan penahanan usulan itu. Naskah yang diunduh tetap memuat paragraf awal.

Pekerjaan tersimpan di `data/jobs` secara bawaan. Berkas sumber, hasil, glosarium, laporan, dan catatan proses dapat memuat materi sensitif. Simpan di lingkungan privat. Hapus pekerjaan lokal yang sudah tidak diperlukan dari antarmuka.

## Cara kerja dan batasan

- [Format pesan](../recast/medical_messages.py) sama dengan [ekspor pelatihan](LORA_DATA.md). Instruksi berada di pesan sistem. Pesan pengguna berisi paragraf `target` utuh dan `context` berisi bagian, glosarium, draf sebelum dan sesudahnya. Konteks berasal dari naskah awal. Model hanya mengembalikan paragraf target.
- [Pelindung format](../recast/protection.py) menyelaraskan kembali angka, kutipan, tautan, sitasi, kode, dan tanda format secara persis. Untuk pecahan sederhana, perubahan dari “3 dari 10 peserta hadir” menjadi “Dari 10 peserta, 3 hadir” dapat lolos bila kedua angka, populasi dan predikat tetap sesuai.
- [Pemeriksa pasangan](../recast/pair_checks.py) menilai perbedaan klaim. Usulan yang lolos diperiksa lagi oleh model dua arah. Jika pemeriksaan gagal, Recast dapat mencoba ulang sesuai `--repairs` (0, 1, atau 2). Jika usulan tetap gagal, draf awal dipertahankan. Paragraf yang terlalu panjang untuk jendela konteks tidak dipotong agar muat.
- Untuk perubahan redaksi tertentu seperti “menghimpun data” dan “mengumpulkan data”, [pemeriksaan tambahan](../recast/equivalence.py) meminta model lokal menunjukkan bukti untuk setiap kalimat hasil dari draf dan setiap kalimat draf dari hasil. Kedua arah harus didukung dengan kutipan yang benar-benar ada. Jalur ini terbatas pada variasi redaksi yang dikenal, setelah pemeriksaan ulang unsur lain. Penolakan tegas, keraguan pada klaim inti dan perubahan kaitan sitasi tetap tertahan. `edit_basis` mencatat `rules` atau `bidirectional_evidence` untuk setiap suntingan yang diterapkan. Kedua pemeriksaan memakai model yang sama sehingga tetap bisa salah.
- [Pemeriksaan naskah](../recast/medical_review.py) menghubungkan definisi singkatan eksplisit, perpindahan fokus kelompok, rujukan dan transisi. Jika usulan menimbulkan konflik baru yang terdeteksi, Recast mengembalikan paragraf terkait dan memeriksa urutannya lagi. Acuan yang meragukan di draf ditandai untuk penulis.
- Pekerjaan yang terputus dapat dilanjutkan dengan konfigurasi yang cocok. Perubahan model, versi pelatihan, berkas bobot, konteks, kode, atau pengaturan percobaan ulang membatalkan pemakaian hasil tersimpan yang tidak cocok. Jika bobot model dasar tidak dapat diakses untuk pemeriksaan hash, paragraf diproses ulang saat dilanjutkan.

## Mendaftarkan hasil pelatihan kelak

Tahap ini hanya berlaku jika model hasil pelatihan sudah tersedia. Untuk versi pertama, gunakan bobot GGUF hasil ekspor dengan adapter yang sudah digabungkan ke model dasar yang sesuai. Daftarkan alias tersendiri pada preset router dan gunakan alias yang sama saat menjalankan Recast. Pertahankan alias model dasar untuk pembanding.

Di luar checkout, buat berkas JSON dengan nama alias sebagai kunci. Ganti nilai contoh dengan versi pelatihan yang dapat ditelusuri ke catatan eksperimen dan 64 digit heksadesimal SHA-256 dari berkas GGUF final.

```json
{
  "kandidat-lokal": {
    "training_version": "versi-eksperimen",
    "weights_sha256": "ganti-dengan-sha256-bobot-final"
  }
}
```

Atur variabel lingkungan `RECAST_TRAINING_MANIFEST` ke lokasi berkas tersebut sebelum menjalankan aplikasi atau CLI. Nama alias yang diawali kata Recast tidak otomatis menjadi bukti pelatihan. Saat memproses kandidat, program memeriksa SHA-256 berkas pada preset dan kecocokan alias yang dikembalikan router. Laporan mencatat `model`, `model_role`, `training_version`, `weights_sha256`, dan hash instruksi. Kecocokan berkas serta alias tidak membuktikan riwayat pelatihan maupun isi memori router. Catatan eksperimen dan pengujian pembanding tetap diperlukan.

## Uji tanpa bobot nyata

```sh
python3 -B -m unittest tests.test_medical tests.test_medical_review tests.test_medical_web tests.test_indonesian_pairs tests.test_equivalence
```

Tes memakai naskah fiktif dan jawaban tiruan. Pengujian format membandingkan pesan pelatihan dengan pesan yang dikirim ke templat, permintaan tokenisasi dan permintaan penyelesaian. Hasilnya belum mengukur perilaku tokenizer atau kualitas keluaran model nyata.
