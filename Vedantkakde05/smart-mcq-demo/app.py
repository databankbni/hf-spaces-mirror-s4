import gradio as gr
import torch
import torch.nn.functional as F
from transformers import AutoTokenizer, AutoModelForSequenceClassification

# Load model from Hugging Face Hub
MODEL_NAME = "Vedantkakde05/smart-mcq-distilbert"

tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
model = AutoModelForSequenceClassification.from_pretrained(MODEL_NAME)

labels = ["A", "B", "C", "D", "E"]

def predict(question, A, B, C, D, E):

    text = (
        f"Question: {question} [SEP] "
        f"A: {A} [SEP] "
        f"B: {B} [SEP] "
        f"C: {C} [SEP] "
        f"D: {D} [SEP] "
        f"E: {E}"
    )

    inputs = tokenizer(
        text,
        return_tensors="pt",
        truncation=True,
        padding=True
    )

    with torch.no_grad():
        outputs = model(**inputs)

    probs = F.softmax(outputs.logits, dim=1)[0]

    pred = torch.argmax(probs).item()

    confidence = float(probs[pred] * 100)

    probability_text = ""

    for i in range(5):
        probability_text += f"{labels[i]} : {float(probs[i]*100):.2f}%\n"

    return labels[pred], f"{confidence:.2f}%", probability_text


demo = gr.Interface(
    fn=predict,
    inputs=[
        gr.Textbox(lines=3, label="Question"),
        gr.Textbox(label="Option A"),
        gr.Textbox(label="Option B"),
        gr.Textbox(label="Option C"),
        gr.Textbox(label="Option D"),
        gr.Textbox(label="Option E"),
    ],
    outputs=[
        gr.Textbox(label="Predicted Answer"),
        gr.Textbox(label="Confidence"),
        gr.Textbox(label="Probability Distribution"),
    ],
    title="Smart MCQ Solver",
    description="Predict the correct option (A–E) using a fine-tuned DistilBERT model."
)

demo.launch()