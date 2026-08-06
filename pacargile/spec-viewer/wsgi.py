"""Single-worker WSGI entry point for Docker and Hugging Face Spaces."""

from __future__ import annotations

import os
from pathlib import Path

from app import build_viewers, make_dash_app
from catalog import SPECTRA


prepared_data = Path(os.environ.get("PREPARED_DATA", "data/prepared"))
max_samples = int(os.environ.get("MAX_SAMPLES", "4000"))

dash_app = make_dash_app(build_viewers(prepared_data, max_samples=max_samples))
server = dash_app.server


@server.get("/healthz")
def healthcheck():
    return {"status": "ok", "spectra": len(SPECTRA)}
