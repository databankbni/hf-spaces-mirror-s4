"""Thin wrapper around the OpenAI-compatible Cerebras proxy (gemma-4-31b)."""
from openai import OpenAI
import config

_client = None


def client():
    global _client
    if _client is None:
        # The HF token doubles as the api_key: it passes HF's private-Space gate,
        # while the proxy ignores the value and uses its own Cerebras key pool.
        _client = OpenAI(
            base_url=config.LLM_BASE_URL,
            api_key=config.LLM_API_TOKEN or "anything",
            timeout=config.LLM_TIMEOUT,
        )
    return _client


def chat(messages, tools=None, tool_choice="auto", temperature=None):
    kwargs = {
        "model": config.LLM_MODEL,
        "messages": messages,
        "temperature": config.LLM_TEMPERATURE if temperature is None else temperature,
    }
    if tools:
        kwargs["tools"] = tools
        kwargs["tool_choice"] = tool_choice
    return client().chat.completions.create(**kwargs)
