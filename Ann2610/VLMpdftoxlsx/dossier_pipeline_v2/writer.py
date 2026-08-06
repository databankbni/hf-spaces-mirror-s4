"""
Tầng ghi kết quả — tầng 3 của pipeline (sau classify + extract).

Đọc 1+ file candidate.json (output của vlm_pipeline.py, xem
CandidateRecord.to_dict()) và ghi vào bản sao Template.xlsx. Mỗi ứng viên
chiếm ĐÚNG 1 DÒNG — 3 khối lặp QT/GD/NK (quá trình học tập/làm việc, thông
tin gia đình, ngoại khoá/NCKH) được GỘP thành text nhiều dòng trong ĐÚNG 1 Ô
(mỗi phần tử 1 dòng con trong ô, ngăn cách bằng "\\n"), không trải ra nhiều
dòng Excel như bản cũ — khớp Template.xlsx hiện tại chỉ có 3 cột "Tóm tắt...".
Ô nằm trong rec["flags"] (chốt kiểm tra chéo Họ tên/Năm sinh lệch giữa các
trang) được tô vàng kèm comment giải thích để người duyệt Excel chú ý.

Vị trí cột được ĐỌC ĐỘNG từ hàng tiêu đề (HEADER_ROW) của chính file đang ghi,
KHÔNG hard-code theo vị trí cố định — để không bị lệch cột nếu Template.xlsx
thay đổi cấu trúc (thêm/xóa/đổi thứ tự cột) sau này.

Sử dụng:
    python writer.py candidate1.json candidate2.json ... \\
        --template Template.xlsx --output KetQua.xlsx

Nếu --output đã tồn tại, ghi TIẾP vào dòng trống đầu tiên (không ghi đè) —
cho phép chạy nhiều batch ứng viên nối tiếp nhau vào cùng 1 file kết quả.
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, PatternFill
from openpyxl.worksheet.worksheet import Worksheet

CROSS_CHECK_FIELDS = ["Năm sinh"]  # phải khớp CROSS_CHECK_FIELDS trong vlm_pipeline.py

SHEET_NAME = "01_NhapLieu_1Sheet"
HEADER_ROW = 2
FIRST_DATA_ROW = HEADER_ROW + 1
STT_COLUMN_NAME = "STT"

FLAG_FILL = PatternFill(start_color="FFFF00", end_color="FFFF00", fill_type="solid")
SUMMARY_ALIGN = Alignment(wrap_text=True, vertical="top")


def _year_range(start, end) -> str | None:
    start, end = (str(start).strip() if start else ""), (str(end).strip() if end else "")
    if not start and not end:
        return None
    return f"{start or '?'}-{end or '?'}"


def _join_parts(parts: list) -> str | None:
    parts = [str(p).strip() for p in parts if p]
    return " | ".join(parts) if parts else None


# 3 khối lặp trong candidate.json (key cố định, do vlm_pipeline.py sinh ra —
# xem REPEATING_GROUPS) -> tên cột "Tóm tắt..." tương ứng trong Template.xlsx
# hiện tại, và cách gộp 1 phần tử (1 dòng con trong ô) thành text.
GROUP_SUMMARY_COLUMNS: dict[str, str] = {
    "QT": "Tóm tắt quá trình",
    "GD": "Tóm tắt thông tin gia đình",
    "NK": "Tóm tắt thông tin ngoại khoá / nghiên cứu khoa học",
}

GROUP_LINE_FORMATTERS = {
    "QT": lambda r: _join_parts([
        r.get("Quá trình_Loại"),
        _year_range(r.get("Quá trình_Từ"), r.get("Quá trình_Đến")),
        r.get("Quá trình_Đơn vị/Trường/Cơ quan"),
        r.get("Quá trình_Ngành/Vị trí/Nội dung"),
    ]),
    "GD": lambda r: _join_parts([
        r.get("Gia đình_Quan hệ"),
        r.get("Gia đình_Họ tên"),
        r.get("Gia đình_Năm sinh"),
        r.get("Gia đình_Nghề nghiệp"),
        r.get("Gia đình_Địa chỉ"),
    ]),
    "NK": lambda r: _join_parts([
        r.get("Ngoại khoá_Thời gian"),
        r.get("Ngoại khoá_Nội dung hoạt động"),
        r.get("Ngoại khoá_Vai trò/Kết quả"),
    ]),
}


def _format_group_summary(group_key: str, rows: list[dict]) -> str | None:
    fmt = GROUP_LINE_FORMATTERS[group_key]
    lines = [fmt(r) for r in rows]
    lines = [line for line in lines if line]
    return "\n".join(lines) if lines else None


def _load_column_index(ws: Worksheet) -> dict[str, int]:
    """Đọc tên cột thật từ HEADER_ROW của chính file đang ghi -> {tên cột: số
    cột}. Cột nào có trong candidate.json nhưng không có trong file (VD người
    dùng đã xóa cột đó khỏi Template.xlsx) sẽ tự bị bỏ qua khi ghi, không lỗi."""
    idx: dict[str, int] = {}
    for col in range(1, ws.max_column + 1):
        name = ws.cell(row=HEADER_ROW, column=col).value
        if name:
            idx[str(name).strip()] = col
    return idx


def _open_or_create(output_path: Path, template_path: Path):
    if not output_path.exists():
        shutil.copy(template_path, output_path)
    wb = load_workbook(output_path)
    return wb, wb[SHEET_NAME]


def _next_free_row(ws: Worksheet, col_index: dict[str, int]) -> int:
    """Dòng trống đầu tiên (dựa vào cột STT) để ghi tiếp, không ghi đè."""
    stt_col = col_index[STT_COLUMN_NAME]
    row = FIRST_DATA_ROW
    while ws.cell(row=row, column=stt_col).value is not None:
        row += 1
    return row


def _next_stt(ws: Worksheet, col_index: dict[str, int]) -> int:
    """STT tự tăng — lấy STT lớn nhất đã ghi trong file (nếu ghi tiếp) + 1."""
    stt_col = col_index[STT_COLUMN_NAME]
    max_stt = 0
    row = FIRST_DATA_ROW
    while True:
        v = ws.cell(row=row, column=stt_col).value
        if v is None:
            break
        if isinstance(v, (int, float)):
            max_stt = max(max_stt, int(v))
        row += 1
    return max_stt + 1


def _key_for_flag(flag_text: str) -> str | None:
    """rec.flags chỉ sinh ra từ CROSS_CHECK_FIELDS (xem CandidateRecord.apply_single),
    format cố định '[Trang N] {key} lệch: ...' -> dò key bằng khớp chuỗi con."""
    for key in CROSS_CHECK_FIELDS:
        if f"{key} lệch" in flag_text:
            return key
    return None


def write_candidate(ws: Worksheet, col_index: dict[str, int], candidate: dict,
                     start_row: int, stt: int) -> int:
    """Ghi 1 ứng viên vào ĐÚNG 1 dòng (start_row). Trả về dòng kế tiếp."""
    single: dict = candidate.get("single", {})
    flags: list[str] = candidate.get("flags", [])

    ws.cell(row=start_row, column=col_index[STT_COLUMN_NAME], value=stt)
    for key, value in single.items():
        col = col_index.get(key)
        if col is None:
            continue  # cột lạ không có trong template -> bỏ qua an toàn
        if isinstance(value, list):
            # model đôi khi trả mảng cho cột đơn có nội dung nhiều ý (VD ghi chú
            # sức khỏe) dù được hỏi 1 giá trị -> gộp lại vì ô Excel không giữ được list
            value = "; ".join(str(v) for v in value if v)
        ws.cell(row=start_row, column=col, value=value)

    # --- 3 khối lặp: gộp mỗi khối vào ĐÚNG 1 ô (nhiều dòng con trong ô) ---
    for group_key, summary_col_name in GROUP_SUMMARY_COLUMNS.items():
        col = col_index.get(summary_col_name)
        if col is None:
            continue  # cột "Tóm tắt..." đã bị xóa/đổi tên khỏi template -> bỏ qua an toàn
        summary = _format_group_summary(group_key, candidate.get(group_key, []))
        if summary is None:
            continue
        cell = ws.cell(row=start_row, column=col, value=summary)
        cell.alignment = SUMMARY_ALIGN

    # --- flags: tô vàng + comment trên ô cột tương ứng ---
    for flag_text in flags:
        key = _key_for_flag(flag_text)
        col = col_index.get(key) if key else None
        if col is None:
            continue
        cell = ws.cell(row=start_row, column=col)
        cell.fill = FLAG_FILL
        cell.comment = Comment(flag_text, "vlm_pipeline.py")

    return start_row + 1


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate_json", nargs="+", type=Path,
                         help="1+ file candidate.json (output extract.py)")
    parser.add_argument("--template", type=Path, default=Path("Template.xlsx"),
                         help="Đường dẫn Template.xlsx gốc (chỉ dùng khi --output chưa tồn tại)")
    parser.add_argument("--output", type=Path, default=Path("KetQua.xlsx"),
                         help="File Excel kết quả (ghi tiếp nếu đã tồn tại)")
    args = parser.parse_args()

    if not args.output.exists() and not args.template.exists():
        raise SystemExit(f"Không tìm thấy template: {args.template}")

    wb, ws = _open_or_create(args.output, args.template)
    col_index = _load_column_index(ws)
    row = _next_free_row(ws, col_index)
    stt = _next_stt(ws, col_index)

    for path in args.candidate_json:
        candidate = json.loads(path.read_text(encoding="utf-8"))
        row = write_candidate(ws, col_index, candidate, row, stt)
        stt += 1
        print(f"Đã ghi {path.name} -> kết thúc ở dòng {row - 1}")

    wb.save(args.output)
    print(f"\nXong: {len(args.candidate_json)} ứng viên -> {args.output}")


if __name__ == "__main__":
    main()
