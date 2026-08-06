FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN apt-get update && apt-get install -y --no-install-recommends \
        libexpat1 \
        libgomp1 \
        git \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir -r requirements.txt

COPY data/ data/

EXPOSE 7860

CMD git clone --depth 1 https://huggingface.co/spaces/jriffard/geodashboard /tmp/space \
    && cp -r /tmp/space/notebooks . \
    && voila \
        --no-browser \
        --port=7860 \
        --Voila.ip=0.0.0.0 \
        --VoilaConfiguration.show_tracebacks=True \
        --strip_sources=True \
        notebooks/
