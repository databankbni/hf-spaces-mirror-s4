"""Orkhon family chat Space — every live model behind one ChatInterface.

A single gradio.ChatInterface with a model selector. Each family member is
loaded on first use (lru_cache) via ``orkhon.export.to_hf.load_exported_model``
from its HF repo. Chat members (``chat_cli.reply``) hold a real conversation;
base members continue the prompt (they "finish the thought").

API contract for orkhon.umutkorkmaz.net's /api/chat proxy:
    respond(message: str, history: list, member_key: str) -> assistant text
The site calls  predict("respond", [message, history, member_key]).

Local test (loads the already-exported folders, no HF download):
    ORKHON_FAMILY_LOCAL_ROOT=exports/huggingface \
      uv run --extra demo python spaces/orkhon-demo/app.py
"""

from __future__ import annotations

import logging
import os
import re
from functools import lru_cache
from pathlib import Path

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("orkhon.space")

HF_OWNER = os.environ.get("ORKHON_HF_OWNER", "korkmazumut")
LOCAL_ROOT = os.environ.get("ORKHON_FAMILY_LOCAL_ROOT")  # point at exports/huggingface to test locally
DEVICE = os.environ.get("ORKHON_DEVICE", "cpu")

# Family registry. Normal public members are chat assistants; exact Kokturk
# transliteration and simple arithmetic are routed deterministically before the
# model is loaded.
FAMILY = {
    "tangri": {
        "repo": f"{HF_OWNER}/orkhon-tangri",
        "local": "orkhon-tangri",
        "interface": "chat",
        "note": "100M unified EN/TR/Kokturk assistant.",
    },
    "bunghu": {
        "repo": f"{HF_OWNER}/orkhon-bunghu",
        "local": "orkhon-bunghu",
        "interface": "chat",
        "note": "57M unified assistant from the bilingual branch.",
    },
    "tegin": {
        "repo": f"{HF_OWNER}/orkhon-tegin",
        "local": "orkhon-tegin",
        "interface": "chat",
        "note": "22M unified assistant from the former story-instruct branch.",
    },
    "tonyuk": {
        "repo": f"{HF_OWNER}/orkhon-tonyuk",
        "local": "orkhon-tonyuk",
        "interface": "chat",
        "note": "22M unified assistant from the story base.",
    },
    "istem": {
        "repo": f"{HF_OWNER}/orkhon-istem",
        "local": "orkhon-istem",
        "interface": "chat",
        "note": "51M unified assistant from the FineWeb-Edu base.",
    },
    "bumin-mini": {
        "repo": f"{HF_OWNER}/orkhon-bumin-mini",
        "local": "orkhon-bumin-mini",
        "interface": "chat",
        "note": "4M compact unified assistant smoke model.",
    },
    "kashgar": {
        "repo": f"{HF_OWNER}/orkhon-kashgar",
        "local": "orkhon-kashgar",
        "interface": "chat",
        "note": "Imported/open-base assistant slot once weights are archived.",
    },
}

DEFAULT_MEMBER = "tangri"


# Compact scholarly Latin values for the Orkhon demo path. Prefer the package
# helper when available; this local map keeps Lab correct even if the Space pin
# is still installing.
_SCHOLARLY = {
    "A": "a", "AE": "ä", "I": "i", "E": "e", "O": "o", "OE": "ö",
    "AB": "b", "AEB": "b", "AG": "ɣ", "AEG": "g", "AD": "d", "AED": "d",
    "EZ": "z", "AY": "y", "AEY": "y", "AEK": "k", "OEK": "k", "AL": "l",
    "AEL": "l", "ELT": "lt", "EM": "m", "AN": "n", "AEN": "n", "ENT": "nt",
    "ENC": "nč", "ENY": "ñ", "ANG": "ŋ", "ENG": "ŋ", "AENG": "ŋ", "EP": "p",
    "OP": "p", "IC": "č", "EC": "č", "AQ": "q", "IQ": "q", "OQ": "q",
    "AR": "r", "AER": "r", "AS": "s", "AES": "s", "ASH": "š", "ESH": "š",
    "AT": "t", "AET": "t", "OT": "t", "BASH": "baš",
}


def _scholarly_rune_to_latin(text: str) -> str:
    import unicodedata

    out = []
    for ch in text:
        try:
            name = unicodedata.name(ch)
        except ValueError:
            out.append(ch)
            continue
        if not name.startswith("OLD TURKIC LETTER "):
            out.append(ch)
            continue
        rest = name[len("OLD TURKIC LETTER "):]
        parts = rest.split(" ", 1)
        inv = parts[1] if len(parts) == 2 else parts[0]
        out.append(_SCHOLARLY.get(inv, inv.lower()))
    return "".join(out)


def _local_rune_reply(message: str) -> str | None:
    from orkhon.data.old_turkic import OLD_TURKIC_RANGE

    text = (message or "").strip()
    if not text:
        return None
    runes = "".join(
        ch if OLD_TURKIC_RANGE[0] <= ord(ch) <= OLD_TURKIC_RANGE[1] else " "
        for ch in text
    )
    runes = " ".join(runes.split())
    if not runes:
        return None
    lower = text.lower()
    latin = _scholarly_rune_to_latin(runes)
    wants_explain = any(
        s in lower
        for s in (
            "explain",
            "token",
            "modern turkish",
            "anlat",
            "acikla",
            "açıkla",
            "translate",
            "çeviri",
            "ceviri",
            "tercüme",
            "tercume",
        )
    )
    wants_tool = wants_explain or any(
        s in lower
        for s in (
            "transliterat",
            "latin",
            "rune",
            "old turkic",
            "gokturk",
            "göktürk",
            "kokturk",
            "harflerine",
            "cevir",
            "çevir",
            "oku",
        )
    ) or all((ch.isspace() or (OLD_TURKIC_RANGE[0] <= ord(ch) <= OLD_TURKIC_RANGE[1])) for ch in text)
    if not wants_tool:
        return None
    if not wants_explain:
        return latin
    rows = []
    import unicodedata
    for ch in runes:
        if ch.isspace():
            continue
        try:
            name = unicodedata.name(ch)
        except ValueError:
            continue
        if not name.startswith("OLD TURKIC LETTER "):
            continue
        rest = name[len("OLD TURKIC LETTER "):]
        parts = rest.split(" ", 1)
        inv = parts[1] if len(parts) == 2 else parts[0]
        rows.append(f"- {ch}: inventory={inv} → latin={_SCHOLARLY.get(inv, inv.lower())}")
    return (
        f"Latin transliteration: {latin}\n"
        "Sign/token table:\n"
        + "\n".join(rows)
        + "\nModern Turkish note: this is sign transliteration, not a full inscription "
        "translation. Without sourced reading I will not invent meanings. "
        "Common lexical matches when they appear: tŋri ≈ Tanrı/Gök; bilge/bilga ≈ bilge."
    )



_ADD_RE = re.compile(
    r"(?:what\s+is\s+)?(?P<a>\d{1,4})\s*\+\s*(?P<b>\d{1,4})(?:\s*(?:\?|kactir|kaçtır))?",
    re.IGNORECASE,
)


def _deterministic_reply(message: str) -> str | None:
    try:
        from orkhon.assistant import deterministic_reply

        out = deterministic_reply(message)
        if out is not None:
            return out
    except Exception:
        pass

    local = _local_rune_reply(message)
    if local is not None:
        return local

    text = (message or "").strip()
    lower = text.lower()
    match = _ADD_RE.search(text)
    if match:
        a = int(match.group("a"))
        b = int(match.group("b"))
        if "kactir" in lower or "kaçtır" in lower:
            return f"Cevap {a + b}."
        return f"The answer is {a + b}."
    return None


def _model_path(member_key: str) -> str:
    member = FAMILY[member_key]
    if LOCAL_ROOT:
        candidate = Path(LOCAL_ROOT) / member["local"]
        if candidate.exists():
            return str(candidate)
    from huggingface_hub import snapshot_download

    return snapshot_download(member["repo"])


@lru_cache(maxsize=8)
def _load(member_key: str):
    """Load + cache (model, tokenizer) for a family member."""
    from orkhon.export.to_hf import load_exported_model
    from orkhon.tokenizer import load_tokenizer

    path = _model_path(member_key)
    model, _cfg = load_exported_model(path, device=DEVICE)
    model.eval()
    tokenizer = load_tokenizer(path)
    log.info("loaded %s from %s", member_key, path)
    return model, tokenizer


def _history_to_msgs(history) -> list[dict[str, str]]:
    """Normalize gradio history (dict or tuple form) into chat messages."""
    msgs: list[dict[str, str]] = []
    for h in history or []:
        if isinstance(h, dict):
            role = h.get("role") or "user"
            content = h.get("content") or ""
            if content:
                msgs.append({"role": role, "content": content})
        elif isinstance(h, (list, tuple)) and len(h) == 2:
            user, assistant = h[0], h[1]
            if user:
                msgs.append({"role": "user", "content": str(user)})
            if assistant:
                msgs.append({"role": "assistant", "content": str(assistant)})
    return msgs


def _complete(member_key: str, prompt: str) -> str:
    from orkhon.model.generation import generate

    model, tok = _load(member_key)
    ids = [tok.special.eos] + tok.encode(prompt)
    # Decoding for a small high-perplexity base model: moderate temperature
    # (low temp locks a weak model onto wrong tokens / repetition death-spiral),
    # top_k 40 (diffuse small-model distributions need hard truncation, not pure
    # top-p), and repetition_penalty to kill the degenerate loops seen in the
    # training samples. This is the research-aligned band (Chip Huyen / arXiv
    # 2509.23234); it CANNOT make a 57M/ppl-47 model factual — that ceiling is
    # the model, not the sampler.
    new_ids = generate(
        model,
        ids,
        max_new_tokens=160,
        temperature=0.2,
        top_k=40,
        repetition_penalty=1.3,
        eos_ids=(tok.special.eos,),
        device=DEVICE,
    )
    return prompt + tok.decode(new_ids, skip_special=True)


def _chat(
    member_key: str,
    message: str,
    history,
    *,
    apply_quality_gate: bool = True,
    max_new_tokens: int = 96,
    temperature: float = 0.2,
) -> str:
    from orkhon.serve.chat_cli import reply

    model, tok = _load(member_key)
    msgs = _history_to_msgs(history)
    msgs.append({"role": "user", "content": message})
    return reply(
        msgs,
        model,
        tok,
        max_new_tokens=max_new_tokens,
        temperature=temperature,
        top_k=40,
        repetition_penalty=1.3,
        device=DEVICE,
        apply_quality_gate=apply_quality_gate,
    )


def _quality_gate_helpers():
    """Prefer package helpers; fall back to deterministic/local honesty if older pin."""
    try:
        from orkhon.assistant import (
            fallback_reply,
            safe_assistant_reply,
            should_use_raw_model,
        )

        return safe_assistant_reply, should_use_raw_model, fallback_reply
    except Exception:
        log.exception("quality-gate helpers unavailable; using local fallbacks")

        def should_use_raw_model(message: str) -> bool:
            # Without package helpers, only attempt raw model for short open prompts.
            text = (message or "").strip()
            if not text:
                return False
            if _deterministic_reply(text) is not None:
                return False
            return len(text.split()) <= 24

        def fallback_reply(message: str) -> str:
            lower = (message or "").lower()
            turkish = any(m in lower for m in (" nedir", "nasıl", "nasil", "kimsin", "merhaba", "selam")) or any(
                ch in (message or "") for ch in "çğıöşüÇĞİÖŞÜ"
            )
            if turkish:
                return (
                    "Bu isteğe güvenilir bir uzman yanıtı üretemedim; bozuk model çıktısı "
                    "göstermek yerine sınırımı söyleyeyim. Türkçe/İngilizce kısa açıklama, "
                    "özet, basit hesaplama, Orkhon nedir sorusu ve Göktürk/Eski Türkçe "
                    "runelerinin Latin transliterasyonu konularında yardımcı olabilirim."
                )
            return (
                "I could not produce a reliable specialist answer for that request, so I am "
                "not showing the raw model output. I can help with English/Turkish "
                "explanations, summaries, simple arithmetic, Orkhon product questions, and "
                "exact Old Turkic/Kokturk rune-to-Latin transliteration."
            )

        def safe_assistant_reply(message: str, model_reply: str | None = None) -> str:
            routed = _deterministic_reply(message)
            if routed is not None:
                return routed
            if model_reply is None or not should_use_raw_model(message):
                return fallback_reply(message)
            text = str(model_reply).strip()
            if not text or text.startswith("[") and "could not respond" in text:
                return fallback_reply(message)
            return text

        return safe_assistant_reply, should_use_raw_model, fallback_reply


def respond(message: str, history, member_key: str = DEFAULT_MEMBER, lab_mode: bool = False):
    """ChatInterface entry point. Routes to chat or completion per member.

    lab_mode=True is used by lab.umutkorkmaz.net to exercise the live generative
    path for the selected family member. Exact tool tasks (math, bare runes)
    still stay deterministic; freeform prompts go to the model and are only
    replaced when the raw output is empty/degenerate.
    """
    message = (message or "").strip()
    if not message:
        return ""
    lab_mode = bool(lab_mode)
    # Keep exact tool answers deterministic even in lab mode.
    routed = _deterministic_reply(message)
    if routed is not None and not lab_mode:
        return routed
    if routed is not None and lab_mode:
        # In lab mode, still short-circuit hard tools so rune/math demos stay correct.
        # Freeform non-tool prompts continue to the live generative path.
        lower = message.lower()
        toolish = any(ch.isdigit() for ch in message) and ("+" in message or "plus" in lower)
        has_runes = any(0x10C00 <= ord(ch) <= 0x10C4F for ch in message)
        rune_tool = has_runes and any(
            s in lower
            for s in (
                "transliterat",
                "latin",
                "rune",
                "token",
                "explain",
                "translate",
                "old turkic",
                "gokturk",
                "göktürk",
                "kokturk",
                "çevir",
                "cevir",
                "oku",
            )
        )
        if toolish or has_runes and (rune_tool or len(message.split()) <= 12):
            return routed
    if member_key not in FAMILY:
        member_key = DEFAULT_MEMBER
    member = FAMILY[member_key]
    safe_assistant_reply, should_use_raw_model, fallback_reply = _quality_gate_helpers()
    try:
        if not lab_mode and not should_use_raw_model(message):
            return safe_assistant_reply(message)
        # Always attempt generation for lab freeform prompts.
        if member["interface"] == "chat":
            raw = _chat(
                member_key,
                message,
                history,
                apply_quality_gate=not lab_mode,
                # Lab freeform runs need less-greedy sampling; 0.2 often collapses
                # tiny models into empty or single-token answers.
                max_new_tokens=128 if lab_mode else 96,
                temperature=0.8 if lab_mode else 0.2,
            )
        else:
            raw = _complete(member_key, message)
        text = str(raw or "").strip()
        if lab_mode:
            if not text:
                return (
                    f"[{member_key}] model returned an empty response. "
                    "The serving path is up, but this family member produced no tokens."
                )
            # Lab is for exercising the live model: always surface the raw text,
            # including weak or degenerate samples from tiny family members.
            try:
                from orkhon.assistant import is_degenerate_reply
                if is_degenerate_reply(text, message):
                    return (
                        f"{text}\n\n"
                        f"[{member_key} note: raw lab output looks weak/degenerate; "
                        "this is expected for tiny smoke models.]"
                    )
            except Exception:
                pass
            return text
        return safe_assistant_reply(message, raw)
    except Exception as exc:  # never crash the chat; surface a readable error
        log.exception("respond failed for %s", member_key)
        if lab_mode:
            return f"[{member_key} could not respond: {type(exc).__name__}: {exc}]"
        try:
            return fallback_reply(message)
        except Exception:
            return f"[{member_key} could not respond: {exc}]"


def _build_demo():
    import gradio as gr

    with gr.Blocks(title="Orkhon model family") as demo:
        gr.Markdown(
            "# Orkhon model family\n"
            "An auditable from-scratch LLM stack. Pick a voice and write to it — "
            "chat members answer; base members continue your text."
        )
        chat = gr.ChatInterface(
            respond,
            additional_inputs=[
                gr.Dropdown(
                    choices=list(FAMILY.keys()),
                    value=DEFAULT_MEMBER,
                    label="Model",
                    info="Chat members answer; base (completion) members continue your text.",
                ),
                gr.Checkbox(
                    value=False,
                    visible=False,
                    label="lab_mode",
                    info="Used by lab.umutkorkmaz.net to exercise the live generative path.",
                ),
            ],
            examples=[
                ["What can you help me with?", "tangri"],
                ["Transliterate this Old Turkic text into Latin: 𐰃𐰡𐰞𐰜", "tangri"],
            ],
        )
    return demo


if __name__ == "__main__":
    _build_demo().launch()

# lab-sampling-0.8
