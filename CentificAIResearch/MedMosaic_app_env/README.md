---
title: "MedMosaic: A Challenging Large Scale Benchmark of Diverse Medical Audio"
emoji: 🩺
colorFrom: red
colorTo: gray
sdk: docker
app_port: 7860
license: apache-2.0
short_description: Interactive demo for the MedMosaic medical-audio benchmark
pinned: false
---

# MedMosaic — Benchmark Demo

An interactive demo for the **MedMosaic** medical-audio reasoning benchmark. Pick
a question, listen to the clip, run an audio model, and see how its answer
compares to the ground truth.

## How to use

1. Open the **Run inference** tab.
2. **Choose a model** — the audio model you want to test.
3. **Choose a QA type** — the kind of medical-audio question (heart / lung /
   cough sounds, speech, multi-turn conversations, voice questions, open-ended, …).
4. **Pick a question** — two curated samples are available per QA type.
5. **Play the clip** to hear the audio the model will reason over.
6. Click **Run inference**. You'll see:
   - the model's **reasoning**,
   - its **answer**,
   - the **ground truth**,
   - and the **result** — correct / incorrect for multiple-choice, or a 0–1
     quality score (graded by an LLM judge) for open-ended questions.

The **Explore** tab shows the published benchmark results — the leaderboard,
the speech-vs-sound modality view, and common failure modes.

## What it tests

| Question type | How the answer is scored |
|---|---|
| Multiple-choice (sounds, speech, long-form, multi-turn, voice) | exact option match vs ground truth |
| Open-ended | LLM-as-judge rubric → 0–1 score |

To keep the demo fast and inexpensive, inference is limited to a small set of
curated questions (two per QA type).

## Attribution

Audio clips are from the **MedMosaic** dataset
([CentificAIResearch/MedMosaic](https://huggingface.co/datasets/CentificAIResearch/MedMosaic)),
licensed under **CC BY 4.0** — https://creativecommons.org/licenses/by/4.0/
Changes: clips are resampled to 16 kHz mono for model inference.

App code © Centific, released under **Apache-2.0**.
