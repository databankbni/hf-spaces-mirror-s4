---
title: AEO GEO RAG Chat
emoji: 🔎
colorFrom: indigo
colorTo: green
sdk: docker
app_port: 7860
pinned: false
---

# AEO/GEO RAG Chat

A retrieval-augmented chat app over 1.19M chunks of crawled AEO/GEO (Answer
Engine Optimization / Generative Engine Optimization) web content, simulating
the "search before answering" flow of ChatGPT/Claude/Gemini — but grounded in
this Space's own knowledge base instead of live web search.

**Pipeline per question:**

1. **Query decomposition** — the selected LLM breaks your question into 4-7
   focused sub-searches (query fanout), date-aware so it doesn't plan searches
   for a stale year. LLM calls retry with backoff so a transient rate-limit
   can't silently collapse the fan-out to a single query.
2. **Retrieval** — each sub-search is embedded with `BAAI/bge-small-en-v1.5`
   and matched against 1.19M chunk embeddings.
3. **RRF fusion + diversity** — hits from all sub-searches are merged with
   Reciprocal Rank Fusion; a soft per-domain cap keeps one domain's
   near-duplicate chunks from swallowing the rerank pool.
4. **Cross-encoder rerank** — the fused candidates are rescored against the
   original question by a selectable reranker. Default is the ModernBERT-based
   **Ettin-150M** (2026 SOTA-per-param, strongest under 600M on MTEB);
   Ettin-17M/68M, GTE-ModernBERT, BGE-base and BGE-v2-m3 are also selectable.
5. **Domain dedup** — only one passage per domain takes a prompt slot, so the
   LLM synthesizes from genuinely independent sources (like a real web search).
6. **Generation** — the selected LLM (**Gemini 3.5 Flash** via OpenRouter, or
   `openai/gpt-oss-120b` via the HF router) answers using only the retrieved
   passages, citing source domains. Sampling matches ChatGPT/Claude defaults
   (temperature 1.0, top_p 1.0; temperature adjustable in the UI).

The right-hand debug panel shows every step live: the planned sub-searches,
each one's retrieved chunks, the RRF/embedding/rerank scores for every
candidate (used and unused), and the exact prompt sent to the model.

Data source: [metehan777/aeo-geo-rag](https://huggingface.co/datasets/metehan777/aeo-geo-rag),
built from [metehan777/cc-aeo-geo-fulltext-CC-MAIN-2026-21](https://huggingface.co/datasets/metehan777/cc-aeo-geo-fulltext-CC-MAIN-2026-21).

## Configuration

- `HF_TOKEN` (required) — Hugging Face token with Inference API access, used to
  download the knowledge base and call `gpt-oss-120b`.
- `OPENROUTER_API_KEY` (optional but recommended) — enables the Gemini models
  for decomposition + generation. When set, Gemini 3.5 Flash becomes the
  default; without it the app falls back to `gpt-oss-120b`.
