"""
Groundlens — remote MCP server (Gradio on Hugging Face Spaces).

A deterministic first-stage grounding check (SGI / DGI) exposed as MCP tools over
HTTPS, so it can be added as a custom connector in claude.ai, Claude Desktop,
Cowork, Cursor, or any MCP client — no install, no model in the scoring path.

Scope, and it matters: this checks whether an answer was DRAWN FROM ITS SOURCE.
It does not check whether the answer is TRUE. A plausible wrong fact stated in the
right frame (right topic, right terminology, one wrong number) passes this check
by design. That is a characterized blind spot, not a bug, and every check says so
in its own output. Escalate those cases to an entailment model (NLI), a source
lookup, or a judge.

Same scoring code as `pip install groundlens` and `uvx groundlens-mcp`.
Every score is deterministic: same inputs -> same score, every time.

Tools:
  - groundlens_check : auto-selects SGI (context given) or DGI (no context)
  - groundlens_sgi   : context grounding for RAG (did the answer use the source?)
  - groundlens_dgi   : context-free grounding for chat (question + answer only)

The MCP endpoint is served at:  <space-url>/gradio_api/mcp/sse
The human demo UI is served at:  <space-url>
"""

from __future__ import annotations

import gradio as gr

# ─────────────────────────────────────────────────────────────────────────────
# Lazy model loading — import groundlens only on first tool call so the Space
# boots fast and MCP tool enumeration is instant. First real call downloads the
# ~90 MB all-MiniLM-L6-v2 embedding model (cached afterwards).
# ─────────────────────────────────────────────────────────────────────────────
_loaded = False


def _ensure_loaded() -> None:
    global _loaded
    if _loaded:
        return
    from groundlens import compute_dgi  # noqa: F401 — triggers model download
    compute_dgi(question="warmup", response="warmup")  # warm the encoder
    _loaded = True


def _format(result) -> str:
    """Render an SGI/DGI result as the canonical CHECK.

    All wording comes from ``groundlens.check`` — the single source of truth
    shared with the library, the docs, and the stdio MCP — so the phrasing is
    identical everywhere. ``render()`` includes the second-stage handoff line,
    which is what stops a passing check from silently green-lighting an
    in-register factual substitution. Requires groundlens >= 2026.7.13.
    """
    from groundlens import check

    v = check(result)
    return f"{v.render()}\n[{v.detail}]"


# ─────────────────────────────────────────────────────────────────────────────
# Tools (function name -> MCP tool name; docstring -> tool + param descriptions)
# ─────────────────────────────────────────────────────────────────────────────

def groundlens_check(question: str, response: str, context: str = "") -> str:
    """Check whether an LLM response was drawn from its source (grounding, not truth).

    The main tool. Automatically selects the right method: if context is provided
    it uses SGI (did the response actually engage the source material?); if
    context is empty it uses DGI (did the answer move away from the question the
    way answers written from a source do?). Deterministic: same inputs always
    produce the same score. No model in the scoring path.

    IMPORTANT — read before you act on the result. A pass means the answer
    ENGAGED ITS SOURCE. It does not mean the facts are correct. A plausible wrong
    fact stated in the right frame (right topic, right terminology, one wrong
    number or date) will pass this check. This is a known, measured blind spot.
    Do not report a passing check to the user as "not hallucinated" or "verified".
    Anything that matters must be escalated to a second stage: an entailment model
    (NLI), a lookup against the source, or a judge.

    Args:
        question: The question that was asked to the LLM.
        response: The LLM's answer to check for grounding.
        context: Optional source material the LLM was given (a document, RAG
            chunks, or any reference text). Leave empty to use DGI.

    Returns:
        A plain-language CHECK (for SGI: Supported / Partly supported / Not
        supported by the document; for DGI: Looks grounded / Partly grounded /
        Not grounded), the score, the raw components, and a handoff line naming
        what the check cannot settle.
    """
    if not question or not question.strip() or not response or not response.strip():
        return "ERROR: both 'question' and 'response' are required."
    _ensure_loaded()
    from groundlens import compute_sgi, compute_dgi

    if context and context.strip():
        return _format(
            compute_sgi(question=question, context=context, response=response)
        )
    return _format(compute_dgi(question=question, response=response))


def groundlens_sgi(question: str, context: str, response: str) -> str:
    """Check whether an LLM response engaged a source document (SGI).

    Use this for RAG verification: did the model actually use the retrieved
    documents, or did it stay anchored to the question? The score is a ratio,
    dist(response, question) / dist(response, context): a high ratio means the
    response moved toward the context; a low ratio means it ignored the context.
    Deterministic: same inputs always produce the same score.

    IMPORTANT: this measures PROVENANCE, not truth. An answer that quotes the
    source's vocabulary and structure but changes one figure will pass. Escalate
    fact-level verification to an entailment model or a judge.

    Args:
        question: The question asked to the LLM.
        context: The source document or retrieved chunks the LLM was given.
        response: The LLM's answer to check.

    Returns:
        A plain-language CHECK (Supported / Partly supported / Not supported by
        the document), the SGI score, the two distances, and the handoff line.
    """
    if not (question and context and response) or not (
        question.strip() and context.strip() and response.strip()
    ):
        return "ERROR: 'question', 'context', and 'response' are all required."
    _ensure_loaded()
    from groundlens import compute_sgi

    return _format(
        compute_sgi(question=question, context=context, response=response)
    )


def groundlens_dgi(question: str, response: str) -> str:
    """Coarse context-free grounding signal, for when no source is available (DGI).

    For open chat or general Q&A where you only have a question and an answer.
    Compares the question-to-answer displacement against the direction typical of
    answers written from a source. Deterministic: same inputs, same score.

    IMPORTANT: this is the weakest signal in the toolkit and it has a measured
    ceiling. With authorship held constant it reaches AUROC 0.606, and the
    ceiling of the whole embedding-similarity class is about 0.68. It is a triage
    signal, not a detector. Prefer groundlens_sgi whenever you have the source.

    Args:
        question: The question asked to the LLM.
        response: The LLM's answer to check.

    Returns:
        A plain-language CHECK (Looks grounded / Partly grounded / Not grounded),
        the DGI score, the displacement magnitude, and the handoff line.
    """
    if not (question and response) or not (question.strip() and response.strip()):
        return "ERROR: both 'question' and 'response' are required."
    _ensure_loaded()
    from groundlens import compute_dgi

    return _format(compute_dgi(question=question, response=response))


# ─────────────────────────────────────────────────────────────────────────────
# UI (doubles as a live demo) + MCP server
# ─────────────────────────────────────────────────────────────────────────────

_SCOPE = (
    "Checks whether an answer was **drawn from its source**, not whether it is true. "
    "A plausible wrong fact in the right frame passes this check by design: that case is "
    "escalated, not answered. Deterministic, milliseconds, no model in the scoring path."
)

check_ui = gr.Interface(
    fn=groundlens_check,
    inputs=[
        gr.Textbox(label="Question", lines=2),
        gr.Textbox(label="Response (the LLM answer to check)", lines=4),
        gr.Textbox(label="Context (optional — leave empty for DGI)", lines=6),
    ],
    outputs=gr.Textbox(label="Check", lines=10),
    title="groundlens_check",
    description="Auto: SGI when context is provided, DGI when it is not. " + _SCOPE,
    api_name="groundlens_check",
)

sgi_ui = gr.Interface(
    fn=groundlens_sgi,
    inputs=[
        gr.Textbox(label="Question", lines=2),
        gr.Textbox(label="Context (source / retrieved chunks)", lines=6),
        gr.Textbox(label="Response", lines=4),
    ],
    outputs=gr.Textbox(label="Check (SGI)", lines=10),
    title="groundlens_sgi",
    description="Context grounding for RAG — did the answer use the source? " + _SCOPE,
    api_name="groundlens_sgi",
)

dgi_ui = gr.Interface(
    fn=groundlens_dgi,
    inputs=[
        gr.Textbox(label="Question", lines=2),
        gr.Textbox(label="Response", lines=4),
    ],
    outputs=gr.Textbox(label="Check (DGI)", lines=10),
    title="groundlens_dgi",
    description=(
        "Context-free grounding for chat — question + answer only. The weakest signal "
        "here, with a measured ceiling (AUROC ~0.68 for the whole class). Prefer SGI "
        "whenever you have the source."
    ),
    api_name="groundlens_dgi",
)

demo = gr.TabbedInterface(
    [check_ui, sgi_ui, dgi_ui],
    ["Check", "SGI (RAG)", "DGI (chat)"],
    title="Groundlens — deterministic grounding check for LLM answers (MCP)",
)

if __name__ == "__main__":
    import os
    _fav = "favicon.png" if os.path.exists("favicon.png") else None
    demo.launch(mcp_server=True, favicon_path=_fav)
