from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from .document import norm
from .model import Observation, Page


SPECIALTIES = {
    "HINH ANH Y HOC": "Kỹ thuật hình ảnh y học",
    "MEDICAL IMAGING": "Kỹ thuật hình ảnh y học",
    "XET NGHIEM Y HOC": "Kỹ thuật xét nghiệm y học",
    "MEDICAL LABORATORY": "Kỹ thuật xét nghiệm y học",
    "PHUC HOI CHUC NANG": "Kỹ thuật phục hồi chức năng",
    "REHABILITATION": "Kỹ thuật phục hồi chức năng",
    "DIEU DUONG": "Điều dưỡng",
    "NURSING": "Điều dưỡng",
    "HO SINH": "Hộ sinh",
    "MIDWIFERY": "Hộ sinh",
    "HO LY": "Hộ lý",
}

# Chuyên ngành (chuyên sâu) — ghép SAU ngành để ra vị trí đầy đủ. VD bằng ghi
# "ngành Điều dưỡng chuyên ngành Gây mê hồi sức" -> Bằng cấp = Cử nhân Điều
# dưỡng, Vị trí = Điều dưỡng Gây mê hồi sức.
SUB_SPECIALTIES = {
    "GAY ME HOI SUC": "Gây mê hồi sức",
    "HOI SUC TICH CUC": "Hồi sức tích cực",
    "SAN PHU KHOA": "Sản phụ khoa",
    "NHI KHOA": "Nhi",
}

_CV_ACTIVITY_START = (
    "XEP LOAI HOC LUC", "DAT DANH HIEU", "CHIEN SI",
    "THAM GIA CHUONG TRINH", "THAM GIA HIEN MAU",
)
_CV_ACTIVITY_STOP = (
    "QUA TRINH THUC TAP", "CAC BENH VIEN DA THUC TAP",
    "KY NANG", "MUC TIEU NGHE NGHIEP", "CHUNG CHI",
    "THUC TAP", "KINH NGHIEM LAM VIEC",
)
_CV_ACTIVITY_PHRASE = re.compile(
    r"(Xếp loại học lực|Đạt danh hiệu|Chiến sĩ|"
    r"Tham gia chương trình|Tham gia hiến máu)",
    re.I)


def printed_cv_activities(pages: list[Page]) -> list[dict]:
    """Lấy hoạt động/thành tích chữ IN trực tiếp từ OCR trang CV.

    Vùng này đã đo thực tế Tesseract chép tên riêng/dấu tiếng Việt tốt hơn
    VLM. VLM vẫn hữu ích cho bảng viết tay, nhưng không được phép diễn giải
    lại chuỗi CV rõ nét rồi làm méo "Sắc thu" thành "Sắc thức".
    """
    rows = []
    for page in pages:
        if "cv" not in page.tags:
            continue
        current: list[str] = []

        def flush() -> None:
            if not current:
                return
            text = re.sub(r"\s+", " ", " ".join(current)).strip(" •¢©s-_")
            current.clear()
            if not text:
                return
            years = re.findall(r"\b(?:19|20)\d{2}\b", text)
            period = "-".join(dict.fromkeys(years))
            rows.append({
                "Ngoại khoá_Thời gian": period,
                "Ngoại khoá_Nội dung hoạt động": text,
                "Ngoại khoá_Vai trò/Kết quả": "",
                "_certainty": "high",
                "_crop_id": f"cv_activity_p{page.number:02d}",
                "_source": "ocr_print",
            })

        for raw in page.text.splitlines():
            line = raw.strip()
            nline = re.sub(r"^[^A-Z0-9]+", "", norm(line))
            if any(token in nline for token in _CV_ACTIVITY_STOP):
                flush()
                continue
            if any(token in nline for token in _CV_ACTIVITY_START):
                flush()
                phrase = _CV_ACTIVITY_PHRASE.search(line)
                current.append(line[phrase.start():] if phrase else line)
            elif current:
                # Dòng OCR tiếp theo của cùng bullet thường bị wrap. Dừng khi
                # gặp heading/bullet nội dung khác không thuộc hoạt động.
                if re.match(r"^[•¢©s]\s+", line) and not any(
                        token in nline for token in _CV_ACTIVITY_START):
                    flush()
                else:
                    current.append(line)
        flush()
    # OCR đôi khi tạo hai bản giống nhau từ cùng một trang scan.
    unique = {}
    for row in rows:
        unique.setdefault(norm(row["Ngoại khoá_Nội dung hoạt động"]), row)
    return list(unique.values())


def _specialty(text: str) -> str:
    """NGÀNH đào tạo (cho Bằng cấp) — quét từ khoá Việt/Anh."""
    return next((value for token, value in SPECIALTIES.items() if token in text), "")


def _position(text: str) -> str:
    """VỊ TRÍ = ngành + chuyên ngành khi có. Xử lý 'chuyên ngành X':
    - X là ngành khác (VD 'Điều dưỡng chuyên ngành Hộ sinh') -> vị trí là X;
    - X là chuyên ngành chuyên sâu ('...Gây mê hồi sức') -> 'ngành + X'."""
    nganh = _specialty(text)
    m = re.search(r"CHUYEN NGANH\s+(.{3,30})", text)
    if m:
        tail = m.group(1)
        child = next((v for tok, v in SPECIALTIES.items() if tok in tail), "")
        if child and child != nganh:
            return child
        sub = next((v for tok, v in SUB_SPECIALTIES.items() if tok in tail), "")
        if sub:
            return f"{nganh} {sub}".strip() if nganh else sub
    return nganh


def _training_place(page: Page) -> str:
    """Đọc tên trường thật ngay sau nhãn 'Nơi đào tạo:' trên trang lý lịch —
    KHÔNG hardcode ĐHYD (đã gặp ĐH Quốc tế Miền Đông, ĐH Hùng Vương)."""
    for line in page.lines:
        if "NOI DAO TAO" not in norm(line.text):
            continue
        parts = re.split(r"[:：]", line.text, maxsplit=1)
        value = parts[1].strip(" .:-") if len(parts) == 2 else ""
        nv = norm(value)
        if value and ("DAI HOC" in nv or "CAO DANG" in nv or "TRUONG" in nv
                      or "HOC VIEN" in nv):
            return re.sub(r"\s+", " ", value).strip()
    return ""


def printed_observations(pdf: Path, pages: list[Page]) -> list[Observation]:
    result: list[Observation] = []
    filename_name = re.sub(
        r"^[^-]+-\s*", "", unicodedata.normalize("NFC", pdf.stem)).strip()
    if 2 <= len(filename_name.split()) <= 8:
        result.append(Observation("Họ tên", filename_name, "filename",
                                  "filename", .97, pdf.name, "high"))
    for page in pages:
        n = norm(page.text)
        spec = _specialty(n)
        pos = _position(n)
        # Vị trí: quét MỌI trang (không chỉ degree/resume) vì trang văn bằng
        # hay bị phân loại nhầm; ghép chuyên ngành (GMHS -> Điều dưỡng Gây mê
        # hồi sức). Chỉ nhận khi có ngữ cảnh ngành/bằng để tránh nhiễu.
        if pos and (spec and ("degree" in page.tags or "resume" in page.tags
                              or "BANG CU NHAN" in n or "DEGREE OF BACHELOR" in n)):
            result.append(Observation("Vị trí tuyển dụng", pos, "ocr_print",
                                      f"page_{page.number}", .90, pos, "high"))
        # Bằng cấp: cấp học + NGÀNH đọc từ chính văn bằng (cụm mạnh, không dùng
        # "CU NHAN" trần vì còn nằm trong danh sách ô form).
        level = ("Cử nhân" if ("BANG CU NHAN" in n or "DEGREE OF BACHELOR" in n)
                 else "Cao đẳng" if ("BANG TOT NGHIEP CAO DANG" in n
                                     or "DEGREE OF ASSOCIATE" in n) else "")
        # 'Hộ lý' là nghiệp vụ (chứng chỉ), KHÔNG phải ngành cử nhân/cao đẳng —
        # loại khỏi ghép bằng cấp (tránh 'Cao đẳng Hộ lý'). Vị trí vẫn nhận.
        if spec and level and spec != "Hộ lý":
            result.append(Observation("Bằng cấp chuyên môn", f"{level} {spec}",
                                      "ocr_print", f"page_{page.number}", .95,
                                      f"Bằng {level} {spec}", "high"))
        # Nơi đào tạo: đọc TÊN TRƯỜNG THẬT từ nhãn 'Nơi đào tạo:' (không hardcode
        # ĐHYD — đã gặp ĐH Quốc tế Miền Đông, ĐH Hùng Vương). Fallback ĐHYD nếu
        # trang bằng có tên đầy đủ mà không có nhãn.
        school = _training_place(page)
        if school:
            result.append(Observation("Nơi đào tạo", school, "ocr_print",
                                      f"page_{page.number}", .92, school, "high"))
        elif "DAI HOC Y DUOC" in n and "THANH PHO HO CHI MINH" in n \
                and ("degree" in page.tags or "BANG CU NHAN" in n):
            result.append(Observation(
                "Nơi đào tạo", "Đại học Y Dược Thành phố Hồ Chí Minh",
                "ocr_print", f"page_{page.number}", .90,
                "Đại học Y Dược Thành phố Hồ Chí Minh", "high"))
        if "CHUNG CHI NGOAI NGU" in n and "TIENG ANH" in n:
            level = re.search(r"(?:BAC|LEVEL)\s*[:\-]?\s*([1-6])", n)
            score = re.search(r"(?:DIEM THI|OVERALL SCORE)\s*[:\-]?\s*(\d+(?:[.,]\d+)?)", n)
            parts = ["Tiếng Anh — Khung NLNN 6 bậc"]
            if level:
                parts.append(f"Bậc {level.group(1)}")
            if score:
                parts.append(f"{score.group(1).replace(',', '.')}/10")
            result.append(Observation("Ngoại ngữ", ", ".join(parts), "ocr_print",
                                      f"page_{page.number}", .95, page.text[:250], "high"))
        elif "language" in page.tags and "assessment" not in page.tags:
            for token, label in (
                ("IELTS", "Tiếng Anh — IELTS"), ("TOEIC", "Tiếng Anh — TOEIC"),
                ("VSTEP", "Tiếng Anh — VSTEP"), ("JLPT", "Tiếng Nhật — JLPT"),
                ("TOPIK", "Tiếng Hàn — TOPIK"), ("HSK", "Tiếng Trung — HSK"),
            ):
                if token in n:
                    score = re.search(rf"{token}\s*[:\-]?\s*(\d+(?:[.,]\d+)?)", n)
                    value = label + (f" {score.group(1)}" if score else "")
                    result.append(Observation("Ngoại ngữ", value, "ocr_print",
                                              f"page_{page.number}", .88,
                                              token, "medium"))
                    break
        if "it" in page.tags:
            level = "Nâng cao" if "NANG CAO" in n else "Cơ bản"
            result.append(Observation("Vi tính", level, "ocr_print",
                                      f"page_{page.number}", .94, level, "high"))
        if "resume" in page.tags and "DOC THAN" in n:
            result.append(Observation("Tình trạng hôn nhân", "Độc thân", "ocr_print",
                                      f"page_{page.number}", .86, "Độc thân", "medium"))
        health = re.search(r"PHAN LOAI SUC KHOE\s*[:|]?\s*([HIVX1-5]{1,4})", n)
        if health:
            value = health.group(1).replace("1", "I")
            if value == "H":
                value = "II"  # common OCR confusion on the printed Roman II
            if value in {"I", "II", "III", "IV", "V"}:
                result.append(Observation("Sức khoẻ_Kết luận/Phân loại", value,
                                          "ocr_print", f"page_{page.number}", .92,
                                          health.group(0), "high"))
        disease = re.search(r"CAC BENH TAT\s*[:.]?\s*(.+)", n, re.S)
        if "health" in page.tags and disease:
            raw = page.text
            start = next((i for i, line in enumerate(page.lines)
                          if "CAC BENH TAT" in norm(line.text)), None)
            if start is not None:
                raw = "\n".join(line.text for line in page.lines[start:])
            result.append(Observation(
                "Sức khoẻ_Bệnh lý kèm theo/Khuyến nghị", raw.strip(),
                "ocr_print", f"page_{page.number}", .88, raw[:300], "medium"))
        for line in page.lines:
            ln = norm(line.text)
            if "NGAY SINH" in ln:
                years = re.findall(r"\b((?:19|20)\d{2})\b", line.text)
                if years:
                    result.append(Observation("Năm sinh", years[-1], "ocr_print",
                                              f"page_{page.number}", line.confidence,
                                              line.text,
                                              "high" if line.confidence >= .88 else "medium"))
            # Chịu được dấu ':'/nhiễu giữa nhãn và giá trị (bằng chính thức ghi
            # 'Hạng tốt nghiệp: Giỏi') — codex cũ dùng \s+ nên trượt hết.
            rank_match = re.search(
                r"(?:XEP LOAI|HANG|TOT NGHIEP LOAI)\s*(?:TOT NGHIEP)?"
                r".{0,15}?(XUAT SAC|GIOI|KHA|TRUNG BINH)", ln)
            if rank_match:
                rank = {"XUAT SAC": "Xuất sắc", "GIOI": "Giỏi",
                        "KHA": "Khá", "TRUNG BINH": "Trung bình"}[rank_match.group(1)]
                result.append(Observation("Xếp loại tốt nghiệp", rank, "ocr_print",
                                          f"page_{page.number}", line.confidence,
                                          line.text, "high" if line.confidence >= .88
                                          else "medium"))
            # CHỈ nhận "Ngày cấp"/"Cấp ngày" trên trang VĂN BẰNG (tag 'degree')
            # — đã gặp thực tế: cùng nhãn này còn xuất hiện ở "Ngày cấp CMND"
            # trên trang lý lịch, bắt nhầm năm cấp CCCD (2021) thành năm tốt
            # nghiệp (đúng phải 2025). "NGAY TOT NGHIEP" đủ đặc hiệu, giữ
            # nguyên cho mọi trang.
            is_grad_label = "NGAY TOT NGHIEP" in ln
            is_generic_cap = any(x in ln for x in ("NGAY CAP", "CAP NGAY"))
            if is_grad_label or (is_generic_cap and "degree" in page.tags):
                years = re.findall(r"\b((?:19|20)\d{2})\b", line.text)
                if years:
                    result.append(Observation("Năm tốt nghiệp", years[-1], "ocr_print",
                                              f"page_{page.number}", line.confidence,
                                              line.text,
                                              "high" if line.confidence >= .88 else "medium"))
        # Fallback quét TOÀN TRANG cho Xếp loại (nhãn và giá trị đôi khi bị OCR
        # tách sang 2 dòng nên vòng per-line ở trên bỏ sót).
        page_rank = re.search(
            r"(?:XEP LOAI|HANG)\s*(?:TOT NGHIEP)?\s*[:\-]?\s*"
            r"(XUAT SAC|GIOI|KHA|TRUNG BINH)", n)
        if page_rank:
            rank = {"XUAT SAC": "Xuất sắc", "GIOI": "Giỏi",
                    "KHA": "Khá", "TRUNG BINH": "Trung bình"}[page_rank.group(1)]
            result.append(Observation("Xếp loại tốt nghiệp", rank, "ocr_print",
                                      f"page_{page.number}", .82, page_rank.group(0),
                                      "medium"))
    return result
