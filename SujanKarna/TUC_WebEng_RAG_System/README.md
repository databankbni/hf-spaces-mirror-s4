---
title: TUC WebEng RAG System
emoji: 💻
colorFrom: indigo
colorTo: indigo
sdk: gradio
sdk_version: 6.14.0
python_version: '3.13'
app_file: app.py
pinned: false
---

# 📘 TUC WebEng RAG System

A Retrieval‑Augmented Generation (RAG) system for answering questions about the **M.Sc. Web Engineering** study regulations at **TU Chemnitz**.  
This application uses local embeddings, vector search, and LLM reasoning to generate accurate, grounded answers based on the official study regulations PDF.

---

## 🚀 Features

- PDF‑based knowledge extraction  
- Fast semantic search using ChromaDB  
- LLM‑powered reasoning via Groq API  
- Fully deployed on Hugging Face Spaces  
- Multilingual query support (English & German)  
- In‑memory vectorstore reconstruction on startup  

---

## 🧠 How It Works

### 1. Document Ingestion (Offline)
- Extract text from the study regulations PDF  
- Chunk text into meaningful segments  
- Generate embeddings using SentenceTransformers  
- Store everything in `vectorstore.pkl`  
- Upload the vectorstore to the HF Space bucket  

### 2. Runtime (Online)
- Download `vectorstore.pkl` from the HF Hub  
- Rebuild an in‑memory ChromaDB collection  
- Accept user queries  
- Retrieve top‑k relevant chunks  
- Use Groq LLM to generate grounded answers  

---

## 🖥️ Tech Stack

| Component | Technology |
|----------|------------|
| UI | Gradio |
| Vector DB | ChromaDB (in‑memory) |
| Embeddings | SentenceTransformers |
| LLM | Groq API |
| Deployment | Hugging Face Spaces |
| Storage | HF Space bucket |

---

## 🔧 Environment Variables

Set these in **Settings → Variables** in your Hugging Face Space:

| Variable | Description |
|---------|-------------|
| `GROQ_API_KEY` | Required for Groq LLM inference |
| `HF_TOKEN` | Optional, for authenticated downloads |

---

## ▶️ Running Locally

```bash
git clone https://huggingface.co/spaces/SujanKarna/TUC_WebEng_RAG_System
cd TUC_WebEng_RAG_System
pip install -r requirements.txt
python app.py
```
---

## 🌐 Live Demo

Public Space:  
https://huggingface.co/spaces/SujanKarna/TUC_WebEng_RAG_System

---

## 📝 Notes

- The vectorstore is loaded from the HF bucket, not from the repo.  
- The app detects HF runtime using `HF_SPACE=1`.  
- ChromaDB runs in memory on Hugging Face Spaces.  

---