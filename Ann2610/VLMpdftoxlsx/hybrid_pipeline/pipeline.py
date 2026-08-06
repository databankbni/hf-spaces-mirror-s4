from __future__ import annotations

import json
from pathlib import Path

import fitz

from .classifier import classify
from .extractors import extract_all
from .models import PageResult
from .ocr import ocr_lines, render_page
from .resolver import resolve


def parse_page_spec(spec: str | None, total: int) -> list[int]:
    if not spec:
        return list(range(total))
    pages: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            start, end = map(int, part.split("-", 1))
            pages.update(range(start - 1, end))
        else:
            pages.add(int(part) - 1)
    invalid = [p + 1 for p in pages if p < 0 or p >= total]
    if invalid:
        raise ValueError(f"Trang ngoài phạm vi 1-{total}: {invalid}")
    return sorted(pages)


def process(pdf_path: Path, dpi: int = 200, page_spec: str | None = None,
            verbose: bool = False, use_vlm: bool = False,
            vlm_model: str | None = None) -> dict:
    doc = fitz.open(pdf_path)
    pages: list[PageResult] = []
    try:
        selected = parse_page_spec(page_spec, len(doc))
        for index in selected:
            image = render_page(doc[index], dpi=dpi)
            lines = ocr_lines(image)
            text = "\n".join(line.text for line in lines)
            doc_type, confidence, anchors = classify(text)
            result = PageResult(index + 1, doc_type, confidence, text, anchors,
                                image.width, image.height, lines)
            pages.append(result)
            if verbose:
                print(f"Trang {index + 1:>2}: {doc_type:<28} conf={confidence:.2f} anchors={anchors}")
    finally:
        doc.close()

    evidence, review = extract_all(pages)
    candidate, _ = resolve(evidence)

    vlm_stats: dict | None = None
    if use_vlm:
        # Import trong nhánh này để pipeline OCR thuần vẫn chạy được khi máy
        # KHÔNG cấu hình VLM (không đặt VLM_API_KEY, không mạng...).
        from .vlm_fill import fill_reviews
        if verbose:
            print("→ Tầng VLM: lấp các field/bảng OCR bỏ trống...")
        vlm_stats = fill_reviews(pdf_path, pages, review, candidate,
                                 model=vlm_model, verbose=verbose)
        if verbose:
            print(f"  VLM: {vlm_stats['vlm_calls']} lượt gọi, "
                  f"điền {len(vlm_stats['filled'])} mục, {len(vlm_stats['failed'])} lỗi")

    result = {
        "candidate": candidate,
        "evidence": [item.to_dict() for item in evidence]
                    + (vlm_stats["vlm_evidence"] if vlm_stats else []),
        "pages": [page.public_dict() for page in pages],
        "review": [item.__dict__ for item in review],
    }
    if vlm_stats is not None:
        result["vlm_stats"] = {k: v for k, v in vlm_stats.items() if k != "vlm_evidence"}
    return result


def write_outputs(result: dict, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    files = [
        ("candidate", "candidate.json"),
        ("evidence", "evidence.json"),
        ("pages", "pages.json"),
        ("review", "review.json"),
    ]
    if "vlm_stats" in result:
        files.append(("vlm_stats", "vlm_stats.json"))
    for key, filename in files:
        (output_dir / filename).write_text(
            json.dumps(result[key], ensure_ascii=False, indent=2), encoding="utf-8"
        )
