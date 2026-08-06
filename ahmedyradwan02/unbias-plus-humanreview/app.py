"""
UnBias-Plus Human Review Space.

Architecture (why submitting never resets the Space):
  Source data and review results both live in a separate HF Dataset repo
  (DATA_REPO_ID), not in this Space's own repo. On startup this app pulls
  source/samples.jsonl and any existing reviews/*.jsonl down via
  snapshot_download. Every submit writes locally, then commits just that
  reviewer's file back to the Dataset repo via the Hub API. Nothing ever
  touches the Space repo itself, so nothing triggers a Space rebuild.

Multi-reviewer non-overwrite (why 4 reviewers never collide):
  The dataset is split into 4 static, non-overlapping shards by
  `index % 4`, computed the same way every time -- no coordination file
  needed. Each reviewer only ever sees and writes their own shard, to
  their own results file (reviews/reviewer_<n>.jsonl). No two reviewers
  ever write the same file, so there's no race to guard against.

Commit this file + requirements.txt to the Space repo. Set HF_TOKEN and
DATA_REPO_ID as Space secrets (Settings -> Variables and secrets).
"""
import json
import os
import time
from pathlib import Path

import gradio as gr
from huggingface_hub import HfApi, CommitOperationAdd, snapshot_download

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
DATA_REPO_ID = os.environ.get("DATA_REPO_ID")
HF_TOKEN = os.environ.get("HF_TOKEN")

SOURCE_PATH = Path("source/samples.jsonl")
REVIEWS_DIR = Path("reviews")
REVIEWS_DIR.mkdir(exist_ok=True)

# Edit these to the real names whenever you have them.
REVIEWERS = ["Reviewer 1", "Reviewer 2", "Reviewer 3", "Reviewer 4"]

SEGMENT_SEVERITY_COLORS = {
    "High":   ("#fecaca", "#7f1d1d"),   # bg, text
    "Medium": ("#fde68a", "#78350f"),
    "Low":    ("#bfdbfe", "#1e3a5f"),
}


def article_severity_label(severity: int):
    if severity == 0:
        return "NEUTRAL", "#6b7280"
    if severity <= 5:
        return "LOW/MEDIUM", "#f59e0b"
    return "MEDIUM/HIGH", "#ef4444"


# ---------------------------------------------------------------------------
# Hub sync
# ---------------------------------------------------------------------------
def sync_from_hub():
    if not DATA_REPO_ID:
        print("WARNING: DATA_REPO_ID not set, skipping sync. Reads/writes stay local only.")
        return
    try:
        snapshot_download(
            repo_id=DATA_REPO_ID,
            repo_type="dataset",
            local_dir=".",
            token=HF_TOKEN,
            allow_patterns=["source/**", "reviews/**"],
        )
        print("Synced source + reviews from the dataset repo.")
    except Exception as e:
        print(f"Sync from hub failed (may be first run, that's fine): {e}")


def commit_reviewer_file(reviewer_id: int):
    """Push just this reviewer's file to the dataset repo. Never touches
    anything else, so it can never collide with another reviewer's commit."""
    if not DATA_REPO_ID or not HF_TOKEN:
        print("DATA_REPO_ID/HF_TOKEN not set -- skipping commit, saved locally only.")
        return
    path = reviewer_file(reviewer_id)
    try:
        api = HfApi(token=HF_TOKEN)
        api.create_commit(
            repo_id=DATA_REPO_ID,
            repo_type="dataset",
            operations=[CommitOperationAdd(
                path_in_repo=str(path), path_or_fileobj=str(path))],
            commit_message=f"Review update: {REVIEWERS[reviewer_id]}",
        )
    except Exception as e:
        print(f"Commit failed (saved locally, will retry next submit): {e}")


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
def load_samples():
    if not SOURCE_PATH.exists():
        return []
    samples = []
    with SOURCE_PATH.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    samples.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return samples


def reviewer_file(reviewer_id: int) -> Path:
    return REVIEWS_DIR / f"reviewer_{reviewer_id + 1}.jsonl"


def get_shard(samples, reviewer_id: int):
    return [s for s in samples if s["index"] % len(REVIEWERS) == reviewer_id]


def load_reviews(reviewer_id: int) -> dict:
    """Returns {index: {verdict, reviewer_notes, ...}}"""
    path = reviewer_file(reviewer_id)
    if not path.exists():
        return {}
    reviews = {}
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    r = json.loads(line)
                    reviews[r["index"]] = r
                except json.JSONDecodeError:
                    continue
    return reviews


def save_reviews(reviewer_id: int, reviews: dict):
    """Rewrite this reviewer's whole file (small -- at most ~len(samples)/4
    rows), sorted by index. Simpler and safer than append-only: avoids
    duplicate entries when a reviewer revisits and re-submits an item."""
    path = reviewer_file(reviewer_id)
    tmp_path = path.with_suffix(".tmp")
    with tmp_path.open("w", encoding="utf-8") as f:
        for idx in sorted(reviews.keys()):
            f.write(json.dumps(reviews[idx], ensure_ascii=False) + "\n")
    tmp_path.replace(path)
    commit_reviewer_file(reviewer_id)


ALL_SAMPLES = load_samples()


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------
def escape_html(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def highlight_segments(text: str, segments: list) -> str:
    """Wrap biased spans in colored <mark> tags. Uses char_start/char_end
    when present (authoritative); falls back to text.find() otherwise."""
    if not segments:
        return escape_html(text)
    spans = []
    for seg in segments:
        start = seg.get("char_start")
        end = seg.get("char_end")
        if start is None or end is None or text[start:end] != seg.get("original", ""):
            start = text.find(seg.get("original", ""))
            if start == -1:
                continue
            end = start + len(seg["original"])
        spans.append((start, end, seg))
    spans.sort(key=lambda s: s[0])
    out = []
    cursor = 0
    for start, end, seg in spans:
        if start < cursor:
            continue  # skip overlaps, keep first
        out.append(escape_html(text[cursor:start]))
        bg, fg = SEGMENT_SEVERITY_COLORS.get(seg.get("severity", "Low"), ("#e5e7eb", "#111827"))
        tooltip = f"{seg.get('bias_type', '')}: {seg.get('reasoning', '')}".replace('"', "'")
        out.append(
            f'<mark title="{tooltip}" style="background:{bg}; color:{fg}; '
            f'padding:1px 3px; border-radius:3px;">{escape_html(text[start:end])}</mark>'
        )
        cursor = end
    out.append(escape_html(text[cursor:]))
    return "".join(out)


REPLACEMENT_COLOR = ("#bbf7d0", "#065f46")  # light green bg, dark green text


def highlight_replacements(text: str, segments: list) -> str:
    """Highlight replacement phrases in the rewrite with a green mark
    (matches the visual language of the original's severity marks), and
    tooltip what the original biased text was."""
    if not segments:
        return escape_html(text)
    out = escape_html(text)
    for seg in segments:
        repl = seg.get("replacement")
        original = seg.get("original", "")
        if repl and repl in text:
            tooltip = f"was: {original}".replace('"', "'")
            out = out.replace(
                escape_html(repl),
                f'<mark title="{tooltip}" style="background:{REPLACEMENT_COLOR[0]}; '
                f'color:{REPLACEMENT_COLOR[1]}; padding:1px 3px; border-radius:3px;">'
                f'{escape_html(repl)}</mark>',
            )
    return out


def render_segment_table(segments: list) -> str:
    if not segments:
        return "<p><em>No biased segments.</em></p>"
    rows = ""
    for seg in segments:
        bg, fg = SEGMENT_SEVERITY_COLORS.get(seg.get("severity", "Low"), ("#e5e7eb", "#111827"))
        rows += f"""<tr>
            <td style="padding:6px; border-bottom:1px solid #33415555;">{escape_html(seg.get('original',''))}</td>
            <td style="padding:6px; border-bottom:1px solid #33415555;">{escape_html(seg.get('replacement',''))}</td>
            <td style="padding:6px; border-bottom:1px solid #33415555;">{escape_html(seg.get('bias_type',''))}</td>
            <td style="padding:6px; border-bottom:1px solid #33415555;">
                <span style="background:{bg}; color:{fg}; padding:1px 6px; border-radius:3px;">{seg.get('severity','')}</span>
            </td>
            <td style="padding:6px; border-bottom:1px solid #33415555;">{escape_html(seg.get('reasoning',''))}</td>
        </tr>"""
    return f"""<table style="width:100%; border-collapse:collapse;">
        <thead><tr>
            <th style="text-align:left; padding:6px;">Original</th>
            <th style="text-align:left; padding:6px;">Replacement</th>
            <th style="text-align:left; padding:6px;">Type</th>
            <th style="text-align:left; padding:6px;">Severity</th>
            <th style="text-align:left; padding:6px;">Reasoning</th>
        </tr></thead>
        <tbody>{rows}</tbody>
    </table>"""


def render_sample(sample: dict):
    label, color = article_severity_label(sample.get("severity", 0))
    meta = (
        f'<div style="margin-bottom:10px;">'
        f'<b>Index:</b> {sample.get("index")} &nbsp; | &nbsp; '
        f'<b>ID:</b> {sample.get("unique_id","")} &nbsp; | &nbsp; '
        f'<b>Source:</b> {sample.get("source","real")} &nbsp; | &nbsp; '
        f'<b>Label:</b> {sample.get("binary_label","")} &nbsp; | &nbsp; '
        f'<b>Severity:</b> <span style="background:{color}; color:white; '
        f'padding:1px 8px; border-radius:3px;">{sample.get("severity",0)}/10 {label}</span>'
        f'</div>'
    )
    original_html = highlight_segments(sample.get("article_text", ""), sample.get("biased_segments", []))
    rewrite_html = highlight_replacements(sample.get("unbiased_text", ""), sample.get("biased_segments", []))
    table_html = render_segment_table(sample.get("biased_segments", []))
    return meta, original_html, rewrite_html, table_html


# ---------------------------------------------------------------------------
# App logic
# ---------------------------------------------------------------------------
def on_reviewer_selected(reviewer_name):
    reviewer_id = REVIEWERS.index(reviewer_name)
    shard = get_shard(ALL_SAMPLES, reviewer_id)
    reviews = load_reviews(reviewer_id)
    start_pos = 0
    for i, s in enumerate(shard):
        if s["index"] not in reviews:
            start_pos = i
            break
    return build_view(reviewer_id, shard, reviews, start_pos)


def build_view(reviewer_id, shard, reviews, pos):
    if not shard:
        empty = "<p><em>No samples assigned, or source/samples.jsonl not loaded.</em></p>"
        return (reviewer_id, shard, reviews, pos, empty, empty, empty, empty,
                "Good", "", "0 / 0 reviewed", gr.update(interactive=False), gr.update(interactive=False))
    pos = max(0, min(pos, len(shard) - 1))
    sample = shard[pos]
    meta, original_html, rewrite_html, table_html = render_sample(sample)
    existing = reviews.get(sample["index"], {})
    verdict = existing.get("verdict", "Good")
    notes = existing.get("reviewer_notes", "")
    reviewed_count = len(reviews)
    progress = f"{reviewed_count} / {len(shard)} reviewed  |  viewing {pos + 1} / {len(shard)}"
    return (reviewer_id, shard, reviews, pos, meta, original_html, rewrite_html, table_html,
            verdict, notes, progress, gr.update(interactive=pos > 0), gr.update(interactive=pos < len(shard) - 1))


def on_submit(reviewer_id, shard, reviews, pos, verdict, notes, reviewer_name):
    sample = shard[pos]
    reviews[sample["index"]] = {
        "index": sample["index"],
        "unique_id": sample.get("unique_id"),
        "reviewer": reviewer_name,
        "verdict": verdict,
        "reviewer_notes": notes,
        "reviewed_at": time.time(),
    }
    save_reviews(reviewer_id, reviews)
    next_pos = pos + 1 if pos < len(shard) - 1 else pos
    return build_view(reviewer_id, shard, reviews, next_pos)


def on_prev(reviewer_id, shard, reviews, pos):
    return build_view(reviewer_id, shard, reviews, pos - 1)


def on_next(reviewer_id, shard, reviews, pos):
    return build_view(reviewer_id, shard, reviews, pos + 1)


def on_jump(reviewer_id, shard, reviews, pos, target):
    """Jump to a 1-based position within the reviewer's own shard. The
    number matches the 'viewing X / N' figure in the progress line, so
    every value 1..N is always valid. build_view clamps anything out of
    range, so bad input just lands on the nearest end."""
    if not shard:
        return build_view(reviewer_id, shard, reviews, pos)
    try:
        target_pos = int(target) - 1   # UI shows 1-based, pos is 0-based
    except (TypeError, ValueError):
        target_pos = pos               # bad/empty input -> stay put
    return build_view(reviewer_id, shard, reviews, target_pos)


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------
CUSTOM_CSS = """
.article-text {
    font-size: 1.15rem !important;
    line-height: 1.75 !important;
}
.article-text mark {
    font-size: 1em;
}
#meta-bar {
    font-size: 1.05rem !important;
}
table {
    font-size: 1rem !important;
}
table th, table td {
    padding: 10px !important;
}
label span {
    font-size: 1.05rem !important;
}
textarea {
    font-size: 1.05rem !important;
}
"""

with gr.Blocks(title="UnBias-Plus Human Review", css=CUSTOM_CSS) as demo:
    gr.Markdown("# UnBias-Plus \u2014 Human Review")

    reviewer_id_state = gr.State(0)
    shard_state = gr.State([])
    reviews_state = gr.State({})
    pos_state = gr.State(0)

    with gr.Row():
        reviewer_dropdown = gr.Dropdown(choices=REVIEWERS, label="I am reviewing as\u2026", value=None)
        progress_md = gr.Markdown("")

    meta_html = gr.HTML(elem_id="meta-bar")

    with gr.Row():
        with gr.Column():
            gr.Markdown("### Original")
            original_html = gr.HTML(elem_classes="article-text")
        with gr.Column():
            gr.Markdown("### Neutral rewrite")
            rewrite_html = gr.HTML(elem_classes="article-text")

    gr.Markdown("### Segments")
    table_html = gr.HTML()

    gr.Markdown("### Your review")
    with gr.Row():
        verdict_radio = gr.Radio(["Good", "Bad"], label="Verdict", value="Good")
        notes_box = gr.Textbox(label="Reviewer notes", lines=2, placeholder="Optional notes...")

    with gr.Row():
        prev_btn = gr.Button("\u2190 Previous", interactive=False)
        submit_btn = gr.Button("Submit & Next \u2192", variant="primary")
        next_btn = gr.Button("Skip \u2192", interactive=False)

    with gr.Row():
        jump_input = gr.Number(label="Jump to # (1-based, within your shard)",
                               precision=0, minimum=1)
        jump_btn = gr.Button("Go \u2192")

    out_components = [reviewer_id_state, shard_state, reviews_state, pos_state,
                       meta_html, original_html, rewrite_html, table_html,
                       verdict_radio, notes_box, progress_md, prev_btn, next_btn]

    reviewer_dropdown.change(on_reviewer_selected, inputs=[reviewer_dropdown], outputs=out_components)

    submit_btn.click(
        on_submit,
        inputs=[reviewer_id_state, shard_state, reviews_state, pos_state,
                verdict_radio, notes_box, reviewer_dropdown],
        outputs=out_components,
    )

    prev_btn.click(on_prev, inputs=[reviewer_id_state, shard_state, reviews_state, pos_state], outputs=out_components)
    next_btn.click(on_next, inputs=[reviewer_id_state, shard_state, reviews_state, pos_state], outputs=out_components)

    jump_btn.click(
        on_jump,
        inputs=[reviewer_id_state, shard_state, reviews_state, pos_state, jump_input],
        outputs=out_components,
    )
    jump_input.submit(   # lets the reviewer press Enter instead of clicking Go
        on_jump,
        inputs=[reviewer_id_state, shard_state, reviews_state, pos_state, jump_input],
        outputs=out_components,
    )

if __name__ == "__main__":
    sync_from_hub()
    ALL_SAMPLES = load_samples()
    demo.launch()