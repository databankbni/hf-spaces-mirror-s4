"""
OpenRouter (OpenAI-compatible) client for audio LLM calls.

  - chat_audio() : system + (audio + text) -> {text, reasoning}
  - chat_text()  : system + text          -> {text, reasoning}   (judge)

Audio is sent as an `input_audio` content part (base64 + format), matching the
working pattern in speech_affective_interpretation/.
"""

import base64
import logging
import re
import shutil
import subprocess
import json
from pathlib import Path
from typing import Dict, List, Optional

from openai import OpenAI

from . import config

logger = logging.getLogger(__name__)

_AUDIO_FORMATS = {
    ".mp3": "mp3", ".wav": "wav", ".m4a": "m4a",
    ".flac": "flac", ".ogg": "ogg", ".aac": "aac", ".webm": "webm",
}


def _audio_part(audio_path: str) -> Dict:
    with open(audio_path, "rb") as f:
        data = base64.b64encode(f.read()).decode("utf-8")
    fmt = _AUDIO_FORMATS.get(Path(audio_path).suffix.lower(), "wav")
    return {"type": "input_audio", "input_audio": {"data": data, "format": fmt}}


def audio_part_16k(audio_path: str) -> Dict:
    """Model-bound audio as 16 kHz mono PCM wav. ~3x smaller than 44.1 kHz, so
    multi-minute clips upload/respond fast (avoids proxy/gateway timeouts);
    models resample to ~16k internally anyway. ffmpeg also decodes any codec,
    so mislabeled containers just work. Falls back to raw bytes if ffmpeg is
    unavailable. Used for BOTH providers; only the played/served clip stays
    native fidelity."""
    if shutil.which("ffmpeg"):
        try:
            out = subprocess.run(
                ["ffmpeg", "-v", "error", "-i", audio_path,
                 "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", "-f", "wav", "pipe:1"],
                stdin=subprocess.DEVNULL, capture_output=True, check=True).stdout
            if out:
                return {"type": "input_audio",
                        "input_audio": {"data": base64.b64encode(out).decode("utf-8"), "format": "wav"}}
        except Exception as e:  # noqa: BLE001
            logger.warning("ffmpeg downsample failed (%s); sending raw audio", e)
    return _audio_part(audio_path)


class OpenRouterClient:
    def __init__(self, api_key: Optional[str] = None):
        self.client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=api_key or config.openrouter_api_key(),
        )

    def _chat(self, model: str, messages: List[dict], temperature: float,
              max_tokens: int, enable_reasoning: bool = False) -> Dict:
        extra_body = {"reasoning": {"enabled": True}} if enable_reasoning else None
        resp = self.client.chat.completions.create(
            model=model, messages=messages, temperature=temperature,
            max_tokens=max_tokens, extra_body=extra_body,
        )
        if not resp or not resp.choices:
            return {"text": "", "reasoning": ""}
        msg = resp.choices[0].message
        text = (msg.content or "") if msg else ""
        reasoning = ""
        details = getattr(msg, "reasoning_details", None) if msg else None
        if details:
            parts = [d.get("text", "") for d in details
                     if isinstance(d, dict) and d.get("type") == "reasoning.text"]
            reasoning = "\n\n".join(p for p in parts if p)
        return {"text": text, "reasoning": reasoning}

    def chat_audio(self, model: str, system_prompt: str, user_text: str,
                   audio_path: str, temperature: float, max_tokens: int,
                   enable_reasoning: bool = True) -> Dict:
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": [
                audio_part_16k(audio_path),
                {"type": "text", "text": user_text or "Answer as instructed."},
            ]},
        ]
        return self._chat(model, messages, temperature, max_tokens, enable_reasoning)

    def chat_text(self, model: str, system_prompt: str, user_text: str,
                  temperature: float, max_tokens: int) -> Dict:
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_text},
        ]
        return self._chat(model, messages, temperature, max_tokens, False)


# ---------------------------------------------------------------------------
# Parsing helpers
# ---------------------------------------------------------------------------
def strip_code_fence(text: str) -> str:
    t = (text or "").strip()
    if t.startswith("```"):
        lines = t.split("\n")
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        t = "\n".join(lines).strip()
    return t


def parse_json(text: str) -> Optional[dict]:
    """Best-effort: parse a JSON object from a model response."""
    t = strip_code_fence(text)
    try:
        obj = json.loads(t)
        return obj[0] if isinstance(obj, list) and obj else obj
    except Exception:  # noqa: BLE001
        m = re.search(r"\{.*\}", t, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(0))
            except Exception:  # noqa: BLE001
                return None
    return None


def parse_answer_letter(raw: str, valid_letters: List[str]) -> str:
    """Extract the chosen option letter from a free-form / JSON model response."""
    if not raw:
        return ""
    letters = "".join(valid_letters)
    obj = parse_json(raw)
    if obj and isinstance(obj, dict):
        ans = str(obj.get("answer", "")).strip()
        m = re.search(rf"([{letters}{letters.lower()}])", ans)
        if m:
            return m.group(1).upper()
    # explicit "Answer: (X)"
    m = re.search(rf"Answer\s*[:\-]?\s*\(?\s*([{letters}{letters.lower()}])\s*\)?",
                  raw, re.IGNORECASE)
    if m:
        return m.group(1).upper()
    # lone "(X)"
    m = re.search(rf"\(\s*([{letters}{letters.lower()}])\s*\)", raw)
    if m:
        return m.group(1).upper()
    m = re.search(rf"\b([{letters}])\b", raw)
    return m.group(1).upper() if m else ""
