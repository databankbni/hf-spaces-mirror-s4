---
title: DrugRAG Intelligence
emoji: 💊
colorFrom: indigo
colorTo: purple
sdk: gradio
sdk_version: 6.19.0
app_file: app.py
pinned: false
license: mit
---

# DrugRAG Intelligence

Dual-pipeline RAG hallucination comparison for FDA drug-label question answering.

- **Pipeline A (Baseline):** retrieve → single Gemini 2.5-flash call → answer
- **Pipeline B (Verify & Correct):** retrieve → draft answer → Gemini verifier call → corrected answer

Knowledge base: FAISS index over FDA drug labels + WHO Essential Medicines List (all-MiniLM-L6-v2 embeddings).

**Research artifact — not a medical-advice product.** Outputs are for academic study of RAG hallucination only.

## Required secret

This Space needs a `GEMINI_API_KEY` set under **Settings → Repository secrets** (get a free key at https://aistudio.google.com/apikey). Never commit it to a file.
