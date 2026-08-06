import os
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from huggingface_hub import hf_hub_download
from llama_cpp import Llama

MODEL_REPO = os.getenv("MODEL_REPO", "bartowski/microsoft_Phi-4-mini-instruct-GGUF")
MODEL_FILE = os.getenv("MODEL_FILE", "microsoft_Phi-4-mini-instruct-Q4_K_M.gguf")
MODEL_PATH = os.getenv("MODEL_PATH", "/data/models")
N_CTX = int(os.getenv("N_CTX", "131072"))
N_THREADS = int(os.getenv("N_THREADS", str(max(1, (os.cpu_count() or 2) - 1))))
N_BATCH = int(os.getenv("N_BATCH", "128"))

app = FastAPI(title="Phi-4-mini CPU API")
llm = None
error = None

@app.on_event("startup")
def load_model():
    global llm, error
    try:
        Path(MODEL_PATH).mkdir(parents=True, exist_ok=True)
        path = hf_hub_download(repo_id=MODEL_REPO, filename=MODEL_FILE, local_dir=MODEL_PATH)
        llm = Llama(model_path=path, n_ctx=N_CTX, n_threads=N_THREADS, n_batch=N_BATCH, verbose=False)
    except Exception as exc:
        error = repr(exc)

@app.get("/health")
def health():
    if llm is None:
        return JSONResponse({"status": "loading_or_error", "error": error}, status_code=503)
    return {"status": "ok", "model": MODEL_REPO, "file": MODEL_FILE, "context": N_CTX}

@app.get("/v1/models")
def models():
    return {"object": "list", "data": [{"id": MODEL_REPO, "object": "model", "owned_by": "microsoft"}]}

@app.post("/v1/chat/completions")
def chat(body: dict):
    if llm is None:
        raise HTTPException(503, detail=error or "model is still loading")
    messages = body.get("messages", [])
    prompt = "\n".join(f"{m.get('role','user').upper()}: {m.get('content','')}" for m in messages) + "\nASSISTANT:"
    out = llm(prompt, max_tokens=int(body.get("max_tokens", 512)), temperature=float(body.get("temperature", 0.6)), stop=["\nUSER:", "\nSYSTEM:"])
    text = out["choices"][0]["text"]
    return {"id":"phi-4-mini", "object":"chat.completion", "model":"microsoft/Phi-4-mini-instruct", "choices":[{"index":0,"message":{"role":"assistant","content":text},"finish_reason":"stop"}], "usage":out.get("usage", {})}
