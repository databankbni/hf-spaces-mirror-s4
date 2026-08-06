#!/usr/bin/env python3
"""Seed the demo database and Qdrant memory index."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.engine import SessionLocal, init_db
from app.memory.rag import MemoryStore
from app.seed.generator import seed_database


async def main() -> None:
    await init_db()
    memory = MemoryStore()
    async with SessionLocal() as session:
        user = await seed_database(session, memory)
        print(f"Seeded user: {user.name} ({user.id})")


if __name__ == "__main__":
    asyncio.run(main())
