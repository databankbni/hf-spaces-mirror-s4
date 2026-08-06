#!/usr/bin/env python3
"""Áp chính sách output nghiêm ngặt lên batch candidate đã chạy.

Dùng để tái tạo Excel sau khi thay đổi validation/output policy mà không gọi
VLM lại. Không biến đổi evidence packet hay output thô ban đầu.
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from pipeline_v3.excel import write
from pipeline_v3.model import Candidate
from pipeline_v3.vlm import _valid_field


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--template", type=Path, required=True)
    parser.add_argument("--xlsx", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    candidates = []
    for source in sorted(args.source.glob("*/candidate.json")):
        payload = json.loads(source.read_text(encoding="utf-8"))
        single = payload.get("single", {})
        status = payload.get("status", {})
        for field in list(single):
            # Completeness pass là gợi ý best-effort, không được đi vào bản
            # strict nếu chưa có nguồn độc lập xác nhận.
            if status.get(field) == "green":
                single.pop(field, None)
                status.pop(field, None)
                continue
            checked = _valid_field(field, str(single[field]))
            if checked:
                single[field] = checked
            else:
                single.pop(field, None)
                status.pop(field, None)
        if "Người sơ vấn" in single:
            status["Người sơ vấn"] = "yellow"
        destination = args.output / source.parent.name
        destination.mkdir(parents=True, exist_ok=True)
        (destination / "candidate.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        metrics = source.parent / "metrics.json"
        if metrics.exists():
            shutil.copy2(metrics, destination / "metrics.json")
        candidates.append(Candidate(
            single=single,
            groups={key: payload.get(key, []) for key in ("QT", "GD", "NK")},
            confidence=payload.get("confidence", {}),
            status=status,
            review=payload.get("review", {}),
            provenance=payload.get("provenance", {}),
        ))
    write(candidates, args.template, args.xlsx)
    print(f"{len(candidates)} candidates -> {args.xlsx}")


if __name__ == "__main__":
    main()
