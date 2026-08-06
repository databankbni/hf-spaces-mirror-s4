---
title: LFM2.5-230M Server
emoji: 🚀
colorFrom: blue
colorTo: green
sdk: docker
app_port: 7860
pinned: false
license: apache-2.0
---

# LFM2.5-230M Inference Server

Fast LFM2.5-230M server powered by llama.cpp (AVX-512).

- Model: LiquidAI/LFM2.5-230M-Q4_0.gguf (Q4_0 quantized)
- Backend: llama.cpp compiled with -O3 -march=native
- Clean output (no timing spam)
