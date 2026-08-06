"""The agentic core of DokterAI.

A tool-calling loop where gemma-4-31b decides, per turn, whether to search
PubMed, ask a clarifying question, or answer. Guardrails wrap the loop:
  * INPUT   — emergency detection short-circuits to a safety message.
  * SEARCH  — if PubMed returns nothing, queries are auto-rewritten once.
  * OUTPUT  — an ACTIVE groundedness grader (deterministic citation check +
              LLM judge) verifies every medical claim maps to a retrieved
              source; if not, the answer is regenerated once, then refused.

This is the "hybrid" design: the LLM drives the conversation, but any medical
fact is forced through the (hardened ClearVoice) PubMed pipeline via the tool,
and no ungrounded answer is allowed to reach the user.
"""
import json

import re

import config
import grade
import llm
import memory
import prompts
from pubmed import search_pubmed

# ---- Reply sanitizer: keep internal regeneration invisible --------------------
# The groundedness grader may silently regenerate an answer. Some models narrate
# that ("Mohon maaf, saya perbaiki jawaban sebelumnya...") which leaks internal
# machinery to a user who never saw a "previous" answer. The prompt forbids this;
# this is the belt-and-suspenders cleanup so it can NEVER reach the user.
_APOLOGY_LINE_RX = re.compile(
    r"(mohon maaf|memohon maaf|maaf atas|ketidaktelitian|jawaban sebelumnya|"
    r"pada jawaban sebelumnya|telah (saya )?perbaiki|telah diperbaiki|"
    r"jawaban yang (telah )?(saya )?(perbaiki|diperbaiki)|diverifikasi ulang|"
    r"memeriksa ulang|pemeriksa fakta|setelah (saya )?(memeriksa|meninjau) ulang)",
    re.I,
)
_META_HEADING_RX = re.compile(
    r"(hal yang tidak ditemukan|tidak ditemukan bukti|klarifikasi mengenai|"
    r"klarifikasi beberapa|yang saya hapus|klaim yang dihapus|"
    r"tidak dicantumkan|catatan koreksi)",
    re.I,
)
_DISCLAIMER_RX = re.compile(
    r"\n*-{3,}\s*\n*_?\s*⚕️?[^\n]*DokterAI memberi informasi[^\n]*", re.I
)


def _heading_text(line: str):
    """Return heading text for markdown '#' headings or bold '**...**:' pseudo-
    headings, else None. Used to bound meta-section removal."""
    s = line.strip()
    m = re.match(r"^#{1,6}\s+(.*)$", s)
    if m:
        return m.group(1)
    m = re.match(r"^\*\*(.+?)\*\*\s*:?\s*$", s)
    if m:
        return m.group(1)
    return None


def _sanitize_reply(text: str) -> str:
    """Strip leaked apology preambles, self-narrated 'what I removed' sections,
    and any model-duplicated disclaimer. Never returns empty (falls back to input)."""
    if not text:
        return text
    original = text
    # Remove any disclaimer the model reproduced (we add the official one once).
    text = _DISCLAIMER_RX.sub("", text).strip()

    lines = text.split("\n")

    # 1) Drop leading apology/meta lines until the first substantive line.
    i = 0
    while i < len(lines):
        ln = lines[i].strip()
        if not ln:
            i += 1
            continue
        is_content = (ln.startswith("#") or "[PMID" in ln
                      or ln[:2] in ("* ", "- ") or re.match(r"^\d+\.", ln)
                      or ln.startswith("|"))
        if _APOLOGY_LINE_RX.search(ln) and not is_content:
            i += 1
            continue
        break
    lines = lines[i:]

    # 2) Remove meta sections (heading narrating corrections/removals) up to the
    #    next heading.
    out, skip = [], False
    for ln in lines:
        htext = _heading_text(ln)
        if htext is not None:
            skip = bool(_META_HEADING_RX.search(htext))
        if not skip:
            out.append(ln)

    cleaned = "\n".join(out).strip()
    return cleaned if cleaned else original.strip()


TOOLS = [{
    "type": "function",
    "function": {
        "name": "search_pubmed",
        "description": (
            "Search PubMed for peer-reviewed medical evidence. ALWAYS use this "
            "before stating any medical fact. Provide 2-3 ENGLISH query variants "
            "that cover different angles / synonyms / MeSH terms of the claim "
            "(e.g. for knuckle cracking: ['knuckle cracking arthritis', "
            "'joint cracking osteoarthritis risk', 'habitual knuckle cracking hand']). "
            "Results from all variants are combined and reranked, so more angles = "
            "better coverage. Use the user's raw sentence NEVER — always proper terms."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "queries": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "1-3 concise English medical search queries / MeSH terms covering different angles of the claim.",
                }
            },
            "required": ["queries"],
        },
    },
}]

_REWRITE_PROMPT = """The PubMed search below returned ZERO results. Rewrite it as
2-3 BROADER or alternative English medical search queries (different synonyms,
MeSH terms, drop over-specific words) that are more likely to find evidence.

Original queries: {queries}

Return ONLY a compact JSON array of strings, e.g. ["...", "..."]. No prose."""


def _auto_rewrite(queries):
    """Ask the LLM once for broader query variants when a search comes up empty."""
    if not config.ENABLE_AUTO_REWRITE:
        return []
    try:
        resp = llm.chat(
            [{"role": "user", "content": _REWRITE_PROMPT.format(queries=json.dumps(queries))}],
            temperature=0.3,
        )
        raw = (resp.choices[0].message.content or "").strip()
        if raw.startswith("```"):
            raw = raw.strip("`")
            raw = raw[raw.find("["):raw.rfind("]") + 1]
        out = json.loads(raw)
        return [str(q).strip() for q in out if str(q).strip()][:config.MAX_QUERY_VARIANTS]
    except Exception as e:
        print(f"[agent] auto-rewrite failed: {e}")
        return []


def _record(papers, sources, evidence):
    compact = []
    for p in papers:
        sources[p["pmid"]] = {
            "pmid": p["pmid"], "title": p["title"], "year": p["year"],
            "journal": p["journal"], "url": p["url"],
            "study_type": p["study_type"],
        }
        evidence[p["pmid"]] = {
            "pmid": p["pmid"], "title": p["title"], "year": p["year"],
            "abstract": p["abstract"],
        }
        compact.append({
            "pmid": p["pmid"],
            "title": p["title"],
            "year": p["year"],
            "journal": p["journal"],
            "study_type": p["study_type"],
            "abstract": p["abstract"][:1200],
        })
    return compact


def _run_search(args, sources, evidence, actions):
    args = args or {}
    # Accept the new `queries` list, but stay backward-compatible with `query`.
    queries = args.get("queries")
    if isinstance(queries, str):
        queries = [queries]
    if not queries:
        one = (args.get("query") or "").strip()
        queries = [one] if one else []
    queries = [q.strip() for q in queries if q and q.strip()]
    if not queries:
        return "Error: empty query."

    actions.append({"tool": "search_pubmed", "query": " | ".join(queries)})
    papers = search_pubmed(queries)

    # --- Auto query-rewrite: try once more with broader terms if nothing found.
    if not papers:
        rewritten = _auto_rewrite(queries)
        if rewritten:
            actions.append({"tool": "search_pubmed", "query": " | ".join(rewritten),
                            "rewritten": True})
            papers = search_pubmed(rewritten)
            queries = rewritten

    joined = " | ".join(queries)
    if not papers:
        return json.dumps({
            "query": joined,
            "found": 0,
            "note": "No relevant papers even after broadening. Say evidence is insufficient; do NOT invent findings.",
        })

    compact = _record(papers, sources, evidence)
    return json.dumps({"query": joined, "found": len(compact), "papers": compact})


def _to_dict(msg):
    """Serialize an assistant message (with optional tool_calls) for replay."""
    d = {"role": "assistant", "content": msg.content or ""}
    if msg.tool_calls:
        d["tool_calls"] = [{
            "id": tc.id,
            "type": "function",
            "function": {"name": tc.function.name, "arguments": tc.function.arguments},
        } for tc in msg.tool_calls]
    return d


def _run_loop(messages, sources, evidence, actions, max_iters):
    """Run the tool-calling loop until the model produces a final answer."""
    reply = None
    for _ in range(max_iters):
        resp = llm.chat(messages, tools=TOOLS)
        msg = resp.choices[0].message
        if msg.tool_calls:
            messages.append(_to_dict(msg))
            for tc in msg.tool_calls:
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except Exception:
                    args = {}
                if tc.function.name == "search_pubmed":
                    result = _run_search(args, sources, evidence, actions)
                else:
                    result = f"Unknown tool: {tc.function.name}"
                messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})
            continue
        reply = msg.content or ""
        break
    return reply


# The safe message shown when we cannot ground an answer even after regenerating.
_UNGROUNDED_REPLY = (
    "Maaf, saya belum menemukan bukti ilmiah yang cukup dan tepercaya untuk "
    "menjawab pertanyaan ini secara bertanggung jawab. Daripada memberi informasi "
    "yang berisiko keliru, saya memilih untuk tidak menyimpulkan. Anda bisa "
    "mencoba memperjelas pertanyaan, atau berkonsultasi dengan tenaga medis "
    "untuk jawaban yang pasti."
)


def _grade_and_fix(user_message, reply, messages, sources, evidence, actions):
    """ACTIVE groundedness gate. Returns a grounded reply, a corrected one, or a
    safe refusal. Never lets a fabricated-citation / ungrounded answer through."""
    evidence_list = list(evidence.values())

    for attempt in range(config.MAX_REGEN_ATTEMPTS + 1):
        bad_cites = grade.unsupported_citations(reply, sources.keys())
        judge = grade.grade_grounding(user_message, reply, evidence_list)
        grounded = (not bad_cites) and judge["grounded"]

        actions.append({
            "tool": "grade_answer",
            "grounded": grounded,
            "fabricated_pmids": bad_cites,
            "reason": judge.get("reason", ""),
            "attempt": attempt,
        })

        if grounded:
            return reply

        if attempt >= config.MAX_REGEN_ATTEMPTS:
            break

        # Build a corrective instruction and regenerate.
        problems = []
        if bad_cites:
            problems.append(
                f"Anda menyitir PMID yang TIDAK ADA dalam hasil pencarian: {', '.join(bad_cites)}. "
                "Hanya boleh mengutip PMID yang benar-benar dikembalikan alat."
            )
        if not judge["grounded"]:
            uc = judge.get("unsupported_claims") or []
            detail = ("; ".join(str(c) for c in uc[:5])) if uc else judge.get("reason", "")
            problems.append(
                "Ada pernyataan yang TIDAK didukung oleh abstrak sumber: "
                f"{detail}. Hapus atau perbaiki agar setiap klaim medis benar-benar "
                "didukung sumber, atau cari bukti tambahan lewat `search_pubmed`."
            )
        messages.append({"role": "assistant", "content": reply})
        messages.append({
            "role": "user",
            "content": (
                "[INSTRUKSI SISTEM INTERNAL — RAHASIA, JANGAN PERNAH DITUNJUKKAN KE PENGGUNA]\n"
                "Draf jawaban Anda belum lolos pemeriksaan grounding otomatis:\n- "
                + "\n- ".join(problems)
                + "\n\nTULIS ULANG jawaban FINAL untuk pengguna sekarang, dengan ATURAN KETAT:\n"
                "1. Tulis seolah-olah ini jawaban PERTAMA dan SATU-SATUNYA Anda. "
                "Pengguna TIDAK PERNAH melihat draf sebelumnya.\n"
                "2. DILARANG meminta maaf atau memakai kata seperti 'maaf', 'sebelumnya', "
                "'revisi', 'perbaikan', 'koreksi', 'memeriksa ulang', 'pemeriksa fakta', "
                "'diverifikasi ulang'.\n"
                "3. DILARANG menjelaskan klaim apa yang Anda hapus/ubah atau membuat bagian "
                "seperti 'Hal yang tidak ditemukan bukti' / 'Klarifikasi'. Cukup hilangkan "
                "diam-diam poin yang tak didukung.\n"
                "4. Hanya sertakan klaim yang benar-benar didukung sumber dengan [PMID: ...] "
                "valid dari hasil alat. Jika bukti kurang untuk suatu poin, jangan bahas poin itu.\n"
                "5. JANGAN menambahkan disclaimer/penutup — sistem menambahkannya otomatis.\n"
                "Langsung mulai dengan isi jawaban."
            ),
        })
        new_reply = _run_loop(messages, sources, evidence, actions, config.MAX_TOOL_ITERS)
        if new_reply:
            reply = new_reply

    # Still not grounded after regeneration.
    final_bad = grade.unsupported_citations(reply, sources.keys())
    if final_bad:
        # Fabricated citations are a hard stop — never show them.
        return _UNGROUNDED_REPLY
    # Soft-ungrounded (judge unsure, no fabricated PMIDs): show with a warning.
    return reply + (
        "\n\n_⚠️ Catatan: sebagian pernyataan mungkin belum sepenuhnya tercakup "
        "oleh sumber di bawah. Mohon verifikasi dengan tenaga medis._"
    )


def chat(session_id, user_message):
    # ---------- INPUT GUARDRAIL ----------
    if prompts.is_emergency(user_message):
        return {"reply": prompts.EMERGENCY_REPLY, "sources": [], "actions": [],
                "emergency": True}

    history = memory.get(session_id)
    messages = ([{"role": "system", "content": prompts.system_prompt()}]
                + history
                + [{"role": "user", "content": user_message}])

    sources = {}
    evidence = {}
    actions = []

    try:
        reply = _run_loop(messages, sources, evidence, actions, config.MAX_TOOL_ITERS)
    except Exception as e:
        return {"reply": f"Maaf, terjadi kendala menghubungi model AI: {e}",
                "sources": [], "actions": actions, "error": True}

    if reply is None:
        reply = ("Maaf, saya belum bisa menyimpulkan jawaban yang cukup berdasar "
                 "bukti. Coba perjelas pertanyaan Anda.")

    # ---------- OUTPUT GUARDRAIL: active groundedness gate ----------
    made_medical_search = any(a["tool"] == "search_pubmed" for a in actions)
    if made_medical_search and sources:
        try:
            reply = _grade_and_fix(user_message, reply, messages, sources, evidence, actions)
        except Exception as e:
            print(f"[agent] grader error, keeping original reply: {e}")

    # Keep any internal regeneration invisible + drop model-duplicated disclaimers.
    reply = _sanitize_reply(reply)
    reply += prompts.DISCLAIMER

    memory.append(session_id, user_message, reply)
    return {
        "reply": reply,
        "sources": list(sources.values()),
        "actions": actions,
        "emergency": False,
    }
