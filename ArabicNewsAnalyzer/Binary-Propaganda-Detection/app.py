import spaces
import re
import torch
import torch.nn as nn
import numpy as np
from transformers import AutoTokenizer, AutoModel
from huggingface_hub import hf_hub_download
import gradio as gr

# Config (copied from notebook)
MODEL_NAME = "UBC-NLP/MARBERTv2"
MAX_LEN = 256
PROP_CLASSES = ["Not Propaganda", "Propaganda"]

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")


def preprocess_arabic_propaganda(text):
    if not isinstance(text, str):
        return ""

    AR_NUM_MAP = str.maketrans({
        '٠': '0', '١': '1', '٢': '2', '٣': '3', '٤': '4', '٥': '5', '٦': '6', '٧': '7', '٨': '8', '٩': '9'
    })
    text = text.translate(AR_NUM_MAP)

    text = re.sub(r"http\S+|www\.\S+", " ", text)
    text = re.sub(r"@\w+", " ", text)

    ARABIC_DIACRITICS = re.compile(r'[\u0617-\u061A\u064B-\u0652]')
    text = ARABIC_DIACRITICS.sub('', text)
    text = text.replace('أ', 'ا').replace('إ', 'ا').replace('آ', 'ا')
    text = text.replace('ة', 'ه')
    text = text.replace('ى', 'ي')

    arabic_punctuations = '''`÷×؛<>()*&^%][ـ،/:".,'{}~¦+|”…”“–ـ'''
    translator = str.maketrans('', '', arabic_punctuations)
    text = text.translate(translator)

    text = re.sub(r"(.)\1{3,}", r"\1\1", text)

    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def mean_pooling(last_hidden_state, attention_mask):
    mask = attention_mask.unsqueeze(-1).float()
    summed = torch.sum(last_hidden_state * mask, dim=1)
    counts = torch.clamp(mask.sum(dim=1), min=1e-9)
    return summed / counts


def max_pooling(last_hidden_state, attention_mask):
    mask = attention_mask.unsqueeze(-1).bool()
    masked = last_hidden_state.masked_fill(~mask, -1e9)
    return torch.max(masked, dim=1).values


class AlHenakiModel(nn.Module):
    def __init__(self, n_propaganda, dropout=0.3):
        super(AlHenakiModel, self).__init__()

        self.arabert = AutoModel.from_pretrained(MODEL_NAME)
        self.hidden_size = self.arabert.config.hidden_size

        self.head_input_dim = self.hidden_size * 3

        self.concat_norm = nn.LayerNorm(self.head_input_dim)
        self.dropout = nn.Dropout(dropout)

        self.prop_head = nn.Sequential(
            nn.Linear(self.head_input_dim, self.head_input_dim // 2),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(self.head_input_dim // 2, n_propaganda),
        )
        self.log_sigma_prop = nn.Parameter(torch.zeros(1))

    def forward(self, input_ids, attention_mask):
        outputs = self.arabert(input_ids=input_ids,
                               attention_mask=attention_mask)
        last_hidden = outputs.last_hidden_state

        cls_vec = last_hidden[:, 0]
        mean_vec = mean_pooling(last_hidden, attention_mask)
        max_vec = max_pooling(last_hidden, attention_mask)
        text_repr = torch.cat([cls_vec, mean_vec, max_vec], dim=1)

        z = text_repr
        z = self.concat_norm(z)
        z = self.dropout(z)

        logits = self.prop_head(z)
        return logits, self.log_sigma_prop


# Initialize tokenizer and model
tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)


def load_model_from_hf(repo_id: str, filename: str):
    # downloads file from HF hub and loads state dict
    model_file = hf_hub_download(repo_id=repo_id, filename=filename)
    model = AlHenakiModel(n_propaganda=len(
        PROP_CLASSES), dropout=0.3).to(DEVICE)
    state = torch.load(model_file, map_location=DEVICE, weights_only=True)
    # state might be a dict saved via state_dict
    model.load_state_dict(state)
    model.eval()
    return model


# Load model (repo/filename from user request)
HF_REPO_ID = "AbdelazizAushar/binary-propaganda-detection"
HF_FILENAME = "best_model_binary_prop.bin"

try:
    model = load_model_from_hf(HF_REPO_ID, HF_FILENAME)
except Exception as e:
    # If download fails, raise with informative message
    raise RuntimeError(f"Failed to load model from HF hub: {e}")


@spaces.GPU
def predict(text: str):
    clean = preprocess_arabic_propaganda(text)
    encoding = tokenizer(
        clean,
        add_special_tokens=True,
        max_length=MAX_LEN,
        padding="max_length",
        truncation=True,
        return_attention_mask=True,
        return_tensors="pt",
    )

    input_ids = encoding["input_ids"].to(DEVICE)
    attention_mask = encoding["attention_mask"].to(DEVICE)

    with torch.no_grad():
        logits, _ = model(input_ids=input_ids, attention_mask=attention_mask)
        probs = torch.softmax(logits, dim=1)[:, 1].cpu().numpy()

    prob = float(probs[0])
    is_propaganda = prob >= 0.5
    label = PROP_CLASSES[int(is_propaganda)]
    confidence = prob if is_propaganda else 1 - prob
    return label, round(confidence, 4)


demo = gr.Interface(
    fn=predict,
    inputs=gr.Textbox(lines=6, label="Input Text (Arabic)"),
    outputs=[gr.Textbox(label="Prediction"), gr.Number(label="Confidence")],
    title="Binary Propaganda Detection",
    description="Detects whether Arabic text contains propaganda. Model: MARBERTv2-based AlHenakiModel.",
)


if __name__ == "__main__":
    demo.launch()
