from __future__ import annotations

import csv
import io
import shutil
import subprocess

import fitz
from PIL import Image, ImageEnhance, ImageOps

from .models import OCRLine


def require_tesseract() -> str:
    executable = shutil.which("tesseract")
    if not executable:
        raise RuntimeError(
            "Không tìm thấy tesseract. macOS: brew install tesseract tesseract-lang"
        )
    return executable


def render_page(page: fitz.Page, dpi: int = 200) -> Image.Image:
    pix = page.get_pixmap(dpi=dpi, colorspace=fitz.csGRAY, alpha=False)
    return Image.frombytes("L", (pix.width, pix.height), pix.samples)


def preprocess(image: Image.Image) -> Image.Image:
    image = ImageOps.autocontrast(image.convert("L"), cutoff=1)
    return ImageEnhance.Sharpness(image).enhance(1.25)


def image_to_png(image: Image.Image) -> bytes:
    buf = io.BytesIO()
    image.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def _run_tesseract(image: Image.Image, output_format: str, psm: int = 6) -> str:
    cmd = [require_tesseract(), "stdin", "stdout", "-l", "vie+eng", "--psm", str(psm)]
    if output_format == "tsv":
        cmd.append("tsv")
    proc = subprocess.run(
        cmd,
        input=image_to_png(preprocess(image)),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode:
        raise RuntimeError(proc.stderr.decode("utf-8", errors="replace").strip())
    return proc.stdout.decode("utf-8", errors="replace")


def ocr_text(image: Image.Image, psm: int = 6) -> str:
    return _run_tesseract(image, "text", psm=psm).strip()


def ocr_lines(image: Image.Image, psm: int = 6) -> list[OCRLine]:
    tsv = _run_tesseract(image, "tsv", psm=psm)
    words: dict[tuple[str, str, str, str], list[dict]] = {}
    # Tesseract does not escape quote characters occurring in OCR text. The
    # default csv parser treats a stray `"` as the start of a multiline field
    # and can swallow hundreds of TSV rows into one OCR line.
    reader = csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE)
    for row in reader:
        text = (row.get("text") or "").strip()
        try:
            conf = float(row.get("conf") or -1)
        except ValueError:
            conf = -1
        if not text or conf < 0:
            continue
        key = tuple(row.get(k, "") for k in ("block_num", "par_num", "line_num", "page_num"))
        words.setdefault(key, []).append(row | {"_conf": conf})

    lines: list[OCRLine] = []
    for rows in words.values():
        rows.sort(key=lambda r: int(r.get("left") or 0))
        left = min(int(r["left"]) for r in rows)
        top = min(int(r["top"]) for r in rows)
        right = max(int(r["left"]) + int(r["width"]) for r in rows)
        bottom = max(int(r["top"]) + int(r["height"]) for r in rows)
        weight = sum(max(1, len(r["text"])) for r in rows)
        confidence = sum(r["_conf"] * max(1, len(r["text"])) for r in rows) / weight
        lines.append(OCRLine(" ".join(r["text"] for r in rows), confidence / 100, (left, top, right, bottom)))
    lines.sort(key=lambda line: (line.bbox[1], line.bbox[0]))
    return lines
