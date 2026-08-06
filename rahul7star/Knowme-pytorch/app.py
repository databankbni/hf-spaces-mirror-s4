import json
import gradio as gr
import torch
import faiss
import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer

PT_FILE = "knowledge.pt"
FAISS_FILE = "knowledge.faiss"

# --------------------------------------------------
# Load data
# --------------------------------------------------

data = torch.load(PT_FILE, map_location="cpu")
index = faiss.read_index(FAISS_FILE)

ids = data["ids"]
embeddings = data["embeddings"]

model = SentenceTransformer(
    data.get(
        "embed_model",
        "BAAI/bge-base-en-v1.5"
    )
)

# --------------------------------------------------
# PT Summary
# --------------------------------------------------

def pt_info():

    emb = embeddings.numpy()

    info = {
        "embed_model": data.get("embed_model"),
        "version": data.get("version"),
        "count": len(ids),
        "keys": list(data.keys()),
        "embedding_shape": list(embeddings.shape),
        "embedding_dtype": str(embeddings.dtype),
        "embedding_min": float(emb.min()),
        "embedding_max": float(emb.max()),
        "embedding_mean": float(emb.mean()),
        "embedding_std": float(emb.std()),
        "tensor_mb": round(
            embeddings.nelement()
            * embeddings.element_size()
            / (1024 * 1024),
            4
        ),
        "unique_ids": len(set(ids)),
    }

    return info


# --------------------------------------------------
# Raw PT Dump
# --------------------------------------------------

def dump_pt():

    result = {}

    for k, v in data.items():

        if isinstance(v, torch.Tensor):

            result[k] = {
                "type": "Tensor",
                "shape": list(v.shape),
                "dtype": str(v.dtype),
                "device": str(v.device),
            }

        elif isinstance(v, list):

            result[k] = {
                "type": "List",
                "length": len(v),
                "preview": v[:10],
            }

        else:

            result[k] = {
                "type": str(type(v)),
                "value": v,
            }

    return result


# --------------------------------------------------
# FAISS Info
# --------------------------------------------------

def faiss_info():

    return {
        "vectors": index.ntotal,
        "dimension": index.d,
        "index_type": type(index).__name__,
    }


# --------------------------------------------------
# Record Viewer
# --------------------------------------------------

def show_record(idx):

    idx = int(idx)

    if idx < 0 or idx >= len(ids):
        return {
            "error": "Index out of range"
        }

    return {
        "index": idx,
        "id": ids[idx],
        "embedding_shape":
            list(embeddings[idx].shape),
        "embedding_preview":
            embeddings[idx][:50].tolist(),
        "embedding_norm":
            float(
                torch.norm(
                    embeddings[idx]
                )
            ),
    }


# --------------------------------------------------
# Self Similarity
# --------------------------------------------------

def self_similarity(idx, top_k):

    idx = int(idx)

    query = (
        embeddings[idx]
        .numpy()
        .astype(np.float32)
        .reshape(1, -1)
    )

    faiss.normalize_L2(query)

    scores, matches = index.search(
        query,
        int(top_k)
    )

    rows = []

    for score, match in zip(
        scores[0],
        matches[0]
    ):
        rows.append({
            "Index": int(match),
            "ID": ids[match],
            "Score": round(
                float(score),
                6
            )
        })

    return pd.DataFrame(rows)


# --------------------------------------------------
# Text Search
# --------------------------------------------------

def text_search(query_text, top_k):

    if not query_text.strip():
        return pd.DataFrame()

    query = model.encode(
        query_text,
        normalize_embeddings=True
    )

    query = (
        np.asarray(query)
        .astype(np.float32)
        .reshape(1, -1)
    )

    scores, matches = index.search(
        query,
        int(top_k)
    )

    rows = []

    for score, match in zip(
        scores[0],
        matches[0]
    ):
        rows.append({
            "Index": int(match),
            "ID": ids[match],
            "Score": round(
                float(score),
                6
            )
        })

    return pd.DataFrame(rows)


# --------------------------------------------------
# Full Search Details
# --------------------------------------------------

def text_search_json(query_text, top_k):

    if not query_text.strip():
        return []

    query = model.encode(
        query_text,
        normalize_embeddings=True
    )

    query = (
        np.asarray(query)
        .astype(np.float32)
        .reshape(1, -1)
    )

    scores, matches = index.search(
        query,
        int(top_k)
    )

    results = []

    for score, match in zip(
        scores[0],
        matches[0]
    ):

        results.append({
            "index": int(match),
            "id": ids[match],
            "score": float(score),
            "embedding_preview":
                embeddings[match][:20]
                .tolist(),
        })

    return results


# --------------------------------------------------
# UI
# --------------------------------------------------

with gr.Blocks() as demo:

    gr.Markdown(
        "# Knowledge PT + FAISS Explorer"
    )

    with gr.Tab("PT Summary"):

        btn = gr.Button(
            "Show Summary"
        )

        out = gr.JSON()

        btn.click(
            pt_info,
            outputs=out
        )

    with gr.Tab("Raw PT"):

        btn = gr.Button(
            "Dump PT"
        )

        out = gr.JSON()

        btn.click(
            dump_pt,
            outputs=out
        )

    with gr.Tab("FAISS Info"):

        btn = gr.Button(
            "Show FAISS Info"
        )

        out = gr.JSON()

        btn.click(
            faiss_info,
            outputs=out
        )

    with gr.Tab("Record Viewer"):

        idx = gr.Number(
            value=0,
            precision=0,
            label="Index"
        )

        btn = gr.Button(
            "View Record"
        )

        out = gr.JSON()

        btn.click(
            show_record,
            inputs=idx,
            outputs=out
        )

    with gr.Tab("Self Similarity"):

        idx = gr.Number(
            value=0,
            precision=0,
            label="Index"
        )

        top_k = gr.Slider(
            1,
            50,
            value=10,
            step=1,
            label="Top K"
        )

        btn = gr.Button(
            "Search"
        )

        out = gr.Dataframe()

        btn.click(
            self_similarity,
            inputs=[
                idx,
                top_k
            ],
            outputs=out
        )

    with gr.Tab("Text Search"):

        query = gr.Textbox(
            label="Query"
        )

        top_k = gr.Slider(
            1,
            50,
            value=10,
            step=1,
            label="Top K"
        )

        btn = gr.Button(
            "Search"
        )

        out = gr.Dataframe()

        btn.click(
            text_search,
            inputs=[
                query,
                top_k
            ],
            outputs=out
        )

    with gr.Tab("Search Details"):

        query = gr.Textbox(
            label="Query"
        )

        top_k = gr.Slider(
            1,
            50,
            value=10,
            step=1,
            label="Top K"
        )

        btn = gr.Button(
            "Search Detailed"
        )

        out = gr.JSON()

        btn.click(
            text_search_json,
            inputs=[
                query,
                top_k
            ],
            outputs=out
        )

demo.launch()