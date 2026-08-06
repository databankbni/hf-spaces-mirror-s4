---
title: MSA — Market Sentiment Analyzer
emoji: 📈
colorFrom: indigo
colorTo: blue
sdk: docker
pinned: false
license: mit
---

# MSA — Market Sentiment Analyzer

A production-robust FastAPI backend that provides stock analysis by combining:

- **Technical indicators** — 50‑ & 200‑day Simple Moving Averages via yfinance (no rate limits)
- **Market sentiment** — CNN Fear & Greed Index (graceful Neutral fallback)
- **News headlines** — Latest headlines from Yahoo Finance
- **AI synthesis** — GPT‑4o (strict JSON mode) fuses all signals into an actionable insight with a confidence score
- **5‑minute TTL cache** — repeat requests for the same ticker are served instantly

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/` | Service info |
| `GET` | `/health` | Health check + cache size |
| `GET` | `/analyze?ticker=AAPL` | **Full pipeline** — SMA + Fear & Greed + News + GPT‑4 (cached 5 min) |
| `GET` | `/sma?ticker=AAPL` | SMA data only |
| `GET` | `/fear-greed` | CNN Fear & Greed Index |
| `GET` | `/news?ticker=AAPL` | Yahoo Finance news headlines |
| `DELETE` | `/cache/{ticker}` | Evict one ticker from cache |
| `DELETE` | `/cache` | Purge entire cache |

## Environment Variables

Set these as **Secrets** in your Hugging Face Space settings:

| Variable | Required | Description |
|----------|----------|-------------|
| `OPENAI_API_KEY` | Yes | OpenAI API key with GPT‑4 access |

## Deploying to Hugging Face Spaces

1. Create a new Space → select **Docker** as the SDK.
2. Push this repo to the Space.
3. Add `OPENAI_API_KEY` as a Secret in the Space settings.
4. The Space will build and expose the API on port **7860**.

## Local Development

```bash
pip install -r requirements.txt
export OPENAI_API_KEY="your_key"
python app.py
```

The server starts on `http://localhost:7860`. Interactive docs at `/docs`.
