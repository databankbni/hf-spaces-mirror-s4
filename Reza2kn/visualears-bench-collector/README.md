---
license: apache-2.0
title: VisualEars Bench Collector
emoji: 📊
colorFrom: blue
colorTo: green
sdk: docker
app_port: 7860
pinned: false
short_description: Collects VisualEars cross-device ASR bench results
---
POST a benchmark JSON to `/collect` and it appends rows to the HF dataset
`Reza2kn/visualears-bench-results` (`results.csv`). `GET /` shows the live table; `GET /results.csv` returns the CSV.
