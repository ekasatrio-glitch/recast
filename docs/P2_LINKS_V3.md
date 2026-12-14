# Recast P2 | Protokol uji bukti lintas kalimat dan pengulangan

15 Desember 2026 WIB. Diagnosis pengembangan setelah H dibuka. Tetap tanpa persetujuan otomatis, pelatihan, korpus pribadi atau perubahan pada pemeriksa 13 dan hasil terdahulu.

## Panel dan ukuran

1. [Panel fiktif baru](../tests/fixtures/p2_cross36.jsonl) berisi 36 teks yang sama untuk SEA-LION 8B dan 27B. Keduanya menggunakan prompt dan skema yang sama. Acuan dan kelas disimpan di Mac. Ada 12 kasus yang memerlukan dua kalimat berdekatan, enam yang memerlukan kalimat pertama dan ketiga dengan satu pengalih, sepuluh yang harus dipisahkan dan delapan dengan rujukan ambigu. Acuan ini buatan pengembang dan belum mendapat telaah manusia.
2. Pada 18 kasus lintas kalimat, ukur tiga tingkat. `target_link` berarti set ID target persis muncul pada setidaknya satu fakta. `target_fact` juga mensyaratkan bukti valid serta isi sembilan kolom target sesuai acuan setelah normalisasi. `exact_facts` menuntut semua fakta tepat, termasuk pengalih, beserta ID masing-masing tanpa tambahan. Ukur juga `exact_sources` untuk seluruh daftar ID tanpa memeriksa isi fakta. Pergantian urutan fakta diperbolehkan. Pencocokan isi konservatif dapat menahan padanan bahasa yang sah.
3. Untuk fakta mandiri, tuntut daftar fakta dan sumber tepat, catat penggabungan keliru. Untuk rujukan ambigu, hanya respons sah dengan `ragu` dan nol fakta yang benar. Kegagalan pemrosesan tetap masuk penyebut.
4. Uji pengulangan khusus 8B pada 120 teks H ringan dan luas yang sama persis seperti v2. Hitung teks dengan baris identik, salinan berlebih, pengulangan sesudah normalisasi, label, teks yang lolos pemeriksaan bukti, B cocok dan C cocok. Bandingkan dengan hasil asli v2 dan pemutaran ulang respons lama memakai pengaman baru. Laporkan jumlah pengulangan sebelum pemeriksaan agar penahanan tidak tampak sebagai perbaikan generasi. Peningkatan jumlah jawaban ragu atau tidak sah harus dilaporkan. Sasaran pemeriksa adalah nol teks berduplikat lolos. Tidak ada penghapusan atau penggabungan otomatis.
5. Hasil panel 36 dan regresi 120 dilaporkan terpisah. Tidak ada inferensi ulang H bebas atau pengukuran baru kelulusan P2.

## Implementasi dan pelaksanaan

[Ekstraktor](../tools/p2_extraction_v3.py) meminta model memilih status dan jumlah fakta terlebih dahulu. Setiap cabang skema mengikat jumlah itu ke panjang daftar. Penggunaannya mengikuti [konversi JSON Schema pada revisi llama.cpp yang dikunci](https://github.com/ggml-org/llama.cpp/blob/88405c1afe4557e6e90e078650d94d61a3a568aa/common/json-schema-to-grammar.cpp#L893-L949). Satu kolom bukti memuat gabungan ID terurut, termasuk pilihan nonberdekatan. Pemeriksa lokal memvalidasi cabang terpilih, ID, keterkaitan bukti v2, dan pengulangan pada seluruh daftar dengan kunci semantik serta ID sumber. Ia menahan seluruh teks jika terjadi pengulangan. Kejadian dengan waktu, jumlah, arah, pelaku atau bukti berbeda dipertahankan terpisah.

Kontrol lokal mendahului GPU. Uji semua jawaban acuan, variasi salah, rujukan berlebih, pengulangan tidak berurutan, status ragu, skema, salinan terputus dan pemulihan. Pastikan 17 teks duplikat lama tertahan, sedangkan seluruh 6 kecocokan B lama tetap ada.

Pakai satu L4 untuk 156 teks 8B dan 36 teks 27B bergantian. Semua lapisan di GPU, empat slot, suhu 0, seed 42, konteks 4.096, maksimal 1.536 token, satu panggilan per teks per model. Tidak ada batas durasi total selama proses maju. Pengaman macet 20 menit, batas jaringan per permintaan dan pencadangan bertahap tetap berlaku. Tiga unit adalah cadangan awal. Periksa sidik hasil dan log sebelum pelepasan. Identitas peluncuran dan salinan lokal diverifikasi lagi sebelum penilaian. Peluncuran dan pengambilan ulang dipisahkan. Tag lokal `recast-p2-links-v3` mengunci percobaan.

Gunakan `python3 -B -m tools.p2_v3_experiment control` dari repo untuk memeriksa acuan tanpa GPU. Sesudah pengujian, gunakan `python3 -B -m tools.p2_v3_experiment report` untuk mengulang verifikasi dan penilaian tanpa inferensi.
