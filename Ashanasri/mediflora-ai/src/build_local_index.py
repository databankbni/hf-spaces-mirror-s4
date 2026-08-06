import argparse
import json
import logging
import os
import pickle
from pathlib import Path
from typing import List

import faiss
import numpy as np

os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("TRANSFORMERS_NO_TF", "1")

from sentence_transformers import SentenceTransformer


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CHUNKS_PATH = PROJECT_ROOT / "data" / "processed" / "rag_chunks.jsonl"
DEFAULT_INDEX_DIR = PROJECT_ROOT / "vector_store_local"
DEFAULT_EMBEDDER = "BAAI/bge-m3"

logger = logging.getLogger("local_index_builder")


def read_chunks(path: Path) -> List[dict]:
    chunks = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                chunks.append(json.loads(line))
    return chunks


def normalise_embeddings(embeddings: np.ndarray) -> np.ndarray:
    embeddings = embeddings.astype("float32")
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    return embeddings / np.clip(norms, 1e-12, None)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build a local FAISS index from prepared GreenCure RAG chunks."
    )
    parser.add_argument("--chunks-path", type=Path, default=DEFAULT_CHUNKS_PATH)
    parser.add_argument("--index-dir", type=Path, default=DEFAULT_INDEX_DIR)
    parser.add_argument("--model-name", default=DEFAULT_EMBEDDER)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--device", default=None, help="Example: cuda, cpu. Defaults to auto.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args.index_dir.mkdir(parents=True, exist_ok=True)

    chunks = read_chunks(args.chunks_path)
    texts = [chunk["text"] for chunk in chunks]
    logger.info("Loaded %s chunks from %s", len(chunks), args.chunks_path)

    model_kwargs = {}
    if args.device:
        model_kwargs["device"] = args.device
    embedder = SentenceTransformer(args.model_name, **model_kwargs)
    embeddings = embedder.encode(
        texts,
        batch_size=args.batch_size,
        show_progress_bar=True,
        convert_to_numpy=True,
        normalize_embeddings=True,
    ).astype("float32")

    dimension = embeddings.shape[1]
    index = faiss.IndexFlatIP(dimension)
    index.add(embeddings)

    faiss.write_index(index, str(args.index_dir / "greencure_bge_m3.faiss"))
    with (args.index_dir / "chunks.pkl").open("wb") as handle:
        pickle.dump(chunks, handle)
    (args.index_dir / "manifest.json").write_text(
        json.dumps(
            {
                "embedder": args.model_name,
                "chunks_path": str(args.chunks_path),
                "chunk_count": len(chunks),
                "dimension": dimension,
                "similarity": "cosine via normalized inner product",
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    logger.info("Saved local FAISS index to %s", args.index_dir)


if __name__ == "__main__":
    main()
