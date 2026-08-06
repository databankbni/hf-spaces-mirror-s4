---
title: BA Agent RL Environment and Benchmark
short_description: RL env & benchmark for enterprise BA agents
colorFrom: purple
colorTo: indigo
sdk: docker
pinned: false
app_port: 8000
base_path: /web
tags:
  - openenv
  - rl-environment
  - business-analysis
  - requirements-engineering
  - benchmark
---

# BA Agent RL Environment and Benchmark

**Enterprise RL environment for Business Analyst (BA) agents.** Agents run a
four-stage requirements-engineering pipeline over real production work-item
specs and earn dense per-step rewards for valid pipeline behaviour plus a
benchmark-aligned terminal score on the generated user stories.

Inspired by [`CentificAIResearch/ehr-clinical-agent-rl-env`](https://huggingface.co/spaces/CentificAIResearch/ehr-clinical-agent-rl-env) (clinKriya) but built for the requirements-generation domain.

## RL formulation

| | |
|---|---|
| **Episode** | one feature / work-item from the BA Agent Bench dataset |
| **Action** | `EXTRACT`, `INTERVIEW`, `GRAPH`, `STORY_GEN`, `FINISH` + free-text/JSON payload |
| **Observation** | feature title + description + list of input documents + current stage + available actions + prior outputs |
| **Horizon** | up to `max_steps=12` (default), terminal on `FINISH` |
| **Multi-agent** | single-agent; one episode = one feature |

### Reward shape

**Dense per-step shaping** (every action):

| component | value |
|---|---|
| `format_ok` | +0.05 |
| `format_partial` | +0.02 |
| `format_fail` | -0.10 |
| `content_grounded` (payload tokens overlap input docs ≥ 10%) | +0.05 |
| `count_match` (STORY_GEN n vs golden n) | up to +0.05 |
| `efficiency_step` | +0.02 |
| `redundant_action` | -0.05 |
| `out_of_order` | -0.10 |
| `early_finish` | -0.10 |
| `step_limit` | -0.10 |

**Terminal composite at `FINISH`** — benchmark-aligned LLM judge (OpenRouter / GPT-4o)
with a deterministic heuristic fallback:

| metric | weight |
|---|---|
| Alignment | 35% |
| Coherence | 24% |
| Completeness | 18% |
| Compliance | 10% |
| Testability | 9% |
| Spec Quality | 4% |

Plus `+0.05` completion bonus and `-0.10` for missing STORY_GEN.

Total episode reward = Σ(step rewards) + terminal reward. Range ~ `[-0.3, +1.2]`.

## Repository layout

```
.
├── README.md
├── Dockerfile           # build container for HF Space / local
├── openenv.yaml         # OpenEnv spec
├── pyproject.toml
├── ba_agent_env/        # action / observation / state models
│   └── models.py
├── server/              # OpenEnv FastAPI server
│   ├── app.py
│   ├── ba_agent_environment.py
│   ├── reward.py        # shaped + terminal reward
│   └── dataset.py       # pulls tasks from CentificAIResearch/BA-Agent-Bench
├── ui/index.html        # in-browser pipeline runner
├── client.py            # HTTP client for /reset, /step
├── verifier.py          # offline scorer over every task
├── train.py             # PPO-style training loop reference
└── baseline_eval.py     # frontier-LLM leaderboard runner
```

## Dataset

Tasks pulled from [`CentificAIResearch/BA-Agent-Bench`](https://huggingface.co/datasets/CentificAIResearch/BA-Agent-Bench) — an 8-feature stratified subset of the full BA Agent Bench covering Customs Client ID processing, Commencement configuration, Brokerage Cargo Reports, Cargo Reporting, TIN / OEM Client ID re-issue, Reference File Processing, OEM Client ID app improvement, and Shipment-level Underbond.

## Quick start

```bash
# 1. build + run the env locally
docker build -t ba-agent-rl-env:latest .
docker run -p 8000:8000 -e OPENROUTER_API_KEY=$OPENROUTER_API_KEY ba-agent-rl-env:latest

# 2. drive it from Python
python client.py
```

### Train (reference loop)

```bash
python train.py --policy stub --episodes 5
python train.py --policy openrouter --model openai/gpt-4o-mini --episodes 5
```

### Evaluate a frontier LLM

```bash
OPENROUTER_API_KEY=... python baseline_eval.py --model openai/gpt-4o
```

### Wire into RLEaaS

In the RLEaaS catalog: **+ Add Environment → Import → HuggingFace → paste this Space URL**.
The backend clones the Space into `hf_spaces/<name>/` and registers the env so it
appears next to clinKriya, sales-revops, and the other OpenEnv environments.

## Web UI

`GET /web` serves an in-browser pipeline runner: task picker, 6-stage tracker,
input-document tabs, action payload editor, generated/golden side-by-side, and
a live composite-score breakdown with weighted-metric bars.

## API

| method | path | body |
|---|---|---|
| `POST` | `/reset` | `{}` |
| `POST` | `/step` | `{ "action": { "action_type": "EXTRACT \| INTERVIEW \| ... \| FINISH", "payload": "..." } }` |
| `GET`  | `/state` | – |
| `GET`  | `/api/tasks` | – |
| `GET`  | `/api/tasks/{task_id}` | – |
| `WS`   | `/ws` | persistent session |

## Full benchmark

This space hosts the runnable environment + leaderboard harness.
The full BA Agent Bench (multi-model scoring, leaderboard, evaluation suite) lives at:

- **Portal:** [centific.com/benchmark/agentic-rl/1#start](https://www.centific.com/benchmark/agentic-rl/1#start)
- **Dataset:** [`CentificAIResearch/BA-Agent-Bench`](https://huggingface.co/datasets/CentificAIResearch/BA-Agent-Bench)

## License

CC-BY-4.0 — free to use with attribution.
