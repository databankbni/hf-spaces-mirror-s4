"""API SEGNAGNA — information juridique togolaise ancrée dans les textes.

Lancement :
    uvicorn app.main:app --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import os
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from pipeline.config import SOURCES

class RateLimiter:
    """Limiteur en mémoire (mono-processus) : fenêtre glissante par IP
    + plafond global journalier pour protéger le quota Gemini gratuit."""

    def __init__(self, per_minute: int, global_per_day: int | None = None):
        self.per_minute = per_minute
        self.global_per_day = global_per_day
        self._by_ip: dict[str, deque] = defaultdict(deque)
        self._global: deque = deque()

    def check(self, request: Request) -> None:
        ip = request.client.host if request.client else "?"
        now = time.time()
        window = self._by_ip[ip]
        while window and window[0] < now - 60:
            window.popleft()
        if len(window) >= self.per_minute:
            raise HTTPException(
                status_code=429,
                detail="Trop de requêtes : patientez une minute avant de réessayer.",
            )
        if self.global_per_day is not None:
            while self._global and self._global[0] < now - 86_400:
                self._global.popleft()
            if len(self._global) >= self.global_per_day:
                raise HTTPException(
                    status_code=429,
                    detail="Le quota journalier gratuit du service est atteint. "
                    "Réessayez demain.",
                )
            self._global.append(now)
        window.append(now)


# /ask et /ask/voice consomment du quota Gemini ; /tts ne coûte que du CPU.
_ask_limiter = RateLimiter(
    per_minute=int(os.environ.get("RATE_ASK_PER_MINUTE", "5")),
    global_per_day=int(os.environ.get("RATE_ASK_GLOBAL_PER_DAY", "1000")),
)
_tts_limiter = RateLimiter(per_minute=int(os.environ.get("RATE_TTS_PER_MINUTE", "12")))

_engine = None
_tts = None


def get_tts():
    global _tts
    if _tts is None:
        from app.tts import LocalTts

        _tts = LocalTts()
    return _tts


def get_engine():
    global _engine
    if _engine is None:
        from app.rag import RagEngine

        _engine = RagEngine()
    return _engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Chargement de l'index et du modèle d'embedding au démarrage
    await run_in_threadpool(get_engine)
    yield


app = FastAPI(
    title="SEGNAGNA API",
    description="Questions juridiques en langage simple, réponses ancrées "
    "dans les textes de loi togolais avec citation des articles.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    code: str | None = Field(default=None, description="Restreindre à un code (slug)")
    k: int = Field(default=8, ge=1, le=20)
    lang: str = Field(
        default="auto",
        pattern="^(auto|fr|ee|gej|kbp)$",
        description="Langue : auto-détection, français, éwé, mina ou kabiyè",
    )


class SourceOut(BaseModel):
    citation: str
    law_ref: str
    code: str
    article: str
    extract: str
    score: float


class AskResponse(BaseModel):
    question: str
    answer: str
    sources: list[SourceOut]
    lang: str = "fr"
    question_fr: str | None = None


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/codes")
def codes() -> list[dict]:
    """Liste des codes disponibles dans le corpus."""
    return [
        {"slug": s.slug, "title": s.title, "law_ref": s.law_ref} for s in SOURCES
    ]


DEGRADED_NOTICE = (
    "⚠️ Le service de réponse est momentanément saturé (quota gratuit). "
    "Voici tout de même les articles de loi les plus pertinents pour votre "
    "question — réessayez dans quelques minutes pour une réponse expliquée."
)


@app.post("/ask", response_model=AskResponse)
async def ask(req: AskRequest, request: Request) -> AskResponse:
    _ask_limiter.check(request)
    engine = get_engine()
    try:
        result = await run_in_threadpool(
            engine.ask, req.question, req.k, req.code, req.lang
        )
    except Exception:
        # Mode dégradé (quota LLM épuisé, réseau…) : le retrieval est local,
        # on renvoie au moins les articles pertinents au lieu d'une erreur.
        try:
            hits = await run_in_threadpool(
                engine._retriever.search, req.question, req.k, req.code
            )
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Service indisponible : {exc}")
        return AskResponse(
            question=req.question,
            answer=DEGRADED_NOTICE,
            sources=[
                SourceOut(
                    citation=h.record["citation"],
                    law_ref=h.record["law_ref"],
                    code=h.record["code"],
                    article=h.record["article"],
                    extract=h.record["text"][:400],
                    score=round(h.score, 4),
                )
                for h in hits
            ],
            lang="fr",
        )
    return AskResponse(
        question=result.question,
        answer=result.answer,
        sources=[SourceOut(**s) for s in result.sources],
        lang=result.lang,
        question_fr=result.question_fr,
    )


MAX_AUDIO_BYTES = 10 * 1024 * 1024  # ~10 Mo ≈ 2 min en m4a haute qualité


@app.post("/ask/voice", response_model=AskResponse)
async def ask_voice(
    request: Request,
    audio: UploadFile = File(..., description="Message vocal (m4a/aac/ogg/wav)"),
    # k plus bas par défaut : latence vocale (moins de contexte → réponse plus courte)
    k: int = Form(default=5, ge=1, le=20),
    code: str | None = Form(default=None),
    lang: str = Form(default="auto", pattern="^(auto|fr|ee|gej|kbp)$"),
) -> AskResponse:
    """Question vocale : transcription puis RAG en mode oral (réponses courtes)."""
    _ask_limiter.check(request)
    engine = get_engine()
    data = await audio.read()
    if not data:
        raise HTTPException(status_code=400, detail="Fichier audio vide.")
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="Audio trop long (max ~2 min).")

    mime = audio.content_type or "audio/mp4"
    try:
        transcript = await run_in_threadpool(engine.transcribe, data, mime)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Transcription indisponible : {exc}")
    if not transcript:
        raise HTTPException(
            status_code=422, detail="Aucune parole détectée dans l'enregistrement."
        )

    # Même filet que /ask : si le LLM est saturé après une transcription OK,
    # on renvoie au moins les articles pertinents plutôt qu'un 502 que l'app
    # mobile interprétait comme une coupure réseau.
    try:
        result = await run_in_threadpool(
            engine.ask, transcript, k, code, lang, True  # voice=True
        )
    except Exception:
        try:
            hits = await run_in_threadpool(
                engine._retriever.search, transcript, k, code
            )
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Service indisponible : {exc}")
        return AskResponse(
            question=transcript,
            answer=DEGRADED_NOTICE,
            sources=[
                SourceOut(
                    citation=h.record["citation"],
                    law_ref=h.record["law_ref"],
                    code=h.record["code"],
                    article=h.record["article"],
                    extract=h.record["text"][:400],
                    score=round(h.score, 4),
                )
                for h in hits
            ],
            lang="fr",
        )
    return AskResponse(
        question=result.question,
        answer=result.answer,
        sources=[SourceOut(**s) for s in result.sources],
        lang=result.lang,
        question_fr=result.question_fr,
    )


@app.get("/tts")
async def tts(
    request: Request,
    text: str = Query(min_length=1, max_length=4000),
    lang: str = Query(pattern="^(ee|gej|kbp)$"),
) -> Response:
    """Synthèse vocale éwé/kabiyè (MMS-TTS local) → WAV.

    Le français est lu sur l'appareil (expo-speech) et ne passe pas par ici.
    GET + query string pour que le lecteur audio mobile puisse streamer l'URL.
    """
    _tts_limiter.check(request)
    engine_tts = get_tts()
    if not engine_tts.available(lang):
        raise HTTPException(
            status_code=503,
            detail=f"Modèle TTS '{lang}' absent de data/models/ (voir docs/VOIX_LOCALES.md).",
        )
    try:
        wav = await run_in_threadpool(engine_tts.synthesize, text, lang)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return Response(content=wav, media_type="audio/wav")


@app.get("/search")
async def search(q: str, k: int = 8, code: str | None = None) -> list[SourceOut]:
    """Recherche d'articles sans génération (rapide, hors quota LLM)."""
    engine = get_engine()
    hits = await run_in_threadpool(engine._retriever.search, q, k, code)
    return [
        SourceOut(
            citation=h.record["citation"],
            law_ref=h.record["law_ref"],
            code=h.record["code"],
            article=h.record["article"],
            extract=h.record["text"][:400],
            score=round(h.score, 4),
        )
        for h in hits
    ]
