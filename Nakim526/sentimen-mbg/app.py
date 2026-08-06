"""
Demo web analisis sentimen MBG menggunakan Gradio, untuk di-deploy
di Hugging Face Spaces.

Model ini BINER (2 kelas: negatif/netral vs positif) dengan output sigmoid
(1 angka probabilitas), sesuai notebook training aslinya.

PENTING: Untuk menghindari masalah kompatibilitas versi Keras antara Colab
dan server, kita tidak memuat model penuh (.keras). Sebagai gantinya,
arsitektur model dibangun ulang PERSIS SAMA seperti di notebook training
(lihat Cell "Arsitektur untuk Klasifikasi 2 Kelas"), lalu hanya bobotnya
(weights) yang dimuat.

File yang harus ada di folder yang sama:
- model_sentimen_mbg.weights.h5
- tokenizer.pickle
- config.json
"""

import json
import pickle

import gradio as gr
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import Embedding, Bidirectional, LSTM, Dense, Dropout
from tensorflow.keras.preprocessing.sequence import pad_sequences

# ------------------ Load config & tokenizer ------------------
with open("config.json", "r") as f:
    config = json.load(f)

with open("tokenizer.pickle", "rb") as f:
    tokenizer = pickle.load(f)

LABELS = config["labels"]          # ["negatif", "positif"]
MAX_LEN = config["max_len"]        # 200
VOCAB_SIZE = 10000                 # harus sama dengan vocab_size di notebook training
EMBEDDING_DIM = 128                # harus sama dengan embedding_dim di notebook training

# ------------------ Bangun ulang arsitektur model (PERSIS sama dengan notebook training) ------------------
model = Sequential([
    Embedding(input_dim=VOCAB_SIZE, output_dim=EMBEDDING_DIM),
    Bidirectional(LSTM(64, return_sequences=False, dropout=0.5)),
    Dense(32, activation="relu"),
    Dropout(0.5),
    Dense(1, activation="sigmoid"),
])
model.build(input_shape=(None, MAX_LEN))
model.load_weights("model_sentimen_mbg.weights.h5")

print("Model berhasil dibangun ulang dan bobot berhasil dimuat.")


def predict_sentiment(text: str):
    if not text or not text.strip():
        return "Masukkan teks terlebih dahulu.", {}

    # Catatan: TIDAK ada cleaning tambahan di sini, karena saat training
    # teks juga langsung dimasukkan apa adanya ke tokenizer.fit_on_texts().
    # Keras Tokenizer otomatis melakukan lowercase + membuang tanda baca.
    sequence = tokenizer.texts_to_sequences([text])
    padded = pad_sequences(sequence, maxlen=MAX_LEN, padding="post", truncating="post")

    prob_positif = float(model.predict(padded, verbose=0)[0][0])
    prob_negatif = 1.0 - prob_positif

    if prob_positif > 0.5:
        label = "positif"
        confidence = prob_positif
    else:
        label = "negatif"
        confidence = prob_negatif

    result_text = f"Sentimen: **{label.upper()}** (keyakinan {confidence*100:.1f}%)"
    scores = {"negatif": prob_negatif, "positif": prob_positif}
    return result_text, scores


with gr.Blocks(title="Analisis Sentimen MBG") as demo:
    gr.Markdown(
        """
        # 🍽️ Analisis Sentimen MBG (Makan Bergizi Gratis)
        Masukkan teks atau tweet tentang program MBG untuk dianalisis sentimennya
        menggunakan model LSTM (Bidirectional LSTM, klasifikasi biner).
        """
    )

    with gr.Row():
        with gr.Column():
            text_input = gr.Textbox(
                label="Teks / Tweet",
                placeholder="Contoh: Program MBG di sekolah saya sangat membantu...",
                lines=4,
            )
            submit_btn = gr.Button("Analisis Sentimen", variant="primary")

        with gr.Column():
            result_label = gr.Markdown()
            result_scores = gr.Label(label="Skor")

    submit_btn.click(
        fn=predict_sentiment,
        inputs=text_input,
        outputs=[result_label, result_scores],
    )

    gr.Examples(
        examples=[
            "Program MBG sangat membantu anak-anak sekolah yang kurang mampu",
            "MBG di daerah saya banyak makanan yang tidak layak dan basi",
            "Alhamdulillah anak saya senang sekali dapat makan gratis di sekolah",
        ],
        inputs=text_input,
    )

if __name__ == "__main__":
    demo.launch()
