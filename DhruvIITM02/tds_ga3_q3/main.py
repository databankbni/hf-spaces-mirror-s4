import json, re, base64, hashlib
from statistics import mean, median, pstdev, pvariance, mode
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import httpx
import config
app = FastAPI()
# CORS wide open — grader calls from a Cloudflare Worker
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"],
    allow_headers=["*"], allow_credentials=False,
)
HEAD = {"Authorization": f"Bearer {config.AIPIPE_TOKEN}",
        "Content-Type": "application/json"}
# --- tiny in-memory cache so repeated grader calls don't cost twice ---
_CACHE = {}
def _ck(*parts):
    return hashlib.sha256("||".join(map(str, parts)).encode()).hexdigest()
async def chat(messages, model=None, max_tokens=800, force_json=True):
    key = _ck("chat", model, json.dumps(messages, sort_keys=True, default=str))
    if key in _CACHE:
        return _CACHE[key]
    body = {"model": model or config.TEXT_MODEL, "messages": messages,
            "temperature": 0, "max_tokens": max_tokens}
    if force_json:
        body["response_format"] = {"type": "json_object"}
    async with httpx.AsyncClient(timeout=90) as c:
        r = await c.post(f"{config.AIPIPE_BASE}/chat/completions",
                         headers=HEAD, json=body)
        r.raise_for_status()
        out = r.json()["choices"][0]["message"]["content"]
    _CACHE[key] = out
    return out
def parse_json(s):
    s = s.strip()
    if s.startswith("```"):
        s = re.sub(r"^```[a-z]*\n?|\n?```$", "", s).strip()
    try:
        return json.loads(s)
    except Exception:
        m = re.search(r"\{.*\}", s, re.DOTALL)
        return json.loads(m.group(0)) if m else {}
@app.get("/")
async def root():
    return {"ok": True, "email": config.EMAIL}

@app.post("/extract")
async def extract(request: Request):
    body = await request.json()

    # ---- Q3: fixed-schema invoice (body has "invoice_text") ----
    if "invoice_text" in body:
        text = body.get("invoice_text", "")
        prompt = (
            "Extract these fields from the invoice text and return JSON with "
            "EXACTLY these keys: invoice_no, date, vendor, amount, tax, currency.\n"
            "- date: ISO YYYY-MM-DD\n"
            "- amount: the SUBTOTAL before tax, as a plain number (no separators)\n"
            "- tax: the tax amount only, as a plain number\n"
            "- currency: ISO code (INR, USD, EUR...)\n"
            "- use null if a field is not present.\n\n"
            f"TEXT:\n{text}"
        )
        try:
            out = parse_json(await chat([{"role": "user", "content": prompt}]))
        except Exception:
            out = {}
        keys = ["invoice_no", "date", "vendor", "amount", "tax", "currency"]
        return {k: out.get(k) for k in keys}