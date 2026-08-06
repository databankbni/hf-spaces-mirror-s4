from __future__ import annotations

import re
import unicodedata
from collections import defaultdict

from .models import Evidence


def _key(value: str) -> str:
    value = unicodedata.normalize("NFD", value.upper())
    value = "".join(c for c in value if unicodedata.category(c) != "Mn")
    value = value.replace("Đ", "D")
    return re.sub(r"\W+", "", value)


def resolve(evidence: list[Evidence]) -> tuple[dict, list[str]]:
    by_field: dict[str, list[Evidence]] = defaultdict(list)
    for item in evidence:
        if item.value.strip():
            by_field[item.field].append(item)

    single: dict[str, str] = {}
    flags: list[str] = []
    for field, items in by_field.items():
        groups: dict[str, list[Evidence]] = defaultdict(list)
        for item in items:
            groups[_key(item.value)].append(item)
        ranked = sorted(
            groups.values(),
            key=lambda group: (sum(i.confidence for i in group), max(i.confidence for i in group), len(group)),
            reverse=True,
        )
        winner = max(ranked[0], key=lambda item: item.confidence)
        single[field] = winner.value
        if len(ranked) > 1:
            alternatives = [max(g, key=lambda i: i.confidence) for g in ranked[1:]]
            strong = [a for a in alternatives if a.confidence >= .5]
            if strong:
                detail = "; ".join(f"trang {a.page}: '{a.value}' ({a.confidence:.2f})" for a in strong)
                flags.append(f"{field}: chọn '{winner.value}' từ trang {winner.page}; nguồn khác: {detail}")

    # Excel only has Năm sinh, but keeping Ngày sinh in evidence is useful.
    single.pop("Ngày sinh", None)
    return {"single": single, "QT": [], "GD": [], "NK": [], "flags": flags}, flags
