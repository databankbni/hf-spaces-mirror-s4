"""DokterAI — FastAPI server: serves the chat UI and the agent endpoint."""
import os
from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import agent
import config
import memory

app = FastAPI(title="DokterAI", version="1.0.0")

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")


class ChatIn(BaseModel):
    session_id: str
    message: str


@app.get("/health")
def health():
    return {"status": "ok", "model": config.LLM_MODEL,
            "llm_configured": bool(config.LLM_API_TOKEN)}


@app.post("/api/chat")
def chat(body: ChatIn):
    msg = (body.message or "").strip()
    if not msg:
        return JSONResponse({"error": "empty message"}, status_code=400)
    result = agent.chat(body.session_id or "default", msg)
    return result


@app.post("/api/reset")
def reset(body: ChatIn):
    memory.reset(body.session_id or "default")
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
