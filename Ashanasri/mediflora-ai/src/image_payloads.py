import base64
import json
import mimetypes
import os
from functools import lru_cache
from pathlib import Path
from typing import Optional


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROCESSED_DIR = Path(os.getenv("GREEN_CURE_PROCESSED_DIR", PROJECT_ROOT / "data" / "processed"))


def image_file_to_data_uri(path: str) -> Optional[str]:
    full_path = PROJECT_ROOT / path
    if not full_path.exists() or not full_path.is_file():
        return None
    mime_type = mimetypes.guess_type(full_path.name)[0] or "image/jpeg"
    encoded = base64.b64encode(full_path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"


@lru_cache(maxsize=1)
def load_image_payload_index(processed_dir: str = str(DEFAULT_PROCESSED_DIR)) -> dict:
    index = {}
    for filename in ("image_payloads.jsonl", "local_image_payloads.jsonl"):
        path = Path(processed_dir) / filename
        if not path.exists():
            continue
        with path.open("r", encoding="utf-8") as handle:
            for line in handle:
                if not line.strip():
                    continue
                payload = json.loads(line)
                key = f"{payload['page_type']}:{payload['slug']}:{payload['image_index']}"
                index[key] = payload
                index.setdefault(f"{payload['page_type']}:{payload['slug']}", payload)
    return index


def get_image_payload(
    page_type: str,
    slug: str,
    image_index: int = 1,
    processed_dir: str = str(DEFAULT_PROCESSED_DIR),
) -> Optional[dict]:
    index = load_image_payload_index(processed_dir)
    return index.get(f"{page_type}:{slug}:{image_index}") or index.get(f"{page_type}:{slug}")
