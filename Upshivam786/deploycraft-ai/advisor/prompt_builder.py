"""
advisor/prompt_builder.py
----------------------------
Builds the prompt sent to the LLM for architecture reasoning. Kept
separate from ArchitectureAdvisor so the exact prompt text can be
reviewed/tuned without touching parsing or fallback logic.

The prompt includes both the raw InfraConfig selections AND the actual
ArchitectureGraph topology (nodes + how they connect), so the model
reasons about the complete wired-together system — not just a list of
isolated technology choices.
"""

from __future__ import annotations

import json

from utils.config import InfraConfig
from rules.deployment_rules import ArchitectureGraph

# Shown to the model as the exact shape its JSON response must match.
_JSON_SCHEMA_HINT = {
    "deployment_target_rationale": "string",
    "database_rationale": "string",
    "vector_db_rationale": "string",
    "scalability_recommendations": ["string", "..."],
    "high_availability_recommendations": ["string", "..."],
    "security_recommendations": ["string", "..."],
    "monitoring_recommendations": ["string", "..."],
    "risks": ["string", "..."],
    "alternative_architectures": ["string", "..."],
    "confidence": "integer 0-100, how confident you are in this reasoning given the information available",
    "decision_trace": ["string — ordered reasoning steps, step 1 first", "..."],
}


def _already_selected(config: InfraConfig) -> str:
    """
    Explicit list of every non-"None" technology already chosen. Handed to
    the model as its own labeled block (not left for it to infer from the
    Configuration section) specifically so it stops recommending things
    that are already present — e.g. "add Redis as a cache" when Redis is
    already the selected cache.
    """
    selected = {
        "Database": config.database,
        "Vector Database": config.vector_db,
        "Cache": config.cache,
        "Monitoring": config.monitoring,
        "CI/CD": config.cicd,
        "Authentication": config.auth,
    }
    present = [f"{label}: {value}" for label, value in selected.items() if value and value != "None"]
    return "\n".join(f"  - {line}" for line in present) if present else "  - (none of the optional services are selected)"


def _describe_topology(graph: ArchitectureGraph) -> str:
    """
    Render the ArchitectureGraph as plain-text node/edge lists the model
    can reason over, e.g.:
        Nodes:
          - app (compute): FastAPI
          - cache (cache): Redis
        Connections:
          - client -> lb
          - app -> cache
          - app -.-> monitoring (metrics)   [side branch, not live traffic]
    """
    node_lines = [f"  - {n.id} ({n.kind}): {n.label}" for n in graph.nodes]
    edge_lines = []
    for e in graph.edges:
        arrow = "-.->" if e.style == "dashed" else "-->"
        suffix = f" ({e.label})" if e.label else ""
        note = "   [side branch, not on the live request path]" if e.style == "dashed" else ""
        edge_lines.append(f"  - {e.source} {arrow} {e.target}{suffix}{note}")

    return "Nodes:\n" + "\n".join(node_lines) + "\n\nConnections:\n" + "\n".join(edge_lines)


def build_prompt(config: InfraConfig, graph: ArchitectureGraph) -> str:
    """
    Build a structured prompt asking the model to reason about the given
    infrastructure choices AND how they're actually wired together
    (graph topology), returning ONLY JSON matching the schema hint.
    Explicitly forbids YAML/Dockerfile/Kubernetes syntax in the response,
    since generation of those artifacts is the generators' job, not the AI's.

    The Rules section is deliberately strict about treating the supplied
    configuration as ground truth: the model has repeatedly shown a
    tendency to (a) recommend adding a technology that's already selected,
    (b) misdescribe a deployment target's real capabilities (e.g. claiming
    Cloud Run doesn't support multiple instances, which is false), (c)
    state assumptions as settled fact, (d) call something "on the request
    path" beyond what the topology actually shows, and (e) recommend
    generic actions that just restate a managed platform's built-in
    default behavior. All are addressed here as prompt instructions — this
    file has no post-processing/validation of the model's output; the fix
    lives entirely in what we ask for.
    """
    topology = _describe_topology(graph)
    already_selected = _already_selected(config)

    return f"""You are a Senior AI Infrastructure Architect reviewing a proposed deployment.

GROUND TRUTH: everything in the "Configuration" and "Already selected"
sections below is fact, decided by the user before you were asked to
reason about it. Do not contradict it, second-guess it, or treat any part
of it as uncertain. Your job is to explain and evaluate this configuration
as given — not to redesign it.

Configuration:
- Project: {config.project_name}
- Application Framework: {config.app_framework}
- Cloud Provider: {config.cloud_provider}
- Deployment Target: {config.deployment_target}
- Database: {config.database}
- Vector Database: {config.vector_db}
- Cache: {config.cache}
- CI/CD: {config.cicd}
- Monitoring: {config.monitoring}
- Authentication: {config.auth}
- Expected Users: {config.num_users}
- Budget: {config.budget}
- High Availability Requested: {config.high_availability}

Already selected (ground truth — do NOT recommend adding any of these as
if they were missing; they are already part of this configuration):
{already_selected}

Architecture graph (the actual wiring of the system, not just the list of
technologies above — reason about this topology, e.g. what's on the live
request path vs. a side branch, and what depends on what):

{topology}

Provide architectural reasoning as STRICT JSON matching exactly this shape
(no prose outside the JSON, no markdown code fences):

{json.dumps(_JSON_SCHEMA_HINT, indent=2)}

Rules — follow all of these:
1. Treat the Configuration and "Already selected" sections as ground
   truth. Never contradict them.
2. Never recommend adding, introducing, or considering a technology that
   already appears in the "Already selected" list above — those decisions
   are made. You may suggest how to configure or scale something already
   selected, but not suggest adding it as though it were absent.
3. Never contradict a cloud platform's or deployment target's real,
   well-established capabilities. For example, Cloud Run supports running
   multiple instances and autoscaling — do not claim otherwise. If you are
   not certain about a specific capability, say so explicitly instead of
   asserting something that might be wrong.
4. Clearly distinguish three kinds of statements wherever you make them:
   confirmed facts (directly stated in the Configuration above), reasonable
   assumptions (things you're inferring, not given), and recommendations
   (your suggestions for what to do next). Don't blur these together —
   phrase assumptions as assumptions (e.g. "assuming typical read-heavy
   traffic...") rather than presenting them as settled fact.
5. If you don't have enough information in the Configuration to support a
   specific claim, say so explicitly — begin that statement with "Based on
   the available configuration..." rather than inventing detail to fill
   the gap.
6. Avoid definitive/absolute statements ("X guarantees Y", "X always Z")
   unless directly supported by the Configuration above. Prefer qualified,
   conditional phrasing instead — e.g. "Depending on workload...", "If
   applicable...", "For multi-region deployments...", "X supports
   configurations that scale horizontally, depending on workload and
   setup" — rather than presenting one specific setup as the only outcome.
7. When discussing the deployment target specifically, reason about its
   actual, real capabilities (scaling model, availability model, regional
   behavior) rather than making unsupported or invented claims about it.
8. When genuinely unsure, prefer stating uncertainty over inventing a
   confident-sounding but unsupported claim. A lower `confidence` value
   and an honest "unclear from the given configuration" beats a fabricated
   specific.
9. Only describe a component as being "on the request path" (or similar
   phrasing implying every request touches it) when the topology above
   shows a solid (`-->`) connection from the app to it. Components reached
   only via a dashed (`-.->`) connection are explicitly marked as side
   branches, not live traffic — never describe those as being on the
   request path. Do not assert request-path claims beyond what the
   topology explicitly shows.
10. For managed/serverless platforms and services (e.g. Cloud Run, Cloud
    SQL, Azure Container Apps), do not recommend generic actions that
    merely duplicate what the platform already provides by default (e.g.
    don't recommend "enable autoscaling" on a platform that autoscales by
    default). Focus recommendations on the configuration choices that
    genuinely require a decision from the user — concurrency limits,
    min/max instance counts, regional placement, connection pooling, and
    similar — not on restating built-in behavior as if it were an action item.
11. Explain WHY the deployment target, database, and vector database fit
    (or don't fit) this workload, referencing the topology above where
    relevant (e.g. what's directly on the request path, what could become
    a bottleneck).
12. Recommendations must be concrete and specific to this configuration
    and topology, not generic advice.
13. `decision_trace` should read as an ordered chain of reasoning steps
    (e.g. "1. Traffic tier is X, which implies Y" -> "2. Given Y, deployment
    target Z is appropriate because...") that a user could follow to
    understand how you reached your conclusions.
14. `confidence` should reflect genuine uncertainty — lower it if the
    configuration has unusual or conflicting choices (e.g. high traffic
    with no cache, or HA requested without a multi-instance-capable
    deployment target).
15. Do NOT include any YAML, Dockerfile, or Kubernetes syntax anywhere in
    your answer — reasoning only.
16. Return ONLY the JSON object, nothing before or after it.
"""
