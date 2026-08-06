"""
advisor/architecture_advisor.py
-----------------------------------
The AI reasoning layer, sitting between deployment rules and the
Blueprint/generators:

    InfraConfig -> rules.build_architecture_graph -> ArchitectureAdvisor -> Blueprint.advice

Responsibilities:
    - Ask an LLM (via LLMClient) WHY the chosen services fit the workload,
      plus scalability / HA / security / monitoring recommendations,
      risks, and alternative architectures.
    - Parse the model's JSON response into a typed ArchitectureAdvice.
    - Never touch YAML, docker-compose, or Kubernetes syntax — the prompt
      explicitly forbids it, and this class has no code path that could
      write infra syntax even if a model ignored that instruction, since
      its only output type is ArchitectureAdvice (narrative fields only).

If the LLM call fails, times out, or returns malformed JSON, `advise()`
falls back to a minimal, clearly-labeled ArchitectureAdvice rather than
raising — a missing/invalid HF_API_TOKEN should never block the rest of
the pipeline (Mermaid/Docker/Kubernetes generation still works).
"""

from __future__ import annotations

import json
import re
import traceback

from utils.config import InfraConfig
from utils.advice import ArchitectureAdvice
from rules.deployment_rules import ArchitectureGraph, high_availability_requested
from advisor.llm_client import LLMClient, get_default_llm_client
from advisor.prompt_builder import build_prompt


class ArchitectureAdvisor:
    """Produces ArchitectureAdvice for a given InfraConfig + ArchitectureGraph."""

    def __init__(self, llm_client: LLMClient | None = None) -> None:
        self._client = llm_client or get_default_llm_client()

    def advise(self, config: InfraConfig, graph: ArchitectureGraph) -> ArchitectureAdvice:
        prompt = build_prompt(config, graph)

        # Split into two stages (was one try/except) so a transport-level
        # failure (network/HTTP — diagnosed in detail inside
        # advisor/llm_client.py, which has the actual status code/response
        # body) can be told apart from the model returning HTTP 200 with
        # text that doesn't parse as our expected JSON schema. Both still
        # fall back to the exact same `_fallback_advice(config)` — nothing
        # about when/what it falls back to has changed, only which
        # diagnostic gets printed on the way there.
        try:
            raw = self._client.complete(prompt)
        except Exception as exc:
            print("\n=== ArchitectureAdvisor: request failed, falling back ===")
            print(f"Exception type:    {type(exc).__name__}")
            print(f"Exception message: {exc}")
            traceback.print_exc()
            print("=== falling back to minimal, rules-derived ArchitectureAdvice ===\n")
            return self._fallback_advice(config)

        try:
            data = self._extract_json(raw)
            advice = ArchitectureAdvice.from_dict(data)
            advice.source = self._client.SOURCE_LABEL
            return advice
        except Exception as exc:
            print("========================")
            print("JSON PARSE ERROR")
            print("========================")
            print(f"Raw model response:\n{raw}")
            print(f"Exception: {type(exc).__name__}: {exc}")
            print("========================")
            traceback.print_exc()
            print("=== falling back to minimal, rules-derived ArchitectureAdvice ===\n")
            return self._fallback_advice(config)

    @staticmethod
    def _extract_json(raw: str) -> dict:
        """
        Models sometimes wrap JSON in markdown fences or add stray prose
        around it. Pull out the first {...} block and parse that, rather
        than requiring the entire response to be pure JSON.
        """
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if not match:
            raise ValueError(f"No JSON object found in LLM response: {raw!r}")
        return json.loads(match.group(0))

    @staticmethod
    def _fallback_advice(config: InfraConfig) -> ArchitectureAdvice:
        """
        Minimal, honest fallback when the LLM is unavailable or returns
        something unparseable. Explicitly labeled `source="fallback"` so
        the UI/report never presents this as real AI reasoning.
        """
        advice = ArchitectureAdvice(
            deployment_target_rationale=(
                f"AI reasoning unavailable — {config.deployment_target} was selected by the "
                "user; no automated rationale could be generated this run."
            ),
            high_availability_recommendations=(
                ["Enable multi-zone/multi-instance deployment."] if high_availability_requested(config) else []
            ),
            risks=["AI reasoning could not be reached this run; recommendations above are minimal."],
            confidence=0,
            decision_trace=[
                "Attempted to call the configured LLM client.",
                "The call failed, timed out, or returned output that could not be parsed as JSON.",
                "Fell back to minimal, rules-derived advice instead of raising an error.",
            ],
        )
        advice.source = "fallback"
        return advice
