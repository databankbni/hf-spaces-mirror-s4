"""
Access layer over medmosaic_stratified_samples.json.

Shape on disk:  { qa_type: [ record0, record1 ] }   (2 records per qa_type)
Each record has all 9 dataset columns:
  id, qa_type, difficulty_level, audio_path, question, options,
  ground_truth, turns, num_turns
"""

import json
from functools import lru_cache
from typing import Dict, List, Optional

from . import config


@lru_cache(maxsize=1)
def _raw() -> Dict[str, List[dict]]:
    with open(config.SAMPLES_JSON) as f:
        return json.load(f)


def qa_types() -> List[str]:
    data = _raw()
    return [qt for qt in config.QA_TYPE_ORDER if qt in data] + \
           [qt for qt in data if qt not in config.QA_TYPE_ORDER]


def questions(qa_type: str) -> List[dict]:
    """The (usually 2) records for a qa_type, with audio resolved + index added."""
    recs = _raw().get(qa_type)
    if recs is None:
        raise KeyError(f"unknown qa_type: {qa_type}")
    out = []
    for i, r in enumerate(recs):
        item = dict(r)
        item["index"] = i
        item["task"] = config.TASK_BY_QA_TYPE.get(qa_type, "mcq")
        item["audio_file"] = config.resolve_audio_path(r["audio_path"])
        out.append(item)
    return out


def get_record(qa_type: str, index: int = 0) -> dict:
    qs = questions(qa_type)
    if not 0 <= index < len(qs):
        raise IndexError(f"index {index} out of range for {qa_type} ({len(qs)})")
    return qs[index]


def find_by_id(qid: str) -> Optional[dict]:
    for qt, recs in _raw().items():
        for i, r in enumerate(recs):
            if r.get("id") == qid:
                return get_record(qt, i)
    return None


def catalog() -> List[dict]:
    """Lightweight listing for the UI dropdowns (no audio bytes)."""
    out = []
    for qt in qa_types():
        for q in questions(qt):
            out.append({
                "id": q["id"],
                "qa_type": qt,
                "index": q["index"],
                "task": q["task"],
                "difficulty_level": q.get("difficulty_level"),
                "question": q.get("question"),
                "num_turns": q.get("num_turns", 0),
            })
    return out
