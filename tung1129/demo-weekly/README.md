---
title: Demo Weekly
emoji: 📈
colorFrom: gray
colorTo: purple
sdk: docker
app_port: 7860
pinned: false
short_description: Weekly reflection engine demo for Lifestylo
---

# Lifestylo Weekly Reflection Engine (Demo)

A demo implementation of the **Weekly Report** as a personal reflection engine — not a chronological event list, but a report that answers:

- What kind of week was this?
- Why did it unfold this way?
- What should I take away?

## Architecture

```
User Data → Analysis Layer (code) → Memory/RAG (Qdrant) → Reflection Agent (+tools) → UI
```

### Design principle: YAGNI

The analytical work — baselines, deltas, cross-domain correlations, contradiction detection — is **deterministic Python**. It is cheap, testable, and cannot hallucinate numbers.

The LLM adds value in one place: turning pre-computed patterns into a natural, human-like weekly reflection. If the agent needs more detail, it calls **tools** (`get_metric_history`, `search_memory`) — not a fleet of domain-specific agents.

### Old vs new report

| Old approach | This demo |
|---|---|
| Chronological list of events | Thematic reflection |
| Generic insights ("you slept less") | Cross-domain patterns with evidence |
| Single prompt over raw data | Code computes patterns; agent narrates |
| No memory | Qdrant retrieves similar past moments |

## Stack

- **FastAPI** — API + static UI
- **PostgreSQL** — structured life data
- **Qdrant** — RAG memory layer
- **PydanticAI** — single reflection agent with structured output
- **OpenAI** — chat model + `text-embedding-3-small`

## Quick start

### 1. Start infrastructure

```bash
docker compose up -d
```

### 2. Configure environment

```bash
cp .env.example .env
# Set OPENAI_API_KEY in .env
```

### 3. Install and run

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 4. Seed and generate

Open http://localhost:8000 — click **Seed demo data**, pick a week, click **Generate report**.

Or via CLI:

```bash
python scripts/seed.py
python scripts/demo.py --week-start 2026-03-16
```

Week starting **2026-03-16** is the synthetic "stress crunch" week with planted sleep/mood/work correlations.

## API

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/seed` | Reset DB, seed synthetic data, index Qdrant |
| GET | `/api/users` | List users |
| GET | `/api/users/{id}/weeks` | Available weeks |
| POST | `/api/reports/generate` | Run full pipeline |
| GET | `/api/reports/{id}` | Fetch stored report |

## Synthetic data

Five weeks for demo user **Alex Rivera**, with deliberate correlations:

- Week of Mar 16: high workload → less sleep → lower mood → missed habits
- Goals drift (10K training vs low workouts, screen-time goal vs missed evening reads)
- Journal entries tagged with stress/work/deadline on crunch days

## Project layout

```
app/
  analysis/       # Deterministic pattern detection (no LLM)
  memory/         # Qdrant RAG layer
  agent/          # Single PydanticAI reflection agent + tools
  pipeline/       # Orchestration and ranking
  seed/           # Synthetic data generator
  api/            # FastAPI routes
  static/         # Web UI
scripts/
  seed.py
  demo.py
```

## Why one agent, not five?

Per [YAGNI](https://en.wikipedia.org/wiki/You_aren%27t_gonna_need_it): domain-specialized agents were speculative complexity. The real work is code. The agent narrates. Tools cover the edge case where the agent needs extra detail. Specialized agents can be added later only if a concrete need appears.
