---
title: KOPMER Coffee KNN Menu Recommender
emoji: ☕
colorFrom: blue
colorTo: indigo
sdk: gradio
sdk_version: 5.29.0
app_file: app.py
pinned: false
license: mit
---

# ☕ KOPMER Coffee — KNN Menu Recommender

Sistem rekomendasi menu minuman **KOPMER Coffee** menggunakan algoritma **K-Nearest Neighbors (KNN)**.

## 📁 File dalam Repository

```
├── app.py                                          ← Aplikasi utama
├── requirements.txt                                ← Dependencies
├── Dataset_Menu_dan_Bahan_Coffe_shop_kopmer.csv   ← Data menu & bahan
└── dataset_bahan_baku_3_bulan.xlsx                ← Stok 3 bulan
```

> `app.py` membaca kedua file dataset langsung dari repository (tidak hardcode).

## 🤖 Cara Kerja KNN

| Langkah | Keterangan |
|---------|-----------|
| Feature | Vektor 13 dimensi (kebutuhan bahan per menu) |
| Query | Rasio stok tersedia vs rata-rata kebutuhan |
| Normalisasi | MinMaxScaler agar semua bahan setara |
| Metric | Euclidean distance |
| Score | `0.4 × KNN_Similarity + 0.6 × Porsi_Norm` |

## 🚀 Tab Aplikasi

| Tab | Fitur |
|-----|-------|
| 🏠 Rekomendasi KNN | Ranking menu dengan KNN score per bulan |
| 📋 Detail Menu | Detail bahan + KNN dist/similarity per menu |
| 🔬 Analisis KNN | Heatmap stok & scatter KNN score vs porsi |
| 📦 Stok Bahan Baku | Grafik & tabel stok dataset asli |
| 🧪 Simulasi Custom | Input stok custom per bulan, disimpan terpisah |
| ℹ️ Tentang | Dokumentasi KNN & dataset |

## 📦 Deploy ke Hugging Face

Upload semua 5 file ke HF Space (SDK: Gradio). Space otomatis build.
