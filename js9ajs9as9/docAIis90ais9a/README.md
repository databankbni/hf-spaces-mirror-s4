---
title: DokterAI
emoji: 🩺
colorFrom: green
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
short_description: Agentic evidence-based medical chatbot (PubMed+LLM)
---

# 🩺 DokterAI

An **agentic, multi-turn** medical information chatbot. It is the conversational
successor to the *ClearVoice* fact-checker: instead of a fixed
claim-in / verdict-out pipeline, an LLM (`gemma-4-31b` via a Cerebras proxy)
drives the conversation and calls tools when it needs evidence.

## How it works

```
User ── chat ──► [Input guardrail: emergency?] ──► Agentic loop (gemma-4-31b)
                                                        │  decides per turn:
                                                        │  • ask a clarifying question
                                                        │  • call search_pubmed(query)
                                                        │  • answer with [PMID] citations
                                                        ▼
                                     search_pubmed  ──►  NCBI Entrez (live)
                                     + PubMedBERT rerank (top-k relevant abstracts)
                                                        ▼
                              [Output guardrail: citation grounding] ──► reply + sources
```

### Design principles (hardened over ClearVoice)
- **Facts are never free-form.** The system prompt forces a `search_pubmed`
  call before any medical claim; the LLM cannot answer from memory.
- **Query rewriting is built in.** The model turns colloquial claims into proper
  English/MeSH queries (fixes ClearVoice's #1 retrieval bug).
- **Evidence weighting.** Each paper is tagged by study type (meta-analysis, RCT,
  cohort…) and year so answers can reflect evidence strength.
- **Grounding guardrail.** Medical answers without a `[PMID: …]` citation are
  flagged before display.
- **Safety first.** Emergency phrases short-circuit to a 119 / IGD referral.
- **Multi-turn memory.** Per-session history enables follow-ups and clarifying
  questions.

## Configuration (Space secrets / variables)

| Name | Type | Purpose |
|---|---|---|
| `LLM_API_TOKEN` | secret | HF token to reach the private Cerebras-proxy Space |
| `LLM_BASE_URL` | variable | proxy base URL (`…/v1`) |
| `LLM_MODEL` | variable | `gemma-4-31b` |
| `NCBI_EMAIL` | variable | contact email for NCBI Entrez |
| `NCBI_API_KEY` | secret | *(optional)* raises PubMed rate limit |

## Endpoints
- `GET /` — chat UI
- `POST /api/chat` — `{session_id, message}` → `{reply, sources, actions}`
- `POST /api/reset` — clear a session
- `GET /health`

> ⚕️ DokterAI provides educational information from scientific literature and is
> **not** a substitute for professional medical care.
