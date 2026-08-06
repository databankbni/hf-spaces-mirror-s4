---
title: NutriChat Paper
emoji: 🚀
colorFrom: purple
colorTo: green
sdk: docker
app_port: 7860
pinned: false
short_description: 'The NutriChat app for my research paper. '
---

Check out the configuration reference at https://huggingface.co/docs/hub/spaces-config-reference

## Run with Docker

Create a local `.env` file from `.env.example`, then set `NVIDIA_API_KEY`.

```bash
docker compose up --build
```

Open http://localhost:7860.

If port `7860` is already in use, set another host port in `.env`:

```bash
HOST_PORT=7861
```

Then open http://localhost:7861.

## Reproducible Local Environment

This project is standardized on Python 3.12. The exact Python dependency
resolution is stored in `uv.lock`.

Install the locked environment:

```bash
uv sync --locked
```

Run the app:

```bash
uv run python app.py
```

If you need pip-compatible requirement files, regenerate them from `uv.lock`
rather than editing them by hand:

```bash
uv export --format requirements.txt --locked --no-dev --no-emit-project --no-hashes --output-file requirements.txt
uv export --format requirements.txt --locked --no-dev --no-emit-project --no-hashes --prune torch --output-file requirements-docker.txt
```

`requirements-docker.txt` intentionally excludes `torch`; the Dockerfile
installs the pinned CPU PyTorch wheel first.

## Runtime Artifacts

The retrieval index used by the app is stored in non-executable files:

- `artifacts/index_sentence_15_no_overlap/chunks.jsonl`
- `artifacts/index_sentence_15_no_overlap/embeddings.npy`
- `artifacts/index_sentence_15_no_overlap/manifest.json`

The manifest records the chunking strategy, embedding model, embedding shape,
dtype, and SHA256 checksums for the artifact files.
