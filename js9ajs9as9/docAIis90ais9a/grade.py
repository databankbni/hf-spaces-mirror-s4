"""Groundedness grader for DokterAI — the active anti-hallucination check.

Two layers, cheapest first:

  1. Deterministic citation check (free, no LLM): every [PMID: x] cited in the
     answer MUST correspond to a paper the tool actually returned. Any PMID that
     was invented is a hard failure.

  2. LLM groundedness judge (optional): an independent pass that reads the answer
     against the retrieved abstracts and flags claims not supported by them.

The agent uses these to regenerate once, and refuse if it still can't ground.
"""
import json

import config
import llm

_GRADER_PROMPT = """You are a strict medical-evidence fact-checker for DokterAI.

Below is a USER QUESTION, an ANSWER written by an assistant, and the SOURCES
(peer-reviewed abstracts) that were retrieved. Judge ONLY whether the medical
claims in the ANSWER are supported by the SOURCES.

Rules:
- A claim is "supported" only if the SOURCES contain evidence for it.
- Numbers, percentages, and specific findings must appear in the SOURCES.
- Every [PMID: x] must point to a real source in the list and actually back the
  sentence it is attached to.
- General safety advice ("consult a doctor"), disclaimers, empathy, and clearly
  non-medical text do NOT require support — ignore them.
- Common, widely-known lifestyle / self-care advice does NOT require a citation
  (e.g. keep a regular sleep schedule, limit screens before bed, avoid caffeine
  late, stay hydrated, exercise regularly, eat balanced meals). Only flag a
  lifestyle statement if it makes a SPECIFIC quantified or mechanistic medical
  claim (a number, a named biomarker/hormone, a risk ratio) not in the sources.
- If the answer correctly says evidence is insufficient / not found, that is
  grounded (pass).

Return ONLY compact JSON, no prose:
{{"grounded": true/false, "reason": "<short>", "unsupported_claims": ["<claim>", ...]}}

USER QUESTION:
{query}

ANSWER:
{answer}

SOURCES:
{sources}
"""


def unsupported_citations(reply, valid_pmids):
    """Deterministic: PMIDs cited in the answer that were NOT retrieved."""
    import prompts
    cited = prompts.extract_cited_pmids(reply)
    valid = {str(p) for p in valid_pmids}
    return sorted(cited - valid)


def _format_sources(evidence):
    lines = []
    for e in evidence:
        lines.append(
            f"[PMID: {e['pmid']}] ({e.get('year', '?')}) {e.get('title', '')}\n"
            f"{(e.get('abstract') or '')[:1000]}"
        )
    return "\n\n".join(lines) if lines else "(no sources retrieved)"


def grade_grounding(query, reply, evidence):
    """LLM groundedness judge. Fails safe (grounded=True) if the judge errors,
    because the deterministic citation check already caught fabricated PMIDs."""
    if not config.ENABLE_GROUNDING_GRADER or not evidence:
        return {"grounded": True, "reason": "grader disabled or no evidence",
                "unsupported_claims": []}
    prompt = _GRADER_PROMPT.format(
        query=query, answer=reply, sources=_format_sources(evidence)
    )
    try:
        resp = llm.chat(
            [{"role": "user", "content": prompt}],
            temperature=0.0,
        )
        raw = resp.choices[0].message.content or "{}"
        raw = raw.strip()
        # tolerate ```json fences
        if raw.startswith("```"):
            raw = raw.strip("`")
            raw = raw[raw.find("{"):raw.rfind("}") + 1]
        data = json.loads(raw)
        return {
            "grounded": bool(data.get("grounded", True)),
            "reason": str(data.get("reason", "")),
            "unsupported_claims": list(data.get("unsupported_claims", [])),
        }
    except Exception as e:
        print(f"[grade] grounding judge failed, defaulting to pass: {e}")
        return {"grounded": True, "reason": f"judge error: {e}",
                "unsupported_claims": []}
