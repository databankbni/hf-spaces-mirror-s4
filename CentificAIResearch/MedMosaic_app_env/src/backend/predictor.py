"""
Prediction stage: given a sample record + a model, listen to the audio and
produce an answer. Dispatches on the record's task (from qa_type).

Returns a uniform dict:
  {
    task, model, predicted_answer, reasoning, raw_output,
    per_turn: [...]   # multi_turn only
    error: str        # on failure
  }
"""

import logging
import re
from typing import Dict, List, Optional

from . import config
from .openrouter_client import OpenRouterClient, parse_answer_letter, parse_json
from .prompts import render

logger = logging.getLogger(__name__)

_LETTER_RE = re.compile(r"^\s*\(?([A-Za-z])\)?[\.\)]?\s+")


def option_letters(options: List[str]) -> List[str]:
    """['(a) ...', '(b) ...'] -> ['A','B', ...]; fallback to A.. by count."""
    out = []
    for i, opt in enumerate(options or []):
        m = _LETTER_RE.match(str(opt))
        out.append((m.group(1).upper() if m else chr(ord("A") + i)))
    return out


def options_block(options: List[str]) -> str:
    return "\n".join(str(o) for o in (options or []))


def _answer_text(raw: str) -> str:
    obj = parse_json(raw)
    if obj and isinstance(obj, dict) and "answer" in obj:
        return str(obj["answer"]).strip()
    return (raw or "").strip()


class Predictor:
    def __init__(self, client: Optional[OpenRouterClient] = None):
        self._openrouter = client                 # may be None -> built lazily
        self._azure_audio = None
        self._active = None                        # client for the current predict()
        self.temperature = config.PREDICT_TEMPERATURE
        self.max_tokens = None   # set per-model from max_output in predict()
        self.enable_reasoning = config.ENABLE_REASONING

    def _client_for(self, provider: str):
        if provider == "openrouter":
            if self._openrouter is None:
                self._openrouter = OpenRouterClient()
            return self._openrouter
        if provider == "azure_audio":
            if self._azure_audio is None:
                from .azure_audio_client import AzureAudioClient
                self._azure_audio = AzureAudioClient()
            return self._azure_audio
        raise ValueError(f"unknown provider: {provider}")

    def _call(self, model_id: str, system: str, user_text: str, audio: str) -> Dict:
        return self._active.chat_audio(
            model=model_id, system_prompt=system, user_text=user_text,
            audio_path=audio, temperature=self.temperature,
            max_tokens=self.max_tokens, enable_reasoning=self.enable_reasoning)

    # -- public ------------------------------------------------------------
    def predict(self, record: dict, model_key: str) -> Dict:
        spec = config.PREDICTION_MODELS.get(model_key)
        if spec is None:
            return {"task": record.get("task"), "model": model_key,
                    "predicted_answer": "", "reasoning": "", "raw_output": "",
                    "error": f"unknown model: {model_key}"}
        provider, model_id = spec["provider"], spec["target"]
        # the model's own max output limit so long answers aren't truncated
        self.max_tokens = spec["max_output"]
        self._active = self._client_for(provider)
        task = record.get("task") or config.TASK_BY_QA_TYPE.get(record["qa_type"], "mcq")
        audio = record["audio_file"]
        base = {"task": task, "model": model_key, "model_id": model_id,
                "provider": provider,
                "predicted_answer": "", "reasoning": "", "raw_output": ""}
        try:
            if task == "mcq":
                return {**base, **self._predict_mcq(record, model_id, audio)}
            if task == "voice_qa":
                return {**base, **self._predict_voice_qa(model_id, audio)}
            if task == "open_ended":
                return {**base, **self._predict_open_ended(record, model_id, audio)}
            if task == "multi_turn":
                return {**base, **self._predict_multi_turn(record, model_id, audio)}
            raise ValueError(f"unknown task: {task}")
        except Exception as e:  # noqa: BLE001
            logger.exception("prediction failed id=%s", record.get("id"))
            return {**base, "error": str(e)}

    # -- per-task ----------------------------------------------------------
    def _predict_mcq(self, record, model_id, audio) -> Dict:
        letters = option_letters(record.get("options"))
        system = render(config.PREDICTION_PROMPTS, "mcq",
                        valid_letters=", ".join(letters),
                        question=record["question"],
                        options_block=options_block(record["options"]))
        out = self._call(model_id, system, "Answer the question as JSON.", audio)
        return {"predicted_answer": parse_answer_letter(out["text"], letters),
                "reasoning": out["reasoning"] or _reasoning_field(out["text"]),
                "raw_output": out["text"], "valid_letters": letters}

    def _predict_voice_qa(self, model_id, audio) -> Dict:
        letters = [chr(ord("A") + i) for i in range(26)]  # unknown count; allow a-z
        system = render(config.PREDICTION_PROMPTS, "voice_qa")
        out = self._call(model_id, system, "Answer based on the audio as JSON.", audio)
        return {"predicted_answer": parse_answer_letter(out["text"], letters),
                "reasoning": out["reasoning"] or _reasoning_field(out["text"]),
                "raw_output": out["text"]}

    def _predict_open_ended(self, record, model_id, audio) -> Dict:
        system = render(config.PREDICTION_PROMPTS, "open_ended",
                        question=record["question"])
        out = self._call(model_id, system, "Answer the question as JSON.", audio)
        return {"predicted_answer": _answer_text(out["text"]),
                "reasoning": out["reasoning"] or _reasoning_field(out["text"]),
                "raw_output": out["text"]}

    def _predict_multi_turn(self, record, model_id, audio) -> Dict:
        turns = record.get("turns") or []
        history: List[str] = []
        per_turn = []
        for t in turns:
            tnum = t.get("turn", len(per_turn) + 1)
            letters = option_letters(t.get("options"))
            hist_block = ""
            if history:
                hist_block = render(config.PREDICTION_PROMPTS, "multi_turn_history",
                                    history_entries="\n".join(history))
            system = render(config.PREDICTION_PROMPTS, "multi_turn",
                            conversation_history=hist_block,
                            turn_number=tnum, question=t["question"],
                            options_block=options_block(t.get("options")))
            out = self._call(model_id, system, "Answer this turn as JSON.", audio)
            letter = parse_answer_letter(out["text"], letters or
                                         [chr(ord("A") + i) for i in range(26)])
            per_turn.append({
                "turn": tnum, "question": t["question"],
                "options": t.get("options"), "ground_truth": t.get("ground_truth"),
                "predicted_answer": letter,
                "reasoning": out["reasoning"] or _reasoning_field(out["text"]),
                "raw_output": out["text"], "valid_letters": letters,
            })
            entry = render(config.PREDICTION_PROMPTS, "multi_turn_history_entry",
                           turn=tnum, question=t["question"], model_response=letter)
            history.append(entry.strip())
        joined = "; ".join(f"T{p['turn']}={p['predicted_answer']}" for p in per_turn)
        return {"predicted_answer": joined, "per_turn": per_turn,
                "reasoning": "", "raw_output": ""}


def _reasoning_field(raw: str) -> str:
    obj = parse_json(raw)
    if obj and isinstance(obj, dict):
        return str(obj.get("reasoning", "")).strip()
    return ""
