from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class OCRLine:
    text: str
    confidence: float
    bbox: tuple[int, int, int, int]


@dataclass
class PageResult:
    page: int
    doc_type: str
    confidence: float
    text: str
    anchors: list[str] = field(default_factory=list)
    width: int = 0
    height: int = 0
    lines: list[OCRLine] = field(default_factory=list)

    def public_dict(self) -> dict[str, Any]:
        result = asdict(self)
        # Full TSV lines make pages.json unnecessarily large. Keep text and
        # classification; evidence already retains relevant source snippets.
        result.pop("lines", None)
        return result


@dataclass
class Evidence:
    field: str
    value: str
    page: int
    method: str
    source_type: str
    confidence: float
    raw_text: str = ""
    bbox: tuple[int, int, int, int] | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ReviewItem:
    page: int
    reason: str
    field: str | None = None
    suggested_action: str = "human_or_vlm_crop"
    bbox: tuple[int, int, int, int] | None = None

