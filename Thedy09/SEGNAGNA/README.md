---
title: SEGNAGNA API
emoji: ⚖️
colorFrom: green
colorTo: yellow
sdk: docker
app_port: 7860
pinned: false
short_description: API juridique togolaise (RAG, 15 codes + guides)
---

# SEGNAGNA API

API FastAPI de l'assistant juridique togolais SEGNAGNA : recherche hybride dans
15 codes de loi + 115 guides pratiques, réponses ancrées via Gemini.

Code source : https://github.com/Thedy09/SEGNAGNA

## Configuration requise

Ajouter dans **Settings → Secrets** du Space :

- `GEMINI_API_KEY` — clé Google AI Studio (sinon l'API fonctionne en mode
  dégradé : elle renvoie les articles pertinents sans réponse rédigée).

## Endpoints

- `GET /health` — état
- `GET /codes` — liste des 15 codes
- `POST /ask` — question texte → réponse + sources
- `POST /ask/voice` — question vocale (audio) → réponse + sources
- `GET /tts?text=…&lang=ee|gej|kbp` — synthèse vocale langues locales
- `GET /search?q=…` — recherche seule (sans LLM)
