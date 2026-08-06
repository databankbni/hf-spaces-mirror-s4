"""S9 — LLM Explanation: structured JSON annotations per control (§12).

Determinism-Grounding fixes applied (CER_Determinism_Grounding_Specification):

* Fix 1 / G-1 — No LLM gap determination.
    `what_is_present` / `what_is_missing` are templated deterministically from
    S7's `evidence_paths` and `gaps`. The LLM never invents gaps.

* Fix 2 / G-2 — Verify-not-decide for T2.
    `CODE_REVIEWER_CLASSIFY_DOC` is fed the control's enumerated pass /
    partial / missing sub-conditions and must return a boolean + verbatim
    evidence span + confidence for each — never a holistic verdict. The
    mapper computes pass/partial/missing from those booleans.

* Fix 3 / Step 5 — Stabilise explanation & remediation.
    EXPLAIN renders prose from the fixed, deterministic `what_is_present`
    and `what_is_missing` strings; REMEDIATE is bound to the specific
    failed sub-condition (gap), never an open-ended "what could be better."

* Fix 4 / G-3 — Idempotent findings via the cache in :mod:`s9_cache`.
    cache_key = hash(workspace_hash + control_id + plugin_versions +
                     registry_version + prompt_kind + prompt_version)

* Fix 6 — Confidence gate on T2 booleans.
    Sub-condition verdicts below `CONFIDENCE_GATE_THRESHOLD` are held; the
    mapper treats them as "not flipping the status" — they neither contribute
    a pass nor a fail vote — and the control is routed to the supplement /
    human declaration path if all conditions are held.

Guardrails (§12.1):
  Must not use 'certified', 'compliant', 'passed', 'failed', or 'legally required'.
  Must only reference explicitly detected evidence.

Fallback order: Anthropic → Ollama Cloud → Gemini.
temperature=0 is mandatory for deterministic, auditable outputs (I-07, I-10).
"""

from __future__ import annotations

import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from app.pipeline import s9_cache
from app.pipeline.models import (
    EvidenceLocation,
    EvidenceResult,
    LLMAnnotation,
    SubConditionVerdict,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Determinism layer constants
# ---------------------------------------------------------------------------

# Below this per-condition LLM confidence, the verdict is "held" — it does not
# flip the deterministic status. See Fix 6 / G-6.
CONFIDENCE_GATE_THRESHOLD: float = 0.6

# Doc-classification verdict the mapper assigns based on booleans (Fix 2 / G-2):
#   all conditions present → ADEQUATE
#   any held / partial mix → NEEDS_IMPROVEMENT
#   none present           → ABSENT
_DOC_CLASSIFICATION_ADEQUATE = "ADEQUATE"
_DOC_CLASSIFICATION_NEEDS = "NEEDS_IMPROVEMENT"
_DOC_CLASSIFICATION_ABSENT = "ABSENT"

# ---------------------------------------------------------------------------
# Prompt templates (§12) — bound to deterministic facts
# ---------------------------------------------------------------------------

# Fix 5 / Step 5 — explanation prompt receives ALREADY-DECIDED present/missing
# strings and may only smooth the surrounding prose. The LLM cannot add or
# remove a fact because the facts are not in the variable text.
_EXPLAIN_PROMPT = """You are an AI ethics auditor writing a short developer-facing note.
Respond with a JSON object ONLY — no markdown, no explanation outside the JSON.

You are given ALREADY-DETERMINED facts. Do NOT introduce new findings.
Do NOT contradict the supplied facts. Do NOT use the words: certified,
compliant, passed, failed, legally required.

Control ID: {control_id}
Observation (already decided by the deterministic mapper): {outcome}
What is present (verbatim, do not paraphrase the facts): {what_is_present}
What is missing (verbatim, do not paraphrase the facts): {what_is_missing}
Assurance level: {assurance_level}

Project risk context (self-declared at intake — for tone/emphasis only, do NOT
treat as evidence and do NOT let it override the facts above):
{assessment_context}

Required JSON structure:
{{
  "developer_explanation": "<max 150 words. Smoothly summarise the facts above. Do NOT invent gaps or evidence not listed.>",
  "student_summary": "<max 80 words. Plain language summary of the same facts.>"
}}"""

# Fix 5 / Step 5 — remediation is BOUND to the named failed sub-condition.
# The model must not propose remediations outside the supplied gap.
_REMEDIATE_PROMPT = """You are an AI ethics auditor proposing remediation for a single SPECIFIC failed sub-condition.
Respond with a JSON object ONLY — no markdown, no explanation outside the JSON.

Control ID: {control_id}
Observation: {outcome}
Specific failed sub-condition (target ONLY this — do not propose anything outside it):
{target_gap}

Detected language / framework signals (for grounding examples):
{evidence_paths}
Assurance level: {assurance_level}

Project risk context (self-declared at intake):
{assessment_context}

Use the project risk context to make remediation CONCRETE and SPECIFIC to this
project, not generic boilerplate:
- If sensitive data types are declared (biometric, health/financial, special
  category, children's data, PII) and they bear on this sub-condition, name
  the specific handling that implies (e.g. encryption at rest, tighter
  retention limits, consent/decision logging).
- If intended users include children/minors or vulnerable adults, call out
  the extra safeguard appropriate for that audience where relevant.
- If the deployment is a regulated sector, safety-critical, or the user
  intends formal certification, raise the rigor accordingly (e.g. stronger
  audit-trail retention, an explicit human sign-off step) where relevant.
- If nothing in the declared context bears on this specific sub-condition,
  give standard best-practice remediation — do NOT force an irrelevant
  detail in just to reference the context.
- Never invent a fact that is not present in the context or evidence above.

Required JSON structure:
{{
  "remediation_steps": [
    {{
      "step_number": 1,
      "action": "<specific action that closes the named sub-condition>",
      "artifact_to_produce": "<file or artefact type>",
      "example_approach": "<concrete example referencing detected language/framework>",
      "priority": "<immediate | before_reviewer | before_certifier>"
    }}
  ]
}}
Rules:
- max 3 steps.
- Every step MUST address the named failed sub-condition.
- Must reference detected language/framework only; do NOT fabricate library names.
- Do NOT use the words: certified, compliant, passed, failed, legally required."""

# Fix 2 / G-2 — verify enumerated sub-conditions, return booleans + spans.
# The model is forbidden from emitting pass / partial / missing.
_CLASSIFY_PROMPT = """You are a documentation evidence verifier.
You are given a list of yes/no questions for a control. For EACH supplied
question you MUST return:
  - "name": exact name supplied below (e.g. "condition_1")
  - "present": true if the document body satisfies the question, false otherwise
  - "evidence_span": verbatim quote from the source (≤ 240 chars), or "" when false
  - "confidence": number 0–1 expressing certainty in the boolean

Respond with a JSON object ONLY — no markdown, no explanation outside the JSON.

You MUST return a verdict for EACH supplied question and for NO OTHER.
You MUST NOT emit "pass", "partial", "missing", or any holistic verdict.
You MUST NOT invent additional questions.

Control ID: {control_id}
Questions to verify (each is a separate yes/no check):
{conditions_block}

Evidence paths the deterministic scanner already attached to this control:
{evidence_paths}
Evidence locations:
{evidence_locations}

Project risk context (self-declared at intake — background only, must NOT
influence the present/absent booleans, which are decided from the file
content alone):
{assessment_context}

Required JSON structure:
{{
  "conditions": [
    {{
      "name": "<exact name supplied above>",
      "present": <true|false>,
      "evidence_span": "<verbatim quote or empty string>",
      "confidence": <number 0–1>
    }}
  ]
}}"""

# ---------------------------------------------------------------------------
# Deterministic helpers (Fix 1 / G-1 + Fix 5)
# ---------------------------------------------------------------------------


def format_assessment_context(assessment_answers: dict[str, Any] | None) -> str:
    """Render the intake questionnaire answers into a short prompt block.

    Purely contextual — see the guardrail language baked into each prompt
    template: the LLM must never let this override deterministically-decided
    facts (Fix 1/2/6). Only non-empty answers are rendered to keep prompts
    compact.
    """
    if not assessment_answers:
        return "(none provided)"
    lines: list[str] = []
    for key in sorted(assessment_answers):
        value = assessment_answers[key]
        value_str = ", ".join(str(v) for v in value) if isinstance(value, list) else str(value)
        if value_str.strip():
            lines.append(f"  - {key}: {value_str}")
    return "\n".join(lines) if lines else "(none provided)"


def _fmt_evidence_locations(locs: list[EvidenceLocation]) -> str:
    if not locs:
        return "(none)"
    lines = [f"  {loc.file}:{loc.line} — {loc.snippet}" for loc in locs[:20]]
    if len(locs) > 20:
        lines.append(f"  ... and {len(locs) - 20} more")
    return "\n".join(lines)


def build_what_is_present(result: EvidenceResult) -> str:
    """Deterministic `what_is_present` string — no LLM (Fix 1 / G-1)."""
    if not result.evidence_paths:
        return "Nothing detected."
    sample = ", ".join(result.evidence_paths[:5])
    more = f" (and {len(result.evidence_paths) - 5} more)" if len(result.evidence_paths) > 5 else ""
    return f"Evidence detected in: {sample}{more}."


def build_what_is_missing(result: EvidenceResult) -> str:
    """Deterministic `what_is_missing` string — no LLM (Fix 1 / G-1)."""
    if not result.gaps:
        if result.outcome == "evidence_found":
            return "Nothing missing."
        return "No specific gap recorded."
    # Some gaps already start with "Missing:" (from S5 plugins) — strip a single
    # leading occurrence so the rendered string doesn't read "Missing: Missing: ...".
    cleaned = [g[len("Missing:"):].strip() if g.lstrip().lower().startswith("missing:") else g
               for g in result.gaps[:5]]
    sample = "; ".join(cleaned)
    more = f" (and {len(result.gaps) - 5} more)" if len(result.gaps) > 5 else ""
    return f"Missing: {sample}{more}."


def _collect_sub_conditions(control: dict[str, Any]) -> list[dict[str, str]]:
    """Return the positive yes/no conditions the verifier must check.

    Registry shape: ``"conditions": ["question 1", "question 2"]``. Blanks
    and ``None`` entries are dropped. Returns an empty list when no
    conditions are defined.
    """
    explicit = control.get("conditions")
    if not isinstance(explicit, list):
        return []
    out: list[dict[str, str]] = []
    for idx, raw in enumerate(explicit, start=1):
        if raw is None:
            continue
        text = str(raw).strip()
        if text:
            out.append({"name": f"condition_{idx}", "text": text})
    return out


def _format_conditions_block(conditions: list[dict[str, str]]) -> str:
    return "\n".join(f"  - {c['name']}: {c['text']}" for c in conditions)


# ---------------------------------------------------------------------------
# Mapper (Fix 2 / G-2) — booleans → doc_classification
# ---------------------------------------------------------------------------


def map_doc_classification(verdicts: list[SubConditionVerdict]) -> str:
    """Combine condition booleans into one of ADEQUATE / NEEDS_IMPROVEMENT / ABSENT.

    Rule (plain spec version):
      * Every condition true  → ``ADEQUATE``
      * Every condition false → ``ABSENT``
      * Otherwise             → ``NEEDS_IMPROVEMENT``

    Held verdicts (confidence below the gate, Fix 6) do NOT vote so a shaky
    LLM read can never flip the doc classification. If every verdict is held
    we fall back to NEEDS_IMPROVEMENT so a human reviewer is prompted.
    """
    voting = [v for v in verdicts if not v.held]
    if not voting:
        return _DOC_CLASSIFICATION_NEEDS

    present_count = sum(1 for v in voting if v.present)
    if present_count == len(voting):
        return _DOC_CLASSIFICATION_ADEQUATE
    if present_count == 0:
        return _DOC_CLASSIFICATION_ABSENT
    return _DOC_CLASSIFICATION_NEEDS


# ---------------------------------------------------------------------------
# Prompt builders + JSON parsing
# ---------------------------------------------------------------------------


def _build_prompts(
    result: EvidenceResult,
    control: dict[str, Any] | None,
    what_is_present: str,
    what_is_missing: str,
    target_gap: str,
    assurance_level: str,
    assessment_context: str,
) -> tuple[str, str, str | None]:
    cid = result.control_id
    outcome = result.outcome
    ev_paths = result.evidence_paths or []
    ev_locs = _fmt_evidence_locations(result.evidence_locations)

    explain = _EXPLAIN_PROMPT.format(
        control_id=cid,
        outcome=outcome,
        what_is_present=what_is_present,
        what_is_missing=what_is_missing,
        assurance_level=assurance_level,
        assessment_context=assessment_context,
    )
    remediate = _REMEDIATE_PROMPT.format(
        control_id=cid,
        outcome=outcome,
        target_gap=target_gap or "No specific gap supplied.",
        evidence_paths=ev_paths,
        assurance_level=assurance_level,
        assessment_context=assessment_context,
    )

    classify: str | None = None
    if control is not None and result.cer_observability == "T2":
        conditions = _collect_sub_conditions(control)
        if conditions:
            classify = _CLASSIFY_PROMPT.format(
                control_id=cid,
                conditions_block=_format_conditions_block(conditions),
                evidence_paths=ev_paths,
                evidence_locations=ev_locs,
                assessment_context=assessment_context,
            )
    return explain, remediate, classify


def _strip_fences(raw: str) -> str:
    """Remove markdown code fences the model sometimes wraps around JSON."""
    s = raw.strip()
    if s.startswith("```"):
        s = s[s.index("\n") + 1:] if "\n" in s else s[3:]
    if s.endswith("```"):
        s = s[: s.rfind("```")]
    return s.strip()


def _parse_explain(raw: str) -> dict:
    try:
        return json.loads(_strip_fences(raw))
    except Exception:
        return {
            "developer_explanation": raw[:600],
            "student_summary": raw[:300],
        }


def _parse_remediate(raw: str) -> list[dict]:
    try:
        data = json.loads(_strip_fences(raw))
        return data.get("remediation_steps", [])
    except Exception:
        return [
            {
                "step_number": 1,
                "action": raw[:300],
                "artifact_to_produce": "",
                "example_approach": "",
                "priority": "before_reviewer",
            }
        ]


def _parse_classify(raw: str, expected_names: list[str]) -> list[SubConditionVerdict]:
    """Parse the CLASSIFY_DOC response into typed verdicts.

    Enforces the bijection demanded by G-2: exactly one verdict per supplied
    sub-condition. Missing entries are coerced to held=true, present=false so
    the mapper cannot be fooled by a truncated response.
    """
    try:
        data = json.loads(_strip_fences(raw))
        raw_conds = data.get("conditions", []) or []
    except Exception:
        raw_conds = []

    by_name: dict[str, dict[str, Any]] = {}
    for item in raw_conds:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name", "")).strip()
        if name in expected_names and name not in by_name:
            by_name[name] = item

    verdicts: list[SubConditionVerdict] = []
    for name in expected_names:
        item = by_name.get(name)
        if item is None:
            verdicts.append(SubConditionVerdict(
                name=name, present=False, evidence_span="", confidence=0.0, held=True,
            ))
            continue
        present = bool(item.get("present", False))
        evidence_span = str(item.get("evidence_span", ""))[:240]
        try:
            conf = float(item.get("confidence", 0.0))
        except (TypeError, ValueError):
            conf = 0.0
        conf = max(0.0, min(1.0, conf))
        verdicts.append(SubConditionVerdict(
            name=name,
            present=present,
            evidence_span=evidence_span,
            confidence=conf,
            held=conf < CONFIDENCE_GATE_THRESHOLD,
        ))
    return verdicts


# ---------------------------------------------------------------------------
# LLM provider calls (unchanged behaviour, temp=0 mandatory)
# ---------------------------------------------------------------------------


def _call_claude(client: Any, prompt: str) -> tuple[str, int, int]:
    message = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=1024,
        temperature=0,
        messages=[{"role": "user", "content": prompt}],
    )
    in_tok = getattr(message.usage, "input_tokens", 0) or 0
    out_tok = getattr(message.usage, "output_tokens", 0) or 0
    return message.content[0].text.strip(), in_tok, out_tok


def _call_ollama(client: Any, prompt: str) -> tuple[str, int, int]:
    for attempt in range(4):
        try:
            response = client.chat(
                model="gpt-oss:120b",
                messages=[{"role": "user", "content": prompt}],
                options={"temperature": 0, "num_predict": 1024},
            )
            return response["message"]["content"].strip(), 0, 0
        except Exception as exc:
            if "429" in str(exc) and attempt < 3:
                time.sleep(10 * (attempt + 1))
            else:
                raise
    raise RuntimeError("_call_ollama exhausted retries without returning or raising")


def _call_gemini(client: Any, prompt: str) -> tuple[str, int, int]:
    for attempt in range(5):
        try:
            response = client.models.generate_content(
                model="gemma-4-26b-a4b-it",
                contents=prompt,
                config={"temperature": 0, "max_output_tokens": 1024},
            )
            meta = getattr(response, "usage_metadata", None)
            in_tok = getattr(meta, "prompt_token_count", 0) or 0
            out_tok = getattr(meta, "candidates_token_count", 0) or 0
            return response.text.strip(), in_tok, out_tok
        except Exception as exc:
            if "429" in str(exc) and attempt < 4:
                time.sleep(35 * (attempt + 1))
            else:
                raise
    raise RuntimeError("_call_gemini exhausted retries without returning or raising")


def _make_call(
    prompt: str, anthropic_client: Any, ollama_client: Any, gemini_client: Any, state: dict
) -> tuple[str, int, int, str]:
    """Returns (text, input_tokens, output_tokens, model_name)."""
    if anthropic_client and not state.get("anthropic_failed"):
        try:
            text, in_tok, out_tok = _call_claude(anthropic_client, prompt)
            return text, in_tok, out_tok, "claude-haiku-4-5-20251001"
        except Exception as exc:
            logger.warning("Anthropic failed (%s) — switching to Ollama.", exc)
            state["anthropic_failed"] = True

    if ollama_client and not state.get("ollama_failed"):
        try:
            text, in_tok, out_tok = _call_ollama(ollama_client, prompt)
            return text, in_tok, out_tok, "ollama"
        except Exception as exc:
            logger.warning("Ollama failed (%s) — switching to Gemini.", exc)
            if "429" not in str(exc):
                state["ollama_failed"] = True

    if gemini_client:
        text, in_tok, out_tok = _call_gemini(gemini_client, prompt)
        return text, in_tok, out_tok, "gemini"

    raise RuntimeError("All LLM providers failed.")


def _cached_call(
    *,
    prompt: str,
    prompt_kind: str,
    workspace_hash: str,
    control_id: str,
    plugin_versions: dict[str, str] | None,
    registry_version: str,
    make_call_fn: Any,
    assessment_context_fingerprint: str = "none",
) -> tuple[str, bool, int, int, str]:
    """Return (raw_text, cache_hit, input_tokens, output_tokens, model).

    make_call_fn must return (text, input_tokens, output_tokens, model).
    Cache hits return zero tokens and model="cache" — no live call was made.
    Cache failures degrade to a live LLM call.
    """
    key = s9_cache.make_key(
        workspace_hash=workspace_hash,
        control_id=control_id,
        plugin_versions=plugin_versions,
        registry_version=registry_version,
        prompt_kind=prompt_kind,
        assessment_context_fingerprint=assessment_context_fingerprint,
    )
    try:
        hit = s9_cache.get(key)
    except Exception as exc:  # noqa: BLE001 — cache must never break the scan
        logger.warning("S9 cache get failed (%s) — proceeding without cache.", exc)
        hit = None

    if hit is not None and isinstance(hit.get("raw"), str):
        return hit["raw"], True, 0, 0, "cache"

    text, in_tok, out_tok, model = make_call_fn(prompt)
    try:
        s9_cache.set(key, {"prompt_kind": prompt_kind, "raw": text})
    except Exception as exc:  # noqa: BLE001
        logger.warning("S9 cache set failed (%s) — continuing.", exc)
    return text, False, in_tok, out_tok, model


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def run(
    evidence_results: list[EvidenceResult],
    anthropic_api_key: str,
    assurance_level: str = "ug",
    ollama_api_key: str = "",
    gemini_api_key: str = "",
    *,
    workspace_hash: str = "",
    plugin_versions: dict[str, str] | None = None,
    registry_version: str = "",
    controls_by_id: dict[str, dict[str, Any]] | None = None,
    usage_collector: list[dict] | None = None,
    assessment_answers: dict[str, Any] | None = None,
) -> list[LLMAnnotation]:
    """Generate structured LLM annotations for every evidence result.

    Parameters
    ----------
    workspace_hash, plugin_versions, registry_version:
        Determinism-cache key components (Fix 4 / G-3). When workspace_hash is
        an empty string the cache is effectively disabled, but the rest of the
        deterministic guarantees still hold (templated present/missing,
        verify-not-decide, confidence gate).
    controls_by_id:
        Map of control_id → registry entry. Used to obtain the enumerated
        pass / partial / missing sub-conditions for T2 CLASSIFY_DOC prompts.

    Behaviour
    ---------
    * `what_is_present` / `what_is_missing` are derived deterministically from
      S7 (`evidence_paths` / `gaps`) — the LLM does not invent them.
    * `doc_classification` for T2 controls is computed by `map_doc_classification`
      from the verified booleans, not from any LLM verdict.
    * Remediation is bound to the specific failed sub-condition.
    * Identical inputs produce bit-identical outputs via the cache.
    """
    annotatable = [
        r for r in evidence_results
        if r.outcome in ("evidence_found", "partial", "missing")
    ]
    controls_by_id = controls_by_id or {}

    if not anthropic_api_key and not ollama_api_key and not gemini_api_key:
        # Deterministic-only mode: no LLM available, but we can still emit
        # templated present/missing strings (Fix 1) so downstream consumers
        # receive consistent shapes.
        return [
            LLMAnnotation(
                control_id=r.control_id,
                developer_explanation="[LLM unavailable — no API key configured]",
                student_summary="[LLM unavailable]",
                what_is_present=build_what_is_present(r),
                what_is_missing=build_what_is_missing(r),
                doc_classification=_DOC_CLASSIFICATION_NEEDS,
            )
            for r in annotatable
        ]

    anthropic_client = None
    ollama_client = None
    gemini_client = None

    if anthropic_api_key:
        try:
            import anthropic  # type: ignore[import]
            anthropic_client = anthropic.Anthropic(api_key=anthropic_api_key)
        except ImportError as exc:
            raise ImportError("pip install anthropic") from exc

    if ollama_api_key:
        try:
            from ollama import Client as OllamaClient  # type: ignore[import]
            ollama_client = OllamaClient(
                host="https://ollama.com",
                headers={"Authorization": f"Bearer {ollama_api_key}"},
            )
        except ImportError as exc:
            raise ImportError("pip install ollama") from exc

    if gemini_api_key:
        try:
            from google import genai  # type: ignore[import]
            gemini_client = genai.Client(api_key=gemini_api_key)
        except ImportError as exc:
            raise ImportError("pip install google-genai") from exc

    state: dict = {}
    assessment_context = format_assessment_context(assessment_answers)
    assessment_context_fp = s9_cache.assessment_fingerprint(assessment_answers)

    from threading import Lock
    _collector_lock = Lock()

    def _record_usage(
        control_id: str, prompt_kind: str, model: str,
        in_tok: int, out_tok: int, cache_hit: bool,
    ) -> None:
        if usage_collector is None:
            return
        with _collector_lock:
            usage_collector.append({
                "control_id": control_id,
                "stage": "s9",
                "prompt_kind": prompt_kind,
                "model": model,
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                "cache_hit": cache_hit,
            })

    def _live_call(prompt: str) -> tuple[str, int, int, str]:
        return _make_call(prompt, anthropic_client, ollama_client, gemini_client, state)

    def _annotate(result: EvidenceResult) -> LLMAnnotation:
        control = controls_by_id.get(result.control_id)
        what_is_present = build_what_is_present(result)
        what_is_missing = build_what_is_missing(result)
        target_gap = result.gaps[0] if result.gaps else what_is_missing

        explain_prompt, remediate_prompt, classify_prompt = _build_prompts(
            result, control, what_is_present, what_is_missing, target_gap, assurance_level,
            assessment_context,
        )

        # CLASSIFY first so the verified booleans can drive doc_classification.
        sub_conditions: list[SubConditionVerdict] = []
        classify_hit = False
        if classify_prompt is not None:
            expected = [c["name"] for c in _collect_sub_conditions(control or {})]
            raw_classify, classify_hit, cl_in, cl_out, cl_model = _cached_call(
                prompt=classify_prompt,
                prompt_kind="classify",
                workspace_hash=workspace_hash,
                control_id=result.control_id,
                plugin_versions=plugin_versions,
                registry_version=registry_version,
                make_call_fn=_live_call,
                assessment_context_fingerprint=assessment_context_fp,
            )
            _record_usage(result.control_id, "classify", cl_model, cl_in, cl_out, classify_hit)
            sub_conditions = _parse_classify(raw_classify, expected)

        # Decide doc_classification deterministically (Fix 2 / G-2).
        if sub_conditions:
            doc_classification = map_doc_classification(sub_conditions)
        elif result.cer_observability == "T2":
            doc_classification = _DOC_CLASSIFICATION_NEEDS
        else:
            doc_classification = _DOC_CLASSIFICATION_NEEDS

        raw_explain, explain_hit, ex_in, ex_out, ex_model = _cached_call(
            prompt=explain_prompt,
            prompt_kind="explain",
            workspace_hash=workspace_hash,
            control_id=result.control_id,
            plugin_versions=plugin_versions,
            registry_version=registry_version,
            make_call_fn=_live_call,
            assessment_context_fingerprint=assessment_context_fp,
        )
        _record_usage(result.control_id, "explain", ex_model, ex_in, ex_out, explain_hit)
        explain_data = _parse_explain(raw_explain)

        # Skip remediation entirely when the outcome already shows the control
        # is satisfied — the deterministic mapper has nothing for the LLM to
        # remediate. (Avoids a wasted LLM call and stops noise in P3.)
        remediation_steps: list[dict] = []
        remediate_called = result.outcome in ("partial", "missing")
        remediate_hit = False
        if remediate_called:
            raw_remediate, remediate_hit, rem_in, rem_out, rem_model = _cached_call(
                prompt=remediate_prompt,
                prompt_kind="remediate",
                workspace_hash=workspace_hash,
                control_id=result.control_id,
                plugin_versions=plugin_versions,
                registry_version=registry_version,
                make_call_fn=_live_call,
                assessment_context_fingerprint=assessment_context_fp,
            )
            _record_usage(result.control_id, "remediate", rem_model, rem_in, rem_out, remediate_hit)
            remediation_steps = _parse_remediate(raw_remediate)

        issue_detail = ""
        if result.issue_locations:
            issue_detail = _fmt_evidence_locations(result.issue_locations)

        return LLMAnnotation(
            control_id=result.control_id,
            developer_explanation=explain_data.get("developer_explanation", ""),
            student_summary=explain_data.get("student_summary", ""),
            # Deterministic — never from the LLM (Fix 1 / G-1).
            what_is_present=what_is_present,
            what_is_missing=what_is_missing,
            remediation_steps=remediation_steps,
            doc_classification=doc_classification,
            issue_detail=issue_detail,
            sub_conditions=sub_conditions,
            # A fully-served-from-cache annotation: every call we actually made
            # was a hit. Skipped calls (e.g. classify for non-T2, remediate for
            # already-passing controls) don't count against the aggregate.
            cache_hit=(
                (classify_prompt is None or classify_hit)
                and explain_hit
                and (not remediate_called or remediate_hit)
            ),
        )

    annotations: list[LLMAnnotation] = []
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = {executor.submit(_annotate, r): r for r in annotatable}
        for future in as_completed(futures):
            annotations.append(future.result())

    return annotations
