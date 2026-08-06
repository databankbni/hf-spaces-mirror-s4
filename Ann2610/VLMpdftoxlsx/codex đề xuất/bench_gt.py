"""Chấm điểm output pipeline (candidate.json mỗi hồ sơ) theo ground_truth.json
đã xác minh thủ công. Bỏ qua field đánh dấu '(chưa xác minh tay)' / '?'.

Dùng:
  python "codex đề xuất/bench_gt.py" "codex đề xuất/ketqua_v3_final"
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

GT_PATH = Path("/Users/tranhien/3.PDFtoxlsx/hybrid_pipeline/eval/ground_truth.json")

SINGLE = [
    "Họ tên", "Năm sinh", "Vị trí tuyển dụng", "Bằng cấp chuyên môn", "Nơi đào tạo",
    "Năm tốt nghiệp", "Xếp loại tốt nghiệp", "Tình trạng hôn nhân", "Vi tính",
    "Ngoại ngữ", "Kết quả sơ vấn", "Ngày sơ vấn", "Khoa dự kiến tuyển dụng",
    "Người sơ vấn", "Thông tin ứng viên", "Sức khoẻ_Kết luận/Phân loại",
]


def norm(t) -> str:
    if t is None:
        return ""
    t = unicodedata.normalize("NFD", str(t).upper())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn").replace("Đ", "D")
    t = re.sub(r"[\-;,.]", " ", t)  # bỏ dấu câu nối để không tính nhầm là sai
    return re.sub(r"\s+", " ", t).strip()


def gt_skip(v) -> bool:
    s = str(v) if v is not None else ""
    return ("chưa xác minh" in s) or s.strip() == "?"


def match(field: str, expected: str, got: str) -> bool:
    e, a = norm(expected), norm(got)
    if not a:
        return False
    if field in {"Năm sinh", "Năm tốt nghiệp", "Kết quả sơ vấn"}:
        # so 4 số / số điểm: khớp nếu chứa nhau
        en = re.findall(r"\d{2,4}", e)
        an = re.findall(r"\d{2,4}", a)
        return bool(en) and en[0] in an
    return e in a or a in e


def score_dir(out_dir: Path) -> dict:
    gt = json.loads(GT_PATH.read_text(encoding="utf-8"))
    per_field = {f: [0, 0] for f in SINGLE}       # [đúng, có-đáp-án]
    per_cand = {}
    detail = {}
    for name, truth in gt.items():
        if name == "_meta":
            continue
        cj = out_dir / name / "candidate.json"
        if not cj.exists():
            per_cand[name] = "THIẾU candidate.json"
            continue
        cand = json.loads(cj.read_text(encoding="utf-8"))
        single = cand.get("single", {})
        hit = miss = blank = 0
        errs = []
        for f in SINGLE:
            gv = truth.get(f)
            if f not in truth or gt_skip(gv) or gv is None:
                continue
            per_field[f][1] += 1
            got = single.get(f, "")
            if match(f, gv, got):
                hit += 1
                per_field[f][0] += 1
            elif not str(got).strip():
                blank += 1
                errs.append(f"[trống] {f}: cần '{gv}'")
            else:
                miss += 1
                errs.append(f"[sai] {f}: '{got}' ≠ '{gv}'")
        per_cand[name] = f"đúng {hit}, sai {miss}, trống {blank}"
        detail[name] = errs
    return {"per_field": per_field, "per_cand": per_cand, "detail": detail}


def main() -> None:
    out_dir = Path(sys.argv[1] if len(sys.argv) > 1
                   else "codex đề xuất/ketqua_v3_final")
    r = score_dir(out_dir)
    print("=" * 72)
    total_hit = total = 0
    for name, summ in r["per_cand"].items():
        print(f"{name[:34]:36s} {summ}")
        for e in r["detail"].get(name, []):
            print("      ", e[:96])
    print("=" * 72)
    print(f"{'FIELD':40s} đúng/có-đáp-án")
    for f in SINGLE:
        h, t = r["per_field"][f]
        total_hit += h
        total += t
        bar = f"{100 * h // t}%" if t else "-"
        flag = "  <== 0%" if t and h == 0 else ""
        print(f"  {f:38s} {h}/{t}  {bar}{flag}")
    print("-" * 72)
    print(f"  {'TỔNG (single fields)':38s} {total_hit}/{total}  "
          f"{100 * total_hit // total if total else 0}%")


if __name__ == "__main__":
    main()
