"""
Real-Time Crop Prediction Script
----------------------------------
Run this after train_model.py has created crop_model.pkl, scaler.pkl,
and label_encoder.pkl. Enter soil/weather readings and instantly get
a recommended crop.

Usage (interactive):
    python predict.py

Usage (single-line, e.g. from a sensor/IoT feed or web form):
    python predict.py --N 90 --P 42 --K 43 --temperature 20.8 --humidity 82 --ph 6.5 --rainfall 202.9
"""

import argparse
import joblib
import numpy as np
import pandas as pd

FEATURES = ["N", "P", "K", "temperature", "humidity", "ph", "rainfall"]


def load_artifacts():
    model = joblib.load("crop_model.pkl")
    scaler = joblib.load("scaler.pkl")
    le = joblib.load("label_encoder.pkl")
    return model, scaler, le


def recommend_crop(model, scaler, le, values: dict):
    """values: dict with keys N, P, K, temperature, humidity, ph, rainfall"""
    row = pd.DataFrame([[values[f] for f in FEATURES]], columns=FEATURES)
    row_scaled = scaler.transform(row)

    pred_idx = model.predict(row_scaled)[0]
    pred_crop = le.inverse_transform([pred_idx])[0]

    # top-3 most likely crops with confidence, useful for real farmers
    # who may want alternatives (e.g. crop rotation, market price changes)
    probs = model.predict_proba(row_scaled)[0]
    top3_idx = np.argsort(probs)[::-1][:3]
    top3 = [(le.inverse_transform([i])[0], round(probs[i] * 100, 2)) for i in top3_idx]

    return pred_crop, top3


def get_interactive_input():
    print("Enter your soil & weather readings:")
    values = {}
    prompts = {
        "N": "Nitrogen content in soil (N, e.g. 90)",
        "P": "Phosphorus content in soil (P, e.g. 42)",
        "K": "Potassium content in soil (K, e.g. 43)",
        "temperature": "Temperature in Celsius (e.g. 21.5)",
        "humidity": "Relative humidity % (e.g. 82)",
        "ph": "Soil pH value (e.g. 6.5)",
        "rainfall": "Rainfall in mm (e.g. 200)",
    }
    for f in FEATURES:
        values[f] = float(input(f"  {prompts[f]}: "))
    return values


def main():
    parser = argparse.ArgumentParser(description="Real-time crop recommendation")
    for f in FEATURES:
        parser.add_argument(f"--{f}", type=float, default=None)
    args = parser.parse_args()

    model, scaler, le = load_artifacts()

    if all(getattr(args, f) is not None for f in FEATURES):
        values = {f: getattr(args, f) for f in FEATURES}
    else:
        values = get_interactive_input()

    crop, top3 = recommend_crop(model, scaler, le, values)

    print("\n" + "=" * 45)
    print(f"  RECOMMENDED CROP: {crop.upper()}")
    print("=" * 45)
    print("Top 3 suitable crops (with confidence):")
    for name, conf in top3:
        print(f"  - {name:15s} {conf}%")


if __name__ == "__main__":
    main()
