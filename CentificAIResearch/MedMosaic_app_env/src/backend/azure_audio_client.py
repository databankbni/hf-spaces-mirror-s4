"""
Azure AI Foundry audio prediction client — the `gpt-audio` model. Endpoint,
api-version and deployment name all come from AZURE_OPENAI_AUDIO_* env vars.

Same `chat_audio(...)` signature as OpenRouterClient so the predictor can use
either interchangeably. gpt-audio is NOT a reasoning model (no reasoning trace);
audio goes in as an `input_audio` part, text comes out (modalities=["text"]).
"""

import logging
from typing import Dict

from openai import AzureOpenAI

from . import config
from .openrouter_client import audio_part_16k

logger = logging.getLogger(__name__)


class AzureAudioClient:
    def __init__(self):
        key, endpoint, version, deployment = config.azure_audio_credentials()
        self.deployment = deployment
        self.client = AzureOpenAI(
            api_key=key, azure_endpoint=endpoint, api_version=version,
        )

    def chat_audio(self, model: str, system_prompt: str, user_text: str,
                   audio_path: str, temperature: float, max_tokens: int,
                   enable_reasoning: bool = False) -> Dict:
        # `model` is accepted for interface parity; the Azure deployment is fixed.
        resp = self.client.chat.completions.create(
            model=self.deployment,
            modalities=["text"],
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": [
                    audio_part_16k(audio_path),
                    {"type": "text", "text": user_text or "Answer as instructed."},
                ]},
            ],
            temperature=temperature,
            max_tokens=max_tokens,
        )
        if not resp or not resp.choices:
            return {"text": "", "reasoning": ""}
        return {"text": resp.choices[0].message.content or "", "reasoning": ""}
