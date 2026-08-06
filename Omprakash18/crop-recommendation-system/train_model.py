"""
Crop Recommendation System - Model Training Script
----------------------------------------------------
Dataset : Crop_recommendation.csv (2200 rows, 22 crop classes)
Features: N, P, K, temperature, humidity, ph, rainfall
Target  : label (crop name)

This script trains several classifiers, compares accuracy, and saves the
best-performing model + scaler + label encoder to disk for real-time use.
"""

import pandas as pd
import numpy as np
import joblib
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.ensemble import RandomForestClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.neighbors import KNeighborsClassifier
from sklearn.svm import SVC
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import GaussianNB
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

# ------------------------------------------------------------------
# 1. Load data
# ------------------------------------------------------------------
df = pd.read_csv("Crop_recommendation.csv")
print("Dataset shape:", df.shape)
print(df.head())

X = df.drop(columns=["label"])
y = df["label"]

# Encode crop names -> integers (needed by some models / for saving)
le = LabelEncoder()
y_enc = le.fit_transform(y)

# ------------------------------------------------------------------
# 2. Train / test split
# ------------------------------------------------------------------
X_train, X_test, y_train, y_test = train_test_split(
    X, y_enc, test_size=0.2, random_state=42, stratify=y_enc
)

# Scale features (helps KNN, SVM, LogisticRegression; harmless for trees)
scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_test_scaled = scaler.transform(X_test)

# ------------------------------------------------------------------
# 3. Try multiple models and compare
# ------------------------------------------------------------------
models = {
    "Logistic Regression": LogisticRegression(max_iter=1000),
    "Naive Bayes": GaussianNB(),
    "KNN": KNeighborsClassifier(n_neighbors=5),
    "Decision Tree": DecisionTreeClassifier(random_state=42),
    "Random Forest": RandomForestClassifier(n_estimators=200, random_state=42),
    "SVM (RBF)": SVC(kernel="rbf", probability=True, random_state=42),
}

results = {}
for name, model in models.items():
    model.fit(X_train_scaled, y_train)
    preds = model.predict(X_test_scaled)
    acc = accuracy_score(y_test, preds)
    cv_score = cross_val_score(model, X_train_scaled, y_train, cv=5).mean()
    results[name] = {"test_acc": acc, "cv_acc": cv_score}
    print(f"{name:22s} | Test Accuracy: {acc*100:.2f}% | CV Accuracy: {cv_score*100:.2f}%")

# ------------------------------------------------------------------
# 4. Choose the production model
# ------------------------------------------------------------------
# Random Forest is selected as the final model even when it ties with
# Naive Bayes on raw accuracy: it handles non-linear feature interactions
# (e.g. N-P-K combos) more robustly, is far less sensitive to the
# distribution assumptions Naive Bayes makes, and gives us feature
# importance -- useful to show farmers *why* a crop was recommended.
best_name = "Random Forest"
best_model = models[best_name]
print(f"\nSelected production model: {best_name} (Test Accuracy: {results[best_name]['test_acc']*100:.2f}%)")

print("\nFeature importance (which factors matter most):")
for feat, imp in sorted(zip(X.columns, best_model.feature_importances_), key=lambda x: -x[1]):
    print(f"  {feat:12s}: {imp:.3f}")

final_preds = best_model.predict(X_test_scaled)
print("\nClassification Report:\n", classification_report(y_test, final_preds, target_names=le.classes_))

# ------------------------------------------------------------------
# 5. Save model, scaler, and label encoder for real-time inference
# ------------------------------------------------------------------
joblib.dump(best_model, "crop_model.pkl")
joblib.dump(scaler, "scaler.pkl")
joblib.dump(le, "label_encoder.pkl")

print("\nSaved: crop_model.pkl, scaler.pkl, label_encoder.pkl")
