"""
Orchestration: tie prediction + evaluation together for the UI.

run_one()  -> single (qa_type, index, model) end-to-end result
run_qa_type() / run_all() -> batch over the staged samples (for offline runs)
"""

import json
import logging
from datetime import datetime, timezone
from typing import Dict, List

from . import config, data_store
from .evaluator import Evaluator
from .openrouter_client import OpenRouterClient
from .predictor import Predictor

logger = logging.getLogger(__name__)


class Benchmark:
    def __init__(self):
        # prediction -> OpenRouter (Gemini);  evaluation judge -> Azure GPT-5.1
        self.predictor = Predictor(OpenRouterClient())
        self.evaluator = Evaluator()                # GPT-5.1 judge built lazily

    def run_one(self, qa_type: str, index: int, model_key: str) -> Dict:
        record = data_store.get_record(qa_type, index)
        prediction = self.predictor.predict(record, model_key)
        evaluation = (None if prediction.get("error")
                      else self.evaluator.evaluate(record, prediction))
        return {
            "id": record["id"],
            "qa_type": qa_type,
            "index": index,
            "task": prediction["task"],
            "difficulty_level": record.get("difficulty_level"),
            "model": model_key,
            "question": record.get("question"),
            "options": record.get("options"),
            "turns": record.get("turns"),
            "ground_truth": record.get("ground_truth"),
            "audio_path": record.get("audio_path"),
            "prediction": prediction,
            "evaluation": evaluation,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def run_qa_type(self, qa_type: str, model_key: str) -> List[Dict]:
        n = len(data_store.questions(qa_type))
        return [self.run_one(qa_type, i, model_key) for i in range(n)]

    def run_all(self, model_key: str, save: bool = True) -> Dict:
        results = []
        for qt in data_store.qa_types():
            results.extend(self.run_qa_type(qt, model_key))
        report = {"model": model_key, "n": len(results),
                  "summary": summarize(results), "results": results,
                  "timestamp": datetime.now(timezone.utc).isoformat()}
        if save:
            config.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
            out = config.RESULTS_DIR / f"benchmark_{model_key.replace('/', '_')}.json"
            with open(out, "w") as f:
                json.dump(report, f, indent=2, ensure_ascii=False)
            logger.info("saved report -> %s", out)
            report["saved_to"] = str(out)
        return report


def summarize(results: List[Dict]) -> Dict:
    """Per-qa_type and overall mean accuracy (skips errored / unscored rows)."""
    by_type: Dict[str, List[float]] = {}
    overall: List[float] = []
    for r in results:
        ev = r.get("evaluation") or {}
        acc = ev.get("accuracy")
        if acc is None:
            continue
        by_type.setdefault(r["qa_type"], []).append(acc)
        overall.append(acc)
    return {
        "overall_accuracy": round(sum(overall) / len(overall), 4) if overall else None,
        "scored": len(overall),
        "by_qa_type": {k: round(sum(v) / len(v), 4) for k, v in by_type.items()},
    }
