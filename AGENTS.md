# Aturan kerja Recast

## Kuota internet dan model

- Gunakan Google Colab terlebih dahulu untuk mencoba, membandingkan, dan memvalidasi model. Jalankan pengunduhan bobot dan inferensi pada VM Colab. Untuk tugas L4, periksa saldo dan jenis GPU sebelum memuat bobot, ambil hasil beserta log, verifikasi sidiknya, lalu lepaskan sesi.
- Jangan mengunduh model apa pun ke Mac sebelum pengguna menetapkan model tersebut sebagai pilihan final. Aturan ini juga berlaku untuk model penulis kasus fiktif, pemeriksa, model eksperimen, variasi kuantisasi, adapter dan unduhan otomatis ke cache. Model yang dipakai dalam eksperimen belum tentu menjadi pilihan final.
- Jika akses Colab terhambat, laporkan kendalanya dan lanjutkan pekerjaan luring yang dapat dilakukan dengan artefak yang sudah tersedia. Jangan menggantikan Colab dengan mengunduh model ke Mac.
- Untuk menghemat kuota, simpan di Mac hanya kode dan hasil yang diperlukan untuk peninjauan dan reproduksi. Gunakan CLI Colab tanpa kontrol browser sesuai arahan pengguna.

## Batas data

Gunakan data fiktif untuk pengujian di Colab. Jaga korpus pribadi dan uji akhir tetap tertutup. Jangan memulai pelatihan korpus pribadi sebelum target P2, validasi, dan izin penggunaan data terpenuhi.

## Jika permintaan GPU gagal

- Periksa `colab status`, sesi aktif dan saldo sebelum meminta GPU. Lepaskan sesi Recast yang sudah selesai. Jangan menghentikan sesi asing atau pekerjaan pengguna yang masih aktif.
- Nonaktifkan percobaan ulang bawaan dengan `COLAB_CLI_ASSIGN_RETRIES=0`. Jika permintaan L4 mendapat HTTP 503, tunggu sedikitnya 60 detik dan coba maksimal satu kali lagi. Beri jeda 3–5 menit bila layanan sedang padat.
- Jika percobaan kedua masih 503, gunakan T4 otomatis hanya bila seluruh tahap itu muat di VRAM yang tersedia dan sesuai protokol. Jika tidak muat, hentikan tahap tersebut dan laporkan. Jangan beralih ke GPU yang lebih mahal tanpa persetujuan. Catat GPU yang benar-benar didapat.
- Jika kuota habis atau autentikasi ditolak, hentikan jalur itu dan beri tahu pengguna. Jangan mengulang permintaan atau mengalihkan pengunduhan model ke Mac.
