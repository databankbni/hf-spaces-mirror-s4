"""SceneDriveBench — Cosmos-Transfer2.5 results gallery (Hugging Face Space).

A single FastAPI app that:
  * renders a gallery of the 56-cell grid (2 inputs x 4 rows x 7 columns),
    showing per cell: the inputs (RGB + edge control, plus mask when the column
    is masked), the model output, and the prompt / negative prompt;
  * exposes a tiny notes API so viewers can write qualitative notes that are
    persisted to the dataset repo (cosmos_test/notes.json) and shown to everyone.

Videos stream directly from the dataset's resolve URLs; only notes.json is
written back. Persistence uses the HF token provided as the Space secret HF_TOKEN
(must have write access to the dataset). Without a token the notes are read-only
(in-memory) and a banner says so.
"""

from __future__ import annotations

import json
import os
import threading
from html import escape

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse

import grid

DATASET = grid.DATASET
NOTES_PATH = "cosmos_test/notes.json"

# Accept several env var names so a Space-secret naming mismatch can't silently
# disable writes. Add ONE of these as a Space secret with dataset-write access.
_TOKEN_ENV_NAMES = ("HF_WRITE_TOKEN", "WRITE_TOKEN", "HF_TOKEN", "HUGGINGFACE_TOKEN")


def _find_token() -> str | None:
    for name in _TOKEN_ENV_NAMES:
        v = os.environ.get(name)
        if v and v.strip():
            print(f"[notes] using token from ${name}")
            return v.strip()
    print(f"[notes] no token env found; checked {_TOKEN_ENV_NAMES}")
    return None


HF_TOKEN = _find_token()

app = FastAPI(title="SceneDriveBench Gallery")

# ───────────────────────── notes persistence ─────────────────────────
# notes.json maps cell_id -> {"text": str, "updated": iso8601}. Loaded from the
# dataset on startup, written back on every save. A lock serializes writers.
_lock = threading.Lock()
_notes: dict[str, dict] = {}


def _load_notes() -> dict:
    try:
        from huggingface_hub import hf_hub_download
        p = hf_hub_download(DATASET, NOTES_PATH, repo_type="dataset",
                            token=HF_TOKEN, force_download=True)
        return json.load(open(p))
    except Exception as e:
        print(f"[notes] none loaded ({e}); starting empty")
        return {}


def _save_notes() -> bool:
    if not HF_TOKEN:
        return False
    try:
        from huggingface_hub import HfApi
        api = HfApi()
        data = json.dumps(_notes, indent=2).encode()
        api.upload_file(path_or_fileobj=data, path_in_repo=NOTES_PATH,
                        repo_id=DATASET, repo_type="dataset", token=HF_TOKEN,
                        commit_message="Update qualitative notes")
        return True
    except Exception as e:
        print(f"[notes] save failed: {e}")
        return False


def _startup_bg():
    """Load notes in a background thread so the server is ready instantly and
    HF's health probe never waits on a (possibly slow) dataset download."""
    global _notes
    try:
        _notes = _load_notes()
        print(f"[notes] loaded {len(_notes)} entries; writable={bool(HF_TOKEN)}")
    except Exception as e:
        print(f"[notes] background load failed: {e}")


@app.on_event("startup")
def _startup():
    threading.Thread(target=_startup_bg, daemon=True).start()


@app.get("/healthz")
def healthz():
    """Instant readiness probe — no work, no network."""
    return {"ok": True}


@app.get("/api/status")
def status():
    """Diagnostic: which token env names are present (values never exposed)."""
    present = [n for n in _TOKEN_ENV_NAMES if os.environ.get(n, "").strip()]
    return JSONResponse({
        "writable": bool(HF_TOKEN),
        "token_env_present": present,
        "notes_count": len(_notes),
    })


@app.get("/api/notes")
def get_notes():
    return JSONResponse(_notes)


@app.post("/api/notes")
async def post_note(req: Request):
    body = await req.json()
    cid = body.get("id", "").strip()
    text = body.get("text", "")
    if not cid:
        return JSONResponse({"ok": False, "error": "missing id"}, status_code=400)
    import datetime
    with _lock:
        _notes[cid] = {"text": text,
                       "updated": datetime.datetime.utcnow().isoformat() + "Z"}
        ok = _save_notes()
    return JSONResponse({"ok": ok, "persisted": bool(HF_TOKEN)})


# ───────────────────────────── page render ─────────────────────────────

def _video(url: str, label: str) -> str:
    # Lazy: the real URL lives in data-src and is attached only when the video
    # scrolls into view (see the IntersectionObserver in the page script). This
    # avoids a connection stampede — dozens of videos all preloading at once
    # overrun the browser's ~6 concurrent-connections-per-host limit and the HF
    # dataset 302→CDN redirect, which made many fail with "No video with
    # supported format" until a reload re-fetched them from the warmed CDN.
    return (
        f'<figure class="vid">'
        f'<video data-src="{escape(url)}" muted loop playsinline preload="none" '
        f'controls onmouseover="this.play&&this.play()" onmouseout="this.pause()"></video>'
        f'<figcaption>{escape(label)}</figcaption></figure>'
    )


def _nid(g, cid: str) -> str:
    """Namespaced note id so the two grids' notes never collide."""
    return f"{g.GRID}:{cid}"


def _cell_html(g, inp: str, row: str, slug: str, label: str,
               model: str, steps: int, masked: bool) -> str:
    cid = g.cell_id(inp, row, slug)
    nid = _nid(g, cid)
    # A grid may decide masking per-row (e.g. only the "background" recipe is
    # masked) via an optional is_masked(row) hook, overriding the column flag.
    # Grids whose masking varies per COLUMN (not per row) accept the slug too.
    if hasattr(g, "is_masked"):
        try:
            masked = g.is_masked(row, slug)
        except TypeError:
            masked = g.is_masked(row)
    # Inputs: by default rgb + edge, plus the mask when masked. A grid whose
    # columns use DIFFERENT control modalities (edge vs depth vs seg) supplies
    # the exact per-cell list via an optional input_videos() hook, so a
    # depth-only cell never shows an edge control it didn't use.
    if hasattr(g, "input_videos"):
        inputs = [_video(url, label) for url, label in g.input_videos(inp, row, slug)]
    else:
        inputs = [
            _video(g.rgb_url(inp), "RGB input"),
            _video(g.edge_url(inp, row, slug), "Edge control"),
        ]
        if masked:
            inputs.append(_video(g.mask_url(inp, row), "Mask"))
    out = _video(g.output_url(inp, row, slug), "Output")

    tag = "masked" if masked else "prompt"
    return f"""
    <div class="cell" id="cell-{escape(nid.replace('/', '-').replace(':', '-'))}">
      <div class="cell-head">
        <span class="badge model-{escape(model)}">{escape(label)}</span>
        <span class="badge tag-{tag}">{tag}</span>
      </div>
      <div class="panes">
        <div class="pane inputs"><h4>Inputs</h4><div class="vids">{''.join(inputs)}</div></div>
        <div class="pane output"><h4>Output</h4><div class="vids">{out}</div></div>
      </div>
      <div class="notes">
        <label>Qualitative notes</label>
        <textarea data-cid="{escape(nid)}" placeholder="Write your views… (saved for everyone)"></textarea>
        <div class="note-status" data-for="{escape(nid)}"></div>
      </div>
    </div>"""


# Grid registry: route path -> grid module.
import grid_edge  # noqa: E402
import grid_edgecompare  # noqa: E402
import grid_cookbook  # noqa: E402
import grid_sdg  # noqa: E402
import grid_sweep  # noqa: E402
GRIDS = {grid.GRID: grid, grid_edge.GRID: grid_edge,
         grid_edgecompare.GRID: grid_edgecompare,
         grid_cookbook.GRID: grid_cookbook,
         grid_sdg.GRID: grid_sdg,
         grid_sweep.GRID: grid_sweep}
NAV = [("cosmos", "/", "Model × steps"), ("edge", "/edge", "Edge thresholds"),
       ("edgecompare", "/edgecompare", "Edge types"),
       ("cookbook", "/cookbook", "Cookbook recipes"),
       ("sdg", "/sdg", "SDG modalities"),
       ("sweep", "/sweep", "Weight sweep")]


def _nav_html(active: str) -> str:
    links = []
    for key, href, label in NAV:
        cls = "navlink active" if key == active else "navlink"
        links.append(f'<a class="{cls}" href="{href}">{escape(label)}</a>')
    return '<nav class="nav">' + "".join(links) + "</nav>"


def _render(g) -> str:
    sections = []
    for inp in g.INPUTS:
        rows_html = []
        for row in g.ROWS:
            prompt = g.prompt_for(inp, row)
            neg = g.negative_for(inp, row)
            # Most grids render every column in every row. A grid whose rows are
            # sweep AXES (each owning only its own configs) narrows the set via
            # an optional columns_for_row() hook.
            cols = (g.columns_for_row(row) if hasattr(g, "columns_for_row")
                    else g.COLUMNS)
            cells = "".join(
                _cell_html(g, inp, row, slug, label, model, steps, masked)
                for slug, label, model, steps, masked in cols
            )
            rows_html.append(f"""
            <section class="rowgroup">
              <h3>{escape(g.ROW_LABEL.get(row, row))}</h3>
              <details class="prompt" open>
                <summary>Prompt</summary>
                <p class="p">{escape(prompt)}</p>
                <p class="neg"><b>Negative:</b> {escape(neg)}</p>
              </details>
              <div class="cells">{cells}</div>
            </section>""")
        sections.append(f"""
        <section class="inputgroup">
          <h2 class="input-title input-{escape(inp)}">{escape(inp.capitalize())} input</h2>
          {''.join(rows_html)}
        </section>""")

    writable_banner = "" if HF_TOKEN else (
        '<div class="banner warn">⚠ Notes are read-only (no write token configured '
        'on this Space). Add an <code>HF_TOKEN</code> secret with write access to '
        'the dataset to enable shared notes.</div>'
    )

    summary_nid = _nid(g, "__summary__")
    return (PAGE
            .replace("{{TITLE}}", escape(g.TITLE))
            .replace("{{NAV}}", _nav_html(g.GRID))
            .replace("{{SUMMARY_NID}}", escape(summary_nid))
            .replace("{{BANNER}}", writable_banner)
            .replace("{{SECTIONS}}", "".join(sections)))


PAGE = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>SceneDriveBench — Cosmos-Transfer2.5 results</title>
<style>
  :root { --bg:#0f1115; --card:#181b22; --muted:#8b93a7; --fg:#e6e9ef; --accent:#5b8cff; --warn:#3a2a12; }
  * { box-sizing: border-box; }
  body { margin:0; background:var(--bg); color:var(--fg); font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif; }
  header.top { padding:24px 28px; border-bottom:1px solid #232733; }
  header.top h1 { margin:0 0 4px; font-size:22px; }
  header.top p { margin:0; color:var(--muted); }
  .banner { margin:16px 28px; padding:10px 14px; border-radius:8px; }
  .banner.warn { background:var(--warn); color:#f0c987; }
  .summary { margin:18px 28px 4px; background:var(--card); border:1px solid #2a2f3d;
    border-left:3px solid var(--accent); border-radius:12px; padding:14px 16px; }
  .summary label { font-size:14px; font-weight:600; color:var(--fg); }
  .summary textarea { width:100%; min-height:96px; margin-top:8px; background:#0d0f14; color:var(--fg);
    border:1px solid #2a2f3d; border-radius:8px; padding:10px; resize:vertical; font:inherit; }
  .summary textarea:focus { outline:2px solid var(--accent); border-color:transparent; }
  main { padding:8px 28px 60px; }
  .inputgroup { margin-top:28px; }
  .input-title { font-size:20px; padding:6px 12px; border-radius:8px; display:inline-block; }
  .input-sunny { background:#2a2410; color:#ffd866; }
  .input-rainy { background:#10202a; color:#7fd0ff; }
  .rowgroup { margin:18px 0 28px; border-top:1px solid #232733; padding-top:14px; }
  .rowgroup h3 { margin:0 0 8px; font-size:17px; }
  details.prompt { background:#12151c; border:1px solid #232733; border-radius:8px; padding:8px 12px; margin-bottom:14px; }
  details.prompt summary { cursor:pointer; color:var(--accent); font-weight:600; }
  details.prompt .p { margin:8px 0 4px; }
  details.prompt .neg { margin:0; color:var(--muted); font-size:13px; }
  .cells { display:grid; grid-template-columns:repeat(auto-fill,minmax(420px,1fr)); gap:16px; }
  .cell { background:var(--card); border:1px solid #232733; border-radius:12px; padding:12px; }
  .cell-head { display:flex; gap:8px; margin-bottom:10px; flex-wrap:wrap; }
  .badge { font-size:12px; padding:3px 8px; border-radius:999px; background:#232733; color:#cdd3e0; }
  .badge.model-distilled { background:#1c2b1c; color:#9be39b; }
  .badge.model-2b { background:#1c2230; color:#9bbfff; }
  .badge.tag-masked { background:#2c1c30; color:#e29bff; }
  .badge.tag-prompt { background:#232733; color:#cdd3e0; }
  .panes { display:grid; grid-template-columns:1fr 1fr; gap:12px; }
  .pane h4 { margin:0 0 6px; font-size:12px; color:var(--muted); text-transform:uppercase; letter-spacing:.04em; }
  .vids { display:flex; flex-wrap:wrap; gap:8px; }
  figure.vid { margin:0; flex:1 1 120px; min-width:110px; }
  figure.vid video { width:100%; border-radius:8px; background:#000; aspect-ratio:16/9; object-fit:cover; }
  figure.vid figcaption { font-size:11px; color:var(--muted); margin-top:3px; text-align:center; }
  .pane.output figure.vid { flex-basis:100%; }
  .notes { margin-top:12px; }
  .notes label { font-size:12px; color:var(--muted); }
  .notes textarea { width:100%; min-height:64px; margin-top:4px; background:#0d0f14; color:var(--fg);
    border:1px solid #2a2f3d; border-radius:8px; padding:8px; resize:vertical; font:inherit; }
  .notes textarea:focus { outline:2px solid var(--accent); border-color:transparent; }
  .note-status { font-size:11px; color:var(--muted); margin-top:4px; min-height:14px; }
  .note-status.saved { color:#7fd08a; } .note-status.saving { color:#f0c987; } .note-status.err { color:#ff8a8a; }
  code { background:#0d0f14; padding:1px 5px; border-radius:4px; }
  .nav { display:flex; gap:8px; margin-top:12px; }
  .nav .navlink { font-size:13px; padding:6px 12px; border-radius:8px; text-decoration:none;
    background:#181b22; color:#cdd3e0; border:1px solid #232733; }
  .nav .navlink.active { background:var(--accent); color:#fff; border-color:transparent; }
</style></head>
<body>
<header class="top">
  <h1>SceneDriveBench — Cosmos-Transfer2.5 results</h1>
  <p>{{TITLE}}. Input video, control modalities (edge / mask) and model outputs. Notes are shared — anyone viewing sees them.</p>
  {{NAV}}
</header>
{{BANNER}}
<section class="summary">
  <label>Summary of findings</label>
  <textarea data-cid="{{SUMMARY_NID}}" placeholder="Summarise the overall findings for this grid… (saved for everyone)"></textarea>
  <div class="note-status" data-for="{{SUMMARY_NID}}"></div>
</section>
<main>{{SECTIONS}}</main>
<script>
// ── Lazy video loading + retry ──────────────────────────────────────────────
// Attach each video's real src only when it scrolls near the viewport, capping
// concurrent requests so the HF dataset CDN (302 redirect + range requests)
// isn't stampeded. On a load error, retry a couple of times with backoff (the
// CDN usually serves it fine on the second attempt) instead of leaving the
// "No video with supported format" placeholder until a manual reload.
function attachVideo(v) {
  if (v.dataset.loaded) return;
  v.dataset.loaded = '1';
  const url = v.dataset.src;
  let tries = 0;
  const load = () => {
    v.preload = 'metadata';
    v.src = url + (tries ? (url.includes('?') ? '&' : '?') + '_r=' + tries : '');
    v.load();
  };
  v.addEventListener('error', () => {
    if (tries++ < 3) setTimeout(load, 400 * tries);  // backoff retry
  });
  load();
}
const vio = new IntersectionObserver((entries) => {
  for (const e of entries) {
    if (e.isIntersecting) { attachVideo(e.target); vio.unobserve(e.target); }
  }
}, { rootMargin: '300px' });   // start loading a bit before they're visible
document.querySelectorAll('video[data-src]').forEach(v => vio.observe(v));

async function loadNotes() {
  try {
    const r = await fetch('/api/notes'); const data = await r.json();
    document.querySelectorAll('textarea[data-cid]').forEach(t => {
      const e = data[t.dataset.cid]; if (e && e.text) {
        t.value = e.text;
        const s = document.querySelector(`.note-status[data-for="${CSS.escape(t.dataset.cid)}"]`);
        if (s && e.updated) s.textContent = 'last saved ' + new Date(e.updated).toLocaleString();
      }
    });
  } catch (e) { console.warn('notes load failed', e); }
}
const timers = {};
function statusEl(cid){ return document.querySelector(`.note-status[data-for="${CSS.escape(cid)}"]`); }
async function save(cid, text) {
  const s = statusEl(cid); if (s){ s.className='note-status saving'; s.textContent='saving…'; }
  try {
    const r = await fetch('/api/notes', {method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({id: cid, text})});
    const j = await r.json();
    if (s){ if(j.ok){ s.className='note-status saved'; s.textContent='saved ' + new Date().toLocaleTimeString(); }
            else { s.className='note-status err'; s.textContent = j.persisted===false ? 'not saved (read-only Space)' : 'save failed'; } }
  } catch(e){ if(s){ s.className='note-status err'; s.textContent='save failed'; } }
}
document.addEventListener('input', e => {
  const t = e.target; if (t.tagName!=='TEXTAREA' || !t.dataset.cid) return;
  const cid = t.dataset.cid; clearTimeout(timers[cid]);
  const s = statusEl(cid); if (s){ s.className='note-status'; s.textContent='editing…'; }
  timers[cid] = setTimeout(()=>save(cid, t.value), 900);  // debounce
});
loadNotes();
</script>
</body></html>"""


# Page HTML is static (notes load client-side via /api/notes), so render once
# and serve the cached string — keeps responses instant under the health probe.
_PAGE_CACHE: dict[str, str] = {}


def _page(g) -> str:
    if g.GRID not in _PAGE_CACHE:
        _PAGE_CACHE[g.GRID] = _render(g)
    return _PAGE_CACHE[g.GRID]


@app.get("/", response_class=HTMLResponse)
def index():
    return HTMLResponse(_page(grid))


@app.get("/edge", response_class=HTMLResponse)
def edge_index():
    return HTMLResponse(_page(grid_edge))


@app.get("/edgecompare", response_class=HTMLResponse)
def edgecompare_index():
    return HTMLResponse(_page(grid_edgecompare))


@app.get("/cookbook", response_class=HTMLResponse)
def cookbook_index():
    return HTMLResponse(_page(grid_cookbook))


@app.get("/sdg", response_class=HTMLResponse)
def sdg_index():
    return HTMLResponse(_page(grid_sdg))


@app.get("/sweep", response_class=HTMLResponse)
def sweep_index():
    return HTMLResponse(_page(grid_sweep))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 7860)))
