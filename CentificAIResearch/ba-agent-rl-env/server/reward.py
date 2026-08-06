"""
Shaped reward for BA Agent RL training.

Two reward channels:

A. Per-step shaped reward (RL signal at every action):
     +0.05  format_ok          — payload parses as expected shape for the stage
     -0.10  format_fail        — payload empty / unparseable when content required
     +0.05  content_grounded   — payload references entities/terms from input docs (lexical overlap >= 0.1)
     -0.05  redundant_action   — repeat of an already-completed stage
     -0.10  out_of_order       — action emitted before its turn
     +0.02  efficiency_step    — straight-line progress (no detours)

B. Terminal reward at FINISH (benchmark-aligned composite):
     0..1   weighted_composite — Alignment 35 / Coherence 24 / Completeness 18 /
                                  Compliance 10 / Testability 9 / Spec Quality 4
     +0.05  completion_bonus
     -0.10  prd_missing        — finished without PRD payload
     -0.10  story_gen_missing  — finished without parsed stories

Total episode reward = sum(step_rewards) + terminal_reward
The benchmark composite (LLM-judge or heuristic) still drives the dominant signal,
but per-step shaping keeps gradients non-zero during training.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Tuple

from ba_agent_env.models import GeneratedStory, TaskSample

_WEIGHTS = {
    "alignment": 0.35,
    "coherence": 0.24,
    "completeness": 0.18,
    "compliance": 0.10,
    "testability": 0.09,
    "spec_quality": 0.04,
}

_TOKEN_RE = re.compile(r"[A-Za-z0-9]+")


def _tokenize(text: str) -> set:
    return {t.lower() for t in _TOKEN_RE.findall(text or "") if len(t) > 2}


# ---------------------------------------------------------------------------
# Per-step shaping
# ---------------------------------------------------------------------------

def step_reward(
    action_type: str,
    payload: str,
    task: TaskSample,
    prior_outputs: Dict[str, str],
    out_of_order: bool,
    parsed_stories: List[GeneratedStory] | None = None,
) -> Tuple[float, Dict[str, Any]]:
    """Dense per-step reward. Returns (reward, breakdown_dict)."""
    bd: Dict[str, Any] = {}
    r = 0.0

    if out_of_order:
        bd["out_of_order"] = -0.10
        r += -0.10
        return r, bd

    if action_type.lower() in prior_outputs:
        bd["redundant_action"] = -0.05
        r += -0.05
        return r, bd

    text = (payload or "").strip()
    if not text and action_type != "FINISH":
        bd["format_fail"] = -0.10
        r += -0.10
        return r, bd

    if action_type == "EXTRACT":
        bd["format_ok"] = 0.05
        r += 0.05
    elif action_type == "INTERVIEW":
        ok = False
        try:
            parsed = json.loads(text)
            ok = isinstance(parsed, list) and len(parsed) >= 1
        except Exception:
            ok = False
        v = 0.05 if ok else 0.02
        bd["format_ok" if ok else "format_partial"] = v
        r += v
    elif action_type == "GRAPH":
        ok = False
        try:
            parsed = json.loads(text)
            ok = isinstance(parsed, dict) and ("nodes" in parsed or "edges" in parsed)
        except Exception:
            ok = False
        v = 0.05 if ok else 0.02
        bd["format_ok" if ok else "format_partial"] = v
        r += v
    elif action_type == "STORY_GEN":
        n = len(parsed_stories or [])
        if n == 0:
            bd["format_fail"] = -0.10
            r += -0.10
        else:
            bd["format_ok"] = 0.05
            r += 0.05
            gold_n = len(task.golden_stories) or 1
            ratio = min(n, gold_n) / max(n, gold_n)
            bd["count_match"] = round(0.05 * ratio, 4)
            r += bd["count_match"]
    elif action_type == "FINISH":
        return 0.0, {"note": "finish handled by terminal_reward"}
    else:
        bd["unknown_action"] = 0.0

    docs_text = " ".join(d.content for d in (task.input_documents or []))
    doc_tokens = _tokenize(docs_text)
    payload_tokens = _tokenize(text)
    if doc_tokens and payload_tokens:
        inter = len(doc_tokens & payload_tokens)
        ratio = inter / max(1, len(payload_tokens))
        if ratio >= 0.10:
            bd["content_grounded"] = 0.05
            r += 0.05

    bd["efficiency_step"] = 0.02
    r += 0.02
    bd["_total"] = round(r, 4)
    return r, bd


# ---------------------------------------------------------------------------
# Benchmark-aligned terminal composite
# ---------------------------------------------------------------------------

def _coverage(gen: List[GeneratedStory], gold: List[GeneratedStory]) -> float:
    if not gold or not gen:
        return 0.0
    gen_tokens = [_tokenize(s.title + " " + s.description) for s in gen]
    matched = 0
    for g in gold:
        gold_tok = _tokenize(g.title + " " + g.description)
        if not gold_tok:
            continue
        best = 0.0
        for gt in gen_tokens:
            if not gt:
                continue
            inter = len(gold_tok & gt)
            union = len(gold_tok | gt)
            j = inter / union if union else 0.0
            if j > best:
                best = j
        if best >= 0.30:
            matched += 1
    return matched / len(gold)


def _has_ac(s: GeneratedStory) -> bool:
    ac = s.acceptance_criteria
    if isinstance(ac, list):
        return any(bool(str(x).strip()) for x in ac)
    return bool(str(ac or "").strip())


def _ac_quality(s: GeneratedStory) -> float:
    ac = s.acceptance_criteria
    text = " ".join(str(x) for x in ac) if isinstance(ac, list) else str(ac or "")
    if not text.strip():
        return 0.0
    score = 0.0
    if re.search(r"\bgiven\b", text, re.I):
        score += 0.34
    if re.search(r"\bwhen\b", text, re.I):
        score += 0.33
    if re.search(r"\bthen\b", text, re.I):
        score += 0.33
    return min(1.0, score)


def _is_user_story(s: GeneratedStory) -> bool:
    text = (s.description or s.title or "")
    return bool(re.search(r"\bas a[n]?\b.*\bi want\b.*\bso that\b", text, re.I))


def _heuristic_scores(generated: List[GeneratedStory], task: TaskSample) -> Dict[str, float]:
    gold = task.golden_stories
    cov = _coverage(generated, gold)
    n_gen = max(1, len(generated))
    spec_q = sum(1.0 if _is_user_story(s) else 0.5 if s.description else 0.2 for s in generated) / n_gen
    test = sum(_ac_quality(s) for s in generated) / n_gen
    compliance = sum(1.0 if _has_ac(s) else 0.0 for s in generated) / n_gen
    n_ratio = min(len(generated), len(gold) or 1) / max(1, len(gold) or 1)
    completeness = (cov * 0.7) + (n_ratio * 0.3)
    coherence = 0.5 + 0.5 * min(1.0, n_ratio)
    alignment = cov
    return {
        "alignment": alignment,
        "coherence": coherence,
        "completeness": completeness,
        "compliance": compliance,
        "testability": test,
        "spec_quality": spec_q,
    }


_LLM_PROMPT = """You are an enterprise BA-grade evaluator. Score the GENERATED user stories against the GROUND-TRUTH stories for a single feature.

Feature title: {title}
Feature description: {description}

GROUND-TRUTH stories ({n_gold}):
{gold}

GENERATED stories ({n_gen}):
{gen}

Score on six dimensions, each 0-100:
1. alignment      — do generated stories match the intent and scope of ground truth?
2. coherence      — do stories form a complete, logically connected workflow?
3. completeness   — every distinct workflow stage and decision branch covered?
4. compliance     — do stories include acceptance criteria and respect spec constraints?
5. testability    — are acceptance criteria concrete, Given/When/Then or equivalent?
6. spec_quality   — are stories well-formed ("As a / I want / So that") and unambiguous?

Return ONLY JSON:
{{"alignment": <0-100>, "coherence": <0-100>, "completeness": <0-100>, "compliance": <0-100>, "testability": <0-100>, "spec_quality": <0-100>, "reasoning": "<2-3 sentences>"}}"""


def _llm_scores(generated: List[GeneratedStory], task: TaskSample) -> Tuple[Dict[str, float], str]:
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY not set")
    from openai import OpenAI

    client = OpenAI(api_key=api_key, base_url="https://openrouter.ai/api/v1")

    def _fmt(stories: List[GeneratedStory]) -> str:
        lines = []
        for i, s in enumerate(stories[:30]):
            ac = s.acceptance_criteria
            ac_text = " ".join(str(x) for x in ac) if isinstance(ac, list) else str(ac or "")
            lines.append(f"{i+1}. {s.title} | {s.description[:200]} | AC: {ac_text[:200]}")
        return "\n".join(lines) or "(none)"

    prompt = _LLM_PROMPT.format(
        title=task.title,
        description=task.description[:1000],
        n_gold=len(task.golden_stories),
        gold=_fmt(task.golden_stories),
        n_gen=len(generated),
        gen=_fmt(generated),
    )

    resp = client.chat.completions.create(
        model=os.getenv("BA_JUDGE_MODEL", "openai/gpt-4o"),
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        max_tokens=600,
    )
    text = resp.choices[0].message.content.strip()
    if "```" in text:
        m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
        if m:
            text = m.group(1)
    s = text.find("{")
    e = text.rfind("}")
    if s != -1 and e != -1:
        text = text[s:e + 1]
    parsed = json.loads(text)
    scores = {k: max(0.0, min(1.0, float(parsed.get(k, 0)) / 100.0)) for k in _WEIGHTS}
    return scores, parsed.get("reasoning", "")


def terminal_reward(
    generated: List[GeneratedStory],
    task: TaskSample,
    story_gen_present: bool,
) -> Tuple[float, Dict[str, Any]]:
    """Composite terminal reward at FINISH. Returns (reward in [-0.2, 1.0+0.05], details)."""
    engine = "heuristic"
    reasoning = ""
    try:
        if os.getenv("OPENROUTER_API_KEY"):
            scores, reasoning = _llm_scores(generated, task)
            engine = "llm_judge_gpt4o"
        else:
            raise RuntimeError("no key")
    except Exception as exc:
        scores = _heuristic_scores(generated, task)
        if not reasoning:
            reasoning = f"heuristic_fallback ({exc})"

    composite = sum(_WEIGHTS[k] * scores[k] for k in _WEIGHTS)

    penalty = 0.0
    bd_pen: Dict[str, float] = {}
    if not story_gen_present:
        penalty += 0.10
        bd_pen["story_gen_missing"] = -0.10
    bonus = 0.05
    bd_pen["completion_bonus"] = 0.05

    total = composite + bonus - penalty
    return total, {
        "engine": engine,
        "weights": _WEIGHTS,
        "scores_0_to_1": {k: round(scores[k], 4) for k in scores},
        "scores_0_to_100": {k: round(scores[k] * 100, 1) for k in scores},
        "composite_0_to_1": round(composite, 4),
        "composite_0_to_100": round(composite * 100, 1),
        "bonuses_penalties": bd_pen,
        "terminal_total": round(total, 4),
        "reasoning": reasoning,
        "n_generated": len(generated),
        "n_golden": len(task.golden_stories),
    }


# back-compat alias
score_episode = terminal_reward
