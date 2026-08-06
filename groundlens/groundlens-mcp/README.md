---
title: Groundlens MCP
colorFrom: indigo
colorTo: blue
sdk: gradio
sdk_version: 6.19.0
app_file: app.py
pinned: false
license: apache-2.0
short_description: Deterministic grounding check for RAG and chat (SGI/DGI)
tags:
  - mcp-server-track
---

# Groundlens — remote MCP server

A deterministic **first-stage grounding check** over HTTPS, as a Model Context Protocol connector. Add it once and Claude (web, Desktop, Cowork, mobile) or any MCP client can check whether an answer was actually drawn from its source, in milliseconds, with no model in the scoring path and the same score for the same inputs every time.

It is a filter, not a judge. It has a characterized blind spot and it tells you when to escalate.

Three tools, the same scoring code as `pip install groundlens`:

- **`groundlens_check`** — auto: SGI when you pass context, DGI when you do not.
- **`groundlens_sgi`** — context grounding for RAG (did the answer use the source?).
- **`groundlens_dgi`** — context-free, coarse, with a measured ceiling. Prefer SGI when you have the source.

SGI is a distance ratio, `dist(response, question) / dist(response, context)`: above the threshold the answer engaged the source; below, it may have ignored it. DGI compares the question-to-answer displacement against the direction typical of answers written from a source. Both are pure embedding geometry: explainable, reproducible, cheap. Both hit the same wall, and the wall is published (below).

## What a check means, and what it does not

Each tool returns a plain-language **CHECK**, the same wording used by the `groundlens` library and docs. A failing check:

```
CHECK: Not supported by the document (Semantic Grounding Index - SGI=0.83)
The answer stays closer to the question than to the source, so it may not come
from the document. Check it before trusting it.
Escalate to your second stage, an LLM judge or a human. Geometry cannot settle this one.
[distance to source 0.66, distance to question 0.50]
```

And a passing one, which is the case people get wrong:

```
CHECK: Supported by the document (Semantic Grounding Index - SGI=4.64)
The answer draws on the source and adds detail beyond the question.
Grounding, not facts: a plausible wrong fact in the right frame would pass this
check. Verify facts in a second stage.
[distance to source 0.21, distance to question 0.96]
```

**A pass means the answer is drawn from the source. It does not mean the facts are right.** In-register factual substitution (right frame, wrong number) passes this check by design and must be escalated.

For SGI the check is *Supported / Partly supported / Not supported by the document*; for context-free DGI it is *Looks grounded / Partly grounded / Not grounded*.

## The wall

Bin confabulations by how far they sit from the register of a correct answer, and every embedding-similarity detector, this one included, declines toward chance as the answer moves *into* register. At the in-register end classic encoders reach AUROC 0.62 to 0.68 and raw cosine 0.595. With authorship held constant the directional score reaches 0.606, and the ceiling of the whole class is about 0.68.

Entailment does not decline: across the same bins it holds 0.836, 0.786, 0.837, 0.719, 0.887, and it is strongest exactly where geometry is weakest. **Entailment is the recommended second stage.** This tool runs first, for free, on everything, and hands over what it cannot settle.

Full write-up: *The Register Wall: What Similarity-Based Hallucination Detectors Actually Measure* (under review). Read it before relying on any similarity-based detector, including this one.

## MCP endpoint

```
https://<this-space>.hf.space/gradio_api/mcp/sse
```

## Add it to Claude (claude.ai / Desktop / Cowork)

1. Open **Settings → Connectors → Add custom connector**.
2. Paste the MCP endpoint URL above. Leave auth empty (this connector is authless).
3. Save. Three tools appear: `groundlens_check`, `groundlens_sgi`, `groundlens_dgi`.

Then ask Claude to verify its own answers, e.g. *"Answer this from the document, then call groundlens_sgi on your answer against the passage you used."*

## Add it to Cursor / other MCP clients

```json
{
  "mcpServers": {
    "groundlens": {
      "url": "https://<this-space>.hf.space/gradio_api/mcp/sse"
    }
  }
}
```

## Try it in the browser

The tabs above (**Check / SGI / DGI**) are a live demo. Paste a question, an answer, and (optionally) a source passage to see the check and score. To see the blind spot, copy a source passage into the answer and change one number: the check will pass, and it will tell you why that is not enough.

---

Groundlens: <https://groundlens.dev> · code: <https://github.com/groundlens-dev/groundlens-mcp>
The geometry behind SGI: arXiv:2512.13771 · the model dynamics: arXiv:2603.13259 · what this method cannot do, and why: *The Register Wall* (under review).
