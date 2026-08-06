"""Seed controls - read registry/controls_v2.json and insert into the controls table.

Usage (from the backend directory):
    python -m scripts.seed_controls

The script is idempotent: records that already exist (matched by control_id) are
left unchanged so admin edits made through the Controls page are not overwritten
on restart.
"""

import json
import os
import sys
import uuid
from pathlib import Path

# Allow running as a standalone script from the backend directory
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.config import settings  # noqa: E402
from app.core.database import SessionLocal  # noqa: E402
from app.models.control import Control  # noqa: E402


def seed(registry_path: str | None = None) -> None:
    """Load controls from JSON and insert records that are missing.

    Existing records are intentionally preserved. The Controls admin UI writes to
    the database, and this boot-time seed must not reset those edits back to the
    bundled registry JSON on every deploy or cold start.
    """
    path = registry_path or settings.registry_path

    if not os.path.exists(path):
        print(f"Registry file not found: {path}", file=sys.stderr)
        sys.exit(1)

    with open(path, encoding="utf-8") as fh:
        records: list[dict] = json.load(fh)

    db = SessionLocal()
    try:
        inserted = 0
        preserved = 0
        for rec in records:
            cid = rec.get("id", "")
            if not cid:
                print(f"Skipping record with missing id: {rec}", file=sys.stderr)
                continue

            control = db.query(Control).filter(Control.control_id == cid).first()
            if control is not None:
                preserved += 1
                continue

            control = Control(id=uuid.uuid4(), control_id=cid)
            db.add(control)
            inserted += 1

            control.pillar = rec.get("pillar", "")
            control.tier = int(rec.get("tier", 1))
            control.auto = bool(rec.get("auto", False))
            control.plugins = rec.get("plugins", [])
            raw_conditions = rec.get("conditions")
            control.conditions = raw_conditions if isinstance(raw_conditions, list) else []
            control.cer_observability = rec.get("cer_observability", "T1")
            control.supplement_prompt = rec.get("supplement_prompt", "")
            control.artefact_type_expected = rec.get("artefact_type_expected", "")

        db.commit()
        print(f"Seed complete: {inserted} inserted, {preserved} existing preserved.")
    except Exception as exc:
        db.rollback()
        print(f"Seed failed: {exc}", file=sys.stderr)
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed()
