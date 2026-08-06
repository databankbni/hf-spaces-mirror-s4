"""
Evaluation stage: prediction vs ground truth.

  - letter match (mcq / voice_qa / multi_turn): deterministic, case-insensitive
    compare of the predicted option letter vs the ground-truth option letter.
    accuracy in {0.0, 1.0}; multi_turn = mean over turns. No LLM judge — the
    API models return clean answers, so a string match is enough.

  - llm_judge (open_ended): Azure GPT-5.1 rubric scoring ->
    accuracy = overall.average_score.
"""

import logging
import re
from typing import Dict, Optional

from . import config
from .judge_client import AzureJudgeClient
from .openrouter_client import parse_json
from .prompts import render

logger = logging.getLogger(__name__)

_GT_LETTER_RE = re.compile(r"\(([A-Za-z])\)")


def ground_truth_letter(ground_truth: str) -> str:
    """'The answer is (c).' -> 'C'."""
    if not ground_truth:
        return ""
    m = _GT_LETTER_RE.search(ground_truth)
    if m:
        return m.group(1).upper()
    m = re.search(r"\b([A-Za-z])\b", ground_truth.strip())
    return m.group(1).upper() if m else ""


def _match(pred_letter: str, gt_letter: str) -> bool:
    """Case-insensitive letter match; empty prediction is always wrong."""
    p = (pred_letter or "").strip().upper()
    g = (gt_letter or "").strip().upper()
    return bool(p) and p == g


class Evaluator:
    def __init__(self, judge_client: Optional[AzureJudgeClient] = None,
                 judge_retries: int = 2):
        self._judge_client = judge_client       # lazy: only built if open-ended
        self.judge_retries = judge_retries

    # -- public ------------------------------------------------------------
    def evaluate(self, record: dict, prediction: dict) -> Dict:
        task = prediction.get("task") or record.get("task")
        if task in ("mcq", "voice_qa"):
            return self._eval_letter(record, prediction)
        if task == "multi_turn":
            return self._eval_multi_turn(prediction)
        if task == "open_ended":
            return self._eval_open_ended(record, prediction)
        return {"method": "none", "accuracy": None,
                "error": f"no evaluator for task {task}"}

    # -- deterministic letter match ----------------------------------------
    def _eval_letter(self, record, prediction) -> Dict:
        gt = ground_truth_letter(record.get("ground_truth", ""))
        pred = (prediction.get("predicted_answer") or "").strip().upper()
        correct = _match(pred, gt)
        return {
            "method": "string_match",
            "ground_truth_letter": gt,
            "predicted_letter": pred,
            "correct": correct,
            "accuracy": 1.0 if correct else 0.0,
            "unanswered": not bool(pred),
        }

    def _eval_multi_turn(self, prediction) -> Dict:
        per_turn = prediction.get("per_turn", [])
        turns_eval = []
        correct_n = 0
        for p in per_turn:
            gt = ground_truth_letter(p.get("ground_truth", ""))
            pred = (p.get("predicted_answer") or "").strip().upper()
            ok = _match(pred, gt)
            correct_n += int(ok)
            turns_eval.append({"turn": p.get("turn"), "ground_truth_letter": gt,
                               "predicted_letter": pred, "correct": ok})
        n = len(per_turn)
        return {
            "method": "string_match",
            "per_turn": turns_eval,
            "turns_total": n,
            "turns_correct": correct_n,
            "accuracy": round(correct_n / n, 4) if n else 0.0,
        }

    # -- GPT-5.1 judge (open-ended) ----------------------------------------
    def judge(self) -> AzureJudgeClient:
        if self._judge_client is None:
            self._judge_client = AzureJudgeClient()
        return self._judge_client

    def _eval_open_ended(self, record, prediction) -> Dict:
        system = render(config.EVALUATION_PROMPTS, "open_ended_qa_evaluation",
                        question=record.get("question", ""),
                        reference_answer=record.get("ground_truth", ""),
                        model_response=prediction.get("predicted_answer", ""))
        judge = self.judge()
        scores, raw = {}, ""
        for _ in range(max(1, self.judge_retries)):
            raw = judge.complete(system, "Return ONLY the evaluation JSON.",
                                 config.JUDGE_MAX_TOKENS)
            parsed = parse_json(raw)
            if parsed:
                scores = parsed
                break
        overall = (scores.get("overall") or {}).get("average_score")
        try:
            acc = float(overall) if overall is not None else None
        except (TypeError, ValueError):
            acc = None
        return {
            "method": "llm_judge",
            "judge_model": judge.model,
            "accuracy": acc,
            "scores": scores,
            "raw_judge_output": raw,
        }
