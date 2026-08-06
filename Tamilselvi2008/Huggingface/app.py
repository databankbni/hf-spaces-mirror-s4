import gradio as gr
from transformers import pipeline

# Load model from Hugging Face
classifier = pipeline(
    "text-classification",
    model="hemapriya26/Huggingface"
)

label_map = {
    "LABEL_0": "Negative 😞",
    "LABEL_1": "Positive 😊"
}


def predict(text):
    if not text.strip():
        return "⚠️ Please enter some text."

    result = classifier(text)[0]

    label = label_map.get(result["label"], result["label"])
    confidence = round(result["score"] * 100, 2)

    return f"{label}\n\nConfidence: {confidence}%"

demo = gr.Interface(
    fn=predict,
    inputs=gr.Textbox(
        lines=5,
        placeholder="Type your review here..."
    ),
    outputs=gr.Textbox(label="Prediction"),
    title="📝 Sentiment Analysis using DistilBERT",
    description="Fine-tuned DistilBERT model for Binary Sentiment Analysis",
    theme=gr.themes.Soft()
)

demo.launch()