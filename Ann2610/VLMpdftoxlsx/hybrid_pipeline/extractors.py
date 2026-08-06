from __future__ import annotations

import re
from collections.abc import Iterable

from .classifier import normalize
from .models import Evidence, PageResult, ReviewItem


DATE_RE = re.compile(r"\b(0?[1-9]|[12]\d|3[01])\s*[/.-]\s*(0?[1-9]|1[0-2])\s*[/.-]\s*((?:19|20)\d{2})\b")
TEXT_DATE_RE = re.compile(
    r"\b(0?[1-9]|[12]\d|3[01])\s*th[aá]ng\s*(0?[1-9]|1[0-2])\s*n[aă]m\s*((?:19|20)\d{2})\b",
    re.I,
)
YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip(" :;|.,\\/`~")


# Ngành đào tạo -> tên chuẩn tiếng Việt. Dò cả từ khóa tiếng Việt (không dấu,
# vì normalize() bỏ dấu) LẪN tiếng Anh — bằng chính thức là bản SONG NGỮ
# ("BẰNG CỬ NHÂN / BACHELOR" rồi dòng "NURSING ĐIỀU DƯỠNG", "MEDICAL IMAGING
# TECHNOLOGY KỸ THUẬT HÌNH ẢNH Y HỌC"). Thứ tự QUAN TRỌNG: cụm cụ thể/dài
# hơn ("HÌNH ẢNH Y HỌC") phải đứng trước cụm chung ("Y HỌC") để khớp đúng.
# CHỈ liệt kê các NGÀNH đào tạo (in trên văn bằng) — KHÔNG đưa "chuyên ngành"
# vào đây. VD bằng GMHS ghi "ngành Điều dưỡng chuyên ngành Gây mê hồi sức":
# ngành (=bằng cấp + vị trí) là "Điều dưỡng", còn "Gây mê hồi sức" chỉ là
# chuyên ngành/khoa (đã có trường "Khoa dự kiến tuyển dụng" lo riêng). Nếu
# đưa "Gây mê hồi sức" vào đây sẽ khớp nhầm, ghi sai bằng cấp thành "Cử nhân
# Gây mê hồi sức". Đã kiểm chứng trên 11 hồ sơ đa ngành.
SPECIALTY_KEYWORDS: list[tuple[tuple[str, ...], str]] = [
    (("HINH ANH Y HOC", "MEDICAL IMAGING"), "Kỹ thuật hình ảnh y học"),
    (("XET NGHIEM Y HOC", "MEDICAL LABORATORY", "LABORATORY TECHNOLOGY"),
     "Kỹ thuật xét nghiệm y học"),
    (("PHUC HOI CHUC NANG", "REHABILITATION"), "Kỹ thuật phục hồi chức năng"),
    (("DIEU DUONG", "NURSING"), "Điều dưỡng"),
    (("HO SINH", "MIDWIFERY"), "Hộ sinh"),
    (("HO LY",), "Hộ lý"),
]


# "Chuyên ngành" (chuyên sâu) — KHÁC ngành đào tạo. Ghép vào SAU ngành để ra
# vị trí đầy đủ: bằng ghi "ngành Điều dưỡng chuyên ngành Gây mê hồi sức" ->
# Bằng cấp = "Cử nhân Điều dưỡng", còn Vị trí = "Điều dưỡng Gây mê hồi sức".
SUB_SPECIALTY_KEYWORDS: list[tuple[tuple[str, ...], str]] = [
    (("GAY ME HOI SUC", "ANESTHESIA"), "Gây mê hồi sức"),
    (("HOI SUC TICH CUC", "INTENSIVE CARE"), "Hồi sức tích cực"),
    (("NHI KHOA", "PEDIATRIC"), "Nhi"),
    (("SAN PHU KHOA", "OBSTETRIC"), "Sản phụ khoa"),
]


def _match_keywords(table, text: str) -> str | None:
    for keywords, canonical in table:
        if any(kw in text for kw in keywords):
            return canonical
    return None


def detect_specialty(normalized_text: str) -> str | None:
    """Trả NGÀNH đào tạo chuẩn (cho Bằng cấp chuyên môn) — quét từ khóa Việt
    hoặc Anh trên text đã normalize. Chỉ nhận ngành, KHÔNG ghép chuyên ngành."""
    return _match_keywords(SPECIALTY_KEYWORDS, normalized_text)


def detect_position(normalized_text: str) -> str | None:
    """Trả VỊ TRÍ tuyển dụng = ngành + chuyên ngành khi có. Xử lý 2 kiểu ghi
    "chuyên ngành X":
    - X là 1 NGÀNH khác (VD "Điều dưỡng chuyên ngành Hộ sinh") -> vị trí là X
      (Hộ sinh) — X thay thế ngành mẹ.
    - X là chuyên ngành chuyên sâu (VD "...chuyên ngành Gây mê hồi sức") ->
      vị trí = "ngành + X" (Điều dưỡng Gây mê hồi sức)."""
    nganh = detect_specialty(normalized_text)
    m = re.search(r"CHUYEN NGANH\s+(.{3,30})", normalized_text)
    if m:
        tail = m.group(1)
        child_nganh = _match_keywords(SPECIALTY_KEYWORDS, tail)
        if child_nganh and child_nganh != nganh:
            return child_nganh
        sub = _match_keywords(SUB_SPECIALTY_KEYWORDS, tail)
        if sub:
            return f"{nganh} {sub}".strip() if nganh else sub
    return nganh


def _plausible_name(value: str) -> bool:
    n = normalize(value)
    if any(word in n for word in ("THANH TICH", "MA SO", "GIOI TINH", "NGAY SINH", "DIEM")):
        return False
    if any(char.isdigit() for char in value):
        return False
    words = re.findall(r"[A-ZÀ-ỸĐa-zà-ỹđ]{2,}", value)
    return 2 <= len(words) <= 7


def _date_values(text: str) -> list[str]:
    matches = DATE_RE.findall(text) + TEXT_DATE_RE.findall(text)
    return [f"{int(d):02d}/{int(m):02d}/{y}" for d, m, y in matches]


def _add_identity(page: PageResult, out: list[Evidence], source_weight: float) -> None:
    for line in page.lines:
        n = normalize(line.text)
        label_positions = [n.find(label) for label in ("HO VA TEN", "HO TEN", "SINH VIEN", "CAP CHO")]
        has_name_label = any(0 <= pos <= 12 for pos in label_positions)
        if has_name_label:
            parts = re.split(r"[:|]", line.text, maxsplit=1)
            if len(parts) == 2 and len(parts[1].strip()) >= 5:
                value = _clean(parts[1])
                if _plausible_name(value):
                    out.append(Evidence("Họ tên", value, page.page, "ocr_anchor", page.doc_type,
                                        min(.98, line.confidence * source_weight), line.text, line.bbox))
        if any(label in n for label in ("NGAY SINH", "SINH NGAY")):
            dates = _date_values(line.text)
            if dates:
                out.append(Evidence("Ngày sinh", dates[0], page.page, "ocr_regex", page.doc_type,
                                    min(.99, line.confidence * source_weight), line.text, line.bbox))
                out.append(Evidence("Năm sinh", dates[0][-4:], page.page, "derived", page.doc_type,
                                    min(.99, line.confidence * source_weight), line.text, line.bbox))


def extract_page(page: PageResult) -> tuple[list[Evidence], list[ReviewItem]]:
    evidence: list[Evidence] = []
    review: list[ReviewItem] = []
    text = page.text
    normalized = normalize(text)

    source_weights = {
        "identity_support": 1.05,
        "bang_cap": 1.02,
        "kham_suc_khoe_ket_luan": 1.0,
        "kham_suc_khoe": .98,
        "ly_lich": .92,
        "cv": .88,
        "checklist": .82,
        "danh_gia_so_tuyen": .78,
    }
    if page.doc_type in source_weights:
        _add_identity(page, evidence, source_weights[page.doc_type])

    if page.doc_type == "danh_gia_so_tuyen":
        match = re.search(r"T[ỔO]NG\s*ĐI[ỂE]M\s*[:|]?\s*(\d{2,3})", text, re.I)
        if match:
            evidence.append(Evidence("Kết quả sơ vấn", match.group(1), page.page,
                                     "ocr_regex", page.doc_type, .9, match.group(0)))
        position = detect_position(normalized)
        if position:
            evidence.append(Evidence("Vị trí tuyển dụng", position, page.page,
                                     "ocr_anchor", page.doc_type, .9, position))
        review.append(ReviewItem(page.page, "Footer có khoa dự kiến và chữ ký viết tay",
                                 "Khoa dự kiến tuyển dụng"))
        review.append(ReviewItem(page.page, "Tên người sơ vấn nằm trong chữ ký",
                                 "Người sơ vấn"))

    elif page.doc_type == "checklist":
        review.append(ReviewItem(page.page, "Cần detector checkbox cho vị trí dự tuyển",
                                 "Vị trí tuyển dụng", "checkbox_detector_then_review"))
        review.append(ReviewItem(page.page, "Khung THÔNG TIN ỨNG VIÊN là chữ viết tay",
                                 "Thông tin ứng viên"))

    elif page.doc_type == "ly_lich":
        if "DOC THAN" in normalized:
            evidence.append(Evidence("Tình trạng hôn nhân", "Độc thân", page.page,
                                     "ocr_anchor", page.doc_type, .65, "Độc thân"))
        review.append(ReviewItem(page.page, "Bảng quá trình/gia đình cần tách cell theo template",
                                 suggested_action="table_cell_extractor_then_review"))

    # (Bằng cấp/Xếp loại/Nơi đào tạo KHÔNG trích ở đây nữa — chuyển sang quét
    #  toàn hồ sơ trong extract_document() để không phụ thuộc phân loại trang,
    #  vì trang văn bằng hay bị classify nhầm identity_support/cc_tin_hoc/unknown.)
        # Prefer a year around graduation wording, not arbitrary issue/birth years.
        for line in page.lines:
            n = normalize(line.text)
            if "TOT NGHIEP" in n or "KHOA HOC" in n:
                years = YEAR_RE.findall(line.text)
                if years:
                    evidence.append(Evidence("Năm tốt nghiệp", years[-1], page.page,
                                             "ocr_regex", page.doc_type, .9, line.text, line.bbox))
        if not any(item.field == "Năm tốt nghiệp" for item in evidence):
            match = re.search(r"tốt\s+nghiệp.{0,100}?\b((?:19|20)\d{2})\b", text, re.I | re.S)
            if match:
                evidence.append(Evidence("Năm tốt nghiệp", match.group(1), page.page,
                                         "ocr_regex", page.doc_type, .82, match.group(0)))

    elif page.doc_type == "cc_tin_hoc":
        level = "Nâng cao" if "NANG CAO" in normalized else "Cơ bản"
        evidence.append(Evidence("Vi tính", level, page.page, "ocr_anchor",
                                 page.doc_type, .98, "ỨNG DỤNG CÔNG NGHỆ THÔNG TIN"))

    elif page.doc_type == "cc_ngoai_ngu":
        for name in ("IELTS", "TOEIC", "TOEFL", "APTIS", "LINGUASKILL"):
            if name in normalized:
                evidence.append(Evidence("Ngoại ngữ", name, page.page, "ocr_anchor",
                                         page.doc_type, .8, name))
                break

    elif page.doc_type == "cv":
        position = detect_position(normalized)
        if position:
            evidence.append(Evidence("Vị trí tuyển dụng", position, page.page,
                                     "ocr_anchor", page.doc_type, .8, position))
        review.append(ReviewItem(page.page, "CV tự do cần layout/bullet parser",
                                 suggested_action="layout_parser_or_vlm_page"))

    elif page.doc_type == "kham_suc_khoe_ket_luan":
        match = re.search(r"Phân\s*loại\s*sức\s*khỏe\s*[:|]?\s*([IVXITL1]{1,4})", text, re.I)
        if match:
            roman = match.group(1).upper().replace("T", "I").replace("L", "I").replace("1", "I")
            evidence.append(Evidence("Sức khoẻ_Kết luận/Phân loại", roman, page.page,
                                     "ocr_regex", page.doc_type, .97, match.group(0)))
        start = re.search(r"(?:2\.|2\s+)\s*Các\s+bệnh\s+tật", text, re.I)
        if start:
            health_text = text[start.start():]
            health_text = re.split(r"Thành\s+ph[oố]", health_text, maxsplit=1, flags=re.I)[0].strip()
            evidence.append(Evidence("Sức khoẻ_Bệnh lý kèm theo/Khuyến nghị", health_text,
                                     page.page, "ocr_section", page.doc_type, .91,
                                     health_text[:300]))

    return evidence, review


RANK_MAP = {"XUAT SAC": "Xuất sắc", "GIOI": "Giỏi", "KHA": "Khá",
            "TRUNG BINH": "Trung bình"}
_RANK_RE = re.compile(
    r"(?:X[EẾ]P\s*LO[AẠ]I|H[AẠ]NG)\s*T[OỐ]T\s*NGHI[EỆ]P"
    r".{0,20}?(XU[AẤ]T\s*S[AẮ]C|GI[OỎ]I|KH[AÁ]|TRUNG\s*B[IÌ]NH)", re.I)


def _diploma_level(normalized: str) -> str | None:
    """Cấp học từ CỤM VĂN BẰNG MẠNH — KHÔNG dùng "CU NHAN"/"CAO DANG" trần vì
    2 cụm này còn xuất hiện trong danh sách ô form ("SAU ĐH, ĐH, CAO ĐẲNG,
    TRUNG CẤP") và tên trường ("...Cao đẳng..."), gây dương tính giả. Ưu tiên
    Cử nhân (đại học) hơn Cao đẳng."""
    if ("BANG CU NHAN" in normalized or "DEGREE OF BACHELOR" in normalized
            or "BACHELOR" in normalized
            or ("CONG NHAN TOT NGHIEP" in normalized and "DAI HOC" in normalized)):
        return "Cử nhân"
    if ("DEGREE OF ASSOCIATE" in normalized or "TOT NGHIEP CAO DANG" in normalized
            or "BANG CAO DANG" in normalized):
        return "Cao đẳng"
    return None


_LEVEL_RANK = {"Cử nhân": 2, "Cao đẳng": 1}


def extract_document(pages: list[PageResult]) -> list[Evidence]:
    """Trích Bằng cấp/Vị trí/Nơi đào tạo/Xếp loại bằng cách QUÉT TOÀN HỒ SƠ,
    độc lập với phân loại trang — đã gặp thực tế: trang văn bằng hay bị
    classify nhầm identity_support/cc_tin_hoc/unknown nên gate theo
    doc_type=='bang_cap' sẽ mất trắng các field này."""
    ev: list[Evidence] = []

    # --- Văn bằng: chọn trang có CỤM VĂN BẰNG MẠNH + nhận ra NGÀNH ĐH ---
    # "Hộ lý" là nghiệp vụ (chứng chỉ), KHÔNG phải ngành cử nhân/cao đẳng —
    # loại khỏi ghép bằng cấp để không ra "Cao đẳng Hộ lý" (bằng Cao đẳng
    # thật của họ ở ngành khác). Vị trí "Hộ lý" vẫn lấy ở vòng quét dưới.
    diplomas = []
    for p in pages:
        n = normalize(p.text)
        level = _diploma_level(n)
        spec = detect_specialty(n)
        if level and spec and spec != "Hộ lý":
            diplomas.append((_LEVEL_RANK[level], -p.page, level, spec, p))
    if diplomas:
        diplomas.sort(reverse=True)          # Cử nhân > Cao đẳng, rồi trang sớm hơn
        _, _, level, spec, page = diplomas[0]
        ev.append(Evidence("Bằng cấp chuyên môn", f"{level} {spec}", page.page,
                           "doc_scan", page.doc_type, .95, f"{level} {spec}"))

    # --- Vị trí tuyển dụng: quét MỌI trang (kể cả Hộ lý), resolver chọn theo
    #     đồng thuận — bù cho hồ sơ có trang đánh giá bị classify nhầm. ---
    for p in pages:
        pos = detect_position(normalize(p.text))
        if pos:
            ev.append(Evidence("Vị trí tuyển dụng", pos, p.page,
                               "doc_scan", p.doc_type, .85, pos))

    # --- Nơi đào tạo + Xếp loại: quét MỌI trang (rank có thể nằm ở trang khác
    #     trang được chọn làm "văn bằng chính"; đã gặp thực tế). ---
    for p in pages:
        n = normalize(p.text)
        if "DAI HOC Y DUOC" in n and "THANH PHO HO CHI MINH" in n:
            ev.append(Evidence("Nơi đào tạo", "Đại học Y Dược Thành phố Hồ Chí Minh",
                               p.page, "doc_scan", p.doc_type, .9,
                               "ĐẠI HỌC Y DƯỢC THÀNH PHỐ HỒ CHÍ MINH"))
        rank = _RANK_RE.search(n)
        if rank:
            key = re.sub(r"\s+", " ", rank.group(1)).strip().upper()
            if key in RANK_MAP:
                ev.append(Evidence("Xếp loại tốt nghiệp", RANK_MAP[key], p.page,
                                   "doc_scan", p.doc_type, .88, rank.group(0)))
    return ev


def extract_all(pages: Iterable[PageResult]) -> tuple[list[Evidence], list[ReviewItem]]:
    pages = list(pages)
    evidence: list[Evidence] = []
    review: list[ReviewItem] = []
    for page in pages:
        ev, rv = extract_page(page)
        evidence.extend(ev)
        review.extend(rv)
    evidence.extend(extract_document(pages))
    return evidence, review
