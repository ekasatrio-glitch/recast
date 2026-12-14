# Recast untuk Bahasa Indonesia

Recast dikembangkan sebagai AI yang menulis ulang draf dengan menerapkan pola penulisan yang dipelajari dari korpus tulisan asli para penulis. Fokus awalnya adalah naskah akademik kedokteran berbahasa Indonesia.

Dalam penulisan ulang, Recast perlu menjaga ketepatan dan konsistensi terminologi medis, menyusun kalimat akademis yang jelas dan efektif, menjaga kesinambungan antarparagraf, serta menggunakan bahasa ilmiah yang alami. Makna klinis dan statistik, angka, dan hubungan sitasi dengan klaimnya harus tetap utuh.

**Mode utama.** [Naskah medis](MEDICAL.md) menerima draf tanpa contoh gaya. Di web, isi bagian naskah dan glosarium bila diperlukan, lalu pilih **Tulis ulang naskah**. Perintah paling sederhana dari CLI adalah `python3 -m recast rewrite --source naskah.txt --output hasil.txt`. Mode ini juga mendukung [persiapan pasangan latih](LORA_DATA.md) dengan format pesan yang sama. Pelatihan dan pengujian model hasil pelatihan masih perlu dilakukan.

Penggunaan AI tetap perlu diungkapkan bila aturan kampus atau jurnal memintanya. Recast mengubah gaya, bukan asal-usul tulisan.

## Pilihan lain dengan referensi gaya

| Bagian | File | Gunanya |
| --- | --- | --- |
| Rujukan dari banyak file | `recast/documents.py` (`build_corpus`), `recast/cli.py` | `--reference` boleh berupa folder atau beberapa file. Contoh gaya diambil dari setiap dokumen, judul dan daftar pustaka dilewati. |
| Model berbahasa Indonesia | `config/models-colab.ini`, `config/colab-models.json` | Empat model GGUF untuk satu GPU L4: SEA-LION v3 (Llama 3.1 8B, bawaan), SEA-LION v4 (Apertus 8B dan Gemma 3 27B), Sahabat-AI v1 (Llama 3 8B, versi GGUF komunitas). |
| Mode Bahasa Indonesia | `recast/prompts/id/`, `--language id` | Prompt analisis gaya, penulisan ulang, dan verifikasi dalam bahasa Indonesia; pemeriksaan kata ragu (mungkin, diduga, cenderung) dan negasi (tidak, bukan, belum). |
| Daftar frasa khas AI | `recast/prompts/id/ai_phrases.txt` | Frasa seperti "memainkan peran penting" diminta untuk dihindari; yang masih tersisa ditandai sebagai peringatan. Silakan edit daftarnya. |
| Uji kunci jawaban | `tools/answer_key.py`, `recast/evaluation.py` | Mengukur apakah hasil Recast lebih mirip tulisan asli Anda dibanding versi AI-nya. |
| Colab | `notebooks/recast_colab.ipynb`, `notebooks/recast_p2_40.ipynb`, `tools/colab_bundle.py` | [Uji satu paragraf, audit makna pada 40 kasus dan 12 kasus tambahan](COLAB_P2.md) dengan SEA-LION tanpa memasang Drive di VM. |

## Cara pakai singkat (CLI)

```sh
# Gabungkan dan cek rujukan gaya (tanpa model)
python -X utf8 -m recast corpus gaya_saya/ --output gaya-gabungan.txt

# Tulis ulang naskah dalam gaya Anda
python -X utf8 -m recast rewrite --source naskah/bab1.md --reference gaya_saya/ \
    --language id --model recast-default --output hasil/bab1-recast.md
```

Untuk uji medis di Colab, buat [notebook mandiri](COLAB_P2.md) dari checkout yang sudah ditinjau.

## Uji kunci jawaban

Gunakan contoh fiktif untuk pengembangan. Simpan data privat di lingkungan yang diizinkan dan pisahkan data uji akhir dari contoh pengembangan.

1. Pisahkan beberapa tulisan lama Anda ke folder `uji_asli/`. Jangan masukkan file ini ke `gaya_saya/`.
2. `python tools/answer_key.py split uji_asli/ --out uji/kunci.jsonl --count 30`
3. Buat draf dengan model lokal melalui `python tools/answer_key.py paraphrase uji/kunci.jsonl --model recast-default`. Untuk draf berpasangan yang sudah ada, gunakan `python tools/answer_key.py import-ai uji/kunci.jsonl uji/ai.txt` dan pastikan urutan paragraf sama.
4. `python tools/answer_key.py source uji/kunci.jsonl --out uji/ai-source.txt`
5. Jalankan Recast pada `uji/ai-source.txt` (lihat di atas), misalnya ke `uji/recast.txt`.
6. `python tools/answer_key.py score uji/kunci.jsonl uji/recast.txt --out uji/hasil.json`

Cara membaca hasil:

- **Jarak gaya** (makin kecil makin mirip): gabungan selisih panjang kalimat, variasi panjang kalimat, panjang kata, koma per kalimat, dan profil kata fungsi (yang, dan, di, ini, namun, ...).
- **Kemiripan kata fungsi** (makin besar makin mirip): kata-kata kecil yang dipakai tanpa sadar adalah "sidik jari" penulis.
- **chrF** (0–100): kemiripan susunan huruf dan kata dengan tulisan asli.
- **Frasa khas AI**: jumlah frasa dari daftar yang masih muncul.
- **Paragraf yang kehilangan angka/sitasi**: harus 0. Bila tidak, periksa `hasil.json`.

Periksa juga tambahan angka dan sitasi. Laporan membandingkan tiga pasangan teks dalam `content_checks`, yaitu draf dengan acuan, hasil dengan draf, serta hasil dengan acuan. Nilai `closer_to_author` hanya menyatakan perubahan jarak gaya. Jika isi salah satu pasangan diragukan, `eligible_style_gain` bernilai `false` dan CLI menahan penilaian. Telaah manusia tetap diperlukan.

## Hal yang belum diuji

Semua tes otomatis berjalan tanpa GPU dengan model tiruan. Kualitas gaya dari tiap model, kecepatan di L4, dan proses build llama.cpp di Colab belum dicoba dengan model sungguhan.
