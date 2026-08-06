---
title: DeployCraft AI
colorFrom: indigo
colorTo: gray
sdk: gradio
app_file: app.py
pinned: false
license: mit
---

#  DeployCraft AI
### AI-Powered MLOps Architecture Designer


An interactive Hugging Face Space that turns a handful of high-level
infrastructure choices into a complete, production-ready deployment
blueprint: an AI-reasoned architecture explanation, a Mermaid diagram,
real deployment manifests (Docker Compose / Kubernetes / Cloud Run), a
CI/CD workflow, Security/Monitoring/Cost reports, and an Architecture
Score — all packaged into one downloadable ZIP.

Built for recruiters and engineers to interact with directly: pick your
stack on the left, click **Generate Blueprint**, and get a reviewable,
downloadable deployment plan on the right.

## 🔗 Live Demo

🤗 Hugging Face

https://huggingface.co/spaces/Upshivam786/deploycraft-ai

💻 GitHub

https://github.com/Upshivam786/deploycraft-ai

## 📸 Screenshot

_No screenshot yet — recommended before publishing. Save one (e.g. the
Architecture Score or AI Insights tab) as `assets/screenshot.png` and
uncomment the line below:_

<!-- ![App screenshot](assets/screenshot.png) -->

## ✨ What it does

1. **You configure** — application framework, cloud provider, deployment
   target, database, vector database, cache, CI/CD, monitoring,
   authentication, expected traffic, budget, and HA requirements.
2. **Deterministic rules** (`rules/`) decide what infrastructure that
   implies — which services are active, how they connect, what each
   container needs (image, ports, env vars, volumes).
3. **An AI reasoning layer** (`advisor/`) explains *why* those choices
   fit — deployment target rationale, database/vector-DB fit,
   scalability/HA/security/monitoring recommendations, risks, and
   alternatives — via a free Hugging Face Inference API model (or a
   deterministic mock when no API token is configured, so the app is
   fully usable out of the box).
4. **Template-driven generators** (`generator/`) render all of the above
   into real artifacts. The AI is *never* used to generate YAML —
   infrastructure code is 100% deterministic Jinja2 templates, informed
   by the rules layer. This keeps the generated manifests trustworthy
   and hallucination-free.
5. Everything is scored (0–100, five categories) and packaged into a ZIP.

## 🖥️ Using the Space

| Tab | What you get |
|---|---|
| 🏆 Architecture Score | Overall + Security/Scalability/Reliability/Cost Efficiency/Observability scores |
| 🧠 AI Insights | Click **🎙 Explain This Architecture** for a plain-English summary, plus the full structured reasoning (rationale, recommendations, risks, confidence, decision trace) |
| 🧭 Architecture Diagram | A copyable Mermaid `graph TD` of your system |
| 📦 Deployment Artifact | Real manifests for your selected target (see below) |
| 🔁 GitHub Actions | A CI/CD workflow whose build/push/deploy steps adapt to your deployment target |
| 🔒 Security Report | Config checklist + AI-identified recommendations + risks |
| 📊 Monitoring | Healthcheck inventory (from the same catalog used to generate containers) + AI recommendations |
| 💰 Cost Estimate | Rough monthly cost across GCP/AWS/Azure side by side |

Click **⬇️ Download ZIP** to get everything as files.

### Deployment targets

| Target | Status | What's generated |
|---|---|---|
| Docker Compose | ✅ | `docker-compose.yml` — app + active cache/database/vector-DB containers |
| Kubernetes | ✅ | Namespace, Deployments, Services, Ingress (TLS), ConfigMaps, Secrets, HPA, PVCs — one manifest set per active service |
| Cloud Run | ✅ | A Knative Service YAML for the app, with autoscaling and Secret Manager references for sensitive env vars |
| Azure Container Apps | ⏳ | Not yet implemented — the app tells you so honestly rather than pretending |
| AWS ECS | ⏳ | Not yet implemented |

## 🚀 Running locally

```bash
pip install -r requirements.txt
python app.py
```

Opens at `http://localhost:7860`. No database, no Docker, no external
services required to run the tool itself — it's a stateless Gradio app.

## 🔑 Enabling real AI reasoning (optional)

Without any configuration, the app uses a deterministic mock in place of
a live model call, so every feature works immediately. To use a real
Hugging Face Inference API model instead:

1. Get a Hugging Face access token: https://huggingface.co/settings/tokens
2. Set it as an environment variable (locally) or a **Space Secret**
   (on Hugging Face Spaces) named `HF_API_TOKEN`.
3. Optionally set `HF_MODEL_ID` to override the default model
   (`meta-llama/Llama-3.1-8B-Instruct`). If the requested model has no
   live chat-completion provider available, the app automatically checks
   a short list of known-good fallback models and explains the switch —
   see `advisor/llm_client.py` for the exact list.

If the token is missing, invalid, or the API call fails for any reason,
the app falls back to a clearly-labeled minimal response rather than
breaking — every AI-derived report shows its source as **"Hugging Face
LLM"**, **"Offline Example Reasoning"**, or **"AI Reasoning Unavailable
(baseline guidance shown)"**, matching exactly what's displayed in the
app's AI Insights tab.

## 🧱 Project structure

```
ai-mlops-designer/
├── app.py                     # Gradio UI + BlueprintController (orchestration only)
├── rules/                     # Deterministic decisions — single source of truth
│   ├── deployment_rules.py       architecture graph (nodes/edges)
│   ├── service_catalog.py        container images/ports/env/volumes per service
│   ├── kubernetes_rules.py       k8s-specific sizing, ConfigMap/Secret split
│   └── scoring_rules.py          Architecture Score heuristics
├── advisor/                   # AI reasoning layer — narrative only, never YAML
│   ├── llm_client.py              real HF Inference client + offline mock
│   ├── prompt_builder.py          builds the structured JSON-schema prompt
│   └── architecture_advisor.py    orchestrates + parses + falls back safely
├── generator/                 # Deterministic rendering — Jinja2 templates
│   ├── targets/                   one module per deployment target
│   │   └── kubernetes/               one module per Kubernetes resource kind
│   ├── mermaid_generator.py
│   ├── github_actions_generator.py
│   ├── security_generator.py / monitoring_generator.py / cost_generator.py
│   └── zip_generator.py
├── templates/                  # Jinja2 templates (.j2) for every generated file
├── tests/                      # Regression tests (plain unittest, no extra dependency)
└── utils/                      # Shared types: InfraConfig, Blueprint, ArchitectureAdvice, ...
```

Run tests with:

```bash
python -m unittest discover -s tests
```

**Design principle:** `rules/` decides, `advisor/` explains, `generator/`
renders. The AI touches only narrative fields (`ArchitectureAdvice`) —
every YAML/JSON artifact is produced by Jinja2 templates fed by
deterministic rules, so infrastructure output is reproducible and
reviewable, not hallucinated.

## 🌐 Deploying to Hugging Face Spaces

1. Push this repository to GitHub (or directly to a Space's git remote).
2. Create a new Space at https://huggingface.co/new-space with:
   - **SDK:** Gradio
   - **Hardware:** CPU Basic (no GPU required — this app only calls a
     remote inference API, it doesn't run any model locally)
3. Push this code to the Space's git repository (or link your GitHub repo).
4. *(Optional)* Add `HF_API_TOKEN` under **Settings → Repository secrets**
   for real AI reasoning instead of the offline mock.
5. The Space builds automatically from `requirements.txt` and launches
   `app.py`.

## 🛠️ Tech stack

Python 3.11 · Gradio · Jinja2 · Hugging Face Inference API · `requests`

No FastAPI, no database, and no Docker are required to *run this tool* —
those are things it *generates* for your project, not dependencies of
its own.
