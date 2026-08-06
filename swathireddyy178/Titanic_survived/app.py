import gradio as gr
import pandas as pd
import numpy as np
import pickle

model = pickle.load(open('model.pkl', 'rb'))
scaler = pickle.load(open('scaler.pkl', 'rb'))

df = pd.read_csv('Titanic-Dataset.csv')

# The model and scaler have already been loaded in cell I7wAB75_7C5H
# model = pickle.load(open('model.pkl', 'rb'))
# scaler = pickle.load(open('scaler.pkl', 'rb'))

def predict_survival(pclass, age, sibsp, parch, fare, sex, embarked):
    # Create a DataFrame from the inputs
    input_df = pd.DataFrame([[pclass, age, sibsp, parch, fare, sex, embarked]],
                            columns=['Pclass', 'Age', 'SibSp', 'Parch', 'Fare', 'Sex', 'Embarked'])

    # Apply one-hot encoding for 'Sex' and 'Embarked' as done during training
    input_df['Sex_male'] = (input_df['Sex'] == 'male').astype(bool)
    input_df['Embarked_Q'] = (input_df['Embarked'] == 'Q').astype(bool)
    input_df['Embarked_S'] = (input_df['Embarked'] == 'S').astype(bool)

    # Drop original 'Sex' and 'Embarked' columns
    input_df = input_df.drop(columns=['Sex', 'Embarked'])
    
    # Ensure the column order matches the training data (x.columns)
    feature_columns = ['Pclass', 'Age', 'SibSp', 'Parch', 'Fare', 'Sex_male', 'Embarked_Q', 'Embarked_S']
    input_df = input_df[feature_columns]

    # Scale the numerical features
    scaled_input = scaler.transform(input_df)

    # Make prediction
    prediction = model.predict(scaled_input)

    if prediction[0] == 1:
        return "Survived"
    else:
        return "Did not survive"

# Gradio Interface
inputs = [
    gr.Dropdown([1, 2, 3], label="PClass"),
    gr.Number(label="Age"),
    gr.Number(label="SibSp (Number of Siblings/Spouses Aboard)"),
    gr.Number(label="Parch (Number of Parents/Children Aboard)"),
    gr.Number(label="Fare"),
    gr.Radio(["male", "female"], label="Sex"),
    gr.Radio(["C", "Q", "S"], label="Embarked (Port of Embarkation)")
]

outputs = gr.Textbox(label="Prediction")

# Using a simpler, softer dark theme, passing the theme object to launch()
gr.Interface(fn=predict_survival, inputs=inputs, outputs=outputs,
             title="Titanic Survival Predictor",
             description="Enter passenger details to predict survival.").launch(debug=True, theme=gr.themes.Soft())