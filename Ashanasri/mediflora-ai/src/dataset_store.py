import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROCESSED_DIR = Path(os.getenv("GREEN_CURE_PROCESSED_DIR", PROJECT_ROOT / "data" / "processed"))


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    if not path.exists():
        return rows
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    return rows


@lru_cache(maxsize=4)
def load_clean_pages(processed_dir: str = str(DEFAULT_PROCESSED_DIR)) -> dict[str, dict[str, Any]]:
    base = Path(processed_dir)
    pages = {}
    for filename in ("herbs_clean.jsonl", "conditions_clean.jsonl", "local_herbs.jsonl"):
        for row in read_jsonl(base / filename):
            pages[row["id"]] = row
            pages[f"{row['page_type']}:{row['slug']}"] = row
    return pages


@lru_cache(maxsize=4)
def load_herb_name_index(processed_dir: str = str(DEFAULT_PROCESSED_DIR)) -> dict[str, dict[str, Any]]:
    herbs = {}
    for row in read_jsonl(Path(processed_dir) / "herbs_clean.jsonl"):
        title = row.get("title", "")
        slug = row.get("slug", "")
        if title:
            herbs[title.lower()] = row
        if slug:
            herbs[slug.replace("-", " ").lower()] = row
        botanical = row.get("botanical_name", "")
        if botanical:
            herbs[botanical.lower()] = row
    return herbs


def get_page(page_type: str, slug: str, processed_dir: str = str(DEFAULT_PROCESSED_DIR)) -> dict[str, Any] | None:
    return load_clean_pages(processed_dir).get(f"{page_type}:{slug}")


def get_herb(slug: str, processed_dir: str = str(DEFAULT_PROCESSED_DIR)) -> dict[str, Any] | None:
    return get_page("herb", slug, processed_dir)


def find_herb_by_name(name: str, processed_dir: str = str(DEFAULT_PROCESSED_DIR)) -> dict[str, Any] | None:
    index = load_herb_name_index(processed_dir)
    key = name.lower().strip()
    if key in index:
        return index[key]
    normalised = key.replace("’", "'").replace("-", " ")
    for candidate, row in index.items():
        if normalised == candidate.replace("-", " "):
            return row
    return None
