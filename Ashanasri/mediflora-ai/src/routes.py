import logging
import asyncio
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.services import handle_chat
from src.local_doctor import get_searcher
from src.query_rewriter import rewrite_for_retrieval


logger = logging.getLogger(__name__)
router = APIRouter()


class QuestionRequest(BaseModel):
    question: str
    session_id: Optional[str] = None


class EmbeddingRequest(BaseModel):
    text: str
    include_query: bool = True


@router.post("/doctor")
async def chat_with_doctor(req: QuestionRequest):
    try:
        session_id = req.session_id or "default"
        user_message = req.question.strip()
        result = await asyncio.to_thread(
            handle_chat,
            session_id=session_id,
            user_message=user_message,
        )
        return {"success": True, "data": result}
    except HTTPException:
        raise
    except FileNotFoundError as exc:
        logger.exception("Knowledge base file missing")
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception:
        logger.exception("Local chat endpoint failed")
        raise HTTPException(status_code=500, detail="Unable to process chat at this time.")


@router.post("/embeddings")
async def create_embedding(req: EmbeddingRequest):
    try:
        text = req.text.strip()
        if not text:
            raise HTTPException(status_code=400, detail="Empty text is not allowed.")

        query = await asyncio.to_thread(rewrite_for_retrieval, text)
        searcher = await asyncio.to_thread(get_searcher)
        vector = await asyncio.to_thread(searcher.embed_query, query)
        payload = {
            "text": text,
            "embedding_dimension": int(vector.shape[0]),
            "embedding": vector.tolist(),
        }
        if req.include_query:
            payload["query"] = query
        embedding_preview = [round(float(value), 6) for value in vector[:10]]
        logger.info("Embedding endpoint text=%s dimension=%s preview=%s", text, vector.shape[0], embedding_preview)
        print(
            "Embedding generated:",
            {
                "text": text,
                "dimension": int(vector.shape[0]),
                "preview": embedding_preview,
            },
            flush=True,
        )
        return {"success": True, "data": payload}
    except HTTPException:
        raise
    except FileNotFoundError as exc:
        logger.exception("Knowledge base file missing")
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception:
        logger.exception("Embedding endpoint failed")
        raise HTTPException(status_code=500, detail="Unable to create embedding at this time.")
