"""Augment the existing FAISS index with:

1. Bilingual (Swahili + English) "router" chunks — one per condition and herb,
   holding local Swahili names and symptom phrases so Swahili queries land on
   the same pages as English ones.
2. Document chunks extracted from the Tanzanian PDFs/HTMLs in `data/`
   (antimalarial plants, Kariakoo market herbs, Swahili tiba texts, ...).

Run:  python -m src.augment_index
Writes a NEW index dir (default vector_store_local_v2) — the old one is untouched.
"""

import argparse
import json
import logging
import os
import pickle
import re
from pathlib import Path

os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("TRANSFORMERS_NO_TF", "1")

import faiss
import numpy as np

from src.dataset_store import read_jsonl
from src.swahili_names import condition_swahili, herb_swahili

logger = logging.getLogger("augment_index")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = Path(os.getenv("GREEN_CURE_PROCESSED_DIR", PROJECT_ROOT / "data" / "processed"))
DATA_DIR = PROJECT_ROOT / "data"
SRC_INDEX_DIR = Path(os.getenv("GREEN_CURE_INDEX_DIR", PROJECT_ROOT / "vector_store_local"))

DOC_CHUNK_CHARS = 1100
DOC_CHUNK_OVERLAP = 150
MAX_CHUNKS_PER_DOC = 220

# documents worth ingesting (Tanzania/East-Africa relevant, readable text)
DOC_FILES = [
    "A_comprehensive_review_of_antimalarial_medicinal_plants_used_by_Tanzanians_4f30a2976a.pdf",
    "MedicinalPlantsofKariakooMarket_DaresSalaam_Tanzania_2015_Posthouwer_Chantal_RP1_NaturalisBiodiversityCenter.pdf",
    "Mitiyaasili.pdf",
    "Common_River_Medicinal_Plant_Handbook_FINAL4.pdf",
    "plants-11-00931.pdf",
    "1746-4269-8-1.pdf",
    "TSWJ2025-6134739.pdf",
    "Tiba Mbadala Ya Maradhi. _ PDF.html",
    "Tiba Mbadala 1 _ PDF.html",
    "hhlppp-children-swahili.pdf",
]


def clean_text(text: str) -> str:
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def useful_line(line: str) -> bool:
    line = line.strip()
    if len(line) < 3:
        return False
    letters = sum(ch.isalpha() for ch in line)
    return letters >= max(3, int(len(line) * 0.5))


def extract_pdf(path: Path) -> str:
    import fitz

    doc = fitz.open(path)
    pages = []
    for page in doc:
        raw = page.get_text("text")
        lines = [l for l in raw.splitlines() if useful_line(l)]
        pages.append("\n".join(lines))
    return clean_text("\n\n".join(pages))


def extract_html(path: Path) -> str:
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="ignore"), "html.parser")
    for tag in soup(["script", "style", "nav", "header", "footer"]):
        tag.decompose()
    lines = [l for l in soup.get_text("\n").splitlines() if useful_line(l)]
    return clean_text("\n".join(lines))


def chunk_document(text: str) -> list[str]:
    chunks = []
    start = 0
    while start < len(text) and len(chunks) < MAX_CHUNKS_PER_DOC:
        end = min(len(text), start + DOC_CHUNK_CHARS)
        if end < len(text):
            # cut on a sentence/word boundary when possible
            window = text[start:end]
            cut = max(window.rfind(". "), window.rfind("\n"))
            if cut > DOC_CHUNK_CHARS // 2:
                end = start + cut + 1
        piece = text[start:end].strip()
        if len(piece) > 220:
            chunks.append(piece)
        start = max(end - DOC_CHUNK_OVERLAP, start + 1)
    return chunks


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60]


def build_document_chunks() -> list[dict]:
    chunks = []
    for filename in DOC_FILES:
        path = DATA_DIR / filename
        if not path.exists():
            logger.warning("Skipping missing document %s", filename)
            continue
        try:
            text = extract_pdf(path) if path.suffix.lower() == ".pdf" else extract_html(path)
        except Exception as exc:
            logger.warning("Failed to extract %s: %s", filename, exc)
            continue
        title = path.stem.replace("_", " ").strip()
        slug = slugify(path.stem)
        pieces = chunk_document(text)
        logger.info("Document %s -> %s chunks", filename, len(pieces))
        for i, piece in enumerate(pieces):
            chunks.append(
                {
                    "id": f"document:{slug}:{i}",
                    "page_type": "document",
                    "section_type": "document",
                    "title": title,
                    "slug": slug,
                    "url": "",
                    "text": f"Title: {title}\nSource: local document\nText: {piece}",
                }
            )
    return chunks


def build_local_plant_chunks() -> list[dict]:
    """Bilingual chunks for the Tanzanian/Zanzibar (Jozani) local plants so that
    Swahili symptom queries retrieve locally available herbs."""
    chunks = []
    for row in read_jsonl(PROCESSED_DIR / "local_herbs.jsonl"):
        slug = row.get("slug", "")
        title = row.get("title", "")
        if not slug or not title:
            continue
        sw_names = ", ".join(row.get("kiswahili_names", []))
        parts = [
            f"Title: {title}",
            "Type: herb (Tanzania/Zanzibar local medicinal plant)",
        ]
        if row.get("botanical_name"):
            parts.append(f"Botanical name: {row['botanical_name']}")
        if sw_names:
            parts.append(f"Majina ya Kiswahili: {sw_names}")
        if row.get("indications"):
            parts.append(f"Maradhi inayotibu / treats: {row['indications']}")
        if row.get("preparation"):
            parts.append(f"Matumizi / preparation: {row['preparation']}")
        parts.append(f"Inapatikana Tanzania: {row.get('availability_sw', '')}")
        chunks.append(
            {
                "id": f"router:herb:{slug}",
                "page_type": "herb",
                "section_type": "clinical_overview",
                "title": title,
                "slug": slug,
                "url": "",
                "text": "\n".join(parts),
            }
        )
    return chunks


def build_router_chunks() -> list[dict]:
    chunks = build_local_plant_chunks()
    for filename, page_type in (("conditions_clean.jsonl", "condition"), ("herbs_clean.jsonl", "herb")):
        for row in read_jsonl(PROCESSED_DIR / filename):
            slug = row.get("slug", "")
            title = row.get("title", "")
            if not slug or not title:
                continue
            sw = condition_swahili(slug) if page_type == "condition" else herb_swahili(slug)
            summary = " ".join((row.get("summary") or "").split())[:420]
            indications = " ".join((row.get("indications") or "").split())[:300]
            related = ", ".join(row.get("related_herbs", [])[:10])
            parts = [f"Title: {title}", f"Type: {page_type}"]
            botanical = row.get("botanical_name") or ""
            if botanical:
                parts.append(f"Botanical name: {botanical}")
            if sw:
                parts.append(f"Majina ya Kiswahili / Swahili names and symptoms: {sw}")
            if summary:
                parts.append(f"Summary: {summary}")
            if indications:
                parts.append(f"Indications / inatibu: {indications}")
            if related and page_type == "condition":
                parts.append(f"Related herbs / mitishamba inayohusiana: {related}")
            chunks.append(
                {
                    "id": f"router:{page_type}:{slug}",
                    "page_type": page_type,
                    "section_type": "clinical_overview",
                    "title": title,
                    "slug": slug,
                    "url": row.get("url", ""),
                    "text": "\n".join(parts),
                }
            )
    return chunks


def main() -> None:
    parser = argparse.ArgumentParser(description="Augment FAISS index with bilingual + document chunks")
    parser.add_argument("--src-index-dir", type=Path, default=SRC_INDEX_DIR)
    parser.add_argument("--out-index-dir", type=Path, default=PROJECT_ROOT / "vector_store_local_v2")
    parser.add_argument("--model-name", default="BAAI/bge-m3")
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--skip-documents", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    index = faiss.read_index(str(args.src_index_dir / "greencure_bge_m3.faiss"))
    with (args.src_index_dir / "chunks.pkl").open("rb") as handle:
        chunks: list[dict] = pickle.load(handle)
    logger.info("Loaded base index: %s chunks", len(chunks))

    new_chunks = build_router_chunks()
    logger.info("Router chunks: %s", len(new_chunks))
    if not args.skip_documents:
        new_chunks += build_document_chunks()
    logger.info("Total new chunks: %s", len(new_chunks))

    from sentence_transformers import SentenceTransformer

    embedder = SentenceTransformer(args.model_name)
    embeddings = embedder.encode(
        [c["text"] for c in new_chunks],
        batch_size=args.batch_size,
        show_progress_bar=True,
        convert_to_numpy=True,
        normalize_embeddings=True,
    ).astype("float32")

    index.add(embeddings)
    chunks.extend(new_chunks)

    args.out_index_dir.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(args.out_index_dir / "greencure_bge_m3.faiss"))
    with (args.out_index_dir / "chunks.pkl").open("wb") as handle:
        pickle.dump(chunks, handle)
    (args.out_index_dir / "manifest.json").write_text(
        json.dumps(
            {
                "embedder": args.model_name,
                "base_index": str(args.src_index_dir),
                "chunk_count": len(chunks),
                "router_and_document_chunks": len(new_chunks),
                "dimension": index.d,
                "similarity": "cosine via normalized inner product",
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    logger.info("Saved augmented index (%s chunks) to %s", len(chunks), args.out_index_dir)


if __name__ == "__main__":
    main()
