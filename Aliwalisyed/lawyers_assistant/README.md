---
title: Legal Search Demo
emoji: ⚖️
colorFrom: indigo
colorTo: gray
sdk: gradio
sdk_version: 5.49.1
app_file: app.py
python_version: 3.11
pinned: false
---

# ⚖️ Legal Search Demo

A lighter legal search demo for Hugging Face Spaces.

This HF-demo edition focuses on a few fast, portfolio-friendly workflows:

- finding similar legal cases from case summaries
- searching legal documents with free-text queries
- comparing two documents directly

The hosted version is intentionally lighter so it starts faster on HF CPU hardware. It uses:

- TF-IDF text features
- cosine similarity

## What the app does

1. Similar legal case search

- pick an existing case and find the closest related cases
- enter a free-text legal scenario and retrieve the nearest case summaries

2. Document search and comparison

- search for related legal documents
- compare two documents directly

## Why this version is better for HF Spaces

- no torch
- no transformers download during build
- no CUDA dependencies
- no t-SNE startup cost
- no clustering startup cost
- lighter install footprint
- faster and more reliable CPU startup

## Files

- `app.py` — Gradio app
- `build_artifacts.py` — placeholder helper for the HF-light version
- `legal_cases.csv` — case dataset
- `legal_documents.csv` — document dataset

## Notes

- this demo is intentionally smaller than the full local app
- the heavier clustering and visualization workflow is better kept in the local version
