from flask import (
    Flask,
    render_template,
    request,
    jsonify,
    send_file
)

import os
import json
from datetime import datetime

import torch
import pandas as pd

from transformers import (
    AutoTokenizer,
    AutoModelForSequenceClassification
)

app = Flask(__name__)

# =====================================================
# CONFIG
# =====================================================

MODEL_PATH = "./best-indobert-sentimen"

FORECAST_FILE = "forecast_result.csv"

HISTORY_FILE = "history.json"

# =====================================================
# CREATE HISTORY FILE
# =====================================================

if not os.path.exists(HISTORY_FILE):

    with open(
        HISTORY_FILE,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump([], f)

# =====================================================
# LOAD MODEL
# =====================================================

print("Loading IndoBERT...")

tokenizer = AutoTokenizer.from_pretrained(
    MODEL_PATH
)

model = AutoModelForSequenceClassification.from_pretrained(
    MODEL_PATH
)

model.eval()

print("✅ IndoBERT Loaded")

# =====================================================
# HOME
# =====================================================

@app.route("/")
def home():

    return render_template(
        "index.html"
    )

# =====================================================
# SENTIMENT PREDICTION
# =====================================================

@app.route(
    "/predict",
    methods=["POST"]
)
def predict():

    try:

        data = request.get_json()

        text = data["text"]

        inputs = tokenizer(
            text,
            return_tensors="pt",
            truncation=True,
            padding=True,
            max_length=512
        )

        with torch.no_grad():

            outputs = model(**inputs)

            probs = torch.softmax(
                outputs.logits,
                dim=1
            )

            confidence, prediction = torch.max(
                probs,
                dim=1
            )

        label_map = {

            0: "Negatif",

            1: "Netral",

            2: "Positif"
        }

        sentiment = label_map.get(
            prediction.item(),
            "Unknown"
        )

        confidence_score = round(
            confidence.item() * 100,
            2
        )

        # ====================================
        # SAVE HISTORY
        # ====================================

        with open(
            HISTORY_FILE,
            "r",
            encoding="utf-8"
        ) as f:

            history = json.load(f)

        history.insert(0, {

            "text": text,

            "sentiment": sentiment,

            "confidence": confidence_score,

            "time": datetime.now().strftime(
                "%d-%m-%Y %H:%M:%S"
            )
        })

        history = history[:100]

        with open(
            HISTORY_FILE,
            "w",
            encoding="utf-8"
        ) as f:

            json.dump(
                history,
                f,
                indent=4,
                ensure_ascii=False
            )

        return jsonify({

            "sentiment": sentiment,

            "confidence": confidence_score
        })

    except Exception as e:

        return jsonify({

            "error": str(e)

        }), 500

# =====================================================
# FORECAST DATA
# =====================================================

@app.route("/forecast")
def forecast():

    try:

        df = pd.read_csv(
            FORECAST_FILE
        )

        bulan = [

            "Periode 1",
            "Periode 2",
            "Periode 3",
            "Periode 4",
            "Periode 5",
            "Periode 6",
            "Periode 7",
            "Periode 8",
            "Periode 9",
            "Periode 10",
            "Periode 11",
            "Periode 12"

        ]

        return jsonify({

            "bulan":
                bulan[:len(df)],

            "positif":
                df["Positif"]
                .astype(float)
                .round(2)
                .tolist(),

            "netral":
                df["Netral"]
                .astype(float)
                .round(2)
                .tolist(),

            "negatif":
                df["Negatif"]
                .astype(float)
                .round(2)
                .tolist()

        })

    except Exception as e:

        print(
            "FORECAST ERROR:",
            str(e)
        )

        return jsonify({

            "error": str(e)

        }), 500

# =====================================================
# HISTORY
# =====================================================

@app.route("/history")
def history():

    with open(
        HISTORY_FILE,
        "r",
        encoding="utf-8"
    ) as f:

        data = json.load(f)

    return jsonify(data)

# =====================================================
# STATS
# =====================================================

@app.route("/stats")
def stats():

    with open(
        HISTORY_FILE,
        "r",
        encoding="utf-8"
    ) as f:

        history = json.load(f)

    total = len(history)

    positif = len([
        x for x in history
        if x["sentiment"] == "Positif"
    ])

    netral = len([
        x for x in history
        if x["sentiment"] == "Netral"
    ])

    negatif = len([
        x for x in history
        if x["sentiment"] == "Negatif"
    ])

    return jsonify({

        "total": total,

        "positif": positif,

        "netral": netral,

        "negatif": negatif
    })

# =====================================================
# EXPORT CSV
# =====================================================

@app.route("/export-history")
def export_history():

    with open(
        HISTORY_FILE,
        "r",
        encoding="utf-8"
    ) as f:

        history = json.load(f)

    df = pd.DataFrame(history)

    export_file = "history_export.csv"

    df.to_csv(
        export_file,
        index=False,
        encoding="utf-8-sig"
    )

    return send_file(
        export_file,
        as_attachment=True
    )

# =====================================================
# MODEL INFO
# =====================================================

@app.route("/model-info")
def model_info():

    return jsonify({

        "sentiment_model":
        "IndoBERT Sentiment Analysis",

        "forecast_model":
        "LSTM Time Series Forecasting",

        "classes":
        [
            "Positif",
            "Netral",
            "Negatif"
        ],

        "forecast_horizon":
        "12 Bulan"
    })

# =====================================================
# RUN
# =====================================================

# if __name__ == "__main__":

#     app.run(
#         debug=True,
#         host="0.0.0.0",
#         port=5000
#     )

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 7860))
    app.run(host="0.0.0.0", port=port)