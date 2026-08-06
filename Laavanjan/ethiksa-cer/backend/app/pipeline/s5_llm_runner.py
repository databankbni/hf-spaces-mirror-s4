"""S5-LLM Runner: bridge-LLM scanner for controls without deterministic plugins.

Per CER_Determinism_Grounding_Specification §8 the bridge LLM is allowed only
when constrained the same way as the T2 verifier in Fix 2 / G-2:

  1. Feed the control's enumerated Pass / Partial / Missing sub-conditions
     from the registry — NOT an open question.
  2. Require a boolean + verbatim evidence span + confidence PER sub-condition.
     The LLM is FORBIDDEN from emitting "pass" / "partial" / "missing" or any
     holistic verdict.
  3. Combine the booleans into a status deterministically (a mapper).
  4. Cache by repository hash so identical input → identical output.
  5. Confidence gate — verdicts below threshold are held and do not vote.

Step 1 (file selector, Haiku) and Step 2 (sub-condition verifier, Sonnet) are
both cached via :mod:`s9_cache` using ``prompt_kind="s5_bridge_select"`` and
``"s5_bridge_classify"`` respectively.

Fallback order: Anthropic → Ollama → Gemini.
temperature=0 is mandatory for deterministic, auditable outputs (I-07, I-10).
"""

from __future__ import annotations

import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from app.pipeline import s9_cache
from app.pipeline.models import LLMFinding, ManifestEntry, SubConditionVerdict
from app.pipeline.s5_plugins.base import BasePlugin
from app.pipeline.s9_llm import CONFIDENCE_GATE_THRESHOLD, format_assessment_context

logger = logging.getLogger(__name__)

_MAX_WORKERS = 4
_MAX_FILES_IN_SELECTOR_PROMPT = 500  # cap paths listed for the file-selector call
_MAX_FILE_CHARS = 3_000              # cap per-file content for the evaluator call
_MAX_SELECTED_FILES = 5              # max files the selector may return

# ---------------------------------------------------------------------------
# Prompt templates  (Section 8: enumerated sub-conditions, no holistic verdict)
# ---------------------------------------------------------------------------

_FILE_SELECTOR_PROMPT = """\
You are an AI ethics code auditor selecting files for evidence review.

Given the repository file paths listed below, identify which files are MOST LIKELY \
to contain evidence relevant to the conditions of the following control. You are \
SELECTING files only — you must NOT judge whether any condition is satisfied.

Control ID:  {control_id}
File scope:  {scope_note}

Conditions that will be verified against the selected files:
{conditions_block}

Project risk context (self-declared at intake — background only, does not
affect file selection criteria):
{assessment_context}

Repository files ({file_count} total):
{file_list}

Respond with JSON ONLY — no markdown, no text outside the JSON:
{{
  "selected_files": ["path/to/file1", "path/to/file2"],
  "reasoning": "one-sentence file-selection rationale"
}}

Rules:
- Return at most {max_files} paths
- Only use paths that appear verbatim in the list above
- Return an empty selected_files list if nothing seems relevant
- Do NOT invent file paths
- Do NOT make a pass/partial/missing judgement here"""


_SUBCONDITION_VERIFIER_PROMPT = """\
You are a documentation-and-code evidence VERIFIER.

You are given a list of yes/no questions about a control. For EACH question
you MUST return one verdict:
  - "name": exact name supplied below (e.g. "condition_1")
  - "present": true if the file contents satisfy the question, false otherwise
  - "evidence_span": verbatim quote (≤ 240 chars) from the file. Required when
                     "present" is true. When "present" is false, quote the
                     closest relevant text that shows the condition is NOT met,
                     or "" if no relevant text exists.
  - "source_file": the filename (from the FILE CONTENTS header) where the
                   evidence_span was found, or "" if no span was found
  - "line_number": integer line number within source_file where the span starts,
                   or null if not applicable
  - "confidence": number 0–1 expressing certainty in the boolean

Respond with a JSON object ONLY — no markdown, no explanation outside the JSON.

You MUST return a verdict for EACH supplied question and for NO OTHER.
You MUST NOT emit "pass", "partial", "missing", or any holistic verdict.
You MUST NOT invent additional questions.
You MUST NOT use the words: certified, compliant, passed, failed, legally required.

Control ID: {control_id}
Questions to verify (each is a separate yes/no check):
{conditions_block}

Project risk context (self-declared at intake — background only, must NOT
influence the present/absent booleans, which are decided from the file
contents alone):
{assessment_context}

--- FILE CONTENTS ---
{file_contents}
--- END ---

Required JSON structure:
{{
  "conditions": [
    {{
      "name": "<exact name supplied above>",
      "present": <true|false>,
      "evidence_span": "<verbatim quote or empty string>",
      "source_file": "<filename or empty string>",
      "line_number": <integer or null>,
      "confidence": <number 0–1>
    }}
  ]
}}"""


# ---------------------------------------------------------------------------
# Sub-condition collection (mirrors s9_llm._collect_sub_conditions)
# ---------------------------------------------------------------------------


def _collect_sub_conditions(control: dict[str, Any]) -> list[dict[str, str]]:
    """Return the positive yes/no conditions to verify, in registry order.

    Registry shape: ``"conditions": ["...", "..."]`` — a list of positive
    yes/no checks. Each becomes ``condition_1``, ``condition_2``, ... .
    Blanks and ``None`` entries are dropped. Returns an empty list when no
    conditions are defined; the caller is expected to short-circuit to
    ``missing`` in that case (a control without conditions is unverifiable).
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
# Mapper (Section 8 / Fix 2 analogue) — booleans → outcome
# ---------------------------------------------------------------------------


def map_bridge_outcome(verdicts: list[SubConditionVerdict]) -> tuple[str, float]:
    """Combine condition booleans into (outcome, confidence) deterministically.

    Rule (from the spec, plain version):
      * Every condition true  → ``evidence_found``
      * Every condition false → ``missing``
      * Otherwise             → ``partial``

    Held verdicts (confidence below the gate) do NOT vote. If every verdict is
    held, we report ``missing`` with confidence 0.0 so a shaky LLM read can
    never silently flip a status (Fix 6 / G-6).

    The returned confidence is the mean of the voting verdicts' confidences —
    a simple, deterministic aggregate of how sure the LLM was per question.
    """
    voting = [v for v in verdicts if not v.held]
    if not voting:
        return "missing", 0.0

    present_count = sum(1 for v in voting if v.present)
    total = len(voting)
    avg_confidence = sum(v.confidence for v in voting) / total

    if present_count == total:
        return "evidence_found", avg_confidence
    if present_count == 0:
        return "missing", avg_confidence
    return "partial", avg_confidence


def _templated_reasoning(verdicts: list[SubConditionVerdict]) -> str:
    """Build a deterministic one-line reasoning string from verified spans.

    The LLM never writes free prose here — this string is mechanical so it
    cannot drift between scans (G-3).
    """
    if not verdicts:
        return "No sub-conditions verified."
    parts: list[str] = []
    for v in verdicts:
        tag = "held" if v.held else ("present" if v.present else "absent")
        if v.evidence_span:
            span = v.evidence_span.replace("\n", " ").strip()[:120]
            parts.append(f"{v.name}: {tag} (span: \"{span}\")")
        else:
            parts.append(f"{v.name}: {tag}")
    return "; ".join(parts)


# ---------------------------------------------------------------------------
# LLM call helpers (mirror s9_llm.py)
# ---------------------------------------------------------------------------


def _strip_fences(raw: str) -> str:
    s = raw.strip()
    if s.startswith("```"):
        s = s[s.index("\n") + 1:] if "\n" in s else s[3:]
    if s.endswith("```"):
        s = s[: s.rfind("```")]
    return s.strip()


def _call_anthropic(client: Any, prompt: str, model: str) -> tuple[str, int, int]:
    msg = client.messages.create(
        model=model,
        max_tokens=1024,
        temperature=0,
        messages=[{"role": "user", "content": prompt}],
    )
    in_tok = getattr(msg.usage, "input_tokens", 0) or 0
    out_tok = getattr(msg.usage, "output_tokens", 0) or 0
    return msg.content[0].text.strip(), in_tok, out_tok


def _call_ollama(client: Any, prompt: str) -> tuple[str, int, int]:
    for attempt in range(4):
        try:
            resp = client.chat(
                model="gpt-oss:120b",
                messages=[{"role": "user", "content": prompt}],
                options={"temperature": 0, "num_predict": 1024},
            )
            return resp["message"]["content"].strip(), 0, 0
        except Exception as exc:
            if "429" in str(exc) and attempt < 3:
                time.sleep(10 * (attempt + 1))
            else:
                raise
    raise RuntimeError("_call_ollama exhausted retries")


def _call_gemini(client: Any, prompt: str) -> tuple[str, int, int]:
    for attempt in range(5):
        try:
            resp = client.models.generate_content(
                model="gemma-4-26b-a4b-it",
                contents=prompt,
                config={"temperature": 0, "max_output_tokens": 1024},
            )
            meta = getattr(resp, "usage_metadata", None)
            in_tok = getattr(meta, "prompt_token_count", 0) or 0
            out_tok = getattr(meta, "candidates_token_count", 0) or 0
            return resp.text.strip(), in_tok, out_tok
        except Exception as exc:
            if "429" in str(exc) and attempt < 4:
                time.sleep(35 * (attempt + 1))
            else:
                raise
    raise RuntimeError("_call_gemini exhausted retries")


def _make_call(
    prompt: str,
    anthropic_client: Any,
    ollama_client: Any,
    gemini_client: Any,
    state: dict,
    anthropic_model: str = "claude-haiku-4-5-20251001",
) -> tuple[str, int, int, str]:
    """Returns (text, input_tokens, output_tokens, model_name)."""
    if anthropic_client and not state.get("anthropic_failed"):
        try:
            text, in_tok, out_tok = _call_anthropic(anthropic_client, prompt, anthropic_model)
            return text, in_tok, out_tok, anthropic_model
        except Exception as exc:
            logger.warning("S5-LLM: Anthropic failed (%s) — switching to Ollama.", exc)
            state["anthropic_failed"] = True

    if ollama_client and not state.get("ollama_failed"):
        try:
            text, in_tok, out_tok = _call_ollama(ollama_client, prompt)
            return text, in_tok, out_tok, "ollama"
        except Exception as exc:
            logger.warning("S5-LLM: Ollama failed (%s) — switching to Gemini.", exc)
            if "429" not in str(exc):
                state["ollama_failed"] = True

    if gemini_client:
        text, in_tok, out_tok = _call_gemini(gemini_client, prompt)
        return text, in_tok, out_tok, "gemini"

    raise RuntimeError("All LLM providers failed for S5-LLM.")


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
    """Wrap a live LLM call with the determinism cache (§6.2).

    make_call_fn must return (text, input_tokens, output_tokens, model).
    Returns (text, cache_hit, input_tokens, output_tokens, model).
    Cache hits return zero tokens and model="cache".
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
    except Exception as exc:  # noqa: BLE001
        logger.warning("S5-LLM cache get failed (%s) — proceeding without cache.", exc)
        hit = None

    if hit is not None and isinstance(hit.get("raw"), str):
        return hit["raw"], True, 0, 0, "cache"

    text, in_tok, out_tok, model = make_call_fn(prompt)
    try:
        s9_cache.set(key, {"prompt_kind": prompt_kind, "raw": text})
    except Exception as exc:  # noqa: BLE001
        logger.warning("S5-LLM cache set failed (%s) — continuing.", exc)
    return text, False, in_tok, out_tok, model


# ---------------------------------------------------------------------------
# Sub-condition response parsing (mirrors s9_llm._parse_classify, bijection enforced)
# ---------------------------------------------------------------------------


_LINE_SEARCH_WINDOW = 50  # max lines to scan forward from the start line when locating the end line


def _verify_line_number(
    repo_root: str, source_file: str, evidence_span: str, llm_line: int | None
) -> tuple[int | None, int | None]:
    """Confirm the LLM's reported line number(s) by searching the file for the span.

    Returns (start_line, end_line), both 1-based, or (None, None) if not found.
    For a single-line span, start_line == end_line. Falls back to the
    LLM-reported line (start == end) if the span is too short to search reliably
    or the file can't be read.
    """
    if not source_file or not evidence_span:
        return None, None
    span = evidence_span.strip()
    fallback = llm_line if llm_line and llm_line > 0 else None
    if len(span) < 8:
        # Too short to locate reliably — trust LLM value as-is
        return fallback, fallback
    try:
        file_path = Path(repo_root) / source_file
        if not file_path.is_file():
            return fallback, fallback
        lines = file_path.read_text(encoding="utf-8", errors="replace").splitlines()

        # Search for the first line that contains the beginning of the span (first 40 chars).
        start_needle = span[:40].lower()
        start_line: int | None = None
        for idx, line in enumerate(lines, start=1):
            if start_needle in line.lower():
                start_line = idx
                break
        if start_line is None:
            # Span not found verbatim — return LLM value as a best-effort hint
            return fallback, fallback

        # Short spans live entirely on the start line.
        if len(span) <= 40:
            return start_line, start_line

        # Locate the end of the span by searching for its trailing chars,
        # scanning forward from the start line within a bounded window so an
        # unrelated earlier repeat of the same text elsewhere doesn't match.
        end_needle = span[-40:].lower()
        window_end = min(start_line + _LINE_SEARCH_WINDOW, len(lines))
        for idx in range(start_line, window_end + 1):
            if end_needle in lines[idx - 1].lower():
                return start_line, idx

        # Trailing text not found nearby — treat conservatively as single-line.
        return start_line, start_line
    except OSError:
        return fallback, fallback


def _parse_verifier(raw: str, expected_names: list[str], repo_root: str = "") -> list[SubConditionVerdict]:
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
        source_file = str(item.get("source_file", "")).strip()
        try:
            llm_line: int | None = int(item["line_number"]) if item.get("line_number") is not None else None
        except (TypeError, ValueError):
            llm_line = None
        try:
            conf = float(item.get("confidence", 0.0))
        except (TypeError, ValueError):
            conf = 0.0
        conf = max(0.0, min(1.0, conf))

        # Verify and pin the line range against the actual file content.
        verified_start, verified_end = _verify_line_number(repo_root, source_file, evidence_span, llm_line)

        verdicts.append(SubConditionVerdict(
            name=name,
            present=present,
            evidence_span=evidence_span,
            source_file=source_file,
            line_number=verified_start,
            line_end=verified_end,
            confidence=conf,
            held=conf < CONFIDENCE_GATE_THRESHOLD,
        ))
    return verdicts


# ---------------------------------------------------------------------------
# Per-control scan logic
# ---------------------------------------------------------------------------


def _scan_control(
    control: dict[str, Any],
    manifest: list[ManifestEntry],
    repo_root: str,
    anthropic_client: Any,
    ollama_client: Any,
    gemini_client: Any,
    state: dict,
    *,
    workspace_hash: str,
    plugin_versions: dict[str, str] | None,
    registry_version: str,
    record_usage_fn: Any = None,
    assessment_context: str = "(none provided)",
    assessment_context_fingerprint: str = "none",
) -> LLMFinding:
    control_id = control.get("id", "unknown")
    observability = control.get("cer_observability", "T2")

    # T3 controls are supplement-only — the bridge LLM must never run on them.
    if observability == "T3":
        return LLMFinding(
            control_id=control_id,
            outcome="missing",
            confidence=0.0,
            reasoning="T3 control — supplement-only, bridge LLM skipped.",
        )

    conditions = _collect_sub_conditions(control)
    if not conditions:
        # No conditions defined → nothing to verify. Honest "missing".
        return LLMFinding(
            control_id=control_id,
            outcome="missing",
            confidence=0.0,
            reasoning="No conditions in registry for this control; verifier not invoked.",
        )

    # Respect the same T1/T2 file-scope rule as the keyword scanner.
    if observability == "T1":
        eligible = [e for e in manifest if BasePlugin.is_code_file(e)]
        scope_note = "T1 — code and config files only (no .md/.txt documentation)"
    else:
        eligible = list(manifest)
        scope_note = "T2 — all files including documentation"

    selector_files = eligible[:_MAX_FILES_IN_SELECTOR_PROMPT]
    file_list_str = "\n".join(e.path for e in selector_files)

    # ------------------------------------------------------------------
    # Step 1: File selector (cached, no verdict)
    # ------------------------------------------------------------------
    selector_prompt = _FILE_SELECTOR_PROMPT.format(
        control_id=control_id,
        conditions_block=_format_conditions_block(conditions),
        scope_note=scope_note,
        file_count=len(eligible),
        file_list=file_list_str,
        max_files=_MAX_SELECTED_FILES,
        assessment_context=assessment_context,
    )

    def _live(prompt: str, model: str = "claude-haiku-4-5-20251001") -> tuple[str, int, int, str]:
        return _make_call(
            prompt, anthropic_client, ollama_client, gemini_client, state,
            anthropic_model=model,
        )

    selector_hit = False
    try:
        raw_selector, selector_hit, sel_in, sel_out, sel_model = _cached_call(
            prompt=selector_prompt,
            prompt_kind="s5_bridge_select",
            workspace_hash=workspace_hash,
            control_id=control_id,
            plugin_versions=plugin_versions,
            registry_version=registry_version,
            make_call_fn=_live,
            assessment_context_fingerprint=assessment_context_fingerprint,
        )
        if record_usage_fn is not None:
            record_usage_fn(control_id, "s5_bridge_select", sel_model, sel_in, sel_out, selector_hit)
        selector_data = json.loads(_strip_fences(raw_selector))
        selected_paths: list[str] = selector_data.get("selected_files", [])
    except Exception as exc:
        logger.warning("S5-LLM: file selector failed for %s: %s", control_id, exc)
        return LLMFinding(
            control_id=control_id,
            outcome="error",
            confidence=0.0,
            reasoning=f"File selector error: {exc}",
        )

    # Validate paths against manifest (prevent hallucination).
    manifest_path_set = {e.path for e in eligible}
    selected_paths = [p for p in selected_paths if p in manifest_path_set][:_MAX_SELECTED_FILES]

    if not selected_paths:
        # Honest "missing" — no files chosen, no booleans to verify. The mapper
        # still owns the outcome (not a free LLM verdict).
        empty_verdicts = [
            SubConditionVerdict(name=c["name"], present=False, evidence_span="",
                                confidence=0.0, held=True, text=c["text"])
            for c in conditions
        ]
        outcome, confidence = map_bridge_outcome(empty_verdicts)
        logger.info(
            "[S5_LLM] %s (%s, %d conditions)\n"
            "  - File selector: %s\n"
            "  - No relevant files identified — skipping verifier\n"
            "  - Outcome: %s (conf %.2f)",
            control_id, observability, len(conditions),
            "cache HIT" if selector_hit else "cache MISS",
            outcome.upper(), confidence,
        )
        return LLMFinding(
            control_id=control_id,
            outcome=outcome,
            confidence=confidence,
            selected_files=[],
            reasoning="No relevant files identified for verification.",
            sub_conditions=empty_verdicts,
            cache_hit=selector_hit,
        )

    # ------------------------------------------------------------------
    # Step 2: Sub-condition verifier (cached, booleans + spans only)
    # ------------------------------------------------------------------
    file_contents_parts: list[str] = []
    for path in selected_paths:
        full_path = Path(repo_root) / path
        try:
            content = full_path.read_text(encoding="utf-8", errors="replace")[:_MAX_FILE_CHARS]
        except OSError:
            content = "(file not readable)"
        file_contents_parts.append(f"### {path}\n{content}")
    file_contents_str = "\n\n".join(file_contents_parts)

    verifier_prompt = _SUBCONDITION_VERIFIER_PROMPT.format(
        control_id=control_id,
        conditions_block=_format_conditions_block(conditions),
        file_contents=file_contents_str,
        assessment_context=assessment_context,
    )

    expected_names = [c["name"] for c in conditions]
    verifier_hit = False
    try:
        raw_verifier, verifier_hit, ver_in, ver_out, ver_model = _cached_call(
            prompt=verifier_prompt,
            prompt_kind="s5_bridge_classify",
            workspace_hash=workspace_hash,
            control_id=control_id,
            plugin_versions=plugin_versions,
            registry_version=registry_version,
            make_call_fn=lambda p: _live(p, model="claude-sonnet-4-6"),
            assessment_context_fingerprint=assessment_context_fingerprint,
        )
        if record_usage_fn is not None:
            record_usage_fn(control_id, "s5_bridge_classify", ver_model, ver_in, ver_out, verifier_hit)
    except Exception as exc:
        logger.warning("S5-LLM: sub-condition verifier failed for %s: %s", control_id, exc)
        return LLMFinding(
            control_id=control_id,
            outcome="error",
            confidence=0.0,
            selected_files=selected_paths,
            reasoning=f"Sub-condition verifier error: {exc}",
        )

    verdicts = _parse_verifier(raw_verifier, expected_names, repo_root=repo_root)
    # Attach the human-readable condition text so downstream code (S7, gaps,
    # report UI) can show "<actual condition wording> — absent" instead of
    # just "condition_2 — absent".
    text_by_name = {c["name"]: c["text"] for c in conditions}
    for v in verdicts:
        v.text = text_by_name.get(v.name, "")
    outcome, confidence = map_bridge_outcome(verdicts)
    quoted_evidence = [v.evidence_span for v in verdicts if v.present and v.evidence_span]

    # ---- Detailed log: one block per control ----
    verdict_lines: list[str] = []
    for v in verdicts:
        if v.held:
            tag = f"[HELD] conf {v.confidence:.2f} — confidence below {CONFIDENCE_GATE_THRESHOLD}"
        elif v.present:
            span_preview = v.evidence_span.replace("\n", " ").strip()[:80]
            tag = f"[PASS] conf {v.confidence:.2f} — span: \"{span_preview}\""
        else:
            tag = f"[FAIL] conf {v.confidence:.2f} — no evidence"
        verdict_lines.append(f"      {v.name}: {tag}\n               text: {v.text}")
    logger.info(
        "[S5_LLM] %s (%s, %d conditions)\n"
        "  - File selector:      %s\n"
        "  - Selected %d files:  %s\n"
        "  - Condition verifier: %s\n"
        "  - Verdicts:\n%s\n"
        "  - Outcome: %s (mean conf %.2f)",
        control_id, observability, len(conditions),
        "cache HIT" if selector_hit else "cache MISS",
        len(selected_paths), ", ".join(selected_paths),
        "cache HIT" if verifier_hit else "cache MISS",
        "\n".join(verdict_lines),
        outcome.upper(), confidence,
    )

    return LLMFinding(
        control_id=control_id,
        outcome=outcome,
        confidence=confidence,
        selected_files=selected_paths,
        # Templated — never free LLM prose.
        reasoning=_templated_reasoning(verdicts),
        quoted_evidence=quoted_evidence,
        sub_conditions=verdicts,
        cache_hit=selector_hit and verifier_hit,
    )


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def run(
    active_controls: list[dict[str, Any]],
    manifest: list[ManifestEntry],
    repo_root: str,
    anthropic_api_key: str = "",
    ollama_api_key: str = "",
    gemini_api_key: str = "",
    *,
    workspace_hash: str = "",
    plugin_versions: dict[str, str] | None = None,
    registry_version: str = "",
    usage_collector: list[dict] | None = None,
    assessment_answers: dict[str, Any] | None = None,
) -> list[LLMFinding]:
    """Run the bridge-LLM scanner for all active T1/T2 controls.

    Per §8, returns ``LLMFinding`` objects where ``outcome`` and ``confidence``
    are computed deterministically from sub-condition booleans — never from an
    LLM holistic verdict. ``reasoning`` is templated from the verified spans.
    Identical input (workspace_hash + control + versions) → identical output
    via the shared :mod:`s9_cache`.

    Returns an empty list when no API keys are configured.
    """
    if not anthropic_api_key and not ollama_api_key and not gemini_api_key:
        logger.info("S5-LLM: no API keys configured — skipping bridge LLM scan")
        return []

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
                "stage": "s5",
                "prompt_kind": prompt_kind,
                "model": model,
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                "cache_hit": cache_hit,
            })

    findings: list[LLMFinding] = []
    with ThreadPoolExecutor(max_workers=_MAX_WORKERS) as executor:
        futures = {
            executor.submit(
                _scan_control,
                control, manifest, repo_root,
                anthropic_client, ollama_client, gemini_client,
                state,
                workspace_hash=workspace_hash,
                plugin_versions=plugin_versions,
                registry_version=registry_version,
                record_usage_fn=_record_usage,
                assessment_context=assessment_context,
                assessment_context_fingerprint=assessment_context_fp,
            ): control
            for control in active_controls
        }
        for future in as_completed(futures):
            control = futures[future]
            cid = control.get("id", "unknown")
            try:
                findings.append(future.result())
            except Exception as exc:
                logger.error("S5-LLM: unexpected error for %s: %s", cid, exc)
                findings.append(LLMFinding(
                    control_id=cid,
                    outcome="error",
                    confidence=0.0,
                    reasoning=f"Unexpected error: {exc}",
                ))

    logger.info("S5-LLM: completed %d findings (bridge-LLM contract)", len(findings))
    return findings
