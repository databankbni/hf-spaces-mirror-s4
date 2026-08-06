#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path

from pipeline_v3.excel import write
from pipeline_v3.model import Candidate
from pipeline_v3.resolve import finalize_payload


def _candidate(payload: dict) -> Candidate:
    return Candidate(
        single=payload.get("single", {}),
        groups={x: payload.get(x, []) for x in ("QT", "GD", "NK")},
        confidence=payload.get("confidence", {}),
        status=payload.get("status", {}),
        review=payload.get("review", {}),
        provenance=payload.get("provenance", {}),
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--template", type=Path, required=True)
    parser.add_argument("--xlsx", type=Path, required=True)
    args = parser.parse_args()
    candidates = []
    for path in sorted(args.output_dir.glob("*/candidate.json")):
        payload = finalize_payload(json.loads(path.read_text(encoding="utf-8")))
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                        encoding="utf-8")
        candidates.append(_candidate(payload))
    write(candidates, args.template, args.xlsx)
    print(f"{len(candidates)} candidates -> {args.xlsx}")


if __name__ == "__main__":
    main()
