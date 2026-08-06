"""
advisor/llm_client.py
------------------------
Abstraction over "a model that turns a prompt into text" so
ArchitectureAdvisor never talks to the network directly. This is what
makes the advisor mockable: swap `HuggingFaceInferenceClient` for
`MockLLMClient` (or vice versa) without touching prompt-building,
JSON-parsing, or fallback logic at all.
"""

from __future__ import annotations

import json
import os
import re
from abc import ABC, abstractmethod


class LLMClient(ABC):
    """Minimal interface: prompt in, raw text out."""

    SOURCE_LABEL: str = "unknown"

    @abstractmethod
    def complete(self, prompt: str) -> str:
        """Return the model's raw text completion for `prompt`."""


class HuggingFaceInferenceClient(LLMClient):
    """
    Calls a free-tier chat model via Hugging Face's Inference Providers
    router — the current, officially recommended API. This REPLACES the
    old `api-inference.huggingface.co` serverless API, which returns
    HTTP 410 ("no longer supported") as of the 2025 migration; verified
    against Hugging Face's current documentation
    (https://huggingface.co/docs/inference-providers/index).

    Key differences from the deprecated API, all reflected below:
        - Endpoint: one fixed router URL, not one URL per model.
        - Request: OpenAI-compatible {"model": ..., "messages": [...]}
          instead of the old {"inputs": ..., "parameters": {...}}.
        - Response: OpenAI-compatible {"choices": [{"message": {...}}]}
          instead of the old [{"generated_text": ...}].
        - hf-inference (HF's own free serverless provider) now focuses on
          CPU/classification tasks, not chat LLMs — real chat completion
          routes through third-party providers (Together, Featherless,
          Groq, etc.) that the router auto-selects. DEFAULT_MODEL_ID and
          FALLBACK_MODEL_IDS below are models HF's own docs show as
          actively served this way, not hf-inference-only legacy models.

    Configured entirely via environment variables (set as HF Space
    secrets, never hardcoded):
        HF_API_TOKEN  - Hugging Face access token (required for real calls)
        HF_MODEL_ID   - model repo id, defaults to DEFAULT_MODEL_ID below
    """

    SOURCE_LABEL = "huggingface"

    API_URL = "https://router.huggingface.co/v1/chat/completions"
    MODEL_INFO_URL_TEMPLATE = "https://huggingface.co/api/models/{model_id}?expand[]=inferenceProviderMapping"

    # Ordered candidates: the requested/default model first, then
    # progressively safer fallbacks. All are popular open instruct models
    # HF's own Inference Providers docs show being served live by at
    # least one provider (Featherless AI, Together, etc.) as of this
    # writing — chosen for broad provider coverage, not any single
    # provider's catalog, since availability shifts over time.
    DEFAULT_MODEL_ID = "meta-llama/Llama-3.1-8B-Instruct"
    FALLBACK_MODEL_IDS = [
        "Qwen/Qwen2.5-7B-Instruct-1M",
        "HuggingFaceH4/zephyr-7b-beta",
    ]

    def __init__(self, model_id: str | None = None, api_token: str | None = None, timeout: int = 30) -> None:
        self.requested_model_id = model_id or os.environ.get("HF_MODEL_ID", self.DEFAULT_MODEL_ID)
        self.api_token = api_token or os.environ.get("HF_API_TOKEN")
        self.timeout = timeout
        self._resolved_model_id: str | None = None  # cached after first resolve

    def _model_has_live_chat_provider(self, model_id: str, headers: dict) -> bool:
        """
        Query HF's model-info API for `model_id`'s inferenceProviderMapping
        and check whether any provider currently serves it live/staging
        for chat ("conversational") use. Best-effort: any failure of this
        *check* (network issue, unexpected shape) returns False rather
        than raising, so an availability-check hiccup can't block the
        real request — it just means we move on to the next candidate.
        """
        import requests

        url = self.MODEL_INFO_URL_TEMPLATE.format(model_id=model_id)
        try:
            resp = requests.get(url, headers=headers, timeout=10)
            if not resp.ok:
                return False
            mapping = resp.json().get("inferenceProviderMapping", {})
            return any(
                info.get("status") in ("live", "staging") and info.get("task") == "conversational"
                for info in mapping.values()
            )
        except Exception:
            return False

    def _resolve_model_id(self) -> str:
        """
        Verify the requested model is actually available for chat
        completion via Inference Providers; if not, walk FALLBACK_MODEL_IDS
        in order and use the first one that is, printing why. Result is
        cached for the lifetime of this client instance (availability
        isn't expected to change mid-session).
        """
        if self._resolved_model_id:
            return self._resolved_model_id

        headers = {"Authorization": f"Bearer {self.api_token}"}
        candidates = [self.requested_model_id, *self.FALLBACK_MODEL_IDS]

        for i, candidate in enumerate(candidates):
            print(f"Checking model availability: {candidate}")
            if self._model_has_live_chat_provider(candidate, headers):
                if i > 0:
                    print(
                        f"NOTE: '{self.requested_model_id}' has no live chat-completion "
                        f"provider on Hugging Face Inference Providers right now. "
                        f"Falling back to '{candidate}' instead."
                    )
                self._resolved_model_id = candidate
                return candidate

        # The availability check itself found nothing live for ANY
        # candidate — could mean they're all genuinely unavailable, or
        # could mean the check call failed (e.g. no network to
        # huggingface.co). Don't block on it either way: proceed with the
        # originally requested model and let the actual request surface
        # the real error if there is one.
        print(
            f"WARNING: could not confirm a live chat provider for any candidate model "
            f"({', '.join(candidates)}). Proceeding with '{self.requested_model_id}' "
            f"anyway — the actual request below will surface the real error if it fails."
        )
        self._resolved_model_id = self.requested_model_id
        return self._resolved_model_id

    def complete(self, prompt: str) -> str:
        # Imported lazily so `requests` is only required when this client
        # is actually used (MockLLMClient has zero extra dependencies).
        import requests

        if not self.api_token:
            raise RuntimeError(
                "HF_API_TOKEN is not set. Set it as a Space secret to enable real "
                "AI reasoning; MockLLMClient is used automatically until then."
            )

        model_id = self._resolve_model_id()
        payload = {"model": model_id, "messages": [{"role": "user", "content": prompt}]}

        print("========================")
        print("HUGGING FACE REQUEST")
        print("========================")
        print(f"Model: {model_id}")
        print(f"Endpoint: {self.API_URL}")
        print(f"Request payload: {json.dumps(payload)[:2000]}")
        print("========================")

        response = requests.post(
            self.API_URL,
            headers={"Authorization": f"Bearer {self.api_token}"},
            json=payload,
            timeout=self.timeout,
        )

        if not response.ok:
            error = RuntimeError(
                f"Hugging Face Inference API request failed: HTTP {response.status_code} "
                f"for model '{model_id}' at {self.API_URL}. Response body: {response.text[:1000]}"
            )
            print("========================")
            print("HUGGING FACE ERROR")
            print("========================")
            print(f"Exception type: {type(error).__name__}")
            print(f"Exception message: {error}")
            print(f"HTTP status code: {response.status_code}")
            print(f"Response body: {response.text[:3000]}")
            print(f"Raw response text: {response.text}")
            print("========================")
            raise error

        try:
            data = response.json()
        except ValueError as exc:
            print("========================")
            print("HUGGING FACE ERROR")
            print("========================")
            print(f"Exception type: {type(exc).__name__}")
            print(f"Exception message: {exc}")
            print(f"HTTP status code: {response.status_code}")
            print(f"Response body: {response.text[:3000]}")
            print(f"Raw response text: {response.text}")
            print("========================")
            raise RuntimeError(
                f"Hugging Face Inference API returned non-JSON output for model "
                f"'{model_id}': {response.text[:500]}"
            ) from exc

        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ValueError(
                f"Unexpected Hugging Face Inference API response shape for model "
                f"'{model_id}' (expected OpenAI-style {{'choices': [{{'message': "
                f"{{'content': ...}}}}]}}}}): {data!r}"
            ) from exc


# ---------------------------------------------------------------------------
# Mock client: no network, no token, fully deterministic — but NOT static.
# It parses the same labeled "- Field: value" lines build_prompt() emits
# (the only contract between them) and weaves the actual values into its
# response, so switching configurations produces visibly different mock
# output rather than one fixed example. This is the default client until
# HF_API_TOKEN is configured, so the app is runnable and demoable out of
# the box on HF Spaces CPU Basic tier.
# ---------------------------------------------------------------------------

_PROMPT_FIELD_PATTERN = re.compile(r"^- ([A-Za-z /]+): (.+)$", re.MULTILINE)


def _parse_prompt_fields(prompt: str) -> dict[str, str]:
    """
    Extract the "- Field: value" lines build_prompt() emits into a dict,
    e.g. {"Application Framework": "Django", "Deployment Target": "AWS ECS", ...}.
    If the prompt format ever changes, this simply returns fewer fields —
    _build_mock_advice() below treats every field as optional.
    """
    return {key.strip(): value.strip() for key, value in _PROMPT_FIELD_PATTERN.findall(prompt)}


def _build_mock_advice(prompt: str) -> dict:
    """Build a mock ArchitectureAdvice payload that actually reflects `prompt`."""
    f = _parse_prompt_fields(prompt)
    framework = f.get("Application Framework", "the application")
    target = f.get("Deployment Target", "the selected platform")
    database = f.get("Database", "None")
    vector_db = f.get("Vector Database", "None")
    cache = f.get("Cache", "None")
    monitoring = f.get("Monitoring", "None")
    auth = f.get("Authentication", "None")
    users = f.get("Expected Users", "the expected traffic level")
    budget = f.get("Budget", "the selected budget")
    high_availability = f.get("High Availability Requested", "False") == "True"

    scalability = [f"Mock: enable autoscaling on {target} to absorb spikes in {users} traffic."]
    if cache != "None":
        scalability.append(f"Mock: {cache} is already in the path to absorb read load ahead of {database}.")
    else:
        scalability.append("Mock: consider adding a cache layer if database read load becomes a bottleneck.")

    if high_availability:
        ha_recs = [f"Mock: deploy {framework} across multiple zones/instances on {target}."]
        ha_recs.append(
            "Mock: configure automated failover for the primary database."
            if database != "None" else "Mock: no stateful database to fail over in this configuration."
        )
    else:
        ha_recs = [f"Mock: high availability wasn't requested — {target} will run as a single instance."]

    security = [
        f"Mock: secure {auth} credentials and enforce TLS end-to-end." if auth != "None"
        else "Mock: no authentication method selected — add one before production use.",
        "Mock: rotate secrets via a managed secret store rather than plain env vars.",
    ]

    monitoring_recs = (
        [f"Mock: track p95/p99 latency and error rate through {monitoring}."]
        if monitoring != "None"
        else ["Mock: no monitoring stack selected — add one before running this in production."]
    )

    risks = [
        f"Mock: {target} without high availability is a single point of failure." if not high_availability
        else f"Mock: verify {target}'s multi-zone setup is actually exercised by a failover test."
    ]
    if auth == "None":
        risks.append("Mock: the app currently has no authentication layer.")

    return {
        "deployment_target_rationale": f"Mock reasoning: {target} was evaluated against {users} traffic and a {budget} budget for a {framework} service.",
        "database_rationale": (
            f"Mock reasoning: {database} fits {framework}'s transactional/query needs." if database != "None"
            else "Mock reasoning: no database selected for this configuration."
        ),
        "vector_db_rationale": (
            f"Mock reasoning: {vector_db} suits the expected embedding volume and retrieval latency." if vector_db != "None"
            else "Mock reasoning: no vector database selected for this configuration."
        ),
        "scalability_recommendations": scalability,
        "high_availability_recommendations": ha_recs,
        "security_recommendations": security,
        "monitoring_recommendations": monitoring_recs,
        "risks": risks,
        "alternative_architectures": [
            f"Mock: a lighter-weight target could reduce ops overhead if {users} traffic stays low.",
            f"Mock: a more managed/orchestrated platform than {target} could help if traffic grows well beyond {users}.",
        ],
        "confidence": 70,
        "decision_trace": [
            f"Mock: read traffic tier ({users}) and budget ({budget}) to gauge scale requirements.",
            f"Mock: checked whether a cache ({cache}) sits between the app and database ({database}).",
            f"Mock: cross-referenced deployment target ({target}) against the HA requirement ({high_availability}).",
            "Mock: derived recommendations from this specific configuration, not a generic template.",
        ],
    }


class MockLLMClient(LLMClient):
    """
    Deterministic stand-in for the real API — no network call, no token
    required — but genuinely driven by the prompt it receives (see
    _build_mock_advice above), so different configurations produce
    different mock output instead of one fixed example.
    """

    SOURCE_LABEL = "mock"

    def complete(self, prompt: str) -> str:
        return json.dumps(_build_mock_advice(prompt))


def get_default_llm_client() -> LLMClient:
    """
    Real Hugging Face client if HF_API_TOKEN is configured (e.g. as an HF
    Space secret); otherwise the deterministic mock, so the app runs out
    of the box with zero required configuration.
    """
    if os.environ.get("HF_API_TOKEN"):
        return HuggingFaceInferenceClient()
    return MockLLMClient()


def print_startup_banner() -> None:
    """
    Print the active LLM configuration once at app startup, so it's
    immediately obvious from the terminal which provider/model/endpoint
    is in effect — no guessing whether HF_API_TOKEN was actually picked up.
    Note: the model printed here is the *requested* one; actual model
    availability (and any automatic fallback) is only resolved lazily on
    the first real request — see HuggingFaceInferenceClient._resolve_model_id.
    """
    token = os.environ.get("HF_API_TOKEN")
    model_id = os.environ.get("HF_MODEL_ID", HuggingFaceInferenceClient.DEFAULT_MODEL_ID)

    print("========================")
    print("LLM Configuration")
    print("========================")
    print(f"Provider : {'Hugging Face' if token else 'Mock (offline)'}")
    print(f"Model    : {model_id}")
    print(f"Endpoint : {HuggingFaceInferenceClient.API_URL if token else '(not used — mock client)'}")
    print(f"Token    : {'Detected' if token else 'Not detected'}")
    print(f"Using Hugging Face client: {'Yes' if token else 'No'}")
    print("========================")
