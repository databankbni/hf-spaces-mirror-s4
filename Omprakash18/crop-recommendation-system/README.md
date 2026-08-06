---
title: ' Crop Recommendation System'
sdk: gradio
colorFrom: green
colorTo: yellow
pinned: false
---
# 🌾 Crop Recommendation System (AIML Project)

A real, working AIML project that recommends the best crop to grow based on
soil nutrients and weather conditions — the kind of tool used in real agri-tech
apps to help farmers choose crops.

## Problem Statement
Given: **N** (Nitrogen), **P** (Phosphorus), **K** (Potassium), **temperature**,
**humidity**, **ph**, and **rainfall** — predict which of 22 crops is most
suitable to grow.

## Dataset
`Crop_recommendation.csv` — 2200 rows, 8 columns, 22 crop classes (100 samples
each, no missing values). Source: publicly available "Crop Recommendation
Dataset" (originally from Kaggle, mirrored on GitHub).

Columns: `N, P, K, temperature, humidity, ph, rainfall, label`

## Model Used
We trained and compared 6 algorithms:

| Model                | Test Accuracy |
|-----------------------|---------------|
| Logistic Regression  | 97.27%        |
| Naive Bayes          | 99.55%        |
| KNN                  | 97.95%        |
| Decision Tree        | 97.95%        |
| **Random Forest**    | **99.55%**    |
| SVM (RBF)            | 98.41%        |

**Random Forest Classifier** was selected as the production model. Even
though Naive Bayes tied on raw accuracy, Random Forest was chosen because it:
- Handles non-linear interactions between N/P/K/weather better
- Doesn't assume feature independence (Naive Bayes does, and NPK values are
  correlated in real soil)
- Gives **feature importance**, so you can explain *why* a crop was
  recommended (rainfall and humidity turned out to be the top two factors)

## Project Structure
```
crop_project/
├── Crop_recommendation.csv   # dataset
├── train_model.py            # trains & compares models, saves best one
├── predict.py                 # CLI: real-time single prediction
├── app.py                     # Flask web app: real-time browser UI
├── crop_model.pkl             # saved trained Random Forest model
├── scaler.pkl                 # saved StandardScaler
├── label_encoder.pkl          # saved crop name <-> integer mapping
└── README.md
```

## How to Run

### 1. Install dependencies
```bash
pip install pandas scikit-learn joblib flask
```

### 2. Train the model (already done, but you can retrain)
```bash
python train_model.py
```

### 3. Real-time prediction from command line
```bash
python predict.py --N 90 --P 42 --K 43 --temperature 20.9 --humidity 82 --ph 6.5 --rainfall 202.9
```
Or run `python predict.py` with no arguments for interactive prompts.

### 4. Real-time prediction from a web browser (recommended for demos)
```bash
python app.py
```
Then open **http://127.0.0.1:5000** — enter soil/weather values and get an
instant crop recommendation with top-3 alternatives and confidence %.

## How This Is "Real-Time Useful"
- A farmer (or an IoT soil sensor feeding live NPK/pH readings) can plug
  numbers in and get an instant recommendation in milliseconds.
- The Flask app can be deployed (Render/Heroku/PythonAnywhere) so it's usable
  from any phone in the field.
- Could be extended with a live weather API (fetch real-time temperature/
  humidity/rainfall for the farmer's GPS location) instead of manual entry.

## Possible Extensions (great for a viva/project report)
1. **Fertilizer recommendation** — add an N/P/K deficiency-based fertilizer
   suggestion module.
2. **Live weather API integration** — auto-fill temperature/humidity/rainfall
   using OpenWeatherMap based on the user's location.
3. **Plant disease detection** — pair this with a CNN-based image classifier
   for leaf-disease detection (a common combo in agri-AI projects).
4. **Yield prediction** — a regression model to estimate expected yield in
   addition to which crop to plant.