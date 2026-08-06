"""
Escarda-Rewrite demo — a two-stage pipeline:

    your question
        -> Escarda-Rewrite (86M)        rewrites it into an optimized instruction prompt
        -> Escarda-86M-Identity (86M)   answers the REWRITTEN prompt

Both models are the Escarda SpikeWhale arch (vocab 16,512), loaded from the Hub.
Rewrite uses greedy decoding (deterministic optimized prompt); the downstream answer
uses the infer_v2 sampling stack (temp 0.8, top-p 0.9, repetition penalty 1.1).
"""
import os, sys, torch, torch.nn.functional as F
import gradio as gr
from huggingface_hub import hf_hub_download

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from spike_tokenizer import SpikeTokenizer
from model_v2 import SpikeWhaleLM

DEV = "cuda" if torch.cuda.is_available() else "cpu"
HF_TOKEN = os.environ.get("HF_TOKEN") or os.environ.get("HUGGING_FACE_HUB_TOKEN")
REWRITE_ID = "Quazim0t0/Escarda-Rewrite"
IDENTITY_ID = "Quazim0t0/Escarda-86M-Identity"
IM_START, IM_END = "<|im_start|>", "<|im_end|>"

print("Loading tokenizer + models ...")
tok = SpikeTokenizer(hf_hub_download(REWRITE_ID, "tokenizer.json", token=HF_TOKEN))
_end = tok.encode(IM_END); END_ID = _end[-1] if _end else None
EOS = getattr(tok, "eos_token_id", None)
REWRITE = SpikeWhaleLM.from_pretrained(REWRITE_ID, token=HF_TOKEN).to(DEV).float().eval()
IDENTITY = SpikeWhaleLM.from_pretrained(IDENTITY_ID, token=HF_TOKEN).to(DEV).float().eval()
print("Loaded.")


def _ban3(ids, n=3):
    """no-repeat-ngram guard, A/B'd on real weights: rewriter rep-4 0.005 -> 0.000
    (outputs otherwise unchanged); identity answerer rep-4 0.042 -> 0.000."""
    if len(ids) < n:
        return ()
    tail = tuple(ids[-(n - 1):])
    return tuple(ids[i + n - 1] for i in range(len(ids) - n + 1)
                 if tuple(ids[i:i + n - 1]) == tail)



@torch.no_grad()
def rewrite_query(query, max_new=120):
    """Greedy -- the optimized prompt is a deterministic rewrite. KV-cached: the prompt
    is prefilled once, then only the new token is fed each step with past_key_values
    (previously this re-ran a full forward over the whole growing sequence, O(n^2)).
    Matches answer_stream's caching below; verified token-identical to the uncached loop."""
    prompt = f"{IM_START}user\n{query}{IM_END}\n{IM_START}assistant\n"
    ids = tok.encode(prompt)
    out = REWRITE(torch.tensor([ids], device=DEV), use_cache=True)
    past, logits = out.past_key_values, out.logits[0, -1]
    seq = list(ids); new = []
    for _ in range(max_new):
        lg = logits.float()
        for b in _ban3(new):
            lg[b] = -float("inf")
        nxt = int(lg.argmax())
        if nxt == END_ID or (EOS is not None and nxt == EOS):
            break
        seq.append(nxt); new.append(nxt)
        # Engram n-grams span up to 3 tokens: pass the 2 tokens before nxt so
        # cached single-token decode matches the full-sequence computation.
        ctx = torch.tensor([seq[-3:-1]], device=DEV)
        out = REWRITE(torch.tensor([[nxt]], device=DEV), past_key_values=past,
                      use_cache=True, engram_context_ids=ctx)
        past, logits = out.past_key_values, out.logits[0, -1]
    return tok.decode(new).strip()


def _filter(logits, temperature, top_p, min_p):
    if temperature and temperature > 0:
        logits = logits / temperature
    if min_p and min_p > 0:
        probs = F.softmax(logits, dim=-1)
        keep = probs >= (min_p * probs.max(dim=-1, keepdim=True).values)
        logits = logits.masked_fill(~keep, -float("inf"))
    if top_p and 0 < top_p < 1.0:
        sl, si = torch.sort(logits, dim=-1, descending=True)
        cum = torch.cumsum(F.softmax(sl, dim=-1), dim=-1)
        rm = cum > top_p; rm[..., 1:] = rm[..., :-1].clone(); rm[..., 0] = False
        logits = logits.masked_fill(rm.scatter(-1, si, rm), -float("inf"))
    return logits


@torch.no_grad()
def answer_stream(prompt_text, repetition_penalty=1.3, max_new=180):
    """Escarda-Identity answers the rewritten prompt; GREEDY decoding (coherent on this
    small model) + repetition penalty to avoid loops; streams tokens."""
    prompt = f"{IM_START}user\n{prompt_text}{IM_END}\n{IM_START}assistant\n"
    ids = tok.encode(prompt)
    x = torch.tensor([ids], device=DEV)
    out = IDENTITY(x, use_cache=True); past = out.past_key_values; logits = out.logits[:, -1, :]
    seen = list(ids); new = []
    for _ in range(max_new):
        lg = logits.float()
        # Penalize only THIS response's tokens: penalizing the whole prompt
        # suppresses exactly the prompt tokens the answer needs to reuse.
        if repetition_penalty != 1.0 and new:
            idx = torch.tensor(list(set(new)), device=DEV)
            sel = lg[:, idx]; lg[:, idx] = torch.where(sel > 0, sel / repetition_penalty, sel * repetition_penalty)
        for b in _ban3(new):
            lg[0, b] = -float("inf")
        nxt = int(lg.argmax(-1))                                      # GREEDY
        if nxt == END_ID or (EOS is not None and nxt == EOS):
            break
        seen.append(nxt); new.append(nxt)
        if len(new) % 3 == 0:
            yield tok.decode(new, skip_special_tokens=True)
        # Engram n-grams span up to 3 tokens: pass the 2 tokens before nxt so
        # cached single-token decode matches the full-sequence computation.
        ctx = torch.tensor([seen[-3:-1]], device=DEV)
        out = IDENTITY(torch.tensor([[nxt]], device=DEV), past_key_values=past,
                       use_cache=True, engram_context_ids=ctx)
        past = out.past_key_values; logits = out.logits[:, -1, :]
    yield tok.decode(new, skip_special_tokens=True).strip()


def pipeline(query):
    if not query or not query.strip():
        yield "", ""
        return
    torch.manual_seed(0)
    optimized = rewrite_query(query.strip())
    yield optimized, ""                       # show the rewrite immediately
    for partial in answer_stream(optimized):  # then stream the identity answer
        yield optimized, partial


CSS = "footer{display:none!important}"
EXAMPLES = [
    "How do I lower my cholesterol?",
    "How do I grow tomatoes?",
    "What are my rights if I am fired?",
    "How does machine learning work?",
    "How can I make my Instagram posts more engaging?",
]

with gr.Blocks(theme=gr.themes.Soft(), css=CSS, title="Escarda-Rewrite") as demo:
    gr.Markdown(
        "# 🔧🐋 Escarda-Rewrite → Escarda-Identity\n"
        "Type a question. **Escarda-Rewrite (86M)** turns it into an optimized, role-grounded "
        "instruction prompt, and that rewritten prompt is then sent to "
        "**[Escarda-86M-Identity](https://huggingface.co/Quazim0t0/Escarda-86M-Identity)** to answer."
    )
    inp = gr.Textbox(label="Your question", lines=2, value=EXAMPLES[0])
    btn = gr.Button("Rewrite & Answer", variant="primary")
    rew = gr.Textbox(label="🔧 Escarda-Rewrite — optimized query", lines=5)
    ans = gr.Textbox(label="🐋 Escarda-Identity — answer to the rewritten query", lines=6)
    btn.click(pipeline, inp, [rew, ans])
    gr.Examples(EXAMPLES, inputs=inp)

if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0", server_port=int(os.environ.get("PORT", 7860)),
                show_api=False, ssr_mode=False)
