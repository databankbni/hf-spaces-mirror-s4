FROM argilla/argilla-hf-spaces:v2.8.0

USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends sqlite3 \
    && rm -rf /var/lib/apt/lists/*
USER argilla

COPY .oauth.yaml /home/argilla/
COPY app.py /home/argilla/app.py
COPY Procfile /home/argilla/Procfile
COPY wait_for_services.sh /home/argilla/wait_for_services.sh

ENV ARGILLA_ENABLE_SHARE_YOUR_PROGRESS=1
ENV ARGILLA_SHOW_HUGGINGFACE_SPACE_PERSISTENT_STORAGE_WARNING=false
ENV UVICORN_APP=app:app
ENV REINDEX_DATASETS=0
