FROM python:3.11-slim

WORKDIR /code

# Build deps for HDF5 (h5ad) + scipy/sklearn wheels. No R: this Space only
# serves a precomputed browser, it never runs the spatial-DE (MERINGUE) path.
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc g++ gfortran libhdf5-dev pkg-config \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# exploreseq app code (with the generic-dataset fixes) + package metadata
COPY pyproject.toml .
COPY app/ ./app/
RUN pip install --no-cache-dir -e . --no-deps

COPY human_da_atlas.yaml .
COPY entrypoint.sh .

# Writable caches for the non-root HF Spaces user (uid 1000)
ENV EXPLORESEQ_CONFIG=/code/human_da_atlas.yaml \
    HF_HOME=/tmp/hf \
    NUMBA_CACHE_DIR=/tmp/numba \
    MPLCONFIGDIR=/tmp/mpl \
    DATA_REPO=elanschonfeld/dopabase-human-data

EXPOSE 7860
CMD ["bash", "entrypoint.sh"]
