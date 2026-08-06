from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path

import fitz
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

from .model import Crop, Line, Page


def norm(value: str) -> str:
    value = unicodedata.normalize("NFD", value.upper().replace("Đ", "D"))
    value = "".join(c for c in value if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", value).strip()


RULES = {
    "assessment": ("BANG DANH GIA UNG VIEN SO TUYEN", "BAN SO TUYEN", "TONG DIEM"),
    "checklist": ("THONG TIN UNG VIEN", "VI TRI DU TUYEN"),
    "resume": ("LY LICH UNG VIEN", "TOM TAT QUA TRINH", "THONG TIN GIA DINH",
               "ANH,CHI EM RUOT", "ANH CHI EM RUOT", "NHUNG THONG TIN KHAC"),
    "cv": ("MUC TIEU NGHE NGHIEP", "HOAT DONG NGOAI KHOA", "MUA HE XANH",
           "XUAN TINH NGUYEN", "HIEN MAU", "SINH VIEN 5 TOT"),
    "degree": ("BANG CU NHAN", "DEGREE OF BACHELOR", "CHUNG NHAN TOT NGHIEP"),
    "language": ("CHUNG CHI NGOAI NGU", "IELTS", "TOEIC", "VSTEP", "JLPT",
                 "TOPIK", "HSK", "DELF"),
    "it": ("UNG DUNG CONG NGHE THONG TIN", "CHUNG CHI TIN HOC"),
    "health": ("IV. KET LUAN", "PHAN LOAI SUC KHOE", "CAC BENH TAT"),
    "identity": ("CAN CUOC CONG DAN", "GIAY KHAI SINH"),
}


def classify(text: str) -> list[str]:
    value = norm(text)
    return [tag for tag, anchors in RULES.items() if any(x in value for x in anchors)]


def render(page: fitz.Page, dpi: int = 150, rgb: bool = False) -> Image.Image:
    pix = page.get_pixmap(dpi=dpi, colorspace=fitz.csRGB if rgb else fitz.csGRAY,
                          alpha=False)
    return Image.frombytes("RGB" if rgb else "L", (pix.width, pix.height), pix.samples)


def _ocr(image: Image.Image) -> list[Line]:
    exe = shutil.which("tesseract")
    if not exe:
        raise RuntimeError("Không tìm thấy tesseract")
    prepared = ImageEnhance.Sharpness(
        ImageOps.autocontrast(image.convert("L"), cutoff=1)).enhance(1.2)
    buf = io.BytesIO()
    prepared.save(buf, "PNG")
    proc = subprocess.run(
        [exe, "stdin", "stdout", "-l", "vie+eng", "--psm", "6", "tsv"],
        input=buf.getvalue(), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode:
        raise RuntimeError(proc.stderr.decode(errors="replace"))
    rows = csv.DictReader(io.StringIO(proc.stdout.decode(errors="replace")),
                          delimiter="\t", quoting=csv.QUOTE_NONE)
    grouped: dict[tuple[str, ...], list[dict]] = {}
    for row in rows:
        text = (row.get("text") or "").strip()
        try:
            conf = float(row.get("conf") or -1)
        except ValueError:
            conf = -1
        if text and conf >= 0:
            key = tuple(row.get(x, "") for x in
                        ("page_num", "block_num", "par_num", "line_num"))
            grouped.setdefault(key, []).append(row | {"_conf": conf})
    result = []
    for words in grouped.values():
        words.sort(key=lambda x: int(x.get("left") or 0))
        left = min(int(x["left"]) for x in words)
        top = min(int(x["top"]) for x in words)
        right = max(int(x["left"]) + int(x["width"]) for x in words)
        bottom = max(int(x["top"]) + int(x["height"]) for x in words)
        weight = sum(max(1, len(x["text"])) for x in words)
        conf = sum(x["_conf"] * max(1, len(x["text"])) for x in words) / weight / 100
        result.append(Line(" ".join(x["text"] for x in words), conf,
                           (left, top, right, bottom)))
    return sorted(result, key=lambda x: (x.bbox[1], x.bbox[0]))


def scan(path: Path, cache_dir: Path, dpi: int = 150) -> tuple[list[Page], bool]:
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache = cache_dir / f"{digest}-dpi{dpi}-v3.json"
    legacy = cache_dir.parent / ".ocr_cache" / f"{digest}-dpi{dpi}-v2.json"
    if not cache.exists() and legacy.exists():
        raw = json.loads(legacy.read_text(encoding="utf-8"))
        migrated = [{
            "number": x["number"], "width": x["width"], "height": x["height"],
            "text": x["text"], "lines": x.get("lines", []),
        } for x in raw]
        cache.write_text(json.dumps(migrated, ensure_ascii=False), encoding="utf-8")
    if cache.exists():
        raw = json.loads(cache.read_text(encoding="utf-8"))
        return [
            Page(x["number"], x["width"], x["height"], x["text"],
                 [Line(**line) for line in x["lines"]], classify(x["text"]))
            for x in raw
        ], True
    doc = fitz.open(path)
    pages = []
    try:
        for i, pdf_page in enumerate(doc):
            image = render(pdf_page, dpi)
            lines = _ocr(image)
            text = "\n".join(x.text for x in lines)
            pages.append(Page(i + 1, image.width, image.height, text, lines,
                              classify(text)))
    finally:
        doc.close()
    cache.write_text(json.dumps([
        {
            "number": p.number, "width": p.width, "height": p.height,
            "text": p.text, "lines": [
                {"text": x.text, "confidence": x.confidence, "bbox": x.bbox}
                for x in p.lines
            ],
        } for p in pages
    ], ensure_ascii=False), encoding="utf-8")
    return pages, False


def _anchor_y(page: Page, needles: tuple[str, ...]) -> float | None:
    for line in page.lines:
        if any(x in norm(line.text) for x in needles):
            return line.bbox[1] / max(1, page.height)
    return None


def build_crops(pdf: Path, pages: list[Page], dpi: int = 220) -> list[Crop]:
    doc = fitz.open(pdf)
    crops: list[Crop] = []

    def add(page: Page, kind: str, box: tuple[float, float, float, float]) -> None:
        image = render(doc[page.number - 1], dpi, rgb=True)
        x1, y1, x2, y2 = box
        region = image.crop((int(x1 * image.width), int(y1 * image.height),
                             int(x2 * image.width), int(y2 * image.height)))
        crops.append(Crop(f"{kind}_p{page.number:02d}", page.number, kind, box, region))

    try:
        for page in pages:
            tags = set(page.tags)
            if "assessment" in tags:
                # Only the final assessment page contains the signed date,
                # interviewers and department. Intermediate score pages share
                # the same tag but are dangerous distractors.
                if "BAN SO TUYEN" in norm(page.text):
                    add(page, "interview_score_date", (0.48, 0.42, 1, 0.68))
                    add(page, "interviewers", (0, 0.57, 1, 0.86))
                    add(page, "department", (0, 0.82, 1, 0.93))
            if "checklist" in tags:
                add(page, "candidate_notes", (0, 0.42, 1, 1))
            if "resume" in tags:
                qy = _anchor_y(page, ("TOM TAT QUA TRINH",))
                gy = _anchor_y(page, ("THONG TIN GIA DINH", "ANH,CHI EM RUOT"))
                if qy is not None:
                    add(page, "resume_history",
                        (0, max(0, qy - .025), 1, min(1, (gy or .72) + .01)))
                if gy is not None:
                    add(page, "family", (0, max(0, gy - .025), 1, 1))
                elif qy is None and "NHUNG THONG TIN KHAC" in norm(page.text):
                    add(page, "family", (0, 0, 1, 1))
            if "cv" in tags:
                add(page, "cv_activity", (0, 0, 1, 1))
            if tags & {"degree", "language", "it", "identity"} \
                    and not tags & {"assessment", "checklist", "resume"}:
                add(page, "identity_education", (0, 0, 1, 1))
            if "health" in tags:
                hy = _anchor_y(page, ("IV. KET LUAN", "CAC BENH TAT"))
                start = max(0, (hy if hy is not None else 0) - .03)
                add(page, "health", (0, start, 1, min(1, start + .58)))
    finally:
        doc.close()
    return crops


def page_hires(pdf: Path, page_number: int, dpi: int = 300) -> Image.Image:
    """Render lại 1 trang cụ thể ở DPI cao (RGB, không downscale/gộp) — dùng
    cho mọi lượt reread/completeness cần đọc chữ nhỏ/viết tay chính xác hơn
    crop dpi=220 mặc định của build_crops."""
    doc = fitz.open(pdf)
    try:
        return render(doc[page_number - 1], dpi, rgb=True)
    finally:
        doc.close()


def crop_hires(pdf: Path, crop: Crop, dpi: int = 300) -> Image.Image:
    """Render lại ĐÚNG vùng của 1 crop ở dpi cao, KHÔNG qua contact_sheet.

    contact_sheet ép mọi crop về tile_w=1400 -> trang A4 render dpi=220
    (1819px) bị hạ còn ~169 dpi hiệu dụng. Đã đo thực tế ở mức đó nemotron
    đọc sai dấu tiếng Việt cả với chữ IN nét căng: 'Tây Thạnh'->'Tôy Thơ',
    'TP. Hồ Chí Minh'->'TP.Hố Chí Nh', 'Sắc thu'->'Sắc thức'. Gọi riêng từng
    crop ở dpi=300 giữ nguyên nét (đổi lại thêm ~2 lượt VLM/hồ sơ)."""
    doc = fitz.open(pdf)
    try:
        image = render(doc[crop.page - 1], dpi, rgb=True)
    finally:
        doc.close()
    x1, y1, x2, y2 = crop.box
    return image.crop((int(x1 * image.width), int(y1 * image.height),
                       int(x2 * image.width), int(y2 * image.height)))


def footer_hires(pdf: Path, pages: list[Page], dpi: int = 300) -> Image.Image | None:
    """Ảnh ĐỘ NÉT CAO của footer trang đánh giá (Khoa dự kiến + khối chữ ký) —
    KHÔNG downscale/gộp như contact_sheet. Chữ viết tay ('Gây mê - Hồi sức Sản
    Phụ khoa' + tên người sơ vấn) cần giữ nguyên độ phân giải mới đọc đúng.
    Chỉ lấy trang assessment thật sự có khối 'BAN SO TUYEN'."""
    target = next((p for p in pages
                   if "assessment" in p.tags and "BAN SO TUYEN" in norm(p.text)), None)
    if target is None:
        return None
    doc = fitz.open(pdf)
    try:
        image = render(doc[target.number - 1], dpi, rgb=True)
    finally:
        doc.close()
    h = image.height
    return image.crop((0, int(h * 0.52), image.width, h))


# Packet đi qua contact_sheet (gộp nhiều crop nhỏ vào 1 ảnh, 1 lượt VLM).
# CHỈ dùng cho nhóm field đơn — chấp nhận hạ nét vì các crop này nhỏ/thoáng.
# 3 nhóm lặp (resume_history/family/cv_activity) KHÔNG ở đây nữa: chúng là
# bảng dày, đọc bằng crop_hires từng crop một (xem GROUP_CROP_KINDS/pipeline).
PACKETS = {
    "identity_education": {"identity_education"},
    "interview": {"interview_score_date", "interviewers", "department",
                  "candidate_notes"},
    "health": {"health"},
}

# Nhóm lặp: mỗi crop 1 lượt VLM riêng ở dpi cao, prompt riêng theo đúng vùng.
# Trước đây gộp resume_history+family vào 1 packet "resume_family" -> khi trang
# chỉ có bảng quá trình, prompt vẫn hỏi cả GD nên model BỊA ra người thân
# (đã gặp: "Chồng / Nguyễn Văn Nam / 1995" trong khi ô gạch chéo để trống).
GROUP_CROP_KINDS = ("resume_history", "family", "cv_activity")


def contact_sheet(crops: list[Crop], packet: str, max_items: int = 10) -> Image.Image | None:
    selected = [x for x in crops if x.kind in PACKETS[packet]][:max_items]
    if not selected:
        return None
    columns = 1 if packet in {"resume_family", "cv", "health"} else 2
    tile_w, label_h, gap = (1400 if columns == 1 else 1050), 72, 18
    tiles = []
    for crop in selected:
        image = crop.image.copy().convert("RGB")
        scale = min(1, tile_w / image.width)
        image = image.resize((round(image.width * scale), round(image.height * scale)),
                             Image.Resampling.LANCZOS)
        tiles.append((crop, image))
    row_heights = []
    for start in range(0, len(tiles), columns):
        row_heights.append(max(label_h + image.height
                               for _, image in tiles[start:start + columns]))
    total_h = sum(x + gap for x in row_heights) + gap
    sheet = Image.new("RGB", (columns * tile_w + (columns + 1) * gap,
                              total_h), "white")
    draw = ImageDraw.Draw(sheet)
    font_path = "/System/Library/Fonts/Supplemental/Arial.ttf"
    try:
        font = ImageFont.truetype(font_path, 30)
    except OSError:
        font = ImageFont.load_default()
    y = gap
    for row_index, start in enumerate(range(0, len(tiles), columns)):
        for col, (crop, image) in enumerate(tiles[start:start + columns]):
            x = gap + col * (tile_w + gap)
            draw.rectangle((x, y, x + tile_w, y + label_h), fill="#E8EEF8")
            draw.text((x + 12, y + 13),
                      f"[{crop.crop_id}] page={crop.page} kind={crop.kind}",
                      fill="black", font=font)
            sheet.paste(image, (x, y + label_h))
        y += row_heights[row_index] + gap
    return sheet


def review_sheet(crops: list[Crop], crop_ids: set[str]) -> Image.Image | None:
    selected = [x for x in crops if x.crop_id in crop_ids][:8]
    if not selected:
        return None
    # Reuse the same rendering contract through a temporary packet membership.
    tile_w, label_h, gap = 1400, 55, 18
    tiles = []
    for crop in selected:
        image = crop.image.copy().convert("RGB")
        scale = min(1, tile_w / image.width)
        image = image.resize((round(image.width * scale), round(image.height * scale)),
                             Image.Resampling.LANCZOS)
        tiles.append((crop, image))
    total_h = sum(label_h + x.height + gap for _, x in tiles) + gap
    sheet = Image.new("RGB", (tile_w + 2 * gap, total_h), "white")
    draw = ImageDraw.Draw(sheet)
    y = gap
    for crop, image in tiles:
        draw.rectangle((gap, y, tile_w + gap, y + label_h), fill="#FFF2CC")
        draw.text((gap + 12, y + 13), f"[{crop.crop_id}] VERIFY",
                  fill="black", font=ImageFont.load_default())
        y += label_h
        sheet.paste(image, (gap, y))
        y += image.height + gap
    return sheet
