import torch
import torch.nn.functional as F
import gradio as gr
from transformers import AutoTokenizer, AutoModelForSequenceClassification
from peft import PeftModel

MODEL_NAME = "monologg/koelectra-small-v3-discriminator"
LORA_PATH = "./lora_adapter"
MAX_LEN = 128
device = "cuda" if torch.cuda.is_available() else "cpu"

tokenizer = AutoTokenizer.from_pretrained(LORA_PATH)
base_model = AutoModelForSequenceClassification.from_pretrained(
    MODEL_NAME, num_labels=2, ignore_mismatched_sizes=True
)
try:
    model = PeftModel.from_pretrained(base_model, LORA_PATH)
except:
    model = base_model
model.to(device).eval()


def classify(text):
    if not text.strip():
        return {}, "", ""
    inputs = tokenizer(text, return_tensors="pt", truncation=True,
                        padding="max_length", max_length=MAX_LEN).to(device)
    with torch.no_grad():
        probs = F.softmax(model(**inputs).logits, dim=-1)[0].cpu().numpy()
    pred = int(probs.argmax())
    label_probs = {"Normal (Climate Change)": float(probs[0]), "Risk (Fake News)": float(probs[1])}
    if pred == 1:
        verdict = f"[High Risk] Fake News Detected ({probs[1]:.1%})"
        detail = "This text may contain misinformation patterns. Critically review whether this information is reliable."
    else:
        verdict = f"[Normal] Judgment ({probs[0]:.1%})"
        detail = "No explicit false risk pattern was detected."
    return label_probs, verdict, detail


MODEL_CARD = """
# Model Card — Climate Change Fake News Detection AI

## 1. Overview
- **Model Name:** Rabbit Hole Escape AI v1.0 (Climate Edition)
- **Purpose:** Education to detect climate change conspiracy theories and fake news.

## 2. Intended Use & Limitations (★ Important)
1. **Small Dataset:** Trained on a small dataset; commercial-grade accuracy is not guaranteed.
2. **Vulnerability to Satire/Irony:** May misclassify satirical or casual expressions as risks.
3. **Domain Limitation:** Limited capability outside the climate change domain.
4. **Adversarial Vulnerability:** Can be fooled by fake info citing authoritative agencies or papers.
5. **Final Responsibility Notice:** Do not judge truth solely based on AI results. Critical thinking must be driven by humans.
"""

HEADER = '<div style="text-align:center; padding:10px 0;"><h1>Rabbit Hole Escape Project (Climate Edition)</h1><h3>Climate Change Fake News Detection AI</h3><p style="color:#E74C3C; font-weight:bold;">Educational Demo. Do not blindly trust AI results.</p></div>'

EXAMPLES = [
    ["IPCC announced its synthesis report warning that achieving the 1.5-degree target is becoming difficult."],
    ["Climate change is a hoax fabricated by global elites to control the economy."],
    ["The Meteorological Administration analyzed that the number of heatwave days this year was the third highest on record."],
    ["NASA temperature data has been intentionally distorted and the actual Earth is cooling."]
]

with gr.Blocks(title="Rabbit Hole Escape — Fake News Detection AI", theme=gr.themes.Soft()) as demo:
    gr.HTML(HEADER)
    with gr.Tabs():
        with gr.TabItem("Real-time Fake News Classifier"):
            gr.Markdown("### Enter a sentence to let AI judge whether it's safe or risky.")
            with gr.Row():
                with gr.Column(scale=3):
                    inp = gr.Textbox(label="Sentence to Evaluate", placeholder="Enter news sentence...", lines=3)
                    btn = gr.Button("Start Classification", variant="primary", size="lg")
                with gr.Column(scale=2):
                    out_label = gr.Label(label="Probability", num_top_classes=2)
                    out_verdict = gr.Textbox(label="Verdict", lines=1)
                    out_detail = gr.Textbox(label="Critical Thinking Guide", lines=2)
            btn.click(classify, inp, [out_label, out_verdict, out_detail])
            gr.Examples(examples=EXAMPLES, inputs=inp)
            gr.Markdown("> **Limitation Notice:** The AI model may misclassify satire or impersonation. Final judgment is yours.")
        with gr.TabItem("Model Card (Limitations)"):
            gr.Markdown(MODEL_CARD)

if __name__ == "__main__":
    demo.queue().launch(server_name="0.0.0.0", server_port=7860, share=False)
