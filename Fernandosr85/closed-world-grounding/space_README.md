---
title: Closed-World Grounding — RASopathy Fabrication Viewer
emoji: 🧬
colorFrom: green
colorTo: red
sdk: gradio
sdk_version: 5.0.0
app_file: app.py
pinned: false
license: mit
---

# Closed-World Grounding — fabrication viewer

Interactive companion to the [closed-world-grounding](https://github.com/Fernandosr85/closed-world-grounding)
benchmark. For any of the 163 RASopathy Tier-1 variants, it shows the **ungrounded**
model output next to the **grounded** (closed-world) one, with every detected
fabrication highlighted inline — invented HGVS c. notation, wrong evidence values,
misattributed citations, and clinical P/LP over-assertions.

The viewer reads the benchmark's saved outputs (`results/tier1_benchmark_detail.json`),
so it shows the exact model responses that produced the published numbers. No API key,
no live generation.

Toggle **Adjudicate detector false positives** to see the raw-vs-adjudicated finding:
the grounded arm's clinical flags are hedged/negated phrasings the high-recall detector
over-triggers on — turning adjudication on removes them and the grounded arm goes clean.

Built for the Built with Claude: Life Sciences hackathon (Researcher track).
