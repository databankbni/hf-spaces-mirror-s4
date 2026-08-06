"""
generator/cost_generator.py
-------------------------------
Renders a rough monthly cost estimate for Google Cloud, AWS, and Azure
side by side. Deterministic arithmetic over configurable per-service
base prices and a traffic-tier multiplier — never LLM-generated numbers.
The existing ArchitectureAdvice isn't re-queried for cost figures (the
advisor's schema has no cost field); this generator only points back at
the AI Insights tab for the scalability/HA context that affects cost.
"""

from __future__ import annotations

from utils.config import InfraConfig
from utils.advice import ArchitectureAdvice

_BASE_MONTHLY_USD = {
    "deployment_target": {
        "Docker Compose": 20, "Kubernetes": 150, "Cloud Run": 30,
        "Azure Container Apps": 40, "AWS ECS": 60,
    },
    "database": {
        "Cloud SQL (PostgreSQL)": 40, "RDS PostgreSQL": 45,
        "Azure Database for PostgreSQL": 45, "MySQL": 35, "None": 0,
    },
    "cache": {"Redis": 15, "Memcached": 10, "None": 0},
    "vector_db": {"Qdrant": 25, "Weaviate": 30, "pgvector": 10, "Pinecone": 70, "None": 0},
    "monitoring": {
        "Prometheus + Grafana": 10,
        "Cloud-native (Stackdriver/CloudWatch/Azure Monitor)": 15,
        "Datadog": 50, "None": 0,
    },
}

_TRAFFIC_MULTIPLIER = {
    "<100/day": 0.5, "100-1,000/day": 0.75, "1,000-10,000/day": 1.0,
    "10,000-100,000/day": 2.5, "100,000+/day": 6.0,
}

_CLOUD_MULTIPLIER = {"Google Cloud Platform": 1.0, "AWS": 1.05, "Azure": 1.1, "Multi-cloud": 1.15}


def _base_total(config: InfraConfig) -> float:
    total = _BASE_MONTHLY_USD["deployment_target"].get(config.deployment_target, 40)
    total += _BASE_MONTHLY_USD["database"].get(config.database, 0)
    total += _BASE_MONTHLY_USD["cache"].get(config.cache, 0)
    total += _BASE_MONTHLY_USD["vector_db"].get(config.vector_db, 0)
    total += _BASE_MONTHLY_USD["monitoring"].get(config.monitoring, 0)
    return total * _TRAFFIC_MULTIPLIER.get(config.num_users, 1.0)


class CostEstimateGenerator:
    """Generates a rough, multi-cloud monthly cost estimate from an InfraConfig."""

    def generate(self, config: InfraConfig, advice: ArchitectureAdvice | None = None) -> str:
        base = _base_total(config)
        rows = "\n".join(
            f"| {cloud} | ${base * mult:,.0f}/mo |" for cloud, mult in _CLOUD_MULTIPLIER.items()
        )
        return (
            f"# Cost Estimate\n\n"
            f"**Configuration:** {config.deployment_target} · database={config.database} · "
            f"cache={config.cache} · vector DB={config.vector_db} · monitoring={config.monitoring} · "
            f"traffic={config.num_users}\n\n"
            f"| Cloud Provider | Estimated Monthly Cost |\n"
            f"|---|---|\n"
            f"{rows}\n\n"
            f"> ⚠️ **Disclaimer:** these are rough, directional estimates from simplified "
            f"per-service assumptions and your selected traffic tier — not a quote. Actual costs "
            f"depend on real usage, data transfer, storage growth, and provider-specific pricing "
            f"tiers/discounts. Budget selected: **{config.budget}**.\n\n"
            f"See the 🧠 AI Insights tab for scalability and high-availability recommendations "
            f"that may affect these numbers.\n"
        )
