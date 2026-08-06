"""
AI Movie Recommendation System
--------------------------------
A clean, modular, enterprise-grade Gradio UI for a semantic movie
recommendation engine built on sentence-transformer embeddings.

Structure:
  1. Data loading & validation
  2. Model loading & embedding generation
  3. Recommendation logic (pure, UI-agnostic)
  4. Presentation layer (HTML card rendering)
  5. Theme & CSS (isolated, easy to re-skin)
  6. Gradio Blocks UI (layout only, no business logic)
"""

import html
import numpy as np
import pandas as pd
import gradio as gr
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

# ============================================================
# 1. DATA LOADING
# ============================================================

DATA_PATH = "datasets/movies_with_emotions.csv"


def load_movies(path: str) -> pd.DataFrame:
    try:
        df = pd.read_csv(path)
    except FileNotFoundError as exc:
        raise FileNotFoundError(
            f"{path} not found. Run the preprocessing notebooks first."
        ) from exc

    df["overview"] = df.get("overview", "").fillna("")
    df["title"] = df.get("title", "Unknown").fillna("Unknown")
    df["genres"] = df["genres"].fillna("") if "genres" in df.columns else ""
    df["emotion"] = df["emotion"].fillna("Unknown") if "emotion" in df.columns else "Unknown"
    df["vote_average"] = (
        pd.to_numeric(df["vote_average"], errors="coerce").fillna(0.0)
        if "vote_average" in df.columns
        else 0.0
    )
    return df


movies = load_movies(DATA_PATH)

# ============================================================
# 2. MODEL + EMBEDDINGS
# ============================================================

MODEL_NAME = "all-MiniLM-L6-v2"
model = SentenceTransformer(MODEL_NAME)

movie_embeddings = model.encode(
    movies["overview"].tolist(),
    convert_to_numpy=True,
    show_progress_bar=False,
)

# ============================================================
# 3. RECOMMENDATION LOGIC (pure functions, no HTML/UI concerns)
# ============================================================


def get_recommendations(query: str, top_k: int) -> list[dict]:
    """Return a list of recommendation dicts, ranked by similarity."""
    query_embedding = model.encode([query])
    scores = cosine_similarity(query_embedding, movie_embeddings)[0]
    top_indices = np.argsort(scores)[::-1][: int(top_k)]

    results = []
    for rank, idx in enumerate(top_indices, start=1):
        row = movies.iloc[idx]
        results.append(
            {
                "rank": rank,
                "title": row["title"],
                "rating": float(row["vote_average"]),
                "genres": row["genres"],
                "emotion": row["emotion"],
                "overview": row["overview"],
                "similarity": float(scores[idx]),
            }
        )
    return results


# ============================================================
# 4. PRESENTATION LAYER — renders results as accessible HTML cards
# ============================================================

EMOTION_COLORS = {
    "joy": "#eab308",
    "happy": "#eab308",
    "sadness": "#3b82f6",
    "sad": "#3b82f6",
    "fear": "#8b5cf6",
    "anger": "#ef4444",
    "surprise": "#ec4899",
    "love": "#f43f5e",
    "neutral": "#64748b",
    "unknown": "#94a3b8",
}


def _emotion_color(emotion: str) -> str:
    return EMOTION_COLORS.get(str(emotion).strip().lower(), "#6366f1")


def _star_rating(rating: float) -> str:
    """Convert a 0-10 rating to an accessible star string."""
    stars = max(0, min(5, round((rating or 0) / 2)))
    return "★" * stars + "☆" * (5 - stars)


def _genre_badges(genres) -> str:
    if not genres or str(genres).strip() == "":
        return ""
    parts = [g.strip() for g in str(genres).replace("|", ",").split(",") if g.strip()]
    return "".join(
        f'<span class="badge badge-genre">{html.escape(g)}</span>' for g in parts[:4]
    )


def render_empty_state(message: str) -> str:
    return f"""
    <div class="empty-state" role="status">
        <div class="empty-icon" aria-hidden="true">🎬</div>
        <p>{html.escape(message)}</p>
    </div>
    """


def render_results(results: list[dict]) -> str:
    if not results:
        return render_empty_state("No matches found. Try a different description.")

    cards = []
    for r in results:
        similarity_pct = max(0.0, min(1.0, r["similarity"])) * 100
        color = _emotion_color(r["emotion"])
        overview = html.escape(r["overview"]) or "No overview available."
        title = html.escape(str(r["title"]))
        emotion = html.escape(str(r["emotion"]))

        card = f"""
        <article class="result-card" aria-label="Recommendation {r['rank']}: {title}">
            <header class="card-header">
                <span class="rank-badge" aria-hidden="true">#{r['rank']}</span>
                <h3 class="card-title">{title}</h3>
            </header>

            <div class="card-meta" role="list">
                <span class="meta-item" role="listitem" title="Rating: {r['rating']:.1f} / 10">
                    <span class="stars" aria-hidden="true">{_star_rating(r['rating'])}</span>
                    <span class="meta-value">{r['rating']:.1f}</span>
                </span>
                <span class="meta-item" role="listitem">
                    <span class="dot" style="background:{color}" aria-hidden="true"></span>
                    <span class="meta-value">{emotion}</span>
                </span>
                <span class="meta-item similarity-item" role="listitem">
                    <span class="meta-label">Match</span>
                    <span class="meta-value">{similarity_pct:.1f}%</span>
                </span>
            </div>

            <div class="similarity-bar" role="progressbar"
                 aria-valuenow="{similarity_pct:.0f}" aria-valuemin="0" aria-valuemax="100"
                 aria-label="Similarity score">
                <div class="similarity-fill" style="width:{similarity_pct:.1f}%"></div>
            </div>

            <div class="badges">{_genre_badges(r['genres'])}</div>

            <p class="card-overview">{overview}</p>
        </article>
        """
        cards.append(card)

    return f'<div class="results-grid">{"".join(cards)}</div>'


def recommend_movies(query: str, top_k: int):
    """Gradio-facing handler: validates input, returns HTML."""
    if not query or query.strip() == "":
        return render_empty_state("Enter a description above to get started.")
    results = get_recommendations(query.strip(), top_k)
    return render_results(results)


# ============================================================
# 5. THEME & CSS — isolated so the look can be re-skinned easily
# ============================================================

theme = gr.themes.Soft(
    primary_hue="indigo",
    secondary_hue="slate",
    neutral_hue="slate",
    font=[gr.themes.GoogleFont("Inter"), "ui-sans-serif", "system-ui", "sans-serif"],
    font_mono=[gr.themes.GoogleFont("JetBrains Mono"), "ui-monospace", "monospace"],
).set(
    body_background_fill="*neutral_50",
    block_background_fill="white",
    block_border_width="1px",
    block_radius="16px",
    block_shadow="0 1px 3px rgba(15, 23, 42, 0.06)",
    button_primary_background_fill="*primary_600",
    button_primary_background_fill_hover="*primary_700",
    button_primary_text_color="white",
    input_radius="12px",
)

CUSTOM_CSS = """
:root {
    --card-radius: 16px;
    --transition-fast: 150ms ease;
    --transition-base: 220ms cubic-bezier(0.4, 0, 0.2, 1);
}

* { box-sizing: border-box; }

.gradio-container {
    max-width: 1180px !important;
    margin: 0 auto !important;
}

/* ---------- Header ---------- */
.app-header {
    text-align: center;
    padding: 2rem 1rem 1rem;
}
.app-header h1 {
    font-size: 1.85rem;
    font-weight: 700;
    letter-spacing: -0.02em;
    margin-bottom: 0.35rem;
}
.app-header p {
    color: var(--body-text-color-subdued, #64748b);
    font-size: 0.98rem;
    max-width: 560px;
    margin: 0 auto;
}

/* ---------- Search panel ---------- */
.search-panel {
    padding: 1.25rem !important;
}
.example-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    margin-top: 0.5rem;
}
.example-chips button {
    transition: transform var(--transition-fast), box-shadow var(--transition-fast);
}
.example-chips button:hover {
    transform: translateY(-1px);
}

/* ---------- Results grid ---------- */
.results-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
    gap: 1rem;
    padding: 0.25rem;
    animation: fadeIn var(--transition-base);
}

@keyframes fadeIn {
    from { opacity: 0; transform: translateY(6px); }
    to { opacity: 1; transform: translateY(0); }
}

.result-card {
    background: var(--block-background-fill, #fff);
    border: 1px solid var(--border-color-primary, #e2e8f0);
    border-radius: var(--card-radius);
    padding: 1.1rem 1.15rem;
    display: flex;
    flex-direction: column;
    gap: 0.6rem;
    transition: box-shadow var(--transition-base), transform var(--transition-base), border-color var(--transition-base);
}

.result-card:hover {
    box-shadow: 0 8px 24px rgba(15, 23, 42, 0.08);
    transform: translateY(-2px);
    border-color: #c7d2fe;
}

.card-header {
    display: flex;
    align-items: baseline;
    gap: 0.5rem;
}

.rank-badge {
    font-size: 0.72rem;
    font-weight: 700;
    color: #6366f1;
    background: #eef2ff;
    padding: 0.15rem 0.5rem;
    border-radius: 999px;
    flex-shrink: 0;
}

.card-title {
    font-size: 1.05rem;
    font-weight: 650;
    line-height: 1.3;
    margin: 0;
    letter-spacing: -0.01em;
}

.card-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 0.9rem;
    font-size: 0.82rem;
    color: #475569;
}

.meta-item {
    display: inline-flex;
    align-items: center;
    gap: 0.32rem;
}

.stars { color: #f59e0b; letter-spacing: 1px; font-size: 0.85rem; }

.dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    display: inline-block;
}

.meta-label { color: #94a3b8; font-size: 0.75rem; }
.meta-value { font-weight: 600; }

.similarity-bar {
    height: 5px;
    background: #e2e8f0;
    border-radius: 999px;
    overflow: hidden;
}
.similarity-fill {
    height: 100%;
    background: linear-gradient(90deg, #6366f1, #8b5cf6);
    border-radius: 999px;
    transition: width var(--transition-base);
}

.badges {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
}
.badge {
    font-size: 0.72rem;
    font-weight: 600;
    padding: 0.18rem 0.55rem;
    border-radius: 999px;
}
.badge-genre {
    background: #f1f5f9;
    color: #334155;
}

.card-overview {
    font-size: 0.86rem;
    line-height: 1.5;
    color: #475569;
    margin: 0;
    display: -webkit-box;
    -webkit-line-clamp: 4;
    -webkit-box-orient: vertical;
    overflow: hidden;
}

/* ---------- Empty state ---------- */
.empty-state {
    text-align: center;
    padding: 3rem 1rem;
    color: #64748b;
}
.empty-icon { font-size: 2.25rem; margin-bottom: 0.5rem; }

/* ---------- Footer ---------- */
.app-footer {
    text-align: center;
    font-size: 0.78rem;
    color: #94a3b8;
    padding: 1.5rem 0 0.5rem;
}

/* ---------- Accessibility & responsiveness ---------- */
@media (max-width: 640px) {
    .app-header h1 { font-size: 1.5rem; }
    .results-grid { grid-template-columns: 1fr; }
}

@media (prefers-reduced-motion: reduce) {
    * { animation-duration: 0.001ms !important; transition-duration: 0.001ms !important; }
}

button:focus-visible,
input:focus-visible,
textarea:focus-visible {
    outline: 2px solid #6366f1 !important;
    outline-offset: 2px !important;
}
"""

EXAMPLE_QUERIES = [
    "Space adventure with an emotional ending",
    "Romantic comedy set in a big city",
    "Horror movie with ghosts",
    "Emotional family drama",
    "Superhero action movie",
]

# ============================================================
# 6. GRADIO UI — layout only; all logic lives above
# ============================================================

with gr.Blocks(theme=theme, css=CUSTOM_CSS, title="AI Movie Recommendation System") as demo:
    gr.HTML(
        """
        <div class="app-header">
            <h1>🎬 AI Movie Recommendation System</h1>
            <p>Describe the movie you're in the mood for, in plain language,
               and get semantically matched recommendations.</p>
        </div>
        """
    )

    with gr.Row(equal_height=False):
        with gr.Column(scale=1, min_width=320):
            with gr.Group(elem_classes=["search-panel"]):
                query_input = gr.Textbox(
                    label="Describe the movie you want",
                    placeholder="e.g. Space adventure with an emotional ending",
                    lines=3,
                    autofocus=True,
                )
                top_k_input = gr.Slider(
                    minimum=1,
                    maximum=10,
                    value=5,
                    step=1,
                    label="Number of recommendations",
                )
                search_btn = gr.Button("Find Movies", variant="primary", size="lg")

                gr.Markdown("**Try an example:**")
                with gr.Row(elem_classes=["example-chips"]):
                    example_buttons = [
                        gr.Button(ex, size="sm", variant="secondary")
                        for ex in EXAMPLE_QUERIES
                    ]

        with gr.Column(scale=2):
            results_output = gr.HTML(
                value=render_empty_state("Enter a description above to get started.")
            )

    gr.HTML(
        f"""<div class="app-footer">Powered by {MODEL_NAME} sentence embeddings ·
        {len(movies):,} movies indexed</div>"""
    )

    # ---- Wiring ----
    search_btn.click(
        fn=recommend_movies,
        inputs=[query_input, top_k_input],
        outputs=results_output,
    )
    query_input.submit(
        fn=recommend_movies,
        inputs=[query_input, top_k_input],
        outputs=results_output,
    )
    for btn in example_buttons:
        btn.click(
            fn=lambda ex=btn.value: ex,
            outputs=query_input,
        ).then(
            fn=recommend_movies,
            inputs=[query_input, top_k_input],
            outputs=results_output,
        )


if __name__ == "__main__":
    demo.launch()