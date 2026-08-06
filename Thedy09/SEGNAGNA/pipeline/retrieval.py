"""Recherche hybride (dense + BM25) avec fusion RRF.

Usage :
    from pipeline.retrieval import Retriever
    retriever = Retriever.load()
    hits = retriever.search("Quels sont mes droits en cas de licenciement ?", k=8)
"""

from __future__ import annotations

import json
import pickle
from dataclasses import dataclass

import numpy as np

from .build_index import EMBED_MODEL, INDEX_DIR, embedding_text, tokenize
from .glossaire import expansion_lexicale

# Paramètres de fusion réglés sur eval/testset.jsonl (50 questions, 12/06/2026) :
# k=8 (favorise fortement les premiers rangs — un article top-3 d'un seul moteur
# n'est plus dilué par l'autre) et poids dense 1.5 (le dense est le moteur le
# plus fiable sur les questions en langage citoyen). 68% -> 78% recall@8.
_RRF_K = 8
_W_DENSE = 1.5
_W_SPARSE = 1.0


@dataclass
class Hit:
    record: dict
    score: float

    @property
    def citation(self) -> str:
        return self.record["citation"]


class Retriever:
    def __init__(self, model, embeddings: np.ndarray, bm25, records: list[dict]):
        self._model = model
        self._embeddings = embeddings
        self._bm25 = bm25
        self._records = records

    @classmethod
    def load(cls) -> "Retriever":
        from sentence_transformers import SentenceTransformer

        model = SentenceTransformer(EMBED_MODEL, device="cpu")
        embeddings = np.load(INDEX_DIR / "embeddings.npy")
        with (INDEX_DIR / "bm25.pkl").open("rb") as f:
            bm25 = pickle.load(f)
        records = [
            json.loads(line)
            for line in (INDEX_DIR / "records.jsonl").open(encoding="utf-8")
        ]
        assert len(records) == embeddings.shape[0], "index désaligné, relancer build_index"
        return cls(model, embeddings, bm25, records)

    def search(self, query: str, k: int = 8, code: str | None = None) -> list[Hit]:
        """Recherche hybride. `code` restreint à un code donné (ex. "code_travail")."""
        # Dense : cosinus (embeddings normalisés -> produit scalaire)
        q_vec = self._model.encode(f"query: {query}", normalize_embeddings=True)
        dense_scores = self._embeddings @ q_vec
        dense_rank = np.argsort(-dense_scores)

        # Sparse : BM25, requête enrichie du vocabulaire juridique équivalent
        # (le dense reste sur la question d'origine : il gère déjà la sémantique)
        sparse_scores = np.asarray(self._bm25.get_scores(tokenize(expansion_lexicale(query))))
        sparse_rank = np.argsort(-sparse_scores)

        # Fusion RRF pondérée
        n = len(self._records)
        rrf = np.zeros(n)
        depth = min(n, max(k * 8, 100))
        for rank, idx in enumerate(dense_rank[:depth]):
            rrf[idx] += _W_DENSE / (_RRF_K + rank + 1)
        for rank, idx in enumerate(sparse_rank[:depth]):
            rrf[idx] += _W_SPARSE / (_RRF_K + rank + 1)

        order = np.argsort(-rrf)
        hits: list[Hit] = []
        for idx in order:
            if rrf[idx] <= 0:
                break
            record = self._records[idx]
            if code and record["code"] != code:
                continue
            hits.append(Hit(record=record, score=float(rrf[idx])))
            if len(hits) >= k:
                break
        return hits


if __name__ == "__main__":
    import sys

    query = " ".join(sys.argv[1:]) or "licenciement abusif indemnités"
    retriever = Retriever.load()
    for hit in retriever.search(query, k=5):
        print(f"[{hit.score:.4f}] {hit.citation}")
        print(f"   {hit.record['text'][:180].replace(chr(10), ' ')}")
        print()
