---
title: SceneDriveBench Gallery
emoji: 🚗
colorFrom: blue
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
---

# SceneDriveBench — Cosmos-Transfer2.5 results gallery

Showcases the Cosmos-Transfer2.5 transfer grid (2 inputs × 4 prompt-rows × 7
model/step columns). For each cell it shows the **inputs** (RGB + edge control,
plus the binary **mask** for masked columns), the **model output**, and the
**prompt / negative prompt**. Videos stream from the
[`Divyanshudiv/SceneDriveBench`](https://huggingface.co/datasets/Divyanshudiv/SceneDriveBench)
dataset (`cosmos_test/`).

## Interactive notes

Each cell has a **qualitative notes** box. Notes are saved back to the dataset
(`cosmos_test/notes.json`) so everyone who opens the page sees the same notes.

### Enabling shared notes

The Space needs write access to the dataset. In **Space → Settings → Variables
and secrets**, add a secret:

- `HF_TOKEN` — a token with **write** access to `Divyanshudiv/SceneDriveBench`.

Without it, notes are read-only and a banner says so.
