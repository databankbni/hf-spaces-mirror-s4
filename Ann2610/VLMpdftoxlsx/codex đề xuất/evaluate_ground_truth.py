#!/usr/bin/env python3
"""Đánh giá candidate.json theo ground truth đã đọc thủ công từ PDF gốc.

Không dùng file Excel/output cũ làm đáp án. Giá trị có ghi "chưa xác minh"
hoặc "?" bị loại khỏi mẫu số. ``null`` trong ground truth nghĩa là hồ sơ
thật sự không có dữ liệu và được dùng để đo tỷ lệ bịa.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import unicodedata
from pathlib import Path


SINGLE_FIELDS = [
    "Họ tên", "Năm sinh", "Vị trí tuyển dụng", "Bằng cấp chuyên môn",
    "Nơi đào tạo", "Năm tốt nghiệp", "Xếp loại tốt nghiệp",
    "Tình trạng hôn nhân", "Vi tính", "Ngoại ngữ", "Kết quả sơ vấn",
    "Ngày sơ vấn", "Khoa dự kiến tuyển dụng", "Người sơ vấn",
    "Thông tin ứng viên", "Sức khoẻ_Kết luận/Phân loại",
    "Sức khoẻ_Bệnh lý kèm theo/Khuyến nghị",
]
GROUP_KEYS = {
    "QT": {
        "Loại": "Quá trình_Loại", "Từ": "Quá trình_Từ",
        "Đến": "Quá trình_Đến",
        "Đơn vị": "Quá trình_Đơn vị/Trường/Cơ quan",
        "Nội dung": "Quá trình_Ngành/Vị trí/Nội dung",
    },
    "GD": {
        "Quan hệ": "Gia đình_Quan hệ", "Họ tên": "Gia đình_Họ tên",
        "Năm sinh": "Gia đình_Năm sinh",
        "Nghề nghiệp": "Gia đình_Nghề nghiệp",
        "Địa chỉ": "Gia đình_Địa chỉ",
    },
}


def norm(value: object) -> str:
    text = unicodedata.normalize(
        "NFD", str(value or "").upper().replace("Đ", "D"))
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return re.sub(r"[^A-Z0-9]+", " ", text).strip()


def unverified(value: object) -> bool:
    text = str(value or "").lower()
    return value == "?" or "chưa xác minh" in text


def equivalent(expected: object, actual: object) -> bool:
    e, a = norm(expected), norm(actual)
    e = e.replace("KHUNG NANG LUC NGOAI NGU", "KHUNG NLNN")
    a = a.replace("KHUNG NANG LUC NGOAI NGU", "KHUNG NLNN")
    # B1 tương ứng Bậc 3 trong Khung NLNN 6 bậc.
    e = e.replace("B1 KHUNG NLNN", "KHUNG NLNN")
    a = a.replace("B1 KHUNG NLNN", "KHUNG NLNN")
    if not e or not a:
        return e == a
    if e == a or e in a or a in e:
        return True
    # Cho phép khác biệt dấu câu/viết tắt/OCR nhỏ, nhưng không nới đến mức
    # hai tên người hoặc hai mốc thời gian khác nhau vẫn được coi là đúng.
    threshold = .90 if re.search(r"\d", e) else .84
    return difflib.SequenceMatcher(None, e, a).ratio() >= threshold


def candidate_dirs(output_dir: Path) -> dict[str, Path]:
    result = {}
    for path in output_dir.glob("*/candidate.json"):
        result[norm(path.parent.name)] = path
    return result


def row_score(group: str, expected: dict, actual: dict) -> float:
    mapping = GROUP_KEYS[group]
    scores = []
    for gt_key, out_key in mapping.items():
        value = expected.get(gt_key)
        if value in (None, "") or unverified(value):
            continue
        e, a = norm(value), norm(actual.get(out_key))
        if not a:
            scores.append(0.0)
        elif e == a or e in a or a in e:
            scores.append(1.0)
        else:
            scores.append(difflib.SequenceMatcher(None, e, a).ratio())
    return sum(scores) / len(scores) if scores else 0.0


def evaluate(output_dir: Path, gt_path: Path) -> dict:
    truth = json.loads(gt_path.read_text(encoding="utf-8"))
    paths = candidate_dirs(output_dir)
    single = {
        "verified_present": 0, "correct": 0, "wrong": 0, "missing": 0,
        "verified_absent": 0, "correct_absent": 0, "fabricated": 0,
    }
    group_totals = {
        "expected_rows": 0, "actual_rows": 0, "matched_rows": 0,
        "unexpected_rows": 0,
    }
    details = []
    by_status: dict[str, dict[str, int | float | None]] = {}
    for dossier, expected in truth.items():
        if dossier == "_meta":
            continue
        path = paths.get(norm(dossier))
        if path is None:
            details.append({"dossier": dossier, "result": "missing_candidate"})
            continue
        candidate = json.loads(path.read_text(encoding="utf-8"))
        actual_single = candidate.get("single", {})
        statuses = candidate.get("status", {})
        for field in SINGLE_FIELDS:
            if field not in expected or unverified(expected[field]):
                continue
            wanted = expected[field]
            got = actual_single.get(field, "")
            if wanted is None:
                single["verified_absent"] += 1
                if norm(got) in {"", "KHONG", "KHONG CO"}:
                    single["correct_absent"] += 1
                else:
                    single["fabricated"] += 1
                    details.append({
                        "dossier": dossier, "field": field,
                        "expected": None, "actual": got, "result": "fabricated",
                    })
                continue
            single["verified_present"] += 1
            status = statuses.get(field, "unrated")
            bucket = by_status.setdefault(
                status, {"correct": 0, "wrong": 0, "missing": 0})
            if not str(got).strip():
                single["missing"] += 1
                bucket["missing"] += 1
                result = "missing"
            elif equivalent(wanted, got):
                single["correct"] += 1
                bucket["correct"] += 1
                result = "correct"
            else:
                single["wrong"] += 1
                bucket["wrong"] += 1
                result = "wrong"
            if result != "correct":
                details.append({
                    "dossier": dossier, "field": field,
                    "expected": wanted, "actual": got, "result": result,
                })

        for group in ("QT", "GD"):
            expected_rows = expected.get(group)
            if not isinstance(expected_rows, list):
                continue
            actual_rows = candidate.get(group) or []
            group_totals["expected_rows"] += len(expected_rows)
            group_totals["actual_rows"] += len(actual_rows)
            unused = set(range(len(actual_rows)))
            for wanted in expected_rows:
                ranked = sorted(
                    ((row_score(group, wanted, actual_rows[i]), i)
                     for i in unused), reverse=True)
                if ranked and ranked[0][0] >= .72:
                    group_totals["matched_rows"] += 1
                    unused.remove(ranked[0][1])
                else:
                    details.append({
                        "dossier": dossier, "field": group,
                        "expected": wanted, "actual": None,
                        "result": "missing_row",
                    })
            group_totals["unexpected_rows"] += len(unused)
            for index in sorted(unused):
                details.append({
                    "dossier": dossier, "field": group,
                    "expected": None, "actual": actual_rows[index],
                    "result": "unexpected_row",
                })

        expected_nk = expected.get("NK")
        if isinstance(expected_nk, list):
            actual_nk = candidate.get("NK") or []
            group_totals["expected_rows"] += len(expected_nk)
            group_totals["actual_rows"] += len(actual_nk)
            unused = set(range(len(actual_nk)))
            for wanted in expected_nk:
                ranked = []
                for index in unused:
                    row = actual_nk[index]
                    got = " ".join(str(row.get(key, "")) for key in (
                        "Ngoại khoá_Nội dung hoạt động",
                        "Ngoại khoá_Vai trò/Kết quả"))
                    score = difflib.SequenceMatcher(
                        None, norm(wanted), norm(got)).ratio()
                    if norm(wanted) in norm(got) or norm(got) in norm(wanted):
                        score = 1.0
                    ranked.append((score, index))
                ranked.sort(reverse=True)
                if ranked and ranked[0][0] >= .76:
                    group_totals["matched_rows"] += 1
                    unused.remove(ranked[0][1])
                else:
                    details.append({
                        "dossier": dossier, "field": "NK",
                        "expected": wanted, "actual": None,
                        "result": "missing_row",
                    })
            group_totals["unexpected_rows"] += len(unused)
            for index in sorted(unused):
                details.append({
                    "dossier": dossier, "field": "NK",
                    "expected": None, "actual": actual_nk[index],
                    "result": "unexpected_row",
                })

    filled = single["correct"] + single["wrong"]
    single["precision"] = round(single["correct"] / filled, 4) if filled else None
    single["recall"] = round(
        single["correct"] / single["verified_present"], 4
    ) if single["verified_present"] else None
    absent_total = single["verified_absent"]
    single["hallucination_rate_on_absent"] = round(
        single["fabricated"] / absent_total, 4) if absent_total else None
    expected_rows = group_totals["expected_rows"]
    actual_rows = group_totals["actual_rows"]
    group_totals["row_recall"] = round(
        group_totals["matched_rows"] / expected_rows, 4
    ) if expected_rows else None
    group_totals["row_precision"] = round(
        group_totals["matched_rows"] / actual_rows, 4
    ) if actual_rows else None
    for bucket in by_status.values():
        filled = int(bucket["correct"]) + int(bucket["wrong"])
        total = filled + int(bucket["missing"])
        bucket["precision"] = round(
            int(bucket["correct"]) / filled, 4) if filled else None
        bucket["recall"] = round(
            int(bucket["correct"]) / total, 4) if total else None
    return {
        "single": single, "single_by_status": by_status,
        "groups": group_totals, "details": details}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--ground-truth", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    report = evaluate(args.output_dir, args.ground_truth)
    report_path = args.report or args.output_dir / "ground_truth_report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(
        {
            "single": report["single"],
            "single_by_status": report["single_by_status"],
            "groups": report["groups"],
        },
        ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
