import os
import json
from gradio import Server
from fastapi.responses import HTMLResponse

app = Server()

# Load real ICML 2026 data from JSON
JSON_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ICML 2026 Events.json")

ALL_EVENTS = []

import re

def load_json_data():
    global ALL_EVENTS
    with open(JSON_PATH, "r", encoding="utf-8") as f:
        raw = json.load(f)
    events = []
    
    # Regex patterns for different artifacts
    patterns = {
        "hf_paper": re.compile(r'https?://(?:www\.)?huggingface\.co/papers/[^\s<>"]+'),
        "dataset": re.compile(r'https?://(?:www\.)?huggingface\.co/datasets/[^\s<>"]+'),
        "space": re.compile(r'https?://(?:www\.)?huggingface\.co/spaces/[^\s<>"]+'),
        "hf_other": re.compile(r'https?://(?:www\.)?huggingface\.co/(?!(?:papers|datasets|spaces|static|blog|docs|settings|join|login|logout|search)/)[^\s<>"]+'),
        "code": re.compile(r'https?://[^\s<>"]+?(?:github\.com|gitlab\.com|bitbucket\.org|anonymous\.4open\.science)[^\s<>"]*')
    }

    for i, row in enumerate(raw):
        event_type = (row.get("type") or "").strip()
        name = (row.get("name") or "").strip()
        url = (row.get("virtualsite_url") or "").strip()
        authors = (row.get("speakers/authors") or "").strip()
        abstract = (row.get("abstract") or "").strip()
        lay_summary = (row.get("lay_summary") or "").strip()
        
        artifacts = {k: None for k in patterns}
        for k, p in patterns.items():
            match = p.search(abstract)
            if match:
                artifacts[k] = match.group(0).rstrip('.,;)')

        if not name:
            continue

        author_list = [a.strip() for a in authors.split(',') if a.strip()]
        total_authors = len(author_list)

        # Prefer artifact URLs already stored in the JSON row (populated by the
        # enrich_hf.py enrichment script); fall back to regex extraction from the
        # abstract only when the row has no value for that field.
        def artifact_url(field, key):
            stored = (row.get(field) or "").strip()
            return stored or artifacts[key]

        events.append({
            "id": i,
            "type": event_type,
            "title": name,
            "url": url,
            "hf_paper_url": artifact_url("hf_paper_url", "hf_paper"),
            "code_url": artifact_url("code_url", "code"),
            "model_url": artifact_url("model_url", "hf_other"),
            "dataset_url": artifact_url("dataset_url", "dataset"),
            "space_url": artifact_url("space_url", "space"),
            "authors": authors,
            "total_authors": total_authors,
            "abstract": abstract,
            "lay_summary": lay_summary,
        })
    ALL_EVENTS = events

# Load data at startup
load_json_data()

@app.api()
def get_events() -> str:
    """Returns the list of ICML 2026 events as a JSON string."""
    return json.dumps(ALL_EVENTS)

@app.api()
def get_event_types() -> str:
    """Returns all unique event types found in the data."""
    types = sorted(set(e["type"] for e in ALL_EVENTS if e["type"]))
    return json.dumps(types)

@app.get("/")
async def homepage():
    html_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html")
    with open(html_path, "r", encoding="utf-8") as f:
        return HTMLResponse(f.read())

if __name__ == "__main__":
    app.launch()
