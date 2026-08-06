#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from pipeline_v3.excel import write  # noqa: E402
from pipeline_v3.pipeline import process_pdf  # noqa: E402
from pipeline_v3.vlm import DEFAULT_MODEL  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path, help="Một PDF hoặc folder PDF")
    parser.add_argument("--output-dir", type=Path, default=HERE / "output_v3")
    parser.add_argument("--template", type=Path,
                        default=HERE.parent / "webapp/template/Template.xlsx")
    parser.add_argument("--xlsx", type=Path)
    parser.add_argument("--no-vlm", action="store_true")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--timeout", type=float, default=90)
    parser.add_argument("--deadline", type=float, default=420)
    args = parser.parse_args()
    pdfs = [args.input] if args.input.is_file() else sorted(args.input.glob("*.pdf"))
    candidates, rows = [], []
    for pdf in pdfs:
        slug = unicodedata.normalize("NFC", pdf.stem)
        candidate, metrics = process_pdf(
            pdf, args.output_dir / slug, use_vlm=not args.no_vlm,
            model=args.model, timeout=args.timeout, deadline_sec=args.deadline)
        candidates.append(candidate)
        rows.append(metrics)
        print(json.dumps(metrics, ensure_ascii=False))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if rows:
        with (args.output_dir / "metrics.csv").open(
                "w", newline="", encoding="utf-8-sig") as fh:
            flat = [{
                **{k: v for k, v in row.items() if k not in {"vlm", "packet_errors"}},
                "vlm_calls": (row["vlm"] or {}).get("calls", 0),
                "timeouts": (row["vlm"] or {}).get("timeouts", 0),
                "http_503": (row["vlm"] or {}).get("http_503", 0),
                "http_429": (row["vlm"] or {}).get("http_429", 0),
            } for row in rows]
            writer = csv.DictWriter(fh, fieldnames=list(flat[0]))
            writer.writeheader()
            writer.writerows(flat)
    xlsx = args.xlsx or args.output_dir / "Ketqua.xlsx"
    write(candidates, args.template, xlsx)
    print(xlsx)


if __name__ == "__main__":
    main()
