from pathlib import Path

import gradio as gr
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer


MODEL_DIR = Path(__file__).resolve().parent
LABELS = {
    0: "非灾难推文",
    1: "灾难相关推文",
}

tokenizer = AutoTokenizer.from_pretrained(MODEL_DIR, local_files_only=True)
model = AutoModelForSequenceClassification.from_pretrained(
    MODEL_DIR,
    local_files_only=True,
)
model.eval()


def classify_tweet(text: str):
    text = (text or "").strip()
    if not text:
        return {"非灾难推文": 0.0, "灾难相关推文": 0.0}

    inputs = tokenizer(
        text,
        return_tensors="pt",
        truncation=True,
        max_length=128,
    )
    with torch.inference_mode():
        probabilities = torch.softmax(model(**inputs).logits, dim=-1)[0].tolist()

    return {LABELS[index]: float(score) for index, score in enumerate(probabilities)}


demo = gr.Interface(
    fn=classify_tweet,
    inputs=gr.Textbox(
        lines=4,
        label="英文推文",
        placeholder="Enter an English tweet...",
    ),
    outputs=gr.Label(label="预测结果", num_top_classes=2),
    title="灾难推文分类器",
    description="使用微调后的 BERT 判断一条英文推文是否描述了真实灾难。",
    examples=[
        ["A forest fire is spreading near the town."],
        ["This new movie is fire!"],
        ["Severe flooding has forced residents to evacuate."],
    ],
)


if __name__ == "__main__":
    demo.launch()
