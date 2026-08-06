#!/usr/bin/env python3
"""Generate a weekly report from the CLI."""

import argparse
import asyncio
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.db.engine import SessionLocal, init_db
from app.db.models import User
from app.pipeline.orchestrator import ReportPipeline
from app.seed.generator import get_seeded_user, seed_database
from app.memory.rag import MemoryStore


async def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a weekly reflection report")
    parser.add_argument("--week-start", type=date.fromisoformat, help="Week start date (Monday), ISO format")
    parser.add_argument("--seed", action="store_true", help="Seed database before generating")
    parser.add_argument("--user-id", help="User ID (defaults to first seeded user)")
    args = parser.parse_args()

    await init_db()
    memory = MemoryStore()
    pipeline = ReportPipeline()

    async with SessionLocal() as session:
        if args.seed:
            user = await seed_database(session, memory)
            print(f"Seeded user: {user.name} ({user.id})")
        else:
            if args.user_id:
                result = await session.execute(select(User).where(User.id == args.user_id))
                user = result.scalar_one_or_none()
            else:
                user = await get_seeded_user(session)

            if user is None:
                print("No user found. Run with --seed first.", file=sys.stderr)
                sys.exit(1)

        week_start = args.week_start or date(2026, 3, 16)  # stress week in synthetic data
        print(f"Generating report for {user.name}, week starting {week_start}…")

        result = await pipeline.generate(session, user.id, week_start)
        print(json.dumps(result.report.model_dump(mode="json"), indent=2))


if __name__ == "__main__":
    asyncio.run(main())
