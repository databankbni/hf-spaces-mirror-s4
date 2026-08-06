import argparse
import json
import os
import pickle
import re
from pathlib import Path
from typing import List

import faiss
import numpy as np

os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("TRANSFORMERS_NO_TF", "1")
if os.getenv("GREEN_CURE_HF_OFFLINE", "1") == "1":
    os.environ.setdefault("HF_HUB_OFFLINE", "1")

from sentence_transformers import SentenceTransformer

from src.image_payloads import get_image_payload


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INDEX_DIR = Path(os.getenv("GREEN_CURE_INDEX_DIR", PROJECT_ROOT / "vector_store_local"))

SWAHILI_QUERY_EXPANSIONS = {
    "kikohozi": "cough bronchitis respiratory expectorant",
    "mafua": "cold flu influenza rhinitis sinusitis respiratory",
    "homa": "fever influenza infection",
    "koo": "sore throat throat infection",
    "pua": "nasal congestion rhinitis sinusitis",
    "kupumua": "breathing breathlessness respiratory asthma",
    "kifua": "chest pain chest tightness respiratory cough bronchitis angina",
    "mgongo": "back pain lower back pain musculoskeletal pain inflammation",
    "mgogo": "back pain lower back pain musculoskeletal pain inflammation",
    "kiuno": "lower back pain waist pain musculoskeletal pain inflammation",
    "banwa": "tightness chest tightness breathing difficulty",
    "kubanwa": "tightness chest tightness breathing difficulty",
    "chunusi": "acne skin pimples",
    "kuhara": "diarrhoea diarrhea digestive",
    "tumbo": "stomach abdominal digestive gastritis",
    "maumivu": "pain inflammation",
    "usingizi": "insomnia sleep",
    "wasiwasi": "anxiety nervous tension stress",
    "dawa": "medicine remedy treatment recommendation",
    "mtishamba": "herbal remedy medicinal plant preparation dosage",
    "mitishamba": "herbal remedies medicinal plants preparation dosage",
}

CLINICAL_SECTION_TYPES = {
    "clinical_overview",
    "preparation_dosage",
    "safety",
    "supporting_detail",
    "document",
}

HABITAT_INTENT_WORDS = {
    "habitat",
    "grow",
    "grows",
    "cultivate",
    "cultivation",
    "where found",
    "where it grows",
    "inapatikana",
    "hupatikana",
    "zinapatikana",
    "kupanda",
    "kulima",
}

SECTION_SCORE_BOOSTS = {
    "clinical_overview": 0.09,
    "preparation_dosage": 0.06,
    "safety": 0.02,
    "supporting_detail": 0.01,
    "document": 0.0,
    "habitat": -0.08,
}


def tokens(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-zA-Z]{3,}", text.lower())}


def lexical_score(query: str, chunk: dict) -> float:
    query_tokens = tokens(query)
    if not query_tokens:
        return 0.0
    title_tokens = tokens(chunk.get("title", ""))
    text_tokens = tokens(chunk.get("text", ""))
    title_overlap = len(query_tokens & title_tokens)
    text_overlap = len(query_tokens & text_tokens)
    return min(0.12, (title_overlap * 0.035) + (text_overlap * 0.008))


def expand_query(query: str) -> str:
    lowered = query.lower()
    expansions = [
        expansion
        for swahili_word, expansion in SWAHILI_QUERY_EXPANSIONS.items()
        if swahili_word in lowered
    ]
    if not expansions:
        return query
    return f"{query}\nEnglish medical meaning: {'; '.join(expansions)}"


def wants_habitat(query: str) -> bool:
    lowered = query.lower()
    return any(word in lowered for word in HABITAT_INTENT_WORDS)


class LocalHerbalSearch:
    def __init__(
        self,
        index_dir: Path = DEFAULT_INDEX_DIR,
        model_name: str = "BAAI/bge-m3",
        device: str | None = None,
    ) -> None:
        self.index = faiss.read_index(str(index_dir / "greencure_bge_m3.faiss"))
        with (index_dir / "chunks.pkl").open("rb") as handle:
            self.chunks = pickle.load(handle)
        kwargs = {"device": device} if device else {}
        if os.getenv("GREEN_CURE_HF_OFFLINE", "1") == "1":
            kwargs["local_files_only"] = True
        try:
            self.embedder = SentenceTransformer(model_name, **kwargs)
        except TypeError:
            kwargs.pop("local_files_only", None)
            self.embedder = SentenceTransformer(model_name, **kwargs)

    def embed_query(self, query: str) -> np.ndarray:
        search_query = expand_query(query)
        return self.embedder.encode(
            [search_query],
            convert_to_numpy=True,
            normalize_embeddings=True,
        ).astype("float32")[0]

    def search(
        self,
        query: str,
        k: int = 6,
        include_images: bool = True,
        clinical_only: bool = True,
    ) -> List[dict]:
        search_query = expand_query(query)
        vector = self.embed_query(query)[None, :]
        candidate_count = min(len(self.chunks), max(k * 8, 30))
        scores, indices = self.index.search(vector, candidate_count)

        results = []
        for score, index in zip(scores[0], indices[0]):
            if index < 0:
                continue
            chunk = dict(self.chunks[index])
            section_type = chunk.get("section_type", "")
            if clinical_only and not wants_habitat(query) and section_type not in CLINICAL_SECTION_TYPES:
                continue
            chunk["score"] = float(score)
            chunk["lexical_score"] = lexical_score(search_query, chunk)
            chunk["reranked_score"] = (
                float(score)
                + SECTION_SCORE_BOOSTS.get(section_type, 0.0)
                + chunk["lexical_score"]
            )
            if include_images and chunk.get("page_type") in {"herb", "condition"}:
                chunk["image"] = get_image_payload(chunk["page_type"], chunk["slug"])
            results.append(chunk)
        results.sort(key=lambda item: item["reranked_score"], reverse=True)
        return results[:k]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Search the local GreenCure FAISS index.")
    parser.add_argument("query")
    parser.add_argument("--index-dir", type=Path, default=DEFAULT_INDEX_DIR)
    parser.add_argument("--model-name", default="BAAI/bge-m3")
    parser.add_argument("--device", default=None)
    parser.add_argument("-k", type=int, default=5)
    parser.add_argument("--no-images", action="store_true")
    parser.add_argument(
        "--include-habitat",
        action="store_true",
        help="Allow habitat/how-to-grow chunks even when the query is clinical.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    searcher = LocalHerbalSearch(
        index_dir=args.index_dir,
        model_name=args.model_name,
        device=args.device,
    )
    results = searcher.search(
        args.query,
        k=args.k,
        include_images=not args.no_images,
        clinical_only=not args.include_habitat,
    )
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
