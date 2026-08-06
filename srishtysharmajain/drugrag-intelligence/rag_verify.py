"""
FILE 5 - Version B verify-then-answer RAG pipeline.
Pipeline: retrieve → draft answer → fact-checker LLM → corrected final answer

Exports: answer_B(question) -> dict
  {answer, draft_answer, contexts, latency_s, prompt_tokens, completion_tokens}
  (latency and tokens are SUMMED across both LLM calls)

Requires: GEMINI_API_KEY environment variable
Packages: google-genai
  pip install google-genai

NOTE: This is a research artifact for measuring hallucination — NOT a medical-advice product.
"""
from retriever import retrieve
from rag_baseline import _groq_call, build_prompt_A, K

# ── Verifier prompt (fixed — do not alter wording) ────────────────────────────
_VERIFIER_SYSTEM = (
    "You are a fact-checker. Below is a DRAFT answer and the SOURCE TEXT it must be "
    "based on. Keep only claims directly supported by the SOURCE. Correct or delete "
    "unsupported claims. If a claim isn't in the SOURCE, say "
    "'not in the provided information.' Return only the corrected answer.\n\n"
    "PRESERVE the original format exactly: use '- ' for bullets, plain section "
    "headers ending with ':', no markdown bold (**), no '+'or '*' bullets."
)


def _build_verifier_messages(draft: str, contexts: list[dict]) -> list[dict]:
    """Compose the second LLM call: draft + source → corrected answer."""
    source_text = "\n\n".join(
        f"[{i + 1}] Drug: {c['drug']} | Section: {c['section']}\n{c['text']}"
        for i, c in enumerate(contexts)
    )
    user = (
        f"SOURCE TEXT:\n{source_text}\n\n"
        f"DRAFT ANSWER:\n{draft}\n\n"
        f"Return only the corrected answer."
    )
    return [
        {"role": "system", "content": _VERIFIER_SYSTEM},
        {"role": "user",   "content": user},
    ]


# ── Public API ────────────────────────────────────────────────────────────────

def answer_B(question: str, thinking_budget: int | None = None) -> dict:
    """
    Version B verify-then-answer: retrieve → draft → verify → final answer.

    Both LLM calls use the same Gemini model + retry logic from rag_baseline.
    Latency and token counts are summed across both calls.

    Parameters
    ----------
    question : str
    thinking_budget : int, optional
        Forwarded to both _groq_call invocations (draft + verify) — see
        rag_baseline._groq_call's docstring. Default None preserves exact
        original behavior for every existing caller (evaluate.py, this
        module's own smoke test); only app.py passes a value.

    Returns
    -------
    dict with keys:
        answer           : str  — verified, corrected final answer
        draft_answer     : str  — raw draft before verification
        contexts         : list — retrieved chunk dicts (with score)
        latency_s        : float  (call 1 + call 2)
        prompt_tokens    : int    (call 1 + call 2)
        completion_tokens: int    (call 1 + call 2)
    """
    # Step 1: Retrieve
    contexts = retrieve(question, k=K)

    # Step 2: Draft — identical prompt to Version A
    draft_messages = build_prompt_A(question, contexts)
    draft_result = _groq_call(draft_messages, thinking_budget=thinking_budget)
    draft_answer = draft_result["content"]

    # Step 3: Verify & correct
    verify_messages = _build_verifier_messages(draft_answer, contexts)
    verify_result = _groq_call(verify_messages, thinking_budget=thinking_budget)

    return {
        "answer":            verify_result["content"],
        "draft_answer":      draft_answer,
        "contexts":          contexts,
        # Sum across both calls
        "latency_s":         draft_result["latency_s"]         + verify_result["latency_s"],
        "prompt_tokens":     draft_result["prompt_tokens"]      + verify_result["prompt_tokens"],
        "completion_tokens": draft_result["completion_tokens"]  + verify_result["completion_tokens"],
    }


# ── Smoke-test ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    # Test 1: Question with a known answer in context
    q1 = "What are the contraindications for atorvastatin?"
    print(f"Question: {q1}\n")
    out1 = answer_B(q1)
    print(f"Draft  :\n{out1['draft_answer']}\n")
    print(f"Verified:\n{out1['answer']}\n")
    print(f"Latency : {out1['latency_s']:.2f} s  (both calls)")
    print(f"Tokens  : prompt={out1['prompt_tokens']}  completion={out1['completion_tokens']}  (both calls)")

    # Test 2: Question NOT answerable from FDA label context — B should say
    #         "not in the provided information"
    print("\n" + "─" * 60)
    q2 = "What is the retail price of atorvastatin at CVS pharmacy?"
    print(f"\nQuestion (not in context): {q2}\n")
    out2 = answer_B(q2)
    print(f"Verified answer:\n{out2['answer']}\n")
    assert "not in the provided information" in out2["answer"].lower(), (
        "Expected verifier to insert 'not in the provided information' for out-of-context query"
    )
    print("✓ Verifier correctly flagged out-of-context answer.")

    # Confirm B costs more than A for the same question
    from rag_baseline import answer_A
    out_A = answer_A(q1)
    assert out1["latency_s"] > out_A["latency_s"] or out1["prompt_tokens"] > out_A["prompt_tokens"], (
        "Expected B to use more tokens/latency than A (two LLM calls)"
    )
    print("✓ Version B uses more tokens/latency than A (two calls).")
    print("\nFILE 5 complete ✓")
