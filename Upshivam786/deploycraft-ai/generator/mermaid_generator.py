"""
generator/mermaid_generator.py
--------------------------------
Renders a Mermaid `graph TD` architecture diagram for a given
InfraConfig.

Design split (per project convention):
    - rules/deployment_rules.py decides WHAT the architecture looks like
      (which nodes exist, how they connect).
    - This module only decides HOW to render that decision as Mermaid
      syntax, via the Jinja2 template in templates/mermaid/architecture.mmd.j2.

No AI/LLM involvement here — the diagram is fully deterministic from the
user's form selections, which is what makes it safe to render and trust
without hallucination risk.
"""

from __future__ import annotations

from utils.config import InfraConfig
from utils.template_env import get_env
from rules.deployment_rules import build_architecture_graph


class MermaidGenerator:
    """Generates a Mermaid architecture diagram from an InfraConfig."""

    TEMPLATE_NAME = "mermaid/architecture.mmd.j2"

    def generate(self, config: InfraConfig) -> str:
        """
        Build the architecture graph via rules, then render it to Mermaid
        syntax via the Jinja2 template.

        Returns:
            A `graph TD` Mermaid string, ready to display in the UI's
            "Architecture Diagram" tab and to save as architecture.mmd.
        """
        graph = build_architecture_graph(config)
        template = get_env().get_template(self.TEMPLATE_NAME)
        return template.render(nodes=graph.nodes, edges=graph.edges)
