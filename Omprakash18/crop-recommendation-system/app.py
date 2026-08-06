import gradio as gr
import joblib
import pandas as pd
import numpy as np

model = joblib.load("crop_model.pkl")
scaler = joblib.load("scaler.pkl")
le = joblib.load("label_encoder.pkl")

FEATURES = ["N", "P", "K", "temperature", "humidity", "ph", "rainfall"]


def recommend_crop(N, P, K, temperature, humidity, ph, rainfall):
    row = pd.DataFrame([[N, P, K, temperature, humidity, ph, rainfall]], columns=FEATURES)
    row_scaled = scaler.transform(row)

    pred_idx = model.predict(row_scaled)[0]
    crop = le.inverse_transform([pred_idx])[0]

    probs = model.predict_proba(row_scaled)[0]
    top3_idx = np.argsort(probs)[::-1][:3]
    top3_text = "\n".join(
        f"{le.inverse_transform([i])[0]} — {round(probs[i]*100, 2)}%" for i in top3_idx
    )

    result = f"### 🌾 Recommended Crop: **{crop.upper()}**\n\n**Top 3 matches:**\n\n{top3_text}"
    return result


demo = gr.Interface(
    fn=recommend_crop,
    inputs=[
        gr.Number(label="Nitrogen (N)", value=90),
        gr.Number(label="Phosphorus (P)", value=42),
        gr.Number(label="Potassium (K)", value=43),
        gr.Number(label="Temperature (°C)", value=20.9),
        gr.Number(label="Humidity (%)", value=82.0),
        gr.Number(label="Soil pH", value=6.5),
        gr.Number(label="Rainfall (mm)", value=202.9),
    ],
    outputs=gr.Markdown(label="Recommendation"),
    title="🌾 Crop Recommendation System",
    description=(
        "Enter your soil nutrients (N, P, K) and local weather conditions "
        "to get an instant AI-powered crop recommendation. "
        "Model: Random Forest Classifier, 99.5% test accuracy on 22 crop classes."
    ),
    examples=[
        [90, 42, 43, 20.9, 82.0, 6.5, 202.9],
        [71, 54, 16, 22.6, 63.7, 5.7, 87.8],
        [20, 67, 20, 17.0, 16.9, 7.5, 88.6],
    ],
)

if __name__ == "__main__":
    demo.launch()