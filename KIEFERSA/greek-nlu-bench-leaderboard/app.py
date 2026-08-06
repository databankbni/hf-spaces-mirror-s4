"""Greek NLU Benchmark — leaderboard (HuggingFace Gradio Space).

Self-contained: reads scores/*.json (written by scripts/leaderboard.py add) and
renders a ranked table. No dependency on the benchmark package — the JSONs hold
only numbers, so nothing else is needed to display them."""
from __future__ import annotations
import base64
import json
from pathlib import Path

import gradio as gr
import pandas as pd
import plotly.graph_objects as go

SCORES_DIR = Path(__file__).parent / "scores"

# --- Branding (KIEFER TEK LTD) -------------------------------------------------
# ponytail: one knob. Drop a logo at assets/logo.png and set the hex; both optional.
BRAND_NAME = "KIEFER TEK LTD"
BRAND_COLOR = "#004818"          # KIEFER logo green (sampled from the logo)
LOGO_PATH = Path(__file__).parent / "assets" / "logo.png"


def load_entries(scores_dir: Path = SCORES_DIR) -> list[dict]:
    entries = [json.loads(p.read_text(encoding="utf-8"))
               for p in sorted(scores_dir.glob("*.json"))]
    return sorted(entries, key=lambda e: e.get("nlu_macro") or 0.0, reverse=True)


def _fmt(x, pct=False):
    if x is None:
        return "—"
    return f"{x*100:.1f}" if pct else f"{x:.3f}"


_MEDALS = {1: "🥇 1", 2: "🥈 2", 3: "🥉 3"}


def leaderboard_df(entries: list[dict]):
    """Styler: rank medals + in-cell bars on the score columns."""
    rows = [{
        "Rank": _MEDALS.get(i + 1, str(i + 1)),
        "Model": e["name"],
        "Modality": "🖼️ Multimodal" if e.get("multimodal") else "📝 Text",
        "Type": "🔧 Fine-tuned" if e.get("finetuned") else "📦 Base",
        "Base model": e.get("base_model") or "—",
        "NLU macro": e.get("nlu_macro"),
        "NLU micro": e.get("nlu_micro"),
        "MT chrF": e.get("mt_chrf"),
    } for i, e in enumerate(entries)]
    df = pd.DataFrame(rows)
    return (df.style.hide(axis="index")
            .bar(subset=["NLU macro", "NLU micro"], vmin=0, vmax=1, color="#86c5a8")
            .bar(subset=["MT chrF"], vmin=0, vmax=100, color="#9ab8e0")
            .format({"NLU macro": "{:.3f}", "NLU micro": "{:.3f}", "MT chrF": "{:.1f}"},
                    na_rep="—"))


def radar_fig(entries: list[dict]) -> go.Figure:
    """Spider chart: one trace per model over the per-task scores."""
    tasks = sorted({t for e in entries for t in (e.get("per_task") or {})})
    fig = go.Figure()
    for e in entries:
        pt = e.get("per_task") or {}
        r = [(pt.get(t) or 0) * 100 for t in tasks]
        fig.add_trace(go.Scatterpolar(
            r=r + r[:1], theta=tasks + tasks[:1],  # close the loop
            fill="toself", name=e["name"], opacity=0.55))
    fig.update_layout(
        polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
        showlegend=True, margin=dict(l=60, r=60, t=30, b=30), height=560)
    return fig


def _heat(v):
    # ponytail: red→yellow→green hue ramp, pure CSS, no matplotlib
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return "background-color: #f0f0f0; color: #bbb"
    hue = max(0.0, min(1.0, float(v))) * 120  # 0=red, 120=green
    return f"background-color: hsl({hue:.0f}, 65%, 85%); color: #222"


def per_task_df(entries: list[dict]):
    """Styler: task × model heatmap. Tasks as rows so long names read cleanly."""
    tasks = sorted({t for e in entries for t in (e.get("per_task") or {})})
    rows = [{"Task": t.replace("_", " "),
             **{e["name"]: (e.get("per_task") or {}).get(t) for e in entries}}
            for t in tasks]
    df = pd.DataFrame(rows)
    score_cols = [c for c in df.columns if c != "Task"]
    return (df.style.hide(axis="index")
            .map(_heat, subset=score_cols)
            .format({c: (lambda v: "—" if v is None or pd.isna(v) else f"{v*100:.0f}")
                     for c in score_cols}))


def build() -> gr.Blocks:
    entries = load_entries()
    theme = gr.themes.Soft(primary_hue=gr.themes.Color(
        c50="#e8f5ec", c100="#c6e7d1", c200="#93d0aa", c300="#5cb681",
        c400="#2f9d5f", c500="#0a8043", c600="#00682f", c700=BRAND_COLOR,
        c800="#003713", c900="#00250c", c950="#001206"))
    css = """
    #hdr{display:flex;align-items:center;gap:22px;padding:20px 24px;margin-bottom:14px;
         border-radius:14px;background:linear-gradient(100deg,#e8f5ec 0%,#f7fbf8 60%);
         border:1px solid #c6e7d1}
    #hdr img{height:84px;width:auto;flex:0 0 auto}
    #hdr .htxt h1{margin:0 0 4px;font-size:1.55rem;line-height:1.2;color:#003713}
    #hdr .htxt p{margin:0;color:#3a5a47;font-size:.9rem;max-width:62ch}
    #hdr .htxt b{color:#00682f}
    #hdr .htxt a{color:#00682f;font-weight:600}
    """
    DATASET_URL = "https://huggingface.co/datasets/KIEFERSA/greek-nlu-bench"
    logo = ""
    if LOGO_PATH.exists():
        b64 = base64.b64encode(LOGO_PATH.read_bytes()).decode()
        logo = f'<img src="data:image/png;base64,{b64}" alt="{BRAND_NAME} logo">'
    with gr.Blocks(theme=theme, css=css, title=f"{BRAND_NAME} — Greek NLU Leaderboard") as demo:
        gr.HTML(
            f'<div id="hdr">{logo}<div class="htxt">'
            "<h1>🇬🇷 Greek NLU Benchmark — Leaderboard</h1>"
            "<p>A frozen, contamination-free Greek language-understanding benchmark (18 tasks)."
            "Ranked by <b>NLU macro</b> (per-task headlines averaged equally; "
            "machine translation reported separately as chrF).<br>"
            f'Benchmark data: <a href="{DATASET_URL}" target="_blank">'
            "🤗 KIEFERSA/greek-nlu-bench</a></p></div></div>")
        if not entries:
            gr.Markdown("_No entries yet._")
        else:
            with gr.Tab("Leaderboard"):
                gr.Dataframe(leaderboard_df(entries), interactive=False, wrap=True)
            with gr.Tab("Per-task"):
                gr.Dataframe(per_task_df(entries), interactive=False, wrap=True)
            with gr.Tab("Profiles"):
                gr.Plot(radar_fig(entries))
        gr.Markdown(
            f"<sub>© KIEFER TEK LTD · numbers only, no benchmark items are published · "
            f"data: [KIEFERSA/greek-nlu-bench]({DATASET_URL})</sub>")
    return demo


if __name__ == "__main__":
    build().launch()
