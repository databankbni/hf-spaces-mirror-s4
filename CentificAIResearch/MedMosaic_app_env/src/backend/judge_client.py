"""
Azure AI Foundry judge client — GPT-5.1 LLM-as-Judge.

GPT-5.1 is a reasoning model: it rejects `temperature` (only the default is
allowed) and requires `max_completion_tokens` (not `max_tokens`). Reasoning
tokens count against that budget, so keep it generous.

Creds (from audio-reasoning/.env, loaded in config):
  AZURE_OPENAI_GPT5_API_KEY / _ENDPOINT / _API_VERSION / _DEPLOYMENT_NAME
"""

import logging
from typing import Optional

from openai import AzureOpenAI

from . import config

logger = logging.getLogger(__name__)


class AzureJudgeClient:
    def __init__(self):
        key, endpoint, version, deployment = config.azure_gpt5_credentials()
        self.deployment = deployment
        self.client = AzureOpenAI(
            api_key=key, azure_endpoint=endpoint, api_version=version,
        )

    @property
    def model(self) -> str:
        return self.deployment

    def complete(self, system_prompt: str, user_text: str,
                 max_tokens: Optional[int] = None) -> str:
        resp = self.client.chat.completions.create(
            model=self.deployment,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_text},
            ],
            max_completion_tokens=max_tokens or config.JUDGE_MAX_TOKENS,
        )
        if not resp or not resp.choices:
            return ""
        return resp.choices[0].message.content or ""
