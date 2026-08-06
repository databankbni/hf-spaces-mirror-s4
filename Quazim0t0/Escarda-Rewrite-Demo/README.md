---
title: Escarda-Rewrite
emoji: 🔧
colorFrom: indigo
colorTo: purple
sdk: gradio
sdk_version: 5.9.1
python_version: "3.12"
app_file: app.py
pinned: false
license: apache-2.0
models:
- Quazim0t0/Escarda-Rewrite
- Quazim0t0/Escarda-86M-Identity
---

# Escarda-Rewrite → Escarda-Identity

A two-stage demo:

1. **Escarda-Rewrite (86M)** rewrites your raw question into an optimized, role-grounded
   instruction prompt (persona + task + clarifying questions).
2. That rewritten prompt is sent to **Escarda-86M-Identity (86M)**, which answers it.

You see both the rewritten query and the downstream answer.

If `Escarda-86M-Identity` is private, set an `HF_TOKEN` Space secret with read access.
