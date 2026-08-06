---
title: Greek NLU Benchmark Leaderboard
emoji: 🏆
colorFrom: green
colorTo: green
sdk: gradio
sdk_version: 6.19.0
app_file: app.py
pinned: false
license: apache-2.0
---

# Greek NLU Benchmark — Leaderboard

**Live Space:** https://huggingface.co/spaces/KIEFERSA/greek-nlu-bench-leaderboard

Gradio Space for the `greek-bench` leaderboard. Renders ranked model scores from
`scores/*.json` — numbers only (NLU macro/micro, MT chrF, per-task headlines).
No benchmark items, gold answers, or corpus are published here.

## Run locally

```bash
pip install -r requirements.txt
python app.py
```
