"""
Central config: paths, model registry, qa_type -> task mapping, env loading.

Credentials are self-contained in this codebase's own .env (process env / HF
Space secrets take precedence): OPENROUTER_API_KEY (Gemini prediction),
AZURE_OPENAI_AUDIO_* (gpt-audio prediction), AZURE_OPENAI_GPT5_* (judge).
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# ---- paths -----------------------------------------------------------------
PKG_DIR = Path(__file__).resolve().parent            # src/backend/
SRC_DIR = PKG_DIR.parent                              # src/
DATA_DIR = SRC_DIR.parent                             # medmosaic-benchmark-demo/
SAMPLES_JSON = DATA_DIR / "medmosaic_stratified_samples.json"
AUDIO_DIR = DATA_DIR / "audio"
PROMPTS_DIR = SRC_DIR / "prompts"                     # src/prompts/
PREDICTION_PROMPTS = PROMPTS_DIR / "prediction_prompts.yaml"
EVALUATION_PROMPTS = PROMPTS_DIR / "evaluation_prompts.yaml"
RESULTS_DIR = DATA_DIR / "results"

# ---- env -------------------------------------------------------------------
# Self-contained: all credentials live in this codebase's own .env
# (process env / HF Space secrets still take precedence).
_LOCAL_ENV = DATA_DIR / ".env"
if _LOCAL_ENV.exists():
    load_dotenv(_LOCAL_ENV, override=False)


def openrouter_api_key() -> str:
    key = os.getenv("OPENROUTER_API_KEY")
    if not key:
        raise ValueError(f"OPENROUTER_API_KEY not set (see {_LOCAL_ENV}).")
    return key


def azure_gpt5_credentials():
    """(api_key, endpoint, api_version, deployment) for the GPT-5.1 judge.
    All four come from env / Space secrets — no hardcoded defaults."""
    key = os.getenv("AZURE_OPENAI_GPT5_API_KEY")
    endpoint = os.getenv("AZURE_OPENAI_GPT5_ENDPOINT")
    version = os.getenv("AZURE_OPENAI_GPT5_API_VERSION")
    deployment = os.getenv("AZURE_OPENAI_GPT5_DEPLOYMENT_NAME")
    if not all((key, endpoint, version, deployment)):
        raise ValueError(
            "GPT-5.1 judge creds missing — set AZURE_OPENAI_GPT5_API_KEY, "
            "_ENDPOINT, _API_VERSION, _DEPLOYMENT_NAME.")
    return key, endpoint, version, deployment


def azure_audio_credentials():
    """(api_key, endpoint, api_version, deployment) for the gpt-audio model.
    All four come from env / Space secrets — no hardcoded defaults."""
    key = os.getenv("AZURE_OPENAI_AUDIO_API_KEY")
    endpoint = os.getenv("AZURE_OPENAI_AUDIO_ENDPOINT")
    version = os.getenv("AZURE_OPENAI_AUDIO_API_VERSION")
    deployment = os.getenv("AZURE_OPENAI_AUDIO_DEPLOYMENT_NAME")
    if not all((key, endpoint, version, deployment)):
        raise ValueError(
            "gpt-audio creds missing — set AZURE_OPENAI_AUDIO_API_KEY, "
            "_ENDPOINT, _API_VERSION, _DEPLOYMENT_NAME.")
    return key, endpoint, version, deployment


# ---- prediction models -----------------------------------------------------
# UI-facing model name -> {provider, target}.
#   provider "openrouter"  -> target = public OpenRouter model id
#   provider "azure_audio" -> target is a display label only; the real Azure
#                             deployment comes from AZURE_OPENAI_AUDIO_* (env).
# max_output = each model's max output-token limit, so long open-ended answers
# aren't truncated. The API only generates what's needed, so a high cap costs
# nothing extra (you pay per token actually generated).
PREDICTION_MODELS = {
    "gemini-2.5-flash": {"provider": "openrouter", "target": "google/gemini-2.5-flash", "max_output": 65536},
    "gemini-2.5-pro": {"provider": "openrouter", "target": "google/gemini-2.5-pro", "max_output": 65536},
    "gpt-audio": {"provider": "azure_audio", "target": "gpt-audio", "max_output": 16384},
}

# ---- generation defaults (tuning knobs, not credentials) -------------------
PREDICT_TEMPERATURE = float(os.getenv("PREDICT_TEMPERATURE", "0.2"))
# (prediction output cap is per-model via PREDICTION_MODELS[...]["max_output"])
# GPT-5.1 (reasoning model) spends hidden reasoning tokens out of this budget
# before emitting the rubric JSON -> keep generous so the JSON never truncates.
# Higher cap only prevents truncation; it doesn't increase how much it thinks.
JUDGE_MAX_TOKENS = int(os.getenv("JUDGE_MAX_TOKENS", "16000"))
ENABLE_REASONING = os.getenv("ENABLE_REASONING", "1") not in ("0", "false", "False")

# ---- qa_type -> task kind --------------------------------------------------
# task drives both the prediction prompt and the evaluation method.
TASK_BY_QA_TYPE = {
    "Cough_Sound_Only": "mcq",
    "Hear_Sound_Only": "mcq",
    "Lung_Sound_Only": "mcq",
    "Speech_Only": "mcq",
    "Speech_Sound": "mcq",
    "Open_Ended_Speech": "open_ended",
    "Open_Ended_Speech_Sound": "open_ended",
    "voice_qa": "voice_qa",
    "Long_Form": "mcq",
    "Multi_Turn": "multi_turn",
}

# evaluation method per task: "string_match" = deterministic case-insensitive
# letter compare, "llm_judge" = GPT-5.1 rubric scoring.
EVAL_METHOD_BY_TASK = {
    "mcq": "string_match",
    "voice_qa": "string_match",
    "multi_turn": "string_match",
    "open_ended": "llm_judge",
}

# display order for the qa_type dropdown
QA_TYPE_ORDER = [
    "Cough_Sound_Only", "Hear_Sound_Only", "Lung_Sound_Only",
    "Speech_Only", "Speech_Sound",
    "Open_Ended_Speech", "Open_Ended_Speech_Sound",
    "voice_qa", "Long_Form", "Multi_Turn",
]


def resolve_audio_path(stored_path: str) -> str:
    """Map a sample's audio_path to a real local file under AUDIO_DIR.

    The samples JSON may carry an absolute path from staging time; on a
    different host (e.g. HF Space) we re-anchor it under AUDIO_DIR using the
    portion after '/audio/'.
    """
    p = Path(stored_path)
    if p.is_file():
        return str(p)
    marker = "/audio/"
    if marker in stored_path:
        rel = stored_path.split(marker, 1)[1]
        cand = AUDIO_DIR / rel
        if cand.is_file():
            return str(cand)
    # last resort: basename search
    cand = AUDIO_DIR / p.name
    if cand.is_file():
        return str(cand)
    raise FileNotFoundError(f"audio not found for {stored_path}")
