"""
advisor package
----------------
The AI reasoning layer. Sits between rules/ (deterministic decisions)
and generator/ (deterministic rendering) in the pipeline:

    InfraConfig -> rules -> ArchitectureAdvisor -> Blueprint -> generators

Only this package is allowed to call an LLM, and only for narrative
reasoning/recommendations (ArchitectureAdvice) — never for YAML or any
other infra syntax. `generator/*` modules never import from here, and
this package never imports from `generator/`.
"""

from advisor.architecture_advisor import ArchitectureAdvisor
from advisor.llm_client import (
    LLMClient,
    HuggingFaceInferenceClient,
    MockLLMClient,
    get_default_llm_client,
    print_startup_banner,
)

__all__ = [
    "ArchitectureAdvisor",
    "LLMClient",
    "HuggingFaceInferenceClient",
    "MockLLMClient",
    "get_default_llm_client",
    "print_startup_banner",
]
