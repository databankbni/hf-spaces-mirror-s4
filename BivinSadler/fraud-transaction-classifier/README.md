---
title: Fraud Transaction Classifier
emoji: 💳
colorFrom: red
colorTo: yellow
sdk: gradio
sdk_version: 5.49.1
python_version: 3.11
app_file: app.py
pinned: false
license: apache-2.0
---

# Fraud Transaction Classifier

This Space loads the LoRA adapter from `BivinSadler/fraud-transaction-qwen-lora` and applies it to
`Qwen/Qwen2.5-1.5B-Instruct`.

It classifies one synthetic transaction at a time using forced-choice
scoring and the same `0.33` fraud-preference threshold used in the
associated Colab notebook.

This is an academic demonstration and is not intended for real financial,
lending, payment, or fraud decisions.
