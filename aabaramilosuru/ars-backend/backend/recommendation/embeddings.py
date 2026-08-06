"""
Content embedding generation.

Uses a simple TF-IDF vectoriser over video metadata (title, description, tags, category)
to produce 128-dim dense embeddings. Falls back to a deterministic hash-based embedding
for items with no metadata (cold content).

In production you would replace this with a sentence-transformer or CLIP model.
"""

import hashlib
import re
import threading
from typing import Optional

import numpy as np

from .storage import get_content_embedding, set_content_embedding, get_all_content_embeddings

# ---------------------------------------------------------------------------
# Simple bag-of-words → dense embedding (trainable pseudo-TF-IDF)
# ---------------------------------------------------------------------------

_EMBEDDING_DIM = 128
_vocab: dict[str, int] = {}  # word → index
_idf: np.ndarray | None = None
_doc_count: int = 0
_vocab_lock = threading.Lock()
_tfidf_fitted = False

# Random projection matrix (Johnson–Lindenstrauss style)
_PROJECTION: np.ndarray | None = None


def _ensure_vocab():
    """Lazy-init the vocabulary and projection matrix."""
    global _PROJECTION, _tfidf_fitted
    if _PROJECTION is None:
        rng = np.random.RandomState(42)
        _PROJECTION = rng.randn(_EMBEDDING_DIM, 512).astype(np.float32)


def _tokenise(text: str) -> list[str]:
    """Simple tokeniser: lowercase, split on non-alphanumeric."""
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return [w for w in text.split() if len(w) > 1 and len(w) < 30]


def _hash_embedding(content_id: str) -> np.ndarray:
    """Deterministic hash-based embedding for cold items with no metadata."""
    h = hashlib.sha256(content_id.encode()).digest()
    arr = np.frombuffer(h[: _EMBEDDING_DIM * 4], dtype=np.float32).copy()
    # Normalise so dot products are bounded
    norm = np.linalg.norm(arr)
    if norm > 0:
        arr /= norm
    return arr


def _bow_vector(tokens: list[str]) -> np.ndarray:
    """Build a 512-dim bag-of-words vector using the learned IDF weights."""
    global _vocab, _idf, _doc_count, _tfidf_fitted
    vec = np.zeros(512, dtype=np.float32)
    if not tokens:
        return vec
    with _vocab_lock:
        for token in tokens:
            idx = _vocab.get(token)
            if idx is not None and idx < 512 and _idf is not None and _doc_count > 0:
                tf = tokens.count(token) / max(len(tokens), 1)
                tfidf = tf * float(_idf[idx])
                vec[idx] = tfidf
        if np.any(vec):
            vec /= np.linalg.norm(vec) + 1e-10
    return vec


def _ensure_fitted(metadata_batch: list[dict]) -> None:
    """Build vocabulary + IDF from a batch of metadata dicts (one-time)."""
    global _vocab, _idf, _doc_count, _tfidf_fitted
    if _tfidf_fitted:
        return
    _ensure_vocab()

    docs_by_words: list[list[str]] = []
    word_docs: dict[str, int] = {}
    for meta in metadata_batch:
        text = " ".join([
            meta.get("title", ""),
            meta.get("description", ""),
            " ".join(meta.get("tags", [])),
            meta.get("category", ""),
        ])
        tokens = _tokenise(text)
        docs_by_words.append(tokens)
        for w in set(tokens):
            word_docs[w] = word_docs.get(w, 0) + 1

    with _vocab_lock:
        # Build vocabulary sorted by frequency (limit to 512)
        sorted_words = sorted(word_docs, key=word_docs.get, reverse=True)[:512]
        _vocab = {w: i for i, w in enumerate(sorted_words)}
        _doc_count = len(docs_by_words)
        _idf = np.zeros(512, dtype=np.float32)
        for w, idx in _vocab.items():
            df = word_docs.get(w, 1)
            _idf[idx] = np.log((_doc_count + 1) / (df + 1)) + 1.0
    _tfidf_fitted = True


def embed_content(
    content_id: str,
    metadata: dict | None = None,
    force: bool = False,
) -> np.ndarray:
    """Return a 128-dim embedding vector for *content_id*.

    If already cached, returns the cached version. If *force* is True,
    recomputes and overwrites any cached value.
    """
    if not force:
        cached = get_content_embedding(content_id)
        if cached is not None:
            return cached

    if metadata:
        _ensure_fitted([metadata])
        tokens = _tokenise(" ".join([
            metadata.get("title", ""),
            metadata.get("description", ""),
            " ".join(metadata.get("tags", [])),
            metadata.get("category", ""),
        ]))
        bow = _bow_vector(tokens)
        embedding = (_PROJECTION @ bow).astype(np.float32)
        norm = np.linalg.norm(embedding)
        if norm > 0:
            embedding /= norm
    else:
        embedding = _hash_embedding(content_id)

    set_content_embedding(content_id, embedding)
    return embedding


def compute_similarity(emb_a: np.ndarray, emb_b: np.ndarray) -> float:
    """Cosine similarity between two normalised vectors."""
    return float(np.dot(emb_a, emb_b))


def compute_all_similarities(content_id: str) -> list[tuple[str, float]]:
    """Return sorted list of (content_id, similarity) for all known embeddings."""
    query_emb = get_content_embedding(content_id)
    if query_emb is None:
        return []
    all_embs = get_all_content_embeddings()
    results: list[tuple[str, float]] = []
    for cid, emb in all_embs.items():
        if cid == content_id:
            continue
        sim = compute_similarity(query_emb, emb)
        results.append((cid, sim))
    results.sort(key=lambda x: x[1], reverse=True)
    return results
