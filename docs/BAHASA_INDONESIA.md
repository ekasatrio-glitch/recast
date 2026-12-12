# Recast untuk Bahasa Indonesia

Tujuan fork ini: mengubah tulisan yang dibantu AI agar kembali terdengar seperti tulisan Anda sendiri, dengan rujukan gaya dari tulisan lama Anda (tugas kuliah, artikel, tesis) yang dibuat sebelum memakai AI. Fakta, angka, dan sitasi tetap dari naskah; yang berubah hanya gaya.

Penggunaan AI tetap perlu diungkapkan bila aturan kampus atau jurnal memintanya. Recast mengubah gaya, bukan asal-usul tulisan.

## Apa yang ditambahkan

| Bagian | File | Gunanya |
| --- | --- | --- |
| Rujukan dari banyak file | `recast/documents.py` (`build_corpus`), `recast/cli.py` | `--reference` boleh berupa folder atau beberapa file. Contoh gaya diambil dari setiap dokumen, judul dan daftar pustaka dilewati. |
| Model berbahasa Indonesia | `config/models-colab.ini`, `config/colab-models.json` | Empat model GGUF untuk satu GPU L4: SEA-LION v3 (Llama 3.1 8B, bawaan), SEA-LION v4 (Apertus 8B dan Gemma 3 27B), Sahabat-AI v1 (Llama 3 8B, versi GGUF komunitas). |
| Mode Bahasa Indonesia | `recast/prompts/id/`, `--language id` | Prompt analisis gaya, penulisan ulang, dan verifikasi dalam bahasa Indonesia; pemeriksaan kata ragu (mungkin, diduga, cenderung) dan negasi (tidak, bukan, belum). |
| Daftar frasa khas AI | `recast/prompts/id/ai_phrases.txt` | Frasa seperti "memainkan peran penting" diminta untuk dihindari; yang masih tersisa ditandai sebagai peringatan. Silakan edit daftarnya. |
| Uji kunci jawaban | `tools/answer_key.py`, `recast/evaluation.py` | Mengukur apakah hasil Recast lebih mirip tulisan asli Anda dibanding versi AI-nya. |
| Colab | `notebooks/recast_colab.ipynb`, `tools/colab_setup.py` | Menjalankan semuanya di GPU Colab; model dan pekerjaan disimpan di Google Drive. |

## Cara pakai singkat (CLI)

```sh
# Gabungkan dan cek rujukan gaya (tanpa model)
python -X utf8 -m recast corpus gaya_saya/ --output gaya-gabungan.txt

# Tulis ulang naskah dalam gaya Anda
python -X utf8 -m recast rewrite --source naskah/bab1.md --reference gaya_saya/ \
    --language id --model recast-default --output hasil/bab1-recast.md
```

Di Colab, buka `notebooks/recast_colab.ipynb` dan jalankan sel dari atas ke bawah.

## Uji kunci jawaban

1. Pisahkan beberapa tulisan lama Anda ke folder `uji_asli/`. Jangan masukkan file ini ke `gaya_saya/`.
2. `python tools/answer_key.py split uji_asli/ --out uji/kunci.jsonl --count 30`
3. Buat versi AI, pilih salah satu:
   - Model lokal: `python tools/answer_key.py paraphrase uji/kunci.jsonl --model recast-default`
   - Chatbot (lebih realistis): `python tools/answer_key.py export uji/kunci.jsonl --out uji/asli.txt`, tempel isinya ke ChatGPT/Gemini/Claude dengan permintaan "rapikan tulisan ini, satu baris kosong antarparagraf", simpan jawaban sebagai `uji/ai.txt`, lalu `python tools/answer_key.py import-ai uji/kunci.jsonl uji/ai.txt`.
4. `python tools/answer_key.py source uji/kunci.jsonl --out uji/ai-source.txt`
5. Jalankan Recast pada `uji/ai-source.txt` (lihat di atas), misalnya ke `uji/recast.txt`.
6. `python tools/answer_key.py score uji/kunci.jsonl uji/recast.txt --out uji/hasil.json`

Cara membaca hasil:

- **Jarak gaya** (makin kecil makin mirip): gabungan selisih panjang kalimat, variasi panjang kalimat, panjang kata, koma per kalimat, dan profil kata fungsi (yang, dan, di, ini, namun, ...).
- **Kemiripan kata fungsi** (makin besar makin mirip): kata-kata kecil yang dipakai tanpa sadar adalah "sidik jari" penulis.
- **chrF** (0–100): kemiripan susunan huruf dan kata dengan tulisan asli.
- **Frasa khas AI**: jumlah frasa dari daftar yang masih muncul.
- **Paragraf yang kehilangan angka/sitasi**: harus 0. Bila tidak, periksa `hasil.json`.

Angka-angka ini adalah petunjuk, bukan bukti. Tetap baca hasilnya sendiri.

## Hal yang belum diuji

Semua tes otomatis berjalan tanpa GPU dengan model tiruan. Kualitas gaya dari tiap model, kecepatan di L4, dan proses build llama.cpp di Colab belum dicoba dengan model sungguhan.
