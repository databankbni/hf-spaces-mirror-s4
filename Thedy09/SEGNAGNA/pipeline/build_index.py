"""Construction de l'index hybride : embeddings denses + BM25.

- Dense : intfloat/multilingual-e5-small (384 dims, CPU-friendly).
  Convention e5 : préfixe "passage: " à l'indexation, "query: " à la recherche.
- Sparse : BM25Okapi sur tokens normalisés (minuscule, sans accents).

Sortie dans data/index/ :
- embeddings.npy   matrice (n_articles, 384) float32, normalisée L2
- bm25.pkl         index BM25 sérialisé
- records.jsonl    métadonnées alignées sur les lignes de la matrice
"""

from __future__ import annotations

import json
import pickle
import re
import unicodedata

import numpy as np

import os

from .config import DATA_DIR, FINAL_DIR

INDEX_DIR = DATA_DIR / "index"
# e5-base par défaut depuis le 12/06/2026 (recall@8 84% vs 82%, MRR 0.571 vs
# 0.515 sur eval/testset.jsonl). SEGNAGNA_EMBED_MODEL=multilingual-e5-small
# pour revenir au modèle léger (machines < 4 Go RAM) — puis reconstruire l'index.
_MODEL_NAME = os.environ.get("SEGNAGNA_EMBED_MODEL", "multilingual-e5-base")
_LOCAL_MODEL = DATA_DIR / "models" / _MODEL_NAME
EMBED_MODEL = str(_LOCAL_MODEL) if _LOCAL_MODEL.exists() else f"intfloat/{_MODEL_NAME}"
_TOKEN_RE = re.compile(r"[a-z0-9]{2,}")


def tokenize(text: str) -> list[str]:
    """Tokenisation simple et robuste aux accents pour BM25."""
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return _TOKEN_RE.findall(text)


def embedding_text(record: dict) -> str:
    """Texte enrichi soumis à l'embedder : contexte + contenu de l'article."""
    hier = " > ".join(record.get("hierarchy", {}).values())
    parts = [record["citation"]]
    if hier:
        parts.append(hier)
    parts.append(record["text"])
    return "\n".join(parts)


def run() -> None:
    from sentence_transformers import SentenceTransformer

    records = [
        json.loads(line)
        for line in (FINAL_DIR / "articles_consolidated.jsonl").open(encoding="utf-8")
    ]
    # Les articles abrogés ne sont pas indexés : ils ne doivent jamais être cités
    records = [r for r in records if r.get("status") != "abroge"]
    # Guides pratiques officiels (démarches administratives, service-public.gouv.tg)
    guides_path = DATA_DIR / "guides" / "guides.jsonl"
    if guides_path.exists():
        guides = [json.loads(line) for line in guides_path.open(encoding="utf-8")]
        records += guides
        print(f"{len(guides)} guides pratiques ajoutés")
    print(f"{len(records)} documents à indexer")

    INDEX_DIR.mkdir(parents=True, exist_ok=True)

    # --- Dense ---------------------------------------------------------
    model = SentenceTransformer(EMBED_MODEL, device="cpu")
    texts = [f"passage: {embedding_text(r)}" for r in records]
    embeddings = model.encode(
        texts,
        batch_size=32,
        show_progress_bar=True,
        normalize_embeddings=True,
    ).astype(np.float32)
    np.save(INDEX_DIR / "embeddings.npy", embeddings)
    print(f"Embeddings : {embeddings.shape}")

    # --- Sparse (BM25) ---------------------------------------------------
    from rank_bm25 import BM25Okapi

    corpus_tokens = [tokenize(embedding_text(r)) for r in records]
    bm25 = BM25Okapi(corpus_tokens)
    with (INDEX_DIR / "bm25.pkl").open("wb") as f:
        pickle.dump(bm25, f)

    # --- Métadonnées alignées -------------------------------------------
    with (INDEX_DIR / "records.jsonl").open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"Index écrit dans {INDEX_DIR}")


if __name__ == "__main__":
    run()
