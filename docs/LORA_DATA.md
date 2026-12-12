# Menyiapkan data latihan LoRA

Tahap ini **hanya menyiapkan data**. Pelatihan adapter LoRA adalah tahap berikutnya.

## Gagasannya

Model belajar satu tugas: mengubah paragraf yang terdengar buatan AI kembali menjadi tulisan manusia.
Karena itu setiap contoh latihan berupa pasangan:

- **Masukan:** versi AI dari sebuah paragraf (dibuat oleh model lokal di Colab).
- **Jawaban:** paragraf asli seperti yang ditulis manusia.

Semua tulisan, milik Anda dan teman, digabung menjadi **satu korpus tanpa nama penulis**, dan dilatih menjadi **satu adapter**.
Tujuannya tulisan yang terdengar manusiawi, bukan meniru satu orang tertentu.

## Cara menjalankan

Paling mudah lewat `notebooks/lora_siapkan_data.ipynb` di Colab. Langkah yang sama lewat baris perintah:

```bash
python tools/lora_data.py split /path/ke/korpus --out /path/ke/lora_data   # tanpa GPU
python tools/lora_data.py paraphrase /path/ke/lora_data --model recast-default   # butuh router model berjalan
python tools/lora_data.py build /path/ke/lora_data
python tools/lora_data.py sample /path/ke/lora_data --count 20
```

| Langkah | Yang dikerjakan | File hasil |
|---|---|---|
| `split` | Memecah tulisan menjadi paragraf 30–220 kata, membuang daftar pustaka dan duplikat, menyisihkan sekitar 12% dokumen untuk ujian | `paragraphs.jsonl`, `split-report.json` |
| `paraphrase` | Membuat versi AI dengan empat gaya bergantian. Bisa dilanjutkan bila terputus | `ai.jsonl` |
| `build` | Membuang pasangan rusak, lalu menulis data latihan dan data ujian | `train.jsonl`, `kunci.jsonl`, `build-report.json` |
| `sample` | Menampilkan pasangan acak untuk diperiksa | (layar) |

Pasangan dibuang bila angka atau sitasi hilang, panjangnya berubah lebih dari sekitar 0,6–1,8 kali, atau versi AI hampir sama dengan aslinya.

Pemisahan ujian dilakukan **per dokumen**, bukan per paragraf, supaya tidak ada dokumen ujian yang ikut dilatih.
`kunci.jsonl` memakai format yang sama dengan `tools/answer_key.py`, sehingga hasil adapter nanti bisa dinilai dengan `answer_key.py score`.

## Berapa banyak tulisan?

- Di bawah 20.000 kata: adapter kemungkinan belum lebih baik dari profil gaya Recast biasa.
- 30.000–150.000 kata: cukup untuk adapter pertama.

## Privasi

- File hasil tidak menyimpan nama file, hanya kode acak per dokumen.
- Teks tetap di Drive dan Colab akun yang menjalankan notebook. Versi AI dibuat oleh model lokal, bukan layanan AI luar.
- Jangan unggah adapter atau data latihan ke tempat umum: keduanya berasal dari tulisan teman yang dipinjamkan.
