"""
Single-process entrypoint — one FastAPI app serves BOTH the React frontend and
the inference API on the same origin (so the browser fetches /predict etc.
with no CORS / second service). Ideal for a single Hugging Face Space.

Run:
  uvicorn app:app --host 0.0.0.0 --port 7860        # Space / Docker
  uvicorn app:app --reload --port 8000              # local dev

Routes:
  GET /                       -> React UI (MedMosaic.jsx via Babel-standalone)
  GET /front_end/MedMosaic.jsx-> the JSX source (static)
  GET /qa_types /models /questions/{t} /audio/{t}/{i}   (from src.backend.server)
  POST /predict
"""

from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from src.backend import config
from src.backend.server import app   # the API app (routes already attached)

FRONT_DIR = config.SRC_DIR / "front_end"


class NoCacheStaticFiles(StaticFiles):
    """Serve the JSX with `Cache-Control: no-cache` so browsers revalidate
    (via ETag) on every load — a new deploy is picked up immediately instead
    of running a stale, cached MedMosaic.jsx. Revalidation is cheap (304 when
    unchanged); only the file body is re-sent when it actually changes."""

    async def get_response(self, path, scope):
        resp = await super().get_response(path, scope)
        resp.headers["Cache-Control"] = "no-cache, must-revalidate"
        return resp


# serve the JSX (and any sibling assets) as static files
app.mount("/front_end", NoCacheStaticFiles(directory=str(FRONT_DIR)), name="front_end")

# React 18 (UMD) + Babel-standalone transpile the single-file component in the
# browser. window.MM_BACKEND="" -> same-origin API calls.
INDEX_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <!-- Google tag (gtag.js) -->
  <script async src="https://www.googletagmanager.com/gtag/js?id=G-W0PWKTFD1G"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){dataLayer.push(arguments);}
    gtag('js', new Date());
    gtag('config', 'G-W0PWKTFD1G');
  </script>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>MedMosaic — benchmark explorer</title>
  <script crossorigin src="https://unpkg.com/react@18/umd/react.production.min.js"></script>
  <script crossorigin src="https://unpkg.com/react-dom@18/umd/react-dom.production.min.js"></script>
  <script src="https://unpkg.com/@babel/standalone@7/babel.min.js"></script>
  <style>html,body{margin:0;background:#FCFBFA}#mm-loading{font-family:ui-monospace,Menlo,monospace;color:#7C746C;padding:40px}</style>
</head>
<body>
  <div id="root"><div id="mm-loading">Loading MedMosaic…</div></div>
  <script>window.MM_BACKEND = "";</script>
  <script type="text/babel" data-presets="react" src="/front_end/MedMosaic.jsx"></script>
  <script type="text/babel" data-presets="react">
    ReactDOM.createRoot(document.getElementById("root"))
      .render(React.createElement(window.MedMosaicApp));
  </script>
</body>
</html>"""


@app.get("/", response_class=HTMLResponse)
def index():
    # no-cache so the shell HTML (which references the JSX) always revalidates
    return HTMLResponse(INDEX_HTML, headers={"Cache-Control": "no-cache, must-revalidate"})
