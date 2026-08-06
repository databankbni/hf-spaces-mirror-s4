---
title: MediFlora AI
emoji: 🌿
colorFrom: green
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
---

# 🌿 MediFlora AI — Herbal Medicine Doctor Assistant

A bilingual (Swahili + English) herbal medicine consultation assistant. It runs
a Retrieval-Augmented Generation (RAG) pipeline over a curated herbal knowledge
base and uses **open-source models on Groq** (Llama 4 Scout, falling back to
Llama 3.3 70B) to hold a real doctor-style consultation, with safe structured
templates as a final fallback.

## Architecture

- **FastAPI** backend (`src/main.py`).
- **Retrieval:** `BAAI/bge-m3` embeddings + FAISS (`vector_store_local_v3/`):
  ~10k chunks from 255 herbs and 102 conditions **plus bilingual Swahili/English
  router chunks, 38 Tanzanian/Zanzibar (Jozani Forest) local plants with their
  Kiswahili names, and Tanzanian medicinal-plant documents** (antimalarial plants,
  Kariakoo market herbs, Swahili tiba texts). Patient queries are rewritten to
  English clinical queries by a Groq model before search.
- **Tanzania-first recommendations:** common local herbs (tangawizi/ginger,
  kitunguu saumu/garlic, mwarobaini/neem, mshubiri/aloe, manjano/turmeric...) are
  prioritised and each answer says where to obtain the herb locally. Final answers
  return the herb's Kiswahili name, a photo (`recommended_image.data_uri`), how to
  prepare/use it, and a clear "see a doctor if it does not improve" note.
- **LLM:** Groq OpenAI-compatible API. Primary `meta-llama/llama-4-scout-17b-16e-instruct`
  (benchmarked best Tanzanian Swahili), automatic fallback `llama-3.3-70b-versatile`,
  then deterministic structured answers if the API is unavailable.
- **Safety (in code, not the LLM):** danger-sign detection → one clear urgent
  warning, then the consultation continues; demographic herb filtering — during
  pregnancy/breastfeeding only herbs with *explicit* safety evidence are allowed,
  child-unsuitable herbs are dropped for young patients, and herbs interacting
  with the patient's declared chronic conditions (kidney, liver, hypertension,
  diabetes, heart) are excluded before the model ever sees them.

## Configuration (environment variables)

| Variable | Purpose |
| --- | --- |
| `GREEN_CURE_LLM_MODEL` | Groq model id (default `llama-3.3-70b-versatile`) |
| `GREEN_CURE_LLM_BASE_URL` | `https://api.groq.com/openai/v1` |
| `GREEN_CURE_LLM_API_KEY` | **Groq API key — set as a Space Secret** |
| `GREEN_CURE_USE_LLM_FOR_INTERVIEW` / `_FINAL` | `1` to let Groq generate replies |
| `ALLOWED_ORIGINS` | CORS origins for the frontend (comma-separated) |

## API for the frontend

`POST /api/doctor`

```json
{ "question": "Nina kikohozi na mafua", "session_id": "patient_1" }
```

Response:

```json
{
  "success": true,
  "data": {
    "answer": "…doctor reply…",
    "doctor": "…same text…",
    "language": "Swahili",
    "mode": "interview | final | greeting | urgent_referral",
    "recommended_herbs": [ { "name": "Andrographis", "image": { "data_uri": "…" } } ],
    "recommended_image": { "data_uri": "…" },
    "session_id": "patient_1"
  }
}
```

Keep the same `session_id` across turns to preserve consultation memory.
A demo chat UI is served at `GET /doctor-ui`.
