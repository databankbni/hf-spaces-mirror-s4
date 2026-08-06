from __future__ import annotations

from datetime import date, datetime
from typing import Any
from uuid import uuid4

from openai import AsyncOpenAI
from qdrant_client import AsyncQdrantClient, models
from qdrant_client.http.exceptions import UnexpectedResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.models import JournalEntry
from app.schemas.analysis import MemoryHit


class MemoryStore:
    def __init__(self) -> None:
        settings = get_settings()
        self.settings = settings
        settings = get_settings()
        self.client = AsyncQdrantClient(url=settings.qdrant_url)
        self._openai: AsyncOpenAI | None = None

    @property
    def openai(self) -> AsyncOpenAI:
        if self._openai is None:
            if not self.settings.openai_api_key:
                raise ValueError("OPENAI_API_KEY is not configured")
            self._openai = AsyncOpenAI(api_key=self.settings.openai_api_key)
        return self._openai

    async def ensure_collection(self) -> None:
        exists = await self.client.collection_exists(self.settings.qdrant_collection)
        if not exists:
            await self.client.create_collection(
                collection_name=self.settings.qdrant_collection,
                vectors_config=models.VectorParams(
                    size=self.settings.embedding_dimensions,
                    distance=models.Distance.COSINE,
                ),
            )

    async def reset_collection(self) -> None:
        try:
            await self.client.delete_collection(self.settings.qdrant_collection)
        except (UnexpectedResponse, ValueError):
            pass
        await self.ensure_collection()

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        response = await self.openai.embeddings.create(
            model=self.settings.openai_embedding_model,
            input=texts,
            dimensions=self.settings.embedding_dimensions,
        )
        return [item.embedding for item in response.data]

    async def index_user_data(self, session: AsyncSession, user_id: str) -> int:
        await self.ensure_collection()
        result = await session.execute(
            select(JournalEntry)
            .where(JournalEntry.user_id == user_id)
            .order_by(JournalEntry.timestamp.asc())
        )
        entries = result.scalars().all()
        if not entries:
            return 0

        texts = [entry.text for entry in entries]
        vectors = await self.embed_texts(texts)
        points = []
        for entry, vector in zip(entries, vectors, strict=True):
            points.append(
                models.PointStruct(
                    id=str(uuid4()),
                    vector=vector,
                    payload={
                        "user_id": user_id,
                        "source_type": "journal_entry",
                        "text": entry.text,
                        "source_date": entry.timestamp.date().isoformat(),
                        "topics": entry.detected_topics or [],
                    },
                )
            )

        await self.client.upsert(collection_name=self.settings.qdrant_collection, points=points)
        return len(points)

    async def search_memory(
        self,
        user_id: str,
        query: str,
        limit: int = 5,
        before_date: date | None = None,
    ) -> list[MemoryHit]:
        await self.ensure_collection()
        vectors = await self.embed_texts([query])
        if not vectors:
            return []

        query_filter: models.Filter | None = models.Filter(
            must=[models.FieldCondition(key="user_id", match=models.MatchValue(value=user_id))]
        )

        results = await self.client.query_points(
            collection_name=self.settings.qdrant_collection,
            query=vectors[0],
            query_filter=query_filter,
            limit=limit * 2,
        )

        hits: list[MemoryHit] = []
        for point in results.points:
            payload: dict[str, Any] = point.payload or {}
            source_date_raw = payload.get("source_date")
            source_date = date.fromisoformat(source_date_raw) if source_date_raw else None
            if before_date and source_date and source_date >= before_date:
                continue
            hits.append(
                MemoryHit(
                    text=str(payload.get("text", "")),
                    source_type=str(payload.get("source_type", "unknown")),
                    source_date=source_date,
                    score=float(point.score or 0.0),
                )
            )
            if len(hits) >= limit:
                break
        return hits

    async def retrieve_for_patterns(
        self,
        user_id: str,
        pattern_titles: list[str],
        before_date: date,
        limit: int = 5,
    ) -> list[MemoryHit]:
        if not pattern_titles:
            return []
        query = " ".join(pattern_titles[:3])
        return await self.search_memory(user_id=user_id, query=query, limit=limit, before_date=before_date)
