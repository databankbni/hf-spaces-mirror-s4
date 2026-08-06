import os
from dataclasses import dataclass
from typing import Any, Tuple

import gradio as gr
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


CASES_CSV = os.getenv("CASES_CSV", "legal_cases.csv")
DOCS_CSV = os.getenv("DOCS_CSV", "legal_documents.csv")
FEATURE_BACKEND = "tfidf"


CASE_QUERY_EXAMPLES = [
    [
        "An employee claims they were fired after reporting workplace harassment, arguing the termination was retaliatory rather than performance-based.",
        7,
    ],
    [
        "A business alleges the other party failed to honor the terms of a commercial contract, causing significant financial losses and lost opportunities.",
        7,
    ],
    [
        "A plaintiff was injured due to unsafe conditions on the defendant’s property, claiming the owner failed to maintain reasonable safety standards.",
        7,
    ],
]


DOC_QUERY_EXAMPLES = [
    ["breach of contract dispute with damages and lost profits", 8],
    ["employment retaliation after reporting harassment", 8],
    ["negligence claim involving unsafe premises and injury", 8],
]


def _clamp_preview(s: str, n: int = 420) -> str:
    s = (s or "").strip()
    return s if len(s) <= n else s[:n].rstrip() + "…"


def _fit_tfidf(texts: pd.Series) -> Tuple[TfidfVectorizer, Any]:
    vectorizer = TfidfVectorizer(
        stop_words="english",
        ngram_range=(1, 2),
        max_features=8000,
        min_df=1,
    )
    matrix = vectorizer.fit_transform(texts.tolist())
    return vectorizer, matrix


@dataclass
class DemoData:
    cases_df: pd.DataFrame
    docs_df: pd.DataFrame
    case_vectorizer: TfidfVectorizer
    doc_vectorizer: TfidfVectorizer
    case_matrix: Any
    doc_matrix: Any


def load_demo_data() -> DemoData:
    cases_df = pd.read_csv(CASES_CSV)
    docs_df = pd.read_csv(DOCS_CSV)

    cases_df["case_summary"] = cases_df["case_summary"].fillna("").astype(str)
    docs_df["text"] = docs_df["text"].fillna("").astype(str)

    case_vectorizer, case_matrix = _fit_tfidf(cases_df["case_summary"])
    doc_vectorizer, doc_matrix = _fit_tfidf(docs_df["text"])

    return DemoData(
        cases_df=cases_df,
        docs_df=docs_df,
        case_vectorizer=case_vectorizer,
        doc_vectorizer=doc_vectorizer,
        case_matrix=case_matrix,
        doc_matrix=doc_matrix,
    )


DATA = load_demo_data()


def dashboard_kpis() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"KPI": "HF mode", "Value": "Light demo"},
            {"KPI": "Feature backend", "Value": FEATURE_BACKEND},
            {"KPI": "# Legal cases", "Value": int(len(DATA.cases_df))},
            {"KPI": "# Legal documents", "Value": int(len(DATA.docs_df))},
            {"KPI": "Case feature dimension", "Value": int(DATA.case_matrix.shape[1])},
            {"KPI": "Doc feature dimension", "Value": int(DATA.doc_matrix.shape[1])},
        ]
    )


def similar_cases_by_case_id(case_id: int, top_n: int = 5) -> Tuple[pd.DataFrame, str]:
    df = DATA.cases_df
    idx = df.index[df["case_id"] == case_id]
    if len(idx) == 0:
        return pd.DataFrame(), f"Case ID {case_id} not found."

    i = int(idx[0])
    sims = cosine_similarity(DATA.case_matrix[i], DATA.case_matrix)[0]
    sims[i] = -1
    top_idx = sims.argsort()[::-1][: int(top_n)]

    rows = []
    for j in top_idx:
        rows.append(
            {
                "rank": len(rows) + 1,
                "case_id": int(df.iloc[j]["case_id"]),
                "case_title": df.iloc[j]["case_title"],
                "court_name": df.iloc[j]["court_name"],
                "date_decided": df.iloc[j]["date_decided"],
                "outcome": df.iloc[j]["outcome"],
                "similarity": float(sims[j]),
                "keywords": df.iloc[j].get("keywords", ""),
                "case_summary_preview": _clamp_preview(df.iloc[j]["case_summary"], 240),
            }
        )

    original = df.iloc[i]
    header = (
        f"**Selected Case**\n\n"
        f"- **Case ID:** {int(original['case_id'])}\n"
        f"- **Title:** {original['case_title']}\n"
        f"- **Court:** {original['court_name']}\n"
        f"- **Outcome:** {original['outcome']}\n\n"
        f"**Summary**: {original['case_summary']}"
    )
    return pd.DataFrame(rows), header


def similar_cases_by_query(query_text: str, top_n: int = 7) -> pd.DataFrame:
    query_text = (query_text or "").strip()
    if not query_text:
        return pd.DataFrame()

    q_vec = DATA.case_vectorizer.transform([query_text])
    sims = cosine_similarity(q_vec, DATA.case_matrix)[0]
    top_idx = sims.argsort()[::-1][: int(top_n)]

    rows = []
    df = DATA.cases_df
    for j in top_idx:
        rows.append(
            {
                "rank": len(rows) + 1,
                "case_id": int(df.iloc[j]["case_id"]),
                "case_title": df.iloc[j]["case_title"],
                "court_name": df.iloc[j]["court_name"],
                "date_decided": df.iloc[j]["date_decided"],
                "outcome": df.iloc[j]["outcome"],
                "similarity": float(sims[j]),
                "keywords": df.iloc[j].get("keywords", ""),
                "case_summary_preview": _clamp_preview(df.iloc[j]["case_summary"], 240),
            }
        )
    return pd.DataFrame(rows)


def similar_documents(query_text: str, top_n: int = 8) -> pd.DataFrame:
    query_text = (query_text or "").strip()
    if not query_text:
        return pd.DataFrame()

    q_vec = DATA.doc_vectorizer.transform([query_text])
    sims = cosine_similarity(q_vec, DATA.doc_matrix)[0]
    top_idx = sims.argsort()[::-1][: int(top_n)]

    rows = []
    df = DATA.docs_df
    for j in top_idx:
        rows.append(
            {
                "rank": len(rows) + 1,
                "doc_id": int(df.iloc[j]["doc_id"]),
                "similarity": float(sims[j]),
                "text_preview": _clamp_preview(df.iloc[j]["text"]),
            }
        )
    return pd.DataFrame(rows)


def doc_details_by_doc_id(doc_id: int) -> Tuple[str, str]:
    df = DATA.docs_df
    idx = df.index[df["doc_id"].astype(int) == int(doc_id)]
    if len(idx) == 0:
        return f"Doc {doc_id} not found.", ""
    row = df.iloc[int(idx[0])]
    return f"**Document {int(row['doc_id'])}**", row["text"]


def compare_docs(doc_id_a: int, doc_id_b: int) -> Tuple[str, str, str]:
    df = DATA.docs_df
    doc_ids = df["doc_id"].astype(int).tolist()
    id_to_pos = {doc_id: pos for pos, doc_id in enumerate(doc_ids)}

    a = int(doc_id_a)
    b = int(doc_id_b)
    if a not in id_to_pos or b not in id_to_pos:
        return "One or both doc IDs not found.", "", ""

    pa = id_to_pos[a]
    pb = id_to_pos[b]
    sim = float(cosine_similarity(DATA.doc_matrix[pa], DATA.doc_matrix[pb])[0, 0])

    ra = df.iloc[pa]
    rb = df.iloc[pb]
    headline = (
        f"**Cosine Similarity:** `{sim:.4f}`  \n"
        f"- Doc A: **{int(ra['doc_id'])}**  \n"
        f"- Doc B: **{int(rb['doc_id'])}**"
    )
    return headline, ra["text"], rb["text"]


def make_app() -> gr.Blocks:
    case_id_choices = sorted(DATA.cases_df["case_id"].astype(int).unique().tolist())
    doc_id_choices = sorted(DATA.docs_df["doc_id"].astype(int).unique().tolist())

    with gr.Blocks(theme=gr.themes.Soft(), title="Legal Search Demo") as demo:
        gr.Markdown(
            """
# ⚖️ Legal Search Demo (HF-Light Edition)

This Hugging Face version is intentionally trimmed for faster CPU startup.

Included:
- similar case search
- free-text legal search
- document search
- document comparison

Removed from the HF demo:
- t-SNE visualization
- K-Means clustering
- artifact rebuild workflow
"""
        )

        with gr.Tab("Dashboard"):
            gr.Dataframe(value=dashboard_kpis(), interactive=False, wrap=True)
            gr.Markdown(
                """
This hosted demo focuses on retrieval-style workflows only, so it can start faster and behave more reliably on CPU Spaces.
"""
            )

        with gr.Tab("Similar Legal Cases"):
            with gr.Row():
                with gr.Column(scale=1):
                    case_id = gr.Dropdown(
                        choices=case_id_choices,
                        value=case_id_choices[0],
                        label="Pick an existing Case ID",
                    )
                    top_n_cases = gr.Slider(3, 15, value=5, step=1, label="Top N similar cases")
                    btn_cases = gr.Button("Find similar cases", variant="primary")
                with gr.Column(scale=2):
                    selected_case_md = gr.Markdown()
                    cases_table = gr.Dataframe(label="Most similar cases", interactive=False, wrap=True)

            btn_cases.click(similar_cases_by_case_id, inputs=[case_id, top_n_cases], outputs=[cases_table, selected_case_md])

            gr.Markdown("### Or search by a free-text query")
            with gr.Row():
                query = gr.Textbox(
                    label="Describe a case in your own words",
                    placeholder="e.g., employment discrimination, wrongful termination, retaliation...",
                )
                top_n_query = gr.Slider(3, 15, value=7, step=1, label="Top N results")

            query_table = gr.Dataframe(label="Results", interactive=False, wrap=True)
            btn_query = gr.Button("Search cases", variant="secondary")
            btn_query.click(similar_cases_by_query, inputs=[query, top_n_query], outputs=[query_table])

            gr.Examples(
                examples=CASE_QUERY_EXAMPLES,
                inputs=[query, top_n_query],
                outputs=[query_table],
                fn=similar_cases_by_query,
                label="Sample legal search queries",
                cache_examples=False,
            )

        with gr.Tab("Document Search"):
            with gr.Row():
                doc_query = gr.Textbox(
                    label="Enter a text query",
                    placeholder="e.g., contract breach, negligence, damages, arbitration clause...",
                )
                doc_top_n = gr.Slider(3, 20, value=8, step=1, label="Top N")

            doc_results = gr.Dataframe(label="Most similar documents", interactive=False, wrap=True)
            btn_doc_sim = gr.Button("Search documents", variant="primary")
            btn_doc_sim.click(similar_documents, inputs=[doc_query, doc_top_n], outputs=[doc_results])

            gr.Examples(
                examples=DOC_QUERY_EXAMPLES,
                inputs=[doc_query, doc_top_n],
                outputs=[doc_results],
                fn=similar_documents,
                label="Sample document search queries",
                cache_examples=False,
            )

            with gr.Row():
                inspect_doc_id = gr.Dropdown(
                    choices=doc_id_choices,
                    value=doc_id_choices[0],
                    label="Inspect a document by ID",
                )
                inspect_btn = gr.Button("Load document")

            inspect_header = gr.Markdown()
            inspect_text = gr.Textbox(label="Full document text", lines=14)
            inspect_btn.click(
                lambda did: doc_details_by_doc_id(int(did)),
                inputs=[inspect_doc_id],
                outputs=[inspect_header, inspect_text],
            )

        with gr.Tab("Compare Documents"):
            with gr.Row():
                with gr.Column(scale=1):
                    doc_a = gr.Dropdown(choices=doc_id_choices, value=doc_id_choices[0], label="Doc A")
                    doc_b = gr.Dropdown(
                        choices=doc_id_choices,
                        value=doc_id_choices[min(1, len(doc_id_choices) - 1)],
                        label="Doc B",
                    )
                    compare_btn = gr.Button("Compare", variant="primary")
                    compare_headline = gr.Markdown()

                with gr.Column(scale=1):
                    text_a = gr.Textbox(label="Doc A text", lines=14)
                with gr.Column(scale=1):
                    text_b = gr.Textbox(label="Doc B text", lines=14)

            compare_btn.click(compare_docs, inputs=[doc_a, doc_b], outputs=[compare_headline, text_a, text_b])

    return demo


demo = make_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT", "7860"))
    demo.launch(server_name="0.0.0.0", server_port=port)
