from __future__ import annotations

import shutil
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, PatternFill

from .model import Candidate


SHEET = "01_NhapLieu_1Sheet"
HEADER_ROW = 2
YELLOW = PatternFill("solid", fgColor="FFFF00")
GREEN = PatternFill("solid", fgColor="C6EFCE")  # xanh lá nhạt: đổ thêm best-effort
WRAP = Alignment(wrap_text=True, vertical="top")
NEEDS_REVIEW = "Cần kiểm tra"


def _review_comment(reason: str, value: object) -> str:
    text = str(value or "").strip()
    suffix = f"\nGợi ý máy (không phải dữ liệu đã xác minh): {text}" if text else ""
    return reason + suffix
GROUP_COLUMNS = {
    "QT": "Tóm tắt quá trình",
    "GD": "Tóm tắt thông tin gia đình",
    "NK": "Tóm tắt thông tin ngoại khoá / nghiên cứu khoa học",
}


def _join(parts: list[object]) -> str:
    return " | ".join(str(x).strip() for x in parts if x not in (None, ""))


def _summary(group: str, rows: list[dict]) -> str:
    values = []
    for row in rows:
        if group == "QT":
            period = _join([row.get("Quá trình_Từ"), row.get("Quá trình_Đến")])
            if period:
                period = period.replace(" | ", "-")
            values.append(_join([
                row.get("Quá trình_Loại"), period,
                row.get("Quá trình_Đơn vị/Trường/Cơ quan"),
                row.get("Quá trình_Ngành/Vị trí/Nội dung")]))
        elif group == "GD":
            values.append(_join([
                row.get("Gia đình_Quan hệ"), row.get("Gia đình_Họ tên"),
                row.get("Gia đình_Năm sinh"), row.get("Gia đình_Nghề nghiệp"),
                row.get("Gia đình_Địa chỉ")]))
        else:
            values.append(_join([
                row.get("Ngoại khoá_Thời gian"),
                row.get("Ngoại khoá_Nội dung hoạt động"),
                row.get("Ngoại khoá_Vai trò/Kết quả")]))
    return "\n".join(x for x in values if x)


def write(candidates: list[Candidate], template: Path, output: Path) -> None:
    shutil.copy(template, output)
    wb = load_workbook(output)
    ws = wb[SHEET]
    columns = {
        str(ws.cell(HEADER_ROW, col).value).strip(): col
        for col in range(1, ws.max_column + 1)
        if ws.cell(HEADER_ROW, col).value
    }
    for index, candidate in enumerate(candidates, 1):
        row = HEADER_ROW + index
        ws.cell(row, columns["STT"], index)
        for field, value in candidate.single.items():
            if field not in columns:
                continue
            cell = ws.cell(row, columns[field], value)
            status = candidate.status.get(field)
            if status == "green":
                cell.value = NEEDS_REVIEW
                cell.fill = GREEN
                cell.comment = Comment(
                    _review_comment(
                        candidate.review.get(
                            field, "Đổ thêm (best-effort) — kiểm tra kỹ"),
                        value),
                    "pipeline_v3")
            elif status == "yellow":
                cell.value = NEEDS_REVIEW
                cell.fill = YELLOW
                cell.comment = Comment(
                    _review_comment(
                        candidate.review.get(field, "Cần kiểm tra"), value),
                    "pipeline_v3")
        for group, heading in GROUP_COLUMNS.items():
            if heading not in columns:
                continue
            cell = ws.cell(row, columns[heading],
                           _summary(group, candidate.groups[group]) or None)
            cell.alignment = WRAP
            if candidate.status.get(group) == "yellow":
                suggestion = cell.value
                cell.value = NEEDS_REVIEW
                cell.fill = YELLOW
                cell.comment = Comment(
                    _review_comment(
                        candidate.review.get(group, "Cần kiểm tra"), suggestion),
                    "pipeline_v3")
            elif cell.value is None:
                cell.value = NEEDS_REVIEW
                cell.fill = YELLOW
                cell.comment = Comment(
                    "Không đọc được hoặc hồ sơ không có dữ liệu; cần xác nhận",
                    "pipeline_v3")
        # Không để ô trống gây hiểu nhầm là hồ sơ không có dữ liệu. Chuỗi
        # "Cần kiểm tra" là trạng thái abstain, KHÔNG phải dữ liệu được suy
        # đoán; ô vẫn tô vàng và có comment giải thích.
        for field in columns:
            if field in {"STT", *GROUP_COLUMNS.values()}:
                continue
            if field not in candidate.single:
                cell = ws.cell(row, columns[field])
                cell.value = NEEDS_REVIEW
                cell.fill = YELLOW
                cell.comment = Comment("Không đọc được giá trị", "pipeline_v3")
    wb.save(output)
