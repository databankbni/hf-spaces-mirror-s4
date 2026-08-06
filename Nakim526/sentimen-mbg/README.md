---
title: Analisis Sentimen MBG
emoji: 🍽️
colorFrom: green
colorTo: blue
sdk: gradio
sdk_version: 6.19.0
python_version: "3.10"
app_file: app.py
pinned: false
---

# Analisis Sentimen MBG — Panduan Deploy ke Hugging Face Spaces

Demo web untuk model LSTM sentimen MBG, bisa diakses publik lewat browser
oleh siapa saja (tidak perlu install apapun) — kamu buka semuanya lewat
**browser biasa** (Chrome/Edge/dsb), tidak perlu install software tambahan.

## Langkah-langkah

### 1. Buat akun Hugging Face (kalau belum punya)
1. Buka browser, kunjungi **https://huggingface.co**
2. Klik **Sign Up** (pojok kanan atas), daftar pakai email (gratis)
3. Verifikasi email kamu

### 2. Buat Space baru
1. Setelah login, klik foto profil (pojok kanan atas) → **New Space**
   (atau langsung buka **https://huggingface.co/new-space**)
2. Isi form:
   - **Space name**: bebas, misal `sentimen-mbg`
   - **License**: boleh dikosongkan/default
   - **Select the Space SDK**: pilih **Gradio**
   - **Space hardware**: pilih **CPU basic · Free**
   - **Visibility**: pilih **Public** (supaya teman-teman bisa akses linknya)
3. Klik **Create Space**

Setelah dibuat, kamu akan diarahkan ke halaman Space kosong — di situlah nanti file-file diupload.

### 3. Export model dari Colab
Notebook kamu sudah saya lengkapi dengan cell ekspor di bagian paling bawah
(file `Analisis_Sentimen_Twitter_mengenai_MBG_lengkap.ipynb`). Tinggal:
1. Buka notebook itu di Google Colab
2. **Run semua cell dari atas sampai bawah** (Runtime → Run all), termasuk cell training (butuh waktu untuk training ulang)
3. Cell paling bawah akan otomatis mendownload 3 file ke laptop kamu:
   - `model_sentimen_mbg.keras`
   - `tokenizer.pickle`
   - `config.json`

Kalau muncul pop-up "izinkan multiple download" di browser saat `files.download()` dipanggil 3x, klik **Allow/Izinkan**.

### 5. Upload semua file ke Space
Di halaman Space kamu (masih di browser yang sama), klik tab **Files** → tombol **Add file** → **Upload files**, lalu upload 6 file berikut sekaligus (drag & drop atau pilih dari folder):
- `app.py` (dari saya)
- `requirements.txt` (dari saya)
- `README.md` (file ini, dari saya)
- `model_sentimen_mbg.weights.h5` (hasil download dari Colab)
- `tokenizer.pickle` (hasil download dari Colab)
- `config.json` (hasil download dari Colab)

Setelah semua terpilih, klik **Commit changes to main** di bagian bawah halaman upload.

**Kalau kamu sebelumnya sudah upload `model_sentimen_mbg.keras` (versi lama)**, hapus file itu dulu dari tab Files (klik file → ikon tempat sampah) supaya tidak membingungkan, lalu upload `model_sentimen_mbg.weights.h5` yang baru.

**Alternatif pakai Git** (kalau lebih familiar dengan git):
```bash
git clone https://huggingface.co/spaces/<username>/sentimen-mbg
cd sentimen-mbg
# copy semua file (app.py, requirements.txt, model_sentimen_mbg.keras, tokenizer.pickle, config.json) ke folder ini
git add .
git commit -m "initial commit"
git push
```

### 6. Tunggu build selesai
Space akan otomatis build (proses install dependencies + jalankan `app.py`), biasanya 2–5 menit.
Statusnya bisa dilihat di tab **App** (ada indikator "Building" → "Running"), atau tab **Logs** untuk detail prosesnya.

### 7. Bagikan link ke teman-teman
URL publiknya berbentuk:
```
https://huggingface.co/spaces/<username>/sentimen-mbg
```
Tinggal share link ini — teman-teman bisa langsung buka di browser HP/laptop dan coba analisis sentimen, tanpa install apapun.

## Catatan penting
- **File model jangan lebih dari ~500MB** (batas gratis Hugging Face Spaces). LSTM sentimen biasanya jauh di bawah itu, harusnya aman.
- Kalau Space "Sleeping" karena tidak dipakai lama, otomatis bangun lagi saat ada yang buka link (agak lambat di request pertama, ini normal untuk tier gratis).
- Kalau error saat build, cek tab **Logs** — biasanya karena `max_len` di `config.json` tidak cocok dengan model, atau versi TensorFlow.

## Troubleshooting

| Masalah | Solusi |
|---|---|
| Build gagal, error `ModuleNotFoundError` | Cek `requirements.txt` sudah terupload dan sesuai |
| Build gagal: `Could not find a version that satisfies the requirement tensorflow==2.16.1` | Space memakai Python versi terlalu baru (3.13) yang belum ada build TF 2.16.1. Pastikan `README.md` punya baris `python_version: "3.10"` di bagian metadata paling atas (sudah termasuk di file ini) |
| Runtime error: `ImportError: cannot import name 'HfFolder' from 'huggingface_hub'` | Bentrok versi Gradio lama dengan `huggingface_hub` baru. Sudah diatasi dengan menaikkan `sdk_version` ke `6.19.0` di `README.md` — pastikan tidak ada baris `gradio` atau `huggingface_hub` lagi di `requirements.txt` |
| Runtime error: `TypeError: unhashable type: 'dict'` (di `jinja2`/`gradio/routes.py`) atau `ValueError: When localhost is not accessible...` | Bug dari versi Gradio lama (`4.44.1`) yang tidak kompatibel dengan komponen server terbaru. Sudah diperbaiki dengan menaikkan `sdk_version` ke `6.19.0` |
| Runtime error: `... could not be deserialized properly` / `Unrecognized keyword arguments passed to Embedding: {'quantization_config'...}` | Versi Keras di Colab (saat save) beda dengan versi Keras di server (saat load). Solusinya: notebook sekarang menyimpan **bobot saja** (`model.save_weights(...)`), dan `app.py` membangun ulang arsitektur modelnya lewat kode sebelum load bobot — ini menghindari masalah kompatibilitas format `.keras`. Pastikan file yang diupload adalah `model_sentimen_mbg.weights.h5` (bukan `.keras`) |
| Space stuck di "Building" lama | Model terlalu besar / koneksi upload lambat, tunggu atau cek Logs |
| Prediksi hasilnya aneh/selalu sama | `max_len` atau urutan `labels` di `config.json` tidak sesuai training |
| Space sleep dan lambat pas dibuka | Normal untuk free tier, tunggu ~30 detik saat request pertama |
