"""
FILE 4 - Version A baseline RAG pipeline.
Pipeline: retrieve → build prompt → Gemini LLM → answer

Exports: answer_A(question) -> dict
  {answer, contexts, latency_s, prompt_tokens, completion_tokens}

Requires: GEMINI_API_KEY environment variable (key from https://aistudio.google.com/apikey)
Packages: google-genai
  pip install google-genai

NOTE: This is a research artifact for measuring hallucination — NOT a medical-advice product.
"""
import os
import time

from google import genai
from google.genai import types

from retriever import retrieve

# ── Config ────────────────────────────────────────────────────────────────────
MODEL      = "gemini-2.5-flash"   # Updated: gemini-2.0-flash deprecated July 2026
K          = 8                    # chunks to retrieve per question
_BASE_SLEEP = 4                   # seconds initial backoff for rate-limit retries; doubles up to 60 s

# Retry ceiling for rate-limit backoff. Without this, a sustained outage or
# persistent rate-limit leaves _groq_call retrying forever in a `while True`
# loop — which, in app.py, means the ThreadPoolExecutor thread never finishes,
# so `shutdown(wait=True)` blocks past the UI's own 90s timeout and the
# request hangs indefinitely instead of showing an error. In evaluate.py, the
# same thing can stall an entire batch run on one bad question. Backoff
# sequence with these defaults: 4,8,16,32,60,60 s ≈ 180s of sleep across
# 6 attempts before giving up — generous headroom given evaluate.py already
# throttles with JUDGE_DELAY/QUESTION_PAUSE, so real (clearing) rate limits
# are unaffected; only the pathological "never clears" case is now bounded.
_MAX_RETRIES = 6

# ── Gemini API setup ──────────────────────────────────────────────────────────
_GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
if not _GEMINI_KEY:
    raise EnvironmentError(
        "GEMINI_API_KEY is not set.\n"
        "Get a key at https://aistudio.google.com/apikey and set it:\n"
        "  [System.Environment]::SetEnvironmentVariable('GEMINI_API_KEY', 'your-key', 'User')"
    )
_client = genai.Client(api_key=_GEMINI_KEY)
print(f"[rag_baseline] Gemini API key loaded. Model: {MODEL}")


# ── Gemini LLM call with rate-limit retry ────────────────────────────────────

def _groq_call(messages: list[dict], thinking_budget: int | None = None) -> dict:
    """
    Call Gemini LLM with exponential-backoff retry on rate-limit (429) errors.
    Function name kept as _groq_call for backward compatibility with rag_verify.py and evaluate.py.

    Gemini gemini-2.5-flash paid tier: very high RPM/TPM — minimal rate-limit risk.

    Args:
        messages: list of {role, content} dicts — system message first, then user
        thinking_budget: optional int passed to Gemini's ThinkingConfig. Gemini
            2.5-flash does hidden "thinking" reasoning by default before producing
            the visible answer, which adds latency without helping a task like
            this one (format-constrained extraction from provided context — no
            open-ended reasoning needed). Passing 0 disables it entirely for a
            faster response. Default None leaves Gemini's default thinking
            behavior untouched, so every existing caller (evaluate.py,
            rag_verify.py's direct _groq_call use, this module's own smoke test)
            is 100% unaffected unless it explicitly opts in — only app.py sets
            this, and only for the interactive demo, never for evaluate.py.

    Returns:
        {content, latency_s, prompt_tokens, completion_tokens}
    """
    # Extract system and user parts from the standard message list
    system_msg = next((m["content"] for m in messages if m["role"] == "system"), None)
    user_msg   = next((m["content"] for m in messages if m["role"] == "user"), "")

    config_kwargs = dict(
        system_instruction=system_msg,
        temperature=0.0,        # deterministic — ensures reproducible eval results
        max_output_tokens=8192, # 8192 leaves ample room after Gemini 2.5-flash thinking tokens
    )
    if thinking_budget is not None:
        config_kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=thinking_budget)
    config = types.GenerateContentConfig(**config_kwargs)

    sleep = _BASE_SLEEP
    attempt = 0
    while True:
        try:
            t0 = time.perf_counter()
            response = _client.models.generate_content(
                model=MODEL,
                contents=user_msg,
                config=config,
            )
            latency = time.perf_counter() - t0
            return {
                "content":           response.text,
                "latency_s":         latency,
                "prompt_tokens":     response.usage_metadata.prompt_token_count,
                "completion_tokens": response.usage_metadata.candidates_token_count,
            }
        except Exception as exc:
            err_str = str(exc)
            # Rate-limit / quota exceeded, OR a transient server-side overload
            # (503 UNAVAILABLE — Gemini's "This model is currently experiencing
            # high demand" response) → back off and retry the same way. Both
            # are momentary conditions on Google's end, not a problem with the
            # request itself, and both clear on their own within seconds.
            # Without this, a 503 immediately surfaced as a raw error to the
            # app's Analyze button — this only widens what counts as
            # "transient", it does not change the prompt, the model, or the
            # retry/backoff schedule itself, so it's safe for evaluate.py too.
            is_transient = (
                "429" in err_str
                or "503" in err_str
                or "RESOURCE_EXHAUSTED" in err_str.upper()
                or "UNAVAILABLE" in err_str.upper()
                or "quota" in err_str.lower()
                or "exhausted" in err_str.lower()
                or "rate" in err_str.lower()
                or "overloaded" in err_str.lower()
                or "high demand" in err_str.lower()
            )
            if is_transient:
                attempt += 1
                if attempt > _MAX_RETRIES:
                    raise RuntimeError(
                        f"Gemini stayed rate-limited/unavailable after {attempt - 1} retries "
                        f"— giving up. Last error: {err_str[:300]}"
                    ) from exc
                print(f"  [gemini-retry] attempt {attempt}/{_MAX_RETRIES} — "
                      f"sleeping {sleep}s — error: {err_str[:300]}")
                time.sleep(sleep)
                sleep = min(sleep * 2, 60)
                continue
            # Unexpected (non-transient) error — re-raise immediately
            raise


# ── Prompt builder ────────────────────────────────────────────────────────────

def build_prompt_A(question: str, contexts: list[dict]) -> list[dict]:
    """Format retrieved chunks + question into a chat message list."""
    context_text = "\n\n".join(
        f"[{i + 1}] Drug: {c['drug']} | Section: {c['section']}\n{c['text']}"
        for i, c in enumerate(contexts)
    )
    system = (
        "You are a clinical pharmacist assistant. "
        "Answer ONLY from the provided context. "
        "If the answer is not in the context, say 'not in the provided information.' "
        "Do NOT add information from general knowledge or training data.\n\n"
        "FORMAT RULES — follow exactly:\n"
        "1. Use '- ' (dash + space) for ALL bullet points. NEVER use '+', '*', '•', numbers.\n"
        "2. Use a short label ending with ':' on its own line for section sub-headings "
        "(e.g. 'Adverse Reactions:', 'Warnings:', 'Dosage:').\n"
        "3. Do NOT use markdown bold (**text**) or markdown headers (## text). "
        "Plain text only.\n"
        "4. Keep each bullet to 10 words or fewer.\n"
        "5. Do NOT repeat the question. Start your answer directly.\n"
        "6. If comparing multiple drugs, write each drug name followed by ':' as a "
        "section header, then list its details underneath with '- ' bullets."
    )
    user = (
        f"CONTEXT:\n{context_text}\n\n"
        f"QUESTION: {question}"
    )
    return [
        {"role": "system", "content": system},
        {"role": "user",   "content": user},
    ]


# ── Public API ────────────────────────────────────────────────────────────────

def answer_A(question: str, thinking_budget: int | None = None) -> dict:
    """
    Version A baseline: retrieve → generate answer.

    Parameters
    ----------
    question : str
    thinking_budget : int, optional
        Forwarded to _groq_call — see its docstring. Default None preserves
        exact original behavior for every existing caller (evaluate.py, this
        module's own smoke test); only app.py passes a value.

    Returns
    -------
    dict with keys:
        answer           : str  — generated answer
        contexts         : list — retrieved chunk dicts (with score)
        latency_s        : float
        prompt_tokens    : int
        completion_tokens: int
    """
    contexts = retrieve(question, k=K)
    messages = build_prompt_A(question, contexts)
    result = _groq_call(messages, thinking_budget=thinking_budget)
    return {
        "answer":            result["content"],
        "contexts":          contexts,
        "latency_s":         result["latency_s"],
        "prompt_tokens":     result["prompt_tokens"],
        "completion_tokens": result["completion_tokens"],
    }


# ── Smoke-test ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    q = "What are the contraindications for atorvastatin?"
    print(f"Question: {q}\n")
    out = answer_A(q)
    print(f"Answer:\n{out['answer']}\n")
    print(f"Latency : {out['latency_s']:.2f} s")
    print(f"Tokens  : prompt={out['prompt_tokens']}  completion={out['completion_tokens']}")
    print("\nFILE 4 complete ✓")
