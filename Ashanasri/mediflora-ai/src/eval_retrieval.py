import argparse
import json
import os
from pathlib import Path
from typing import List

os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("TRANSFORMERS_NO_TF", "1")

from src.local_search import LocalHerbalSearch


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INDEX_DIR = PROJECT_ROOT / "vector_store_local"

DEFAULT_PAIRS = [
    {
        "name": "chest_pain",
        "sw": "naumwa kifua natumie dawa gani ya asili?",
        "en": "I have chest pain, what herbal remedy should I use?",
    },
    {
        "name": "cough_flu",
        "sw": "nina kikohozi na mafua natakiwa kutumia mtishamba gani?",
        "en": "I have cough and flu, what herbal remedy should I use?",
    },
    {
        "name": "acne",
        "sw": "nina chunusi usoni na ngozi inawasha nitumie dawa gani ya asili?",
        "en": "I have acne on my face and itchy skin, what herbal remedy should I use?",
    },
    {
        "name": "stomach_diarrhoea",
        "sw": "nina tumbo linauma na kuharisha nitumie mtishamba gani?",
        "en": "I have stomach pain and diarrhoea, what herbal remedy should I use?",
    },
]


def compact(results: List[dict]) -> List[dict]:
    return [
        {
            "title": item["title"],
            "page_type": item["page_type"],
            "section_type": item.get("section_type", ""),
            "score": round(item.get("score", 0.0), 4),
            "reranked_score": round(item.get("reranked_score", item.get("score", 0.0)), 4),
            "slug": item["slug"],
        }
        for item in results
    ]


def overlap(left: List[dict], right: List[dict]) -> List[str]:
    left_titles = {item["title"] for item in left}
    right_titles = {item["title"] for item in right}
    return sorted(left_titles & right_titles)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Evaluate whether Swahili and English queries retrieve similar GreenCure results."
    )
    parser.add_argument("--index-dir", type=Path, default=DEFAULT_INDEX_DIR)
    parser.add_argument("--model-name", default="BAAI/bge-m3")
    parser.add_argument("--device", default=None)
    parser.add_argument("-k", type=int, default=8)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    searcher = LocalHerbalSearch(
        index_dir=args.index_dir,
        model_name=args.model_name,
        device=args.device,
    )

    report = []
    for pair in DEFAULT_PAIRS:
        sw_results = compact(searcher.search(pair["sw"], k=args.k, include_images=False))
        en_results = compact(searcher.search(pair["en"], k=args.k, include_images=False))
        report.append(
            {
                "name": pair["name"],
                "swahili_query": pair["sw"],
                "english_query": pair["en"],
                "overlap_titles": overlap(sw_results, en_results),
                "swahili_top": sw_results,
                "english_top": en_results,
            }
        )

    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
