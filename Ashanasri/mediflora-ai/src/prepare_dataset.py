import argparse
import base64
import json
import logging
import mimetypes
import re
from pathlib import Path
from typing import Dict, Iterable, List, Optional

import fitz
from bs4 import BeautifulSoup


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RAW_DIR = PROJECT_ROOT / "data"
DEFAULT_SCRAPED_DIR = DEFAULT_RAW_DIR / "herbal_reality"
DEFAULT_OUTPUT_DIR = DEFAULT_RAW_DIR / "processed"

logger = logging.getLogger("dataset_preparer")

SECTION_ALIASES = {
    "preparation": (
        "preparation",
        "preperation",
        "herbal preparation",
        "plant parts used",
        "recipe",
        "ingredients",
        "how to make",
        "infusion",
        "decoction",
        "tincture",
        "capsule",
        "powder",
    ),
    "dosage": ("dosage", "dose"),
    "safety": ("safety", "avoid", "side effects"),
    "contraindications": ("contraindications", "interactions"),
    "habitat": ("habitat", "where it grows", "how to grow", "sustainability", "quality"),
    "indications": ("key indications", "what can i use", "herbal solutions", "signs and symptoms"),
    "actions": ("key actions", "herbal actions", "western actions", "ayurvedic actions", "chinese actions"),
}

SKIP_SECTION_HEADINGS = {
    "references",
    "contents",
    "related articles",
    "meet our herbal experts",
}

SKIP_DATA_DIRS = {
    "herbal_reality",
    "herbal_reality_test",
    "herbal_reality_smoke",
    "processed",
}


def clean_text(value: str) -> str:
    value = re.sub(r"\r\n?", "\n", value or "")
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


def read_jsonl(path: Path) -> List[dict]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def write_jsonl(path: Path, rows: Iterable[dict]) -> int:
    count = 0
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            count += 1
    return count


def section_matches(heading: str, aliases: Iterable[str]) -> bool:
    lowered = heading.lower()
    return any(alias in lowered for alias in aliases)


def collect_sections(sections: Dict[str, str], field: str) -> str:
    aliases = SECTION_ALIASES[field]
    parts = []
    seen = set()
    for heading, text in sections.items():
        if section_matches(heading, aliases):
            cleaned = clean_text(text)
            if cleaned and cleaned not in seen:
                parts.append(f"{heading}: {cleaned}")
                seen.add(cleaned)
    return "\n\n".join(parts)


def normalise_images(images: List[dict]) -> List[dict]:
    records = []
    for index, image in enumerate(images or [], start=1):
        local_path = image.get("local_path", "")
        mime_type = mimetypes.guess_type(local_path)[0] or "image/jpeg"
        records.append(
            {
                "index": index,
                "alt": clean_text(image.get("alt", "")),
                "source_url": image.get("url", ""),
                "local_path": local_path,
                "mime_type": mime_type,
            }
        )
    return records


def clean_scraped_page(page: dict) -> dict:
    sections = page.get("sections") or {}
    images = normalise_images(page.get("images") or [])
    return {
        "id": f"{page.get('page_type')}:{page.get('slug')}",
        "page_type": page.get("page_type", ""),
        "title": clean_text(page.get("title", "")),
        "slug": page.get("slug", ""),
        "url": page.get("url", ""),
        "source": page.get("source", "Herbal Reality"),
        "summary": clean_text(page.get("summary", "")),
        "botanical_name": clean_text(page.get("botanical_name", "")),
        "family": clean_text(page.get("family", "")),
        "last_reviewed": page.get("last_reviewed", ""),
        "indications": collect_sections(sections, "indications"),
        "actions": collect_sections(sections, "actions"),
        "preparation": collect_sections(sections, "preparation"),
        "dosage": collect_sections(sections, "dosage"),
        "safety": collect_sections(sections, "safety"),
        "contraindications": collect_sections(sections, "contraindications"),
        "habitat": collect_sections(sections, "habitat"),
        "sections": {key: clean_text(value) for key, value in sections.items()},
        "related_herbs": page.get("related_herbs") or [],
        "related_conditions": page.get("related_conditions") or [],
        "images": images,
        "primary_image": images[0] if images else None,
    }


def image_to_data_uri(path: Path, mime_type: str) -> Optional[str]:
    if not path.exists() or not path.is_file():
        return None
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"


def build_image_payloads(clean_pages: Iterable[dict], project_root: Path) -> List[dict]:
    payloads = []
    for page in clean_pages:
        for image in page.get("images") or []:
            local_path = image.get("local_path")
            if not local_path:
                continue
            full_path = project_root / local_path
            data_uri = image_to_data_uri(full_path, image.get("mime_type", "image/jpeg"))
            if not data_uri:
                continue
            payloads.append(
                {
                    "page_id": page["id"],
                    "page_type": page["page_type"],
                    "slug": page["slug"],
                    "title": page["title"],
                    "image_index": image["index"],
                    "alt": image.get("alt", ""),
                    "mime_type": image.get("mime_type", "image/jpeg"),
                    "source_url": image.get("source_url", ""),
                    "data_uri": data_uri,
                }
            )
    return payloads


def page_to_document_text(page: dict) -> str:
    fields = [
        ("Title", page["title"]),
        ("Type", page["page_type"]),
        ("Botanical name", page.get("botanical_name", "")),
        ("Summary", page.get("summary", "")),
        ("Indications", page.get("indications", "")),
        ("Actions", page.get("actions", "")),
        ("Preparation", page.get("preparation", "")),
        ("Dosage", page.get("dosage", "")),
        ("Safety", page.get("safety", "")),
        ("Contraindications and interactions", page.get("contraindications", "")),
        ("Habitat and availability clues", page.get("habitat", "")),
        ("Related herbs", "; ".join(page.get("related_herbs") or [])),
        ("Related conditions", "; ".join(page.get("related_conditions") or [])),
        ("URL", page.get("url", "")),
    ]
    return "\n".join(f"{label}: {value}" for label, value in fields if value).strip()


def build_page_section_documents(page: dict) -> List[dict]:
    related = []
    if page.get("related_herbs"):
        related.append(f"Related herbs: {'; '.join(page['related_herbs'])}")
    if page.get("related_conditions"):
        related.append(f"Related conditions: {'; '.join(page['related_conditions'])}")

    common = [
        f"Title: {page['title']}",
        f"Type: {page['page_type']}",
        f"Botanical name: {page.get('botanical_name', '')}" if page.get("botanical_name") else "",
        f"Summary: {page.get('summary', '')}" if page.get("summary") else "",
    ]
    common_text = "\n".join(part for part in common if part)

    documents = [
        {
            "section_type": "clinical_overview",
            "text": "\n".join(
                part
                for part in [
                    common_text,
                    f"Indications and uses:\n{page.get('indications', '')}",
                    f"Actions:\n{page.get('actions', '')}",
                    "\n".join(related),
                    f"URL: {page.get('url', '')}",
                ]
                if part and not part.endswith(":\n")
            ),
        },
        {
            "section_type": "preparation_dosage",
            "text": "\n".join(
                part
                for part in [
                    common_text,
                    f"Preparation and how to use:\n{page.get('preparation', '')}",
                    f"Dosage:\n{page.get('dosage', '')}",
                    f"URL: {page.get('url', '')}",
                ]
                if part and not part.endswith(":\n")
            ),
        },
        {
            "section_type": "safety",
            "text": "\n".join(
                part
                for part in [
                    common_text,
                    f"Safety:\n{page.get('safety', '')}",
                    f"Contraindications and interactions:\n{page.get('contraindications', '')}",
                    f"URL: {page.get('url', '')}",
                ]
                if part and not part.endswith(":\n")
            ),
        },
        {
            "section_type": "habitat",
            "text": "\n".join(
                part
                for part in [
                    common_text,
                    f"Habitat and availability clues:\n{page.get('habitat', '')}",
                    f"URL: {page.get('url', '')}",
                ]
                if part and not part.endswith(":\n")
            ),
        },
    ]

    for heading, text in page.get("sections", {}).items():
        if heading.lower().strip() in SKIP_SECTION_HEADINGS:
            continue
        if any(section_matches(heading, aliases) for aliases in SECTION_ALIASES.values()):
            continue
        cleaned = clean_text(text)
        if len(cleaned.split()) < 40:
            continue
        documents.append(
            {
                "section_type": "supporting_detail",
                "text": "\n".join([common_text, f"{heading}:\n{cleaned}", f"URL: {page.get('url', '')}"]),
            }
        )

    return [doc for doc in documents if len(clean_text(doc["text"]).split()) >= 20]


def chunk_text(text: str, chunk_size: int, overlap: int) -> List[str]:
    words = clean_text(text).split()
    if not words:
        return []
    chunks = []
    step = max(1, chunk_size - overlap)
    for start in range(0, len(words), step):
        chunk = " ".join(words[start : start + chunk_size])
        if chunk:
            chunks.append(chunk)
        if start + chunk_size >= len(words):
            break
    return chunks


def chunks_from_pages(pages: List[dict], chunk_size: int, overlap: int) -> List[dict]:
    chunks = []
    for page in pages:
        section_documents = build_page_section_documents(page)
        chunk_index = 1
        for section_doc in section_documents:
            section_chunks = chunk_text(section_doc["text"], chunk_size, overlap)
            for chunk in section_chunks:
                section_type = section_doc["section_type"]
                chunk_id = f"{page['id']}:{section_type}:chunk:{chunk_index}"
                chunk_index += 1
                chunks.append(
                    {
                        "chunk_id": chunk_id,
                        "source_type": "scraped_page",
                        "section_type": section_type,
                        "page_id": page["id"],
                        "page_type": page["page_type"],
                        "title": page["title"],
                        "slug": page["slug"],
                        "url": page.get("url", ""),
                        "primary_image_key": (
                            f"{page['page_type']}:{page['slug']}:1"
                            if page.get("primary_image")
                            else ""
                        ),
                        "text": chunk,
                    }
                )
    return chunks


def extract_pdf_text(path: Path) -> str:
    parts = []
    with fitz.open(path) as document:
        for page in document:
            parts.append(page.get_text())
    return clean_text("\n".join(parts))


def extract_html_text(path: Path) -> str:
    soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="ignore"), "html.parser")
    for tag in soup(["script", "style", "nav", "footer"]):
        tag.decompose()
    return clean_text(soup.get_text("\n"))


def iter_document_files(data_dir: Path) -> Iterable[Path]:
    for path in sorted(data_dir.iterdir()):
        if path.is_dir() and path.name in SKIP_DATA_DIRS:
            continue
        if path.is_file() and path.suffix.lower() in {".pdf", ".html", ".htm"}:
            yield path


def chunks_from_documents(data_dir: Path, chunk_size: int, overlap: int) -> List[dict]:
    chunks = []
    for path in iter_document_files(data_dir):
        try:
            if path.suffix.lower() == ".pdf":
                text = extract_pdf_text(path)
            else:
                text = extract_html_text(path)
        except Exception as exc:
            logger.warning("Skipping %s: %s", path, exc)
            continue

        source_id = f"document:{path.stem}"
        for index, chunk in enumerate(chunk_text(text, chunk_size, overlap), start=1):
            chunks.append(
                {
                    "chunk_id": f"{source_id}:chunk:{index}",
                    "source_type": "document",
                    "section_type": "document",
                    "page_id": source_id,
                    "page_type": "document",
                    "title": path.name,
                    "slug": path.stem,
                    "url": "",
                    "primary_image_key": "",
                    "text": chunk,
                }
            )
    return chunks


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Prepare GreenCure scraped pages and existing documents for local multilingual RAG."
    )
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--scraped-dir", type=Path, default=DEFAULT_SCRAPED_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--chunk-size", type=int, default=450)
    parser.add_argument("--chunk-overlap", type=int, default=80)
    parser.add_argument(
        "--skip-image-payloads",
        action="store_true",
        help="Do not write base64 data URI image payloads.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args.output_dir.mkdir(parents=True, exist_ok=True)

    herbs = [clean_scraped_page(row) for row in read_jsonl(args.scraped_dir / "herbs.jsonl")]
    conditions = [
        clean_scraped_page(row) for row in read_jsonl(args.scraped_dir / "conditions.jsonl")
    ]
    pages = herbs + conditions

    scraped_chunks = chunks_from_pages(pages, args.chunk_size, args.chunk_overlap)
    document_chunks = chunks_from_documents(args.data_dir, args.chunk_size, args.chunk_overlap)
    all_chunks = scraped_chunks + document_chunks

    counts = {
        "herbs_clean": write_jsonl(args.output_dir / "herbs_clean.jsonl", herbs),
        "conditions_clean": write_jsonl(args.output_dir / "conditions_clean.jsonl", conditions),
        "rag_chunks": write_jsonl(args.output_dir / "rag_chunks.jsonl", all_chunks),
        "scraped_chunks": len(scraped_chunks),
        "document_chunks": len(document_chunks),
    }

    if not args.skip_image_payloads:
        image_payloads = build_image_payloads(pages, PROJECT_ROOT)
        counts["image_payloads"] = write_jsonl(
            args.output_dir / "image_payloads.jsonl", image_payloads
        )

    manifest = {
        "embedder_recommendation": "BAAI/bge-m3",
        "llm_recommendation": "Qwen/Qwen2.5-7B-Instruct in 4-bit on GPU",
        "notes": [
            "Use rag_chunks.jsonl for embeddings.",
            "Do not embed image data_uri strings.",
            "Return images to the client from image_payloads.jsonl or encode them at API response time.",
        ],
        "counts": counts,
    }
    (args.output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    logger.info("Prepared dataset in %s", args.output_dir)
    logger.info("Counts: %s", counts)


if __name__ == "__main__":
    main()
