from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


SINGLE_FIELDS = [
    "Họ tên", "Năm sinh", "Vị trí tuyển dụng", "Khoa dự kiến tuyển dụng",
    "Thông tin ứng viên", "Năm tốt nghiệp", "Xếp loại tốt nghiệp",
    "Người sơ vấn", "Ngày sơ vấn", "Kết quả sơ vấn",
    "Bằng cấp chuyên môn", "Nơi đào tạo", "Ngoại ngữ", "Vi tính",
    "Tình trạng hôn nhân", "Sức khoẻ_Kết luận/Phân loại",
    "Sức khoẻ_Bệnh lý kèm theo/Khuyến nghị",
]

# Tên cột 3 khối lặp — PHẢI khớp đúng key trong observations() (vlm.py) và
# _summary() (excel.py). Nguồn dùng chung duy nhất cho webapp dựng bảng sửa
# trên frontend, tránh chép tay 2 nơi dễ lệch nhau.
REPEATING_GROUPS: dict[str, list[str]] = {
    "QT": ["Quá trình_Loại", "Quá trình_Từ", "Quá trình_Đến",
           "Quá trình_Đơn vị/Trường/Cơ quan", "Quá trình_Ngành/Vị trí/Nội dung"],
    "GD": ["Gia đình_Quan hệ", "Gia đình_Họ tên", "Gia đình_Năm sinh",
           "Gia đình_Nghề nghiệp", "Gia đình_Địa chỉ"],
    "NK": ["Ngoại khoá_Thời gian", "Ngoại khoá_Nội dung hoạt động",
           "Ngoại khoá_Vai trò/Kết quả"],
}


@dataclass
class Line:
    text: str
    confidence: float
    bbox: tuple[int, int, int, int]


@dataclass
class Page:
    number: int
    width: int
    height: int
    text: str
    lines: list[Line]
    tags: list[str]


@dataclass
class Crop:
    crop_id: str
    page: int
    kind: str
    box: tuple[float, float, float, float]
    image: Any = field(repr=False)


@dataclass
class Observation:
    field: str
    value: str
    source: str
    crop_id: str
    confidence: float
    evidence: str = ""
    certainty: str = "medium"

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Candidate:
    single: dict[str, str] = field(default_factory=dict)
    groups: dict[str, list[dict]] = field(
        default_factory=lambda: {"QT": [], "GD": [], "NK": []})
    confidence: dict[str, float] = field(default_factory=dict)
    status: dict[str, str] = field(default_factory=dict)
    review: dict[str, str] = field(default_factory=dict)
    provenance: dict[str, list[dict]] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "single": self.single,
            "QT": self.groups["QT"],
            "GD": self.groups["GD"],
            "NK": self.groups["NK"],
            "confidence": self.confidence,
            "status": self.status,
            "review": self.review,
            "provenance": self.provenance,
        }
