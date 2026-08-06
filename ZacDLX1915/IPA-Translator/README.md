---
title: IPA-Translator
emoji: 🎙️
colorFrom: blue
colorTo: purple
sdk: gradio
sdk_version: 4.7.1
app_file: app.py
pinned: false
---

# IPA Translator

Compare **target pronunciation** (what should be said) with **actual pronunciation** (what was heard), using IPA phoneme analysis.

## How it works

| Stage | Model | What it does |
|-------|-------|--------------|
| Transcription | OpenAI Whisper | Converts audio → text |
| Target IPA | eSpeak-ng | Converts text → expected phoneme sequence |
| Actual IPA | Wav2Vec2 | Converts raw audio → heard phoneme sequence |
| Comparison | Sequence alignment | Phoneme-level diff with confidence scores |

## Confidence scores

- **Transcription confidence** — how certain Whisper was about the words
- **Phoneme model confidence** — how certain Wav2Vec2 was about each sound
- **Per-phoneme confidence** — shown as a % badge next to each detected phoneme
