#!/usr/bin/env python3
from __future__ import annotations

import argparse
import difflib
import json
import re
import unicodedata
from pathlib import Path

from openpyxl import load_workbook

from pipeline_v3.excel import GROUP_COLUMNS, _summary


def norm(value: object) -> str:
    text = unicodedata.normalize("NFD", str(value or "").upper().replace("Đ", "D"))
    text = "".join(x for x in text if unicodedata.category(x) != "Mn")
    return re.sub(r"\W+", "", text)


def equivalent(field: str, actual: object, expected: object) -> bool:
    a, e = norm(actual), norm(expected)
    if a == e:
        return True
    if field.startswith("Tóm tắt") or field.startswith("Sức khoẻ_Bệnh"):
        ratio = difflib.SequenceMatcher(None, a, e).ratio()
        return ratio >= .86
    return False


def golden(path: Path) -> dict[str, dict]:
    wb = load_workbook(path, data_only=True)
    ws, ev = wb["golden"], wb["evidence"]
    headers = [x.value for x in ws[1]]
    verified = {(row[0], row[1]) for row in ev.iter_rows(min_row=2, values_only=True)
                if row[4] == "verified"}
    return {
        row[0]: {headers[i]: row[i] for i in range(1, len(headers))
                 if (row[0], headers[i]) in verified and row[i] not in (None, "")}
        for row in ws.iter_rows(min_row=2, values_only=True)
    }


def view(candidate: dict) -> tuple[dict, dict]:
    values = dict(candidate["single"])
    statuses = dict(candidate.get("status", {}))
    for group, column in GROUP_COLUMNS.items():
        values[column] = _summary(group, candidate.get(group, []))
        statuses[column] = statuses.get(group, "yellow")
    return values, statuses


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--golden", type=Path, required=True)
    args = parser.parse_args()
    gold = golden(args.golden)
    counts = {
        "verified": 0, "correct": 0, "wrong": 0, "missing": 0,
        "white_correct": 0, "white_wrong": 0,
        "yellow_correct": 0, "yellow_wrong": 0,
        "green_correct": 0, "green_wrong": 0,
    }
    details = []
    for candidate_path in args.output_dir.glob("*/candidate.json"):
        name = candidate_path.parent.name
        pdf_name = next((x for x in gold
                         if unicodedata.normalize("NFC", Path(x).stem) == name), None)
        if not pdf_name:
            continue
        candidate = json.loads(candidate_path.read_text(encoding="utf-8"))
        values, statuses = view(candidate)
        for field, expected in gold[pdf_name].items():
            actual = values.get(field, "")
            status = statuses.get(field, "yellow")
            ok = equivalent(field, actual, expected)
            counts["verified"] += 1
            if not actual:
                counts["missing"] += 1
                result = "missing"
            elif ok:
                counts["correct"] += 1
                counts[f"{status}_correct"] += 1
                result = "correct"
            else:
                counts["wrong"] += 1
                counts[f"{status}_wrong"] += 1
                result = "wrong"
            details.append({
                "pdf": pdf_name, "field": field, "expected": expected,
                "actual": actual, "status": status, "result": result,
            })
    filled = counts["correct"] + counts["wrong"]
    counts["precision"] = round(counts["correct"] / filled, 4) if filled else None
    counts["recall"] = round(counts["correct"] / counts["verified"], 4) \
        if counts["verified"] else None
    for status in ("white", "yellow", "green"):
        total = counts[f"{status}_correct"] + counts[f"{status}_wrong"]
        counts[f"{status}_precision"] = round(
            counts[f"{status}_correct"] / total, 4) if total else None
    report = {"summary": counts, "details": details}
    (args.output_dir / "benchmark_v3.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(counts, ensure_ascii=False))


if __name__ == "__main__":
    main()
