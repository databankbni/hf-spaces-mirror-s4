FROM python:3.12-slim

WORKDIR /app

# unbuffered stdout so startup/error logs actually show up in the Space's log viewer
ENV PYTHONUNBUFFERED=1

# Pure Python stdlib — same engine as the local Mac tool, no pip deps.
COPY bm3/ ./bm3/
COPY app.py gui_remote.html ./

# data/ (bm3_index.json + templates/*.bm3) is pushed by tool/push_to_hf.py via
# the Hugging Face Hub API. Every push is a commit to this repo, which is what
# triggers this rebuild, so COPY here always picks up the latest data — it
# must exist in the repo at least once (via push_to_hf.py) before this builds.
RUN mkdir -p /app/data/templates
COPY data/ ./data/

EXPOSE 7860
CMD ["python3", "app.py"]
