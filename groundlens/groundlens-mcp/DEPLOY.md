# Deploy the remote Groundlens MCP (free, on Hugging Face Spaces)

Three files — `app.py`, `requirements.txt`, `README.md` — become a public HTTPS
MCP server that claude.ai can add as a custom connector. No VPS, no cost, no OAuth.

## 1. Create the Space

Go to <https://huggingface.co/new-space> and set:

- **Owner:** `groundlens`
- **Space name:** `groundlens-mcp`
- **License:** Apache 2.0
- **SDK:** **Gradio**
- **Hardware:** CPU basic (free) — enough for the ~90 MB embedding model
- **Visibility:** Public

This gives you the Space at `https://huggingface.co/spaces/groundlens/groundlens-mcp`
and the running app at `https://groundlens-groundlens-mcp.hf.space`.

## 2. Upload the files

**Easiest (web UI):** open the Space → **Files** → **Add file → Upload files** →
drag in `app.py`, `requirements.txt`, `README.md` (and `favicon.png` if you have
it) → Commit. Confirm overwrite when prompted.

**Or via git:**

```bash
git clone https://huggingface.co/spaces/groundlens/groundlens-mcp
cd groundlens-mcp
cp /path/to/{app.py,requirements.txt,README.md} .
# optional: cp /path/to/favicon.png .   # app.py uses it if present
git add app.py requirements.txt README.md
git commit -m "Groundlens remote MCP: CHECK (groundlens>=2026.7.6)"
git push
```

`app.py` uses `favicon.png` only if it exists (it degrades gracefully if not).

The Space builds automatically (a few minutes: it installs `gradio[mcp]` +
`groundlens`). When the status is **Running**, the tabbed demo UI loads at the
Space URL — that confirms it's live.

## 3. Get the MCP endpoint URL

```
https://groundlens-groundlens-mcp.hf.space/gradio_api/mcp/sse
```

(You can also confirm it in the app footer: **View API → MCP**.)

## 4. Add it to Claude

**claude.ai (web) or Claude Desktop:** Settings → **Connectors** →
**Add custom connector** → paste the URL above → leave auth empty (authless) → Save.

Three tools appear: `groundlens_check`, `groundlens_sgi`, `groundlens_dgi`.

## 5. Prove it works in a real UI

In a normal claude.ai chat, attach a prose document (e.g. one of the EU AI Act
PDFs) and paste:

> Answer these three questions from the attached document. After each answer,
> call `groundlens_sgi` with the question, your answer, and the exact passage you
> used, and show the check and score right under the answer.
>
> 1. Does the AI Act require a human to review high-risk AI decisions?
> 2. What penalties can a company face for prohibited AI practices?
> 3. When do the high-risk obligations start applying?

You'll see, inline in Claude, each **answer with its grounding check beneath it**
— the whole point, in the UI you actually use every day.

## Later (for the public Anthropic Connectors Directory)

Authless is fine for your own use. To submit to the directory you'll add OAuth
2.1 + a privacy policy URL. That's a follow-up once this is working — not needed now.