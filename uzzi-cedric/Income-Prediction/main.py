from fastapi import FastAPI
from pydantic import BaseModel
import pandas as pd
import joblib

app = FastAPI()

# Load model
model = joblib.load("model.pkl")


class AdultInput(BaseModel):
    age: int
    workclass: str
    education: str
    educational_num: int
    marital_status: str
    occupation: str
    relationship: str
    race: str
    gender: str
    capital_gain: int
    capital_loss: int
    hours_per_week: int


@app.get("/")
def home():
    return {"message": "Income Prediction API is running"}


@app.post("/predict")
def predict(data: AdultInput):

    df = pd.DataFrame([{
        "age": data.age,
        "workclass": data.workclass,
        "education": data.education,
        "educational_num": data.educational_num,
        "marital_status": data.marital_status,
        "occupation": data.occupation,
        "relationship": data.relationship,
        "race": data.race,
        "gender": data.gender,
        "capital_gain": data.capital_gain,
        "capital_loss": data.capital_loss,
        "hours_per_week": data.hours_per_week
    }])

    prediction = model.predict(df)[0]

    return {"prediction": int(prediction)}