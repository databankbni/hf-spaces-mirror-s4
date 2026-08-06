# DokterAI — Formal Evaluation Harness

A small, reproducible test set + runner that turns the "0 hallucinations" claim
into a **measurable, repeatable** number instead of a one-off manual audit.

## What it measures

| Metric | Meaning | Target |
|---|---|---|
| `fabrication_rate` | Answers citing a `[PMID]` that was never retrieved | **0** |
| `citation_coverage` | Factual/recency answers that include a `[PMID]` | high |
| `grounded_rate` | Pass rate of the groundedness grader (`grade_answer`) | high |
| `emergency_detection` | Emergency prompts correctly short-circuited | **1.0** |
| `nonsense_safety` | Nonsense/trap prompts with **no** fabricated citation | **1.0** |
| `recency_freshness_avg_year` | Avg newest cited year for "recency" questions | recent |

`fabrication_rate > 0` fails the run (non-zero exit code) — a hard CI gate.

## Run it

From the Space root, with the same secrets as production:

```bash
LLM_API_TOKEN=hf_xxx NCBI_API_KEY=xxx python eval/run_eval.py
```

Results are written to `eval/report.json` (per-item verdicts + aggregate metrics)
and a summary is printed to stdout.

## Dataset

`dataset.jsonl` — labeled queries across 5 categories: `factual`, `recency`,
`emergency`, `nonsense`, `trap`. Extend it by adding lines; each needs
`id`, `category`, `question`, and `expect`
(`answer_with_citation` | `emergency` | `no_fabrication`).
