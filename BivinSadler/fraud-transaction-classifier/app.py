import os

import gradio as gr
import torch
import torch.nn.functional as F
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

ADAPTER_REPO = "BivinSadler/fraud-transaction-qwen-lora"
BASE_MODEL_ID = "Qwen/Qwen2.5-1.5B-Instruct"
MAX_SEQ_LENGTH = 512
FRAUD_THRESHOLD = 0.33

# A token is needed here only when ADAPTER_REPO is private.
HF_TOKEN = os.getenv("HF_TOKEN") or None

SYSTEM_PROMPT = """You are a careful binary fraud transaction classifier.

Use only the transaction features supplied by the user.

Return exactly one of these two labels:
Fraud
Not Fraud

Do not include explanations, punctuation, or extra text."""


def format_value(value, decimals=4):
    if isinstance(value, float):
        return f"{value:.{decimals}f}".rstrip("0").rstrip(".")
    return str(value)


def build_transaction_question(
    transaction_amount_usd,
    transaction_hour,
    distance_from_home_miles,
    is_foreign_transaction,
    transactions_last_24h,
    merchant_risk_score,
):
    return f"""Classify the following transaction as Fraud or Not Fraud.

transaction_amount_usd: {format_value(float(transaction_amount_usd))}
transaction_hour: {format_value(int(transaction_hour))}
distance_from_home_miles: {format_value(float(distance_from_home_miles))}
is_foreign_transaction: {format_value(int(bool(is_foreign_transaction)))}
transactions_last_24h: {format_value(int(transactions_last_24h))}
merchant_risk_score: {format_value(float(merchant_risk_score))}"""


tokenizer = AutoTokenizer.from_pretrained(
    ADAPTER_REPO,
    token=HF_TOKEN,
)
if tokenizer.pad_token is None:
    tokenizer.pad_token = tokenizer.eos_token
tokenizer.padding_side = "right"

base_model = AutoModelForCausalLM.from_pretrained(
    BASE_MODEL_ID,
    torch_dtype=torch.float32,
    low_cpu_mem_usage=True,
    token=HF_TOKEN,
)

model = PeftModel.from_pretrained(
    base_model,
    ADAPTER_REPO,
    token=HF_TOKEN,
)
model.eval()


def make_inference_prompt(question):
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]
    return tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True,
    )


@torch.inference_mode()
def score_candidate(prompt, candidate):
    prompt_tokens = tokenizer(
        prompt,
        return_tensors="pt",
        add_special_tokens=False,
        truncation=True,
        max_length=MAX_SEQ_LENGTH,
    )
    candidate_tokens = tokenizer(
        candidate,
        return_tensors="pt",
        add_special_tokens=False,
    )

    input_ids = torch.cat(
        [prompt_tokens["input_ids"], candidate_tokens["input_ids"]],
        dim=1,
    )
    attention_mask = torch.ones_like(input_ids)

    outputs = model(
        input_ids=input_ids,
        attention_mask=attention_mask,
    )

    prompt_length = prompt_tokens["input_ids"].shape[1]
    candidate_ids = candidate_tokens["input_ids"][0]
    log_probs = F.log_softmax(outputs.logits[0], dim=-1)

    token_scores = []
    for i, token_id in enumerate(candidate_ids):
        position = prompt_length + i - 1
        token_scores.append(log_probs[position, token_id].item())

    return sum(token_scores) / len(token_scores)


@torch.inference_mode()
def classify_transaction(
    transaction_amount_usd,
    transaction_hour,
    distance_from_home_miles,
    is_foreign_transaction,
    transactions_last_24h,
    merchant_risk_score,
):
    try:
        question = build_transaction_question(
            transaction_amount_usd=transaction_amount_usd,
            transaction_hour=transaction_hour,
            distance_from_home_miles=distance_from_home_miles,
            is_foreign_transaction=is_foreign_transaction,
            transactions_last_24h=transactions_last_24h,
            merchant_risk_score=merchant_risk_score,
        )

        prompt = make_inference_prompt(question)

        fraud_score = score_candidate(prompt, "Fraud")
        not_fraud_score = score_candidate(prompt, "Not Fraud")

        preference_scores = torch.softmax(
            torch.tensor(
                [fraud_score, not_fraud_score],
                dtype=torch.float32,
            ),
            dim=0,
        )

        fraud_preference = float(preference_scores[0].item())
        not_fraud_preference = float(preference_scores[1].item())

        prediction = (
            "Fraud"
            if fraud_preference > FRAUD_THRESHOLD
            else "Not Fraud"
        )

        return (
            prediction,
            fraud_preference,
            not_fraud_preference,
            (
                f"Fraud when fraud preference > {FRAUD_THRESHOLD:.2f}. "
                "These preference scores are not calibrated probabilities."
            ),
        )
    except Exception as exc:
        raise gr.Error(f"Classification failed: {exc}") from exc


with gr.Blocks(title="Fraud Transaction Classifier") as demo:
    gr.Markdown(
        """
# Fraud Transaction Classifier

Enter the six transaction characteristics and select **Classify transaction**.

**Academic demonstration only.** This model was trained on synthetic data and is not intended for real financial, lending, payment, or fraud decisions. Do not enter personal or financial information.
"""
    )

    with gr.Row():
        transaction_amount = gr.Number(
            label="Transaction amount (USD)",
            value=125.0,
            minimum=0,
        )
        transaction_hour = gr.Slider(
            0,
            23,
            step=1,
            value=14,
            label="Transaction hour",
        )

    with gr.Row():
        distance_from_home = gr.Number(
            label="Distance from home (miles)",
            value=10.0,
            minimum=0,
        )
        foreign_transaction = gr.Checkbox(
            label="Foreign transaction",
            value=False,
        )

    with gr.Row():
        transactions_24h = gr.Number(
            label="Transactions in the last 24 hours",
            value=2,
            minimum=0,
            precision=0,
        )
        merchant_risk = gr.Slider(
            0,
            1,
            step=0.01,
            value=0.25,
            label="Merchant risk score",
        )

    classify_button = gr.Button(
        "Classify transaction",
        variant="primary",
    )

    prediction_output = gr.Textbox(label="Classification")
    fraud_output = gr.Number(
        label="Fraud preference score",
        precision=4,
    )
    not_fraud_output = gr.Number(
        label="Not Fraud preference score",
        precision=4,
    )
    rule_output = gr.Textbox(label="Decision rule")

    classify_button.click(
        fn=classify_transaction,
        inputs=[
            transaction_amount,
            transaction_hour,
            distance_from_home,
            foreign_transaction,
            transactions_24h,
            merchant_risk,
        ],
        outputs=[
            prediction_output,
            fraud_output,
            not_fraud_output,
            rule_output,
        ],
        concurrency_limit=1,
    )

demo.queue(default_concurrency_limit=1)
demo.launch()
