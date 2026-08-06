---
title: GOOS Reader Pilot
emoji: 🎧
colorFrom: gray
colorTo: blue
sdk: gradio
sdk_version: 6.20.0
python_version: "3.12"
app_file: app.py
pinned: false
short_description: PDF em áudio para estudo. Vozes Dora-A e Alex-A.
---

# GOOS Reader Pilot

Piloto de validação. Transforma um PDF em um único MP3, com voz gerada pelo
**Kokoro-82M** rodando neste servidor.

Duas vozes: **Dora** (`pf_dora`, speed 0.90) e **Alex** (`pm_alex`, speed 0.90).

PDFs e áudios são apagados automaticamente após 24 horas. Sem login, sem
histórico, sem pagamento.

## Arquitetura

```
app.py        interface (Gradio) — camada fina, sem regra de negócio
core/         motor, reaproveitável integralmente pela PWA comercial
  config.py       toda a configuração
  voices.py       Dora/Alex -> parâmetros do Kokoro
  pdf_extract.py  PDF -> texto bruto
  text_clean.py   limpeza e segmentação
  tts.py          Kokoro real (sem motor simulado)
  audio.py        montagem e MP3
  retention.py    exclusão automática em 24h
selfcheck.py  autoteste que prova o Kokoro real
```

O Kokoro é importado em um único arquivo (`core/tts.py`). Trocar o Gradio por
FastAPI + PWA não toca em nenhum arquivo de `core/`.
