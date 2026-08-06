from __future__ import annotations

import re
from collections import defaultdict
from datetime import date

from .document import norm
from .model import Candidate, Observation


KHOA = [
    "Chẩn đoán hình ảnh", "Gây mê - Hồi sức", "Sản phụ khoa",
    "Gây mê - Hồi sức Sản phụ khoa", "Hồi sức tích cực",
    "Khám bệnh", "Điều dưỡng", "Hộ sinh",
]

# Nhãn IN SẴN của mẫu lý lịch. VLM nhiều lần chép chính nhãn này ra làm giá
# trị ứng viên (đã gặp: Nghề nghiệp="Trước 1975: Lao động tự do", Địa
# chỉ="Địa chỉ thường trú: 373/15", và bản đọc sai "Dịch vụ thường trú").
# Prompt đã cấm, nhưng đây là chốt chặn bằng code — không phụ thuộc model.
PRINTED_LABELS = {
    "HO VA TEN", "NAM SINH", "QUAN HE", "NGHE NGHIEP", "DIA CHI",
    "NGHE NGHIEP VA NOI CONG TAC", "DIA CHI THUONG TRU",
    "TRUOC 1975", "SAU 1975", "CHA VO CHONG", "ME VO CHONG", "VO CHONG",
    "ANH CHI EM RUOT", "CON", "NHUNG THONG TIN KHAC",
    "NAM BAT DAU", "NAM KET THUC", "TEN TRUONG CO QUAN CONG TAC",
    "CHUC DANH LAM GI NOI DUNG CONG VIEC", "TOM TAT QUA TRINH BAN THAN",
}

# Tiền tố nhãn bị chép lẫn vào ĐẦU giá trị (giá trị vẫn có phần thật phía sau
# nên chỉ cắt tiền tố, không bỏ cả ô). Gồm cả biến thể OCR/VLM đọc lệch dấu.
_LABEL_PREFIX = re.compile(
    r"^\s*(?:(?:Trước|Sau)\s*1975"
    r"|(?:Địa|Dịa|Dịch)\s*(?:chỉ|vụ)?\s*thường\s*trú"
    r"|Họ\s*(?:và\s*)?tên|Năm\s*sinh|Quan\s*hệ"
    r"|Nghề\s*nghiệp(?:\s*và\s*Nơi\s*công\s*tác)?)\s*[:.\-]?\s*",
    re.I)


def _is_printed_label(value: str) -> bool:
    """True nếu ô CHỈ chứa nhãn in sẵn -> không phải dữ liệu ứng viên."""
    text = re.sub(r"[^A-Z0-9 ]", " ", norm(str(value)))
    return re.sub(r"\s+", " ", text).strip() in PRINTED_LABELS


def _strip_label(value: str) -> str:
    return _LABEL_PREFIX.sub("", str(value)).strip(" :.-")


def _row_signature(row: dict) -> str:
    """Chữ ký hàng để chống LẶP — đã đo thực tế model trả cùng 1 hàng tới 4
    lần (VD hoạt động 'Sắc thu' lặp 4 dòng y hệt)."""
    return "|".join(norm(str(v)) for k, v in sorted(row.items())
                    if not k.startswith("_"))


def _year_only(value: str) -> str:
    """Ô 'Năm sinh' hay bị điền ngày đầy đủ (20/05/1940) -> chỉ giữ năm."""
    years = re.findall(r"\b((?:19|20)\d{2})\b", str(value))
    return years[-1] if years else ""


def _year(value: object) -> int | None:
    text = str(value or "").strip()
    return int(text) if re.fullmatch(r"(?:19|20)\d{2}", text) else None


def _append_review(candidate: Candidate, field: str, reason: str) -> None:
    previous = candidate.review.get(field, "")
    candidate.review[field] = f"{previous}; {reason}".strip("; ")
    candidate.status[field] = "yellow"
    candidate.confidence[field] = min(candidate.confidence.get(field, .72), .60)


def _family_year_problem(relation: str, family_year: int,
                         candidate_year: int) -> str | None:
    """Return a reason only for contradictions that are safe to assert.

    Wide age ranges are intentional: unusual families must not be rejected.
    The function never guesses a replacement year.
    """
    rel = norm(relation)
    age_gap = candidate_year - family_year
    if rel in {"CHA", "BO", "ME"}:
        if age_gap < 14:
            return "cha/mẹ phải sinh trước ứng viên ít nhất 14 năm"
        if age_gap > 80:
            return "chênh lệch tuổi cha/mẹ và ứng viên vượt 80 năm"
    elif rel in {"EM", "EM RUOT", "EM TRAI", "EM GAI"}:
        if family_year <= candidate_year:
            return "em phải có năm sinh sau năm sinh ứng viên"
    elif rel in {"ANH", "ANH RUOT", "CHI", "CHI RUOT"}:
        if family_year >= candidate_year:
            return "anh/chị phải có năm sinh trước năm sinh ứng viên"
    elif rel in {"CON", "CON TRAI", "CON GAI"}:
        if family_year - candidate_year < 14:
            return "con phải sinh sau ứng viên ít nhất 14 năm"
    return None


def _apply_temporal_consistency(candidate: Candidate) -> None:
    """Cross-check years after extraction; abstain instead of correcting."""
    now = date.today().year
    birth = _year(candidate.single.get("Năm sinh"))
    graduation = _year(candidate.single.get("Năm tốt nghiệp"))

    if birth and not (now - 80 <= birth <= now - 14):
        _append_review(
            candidate, "Năm sinh",
            f"Mâu thuẫn logic: {birth} ngoài độ tuổi ứng tuyển hợp lý 14–80")

    if graduation:
        reasons = []
        if graduation > now + 1:
            reasons.append(f"năm tốt nghiệp {graduation} nằm trong tương lai")
        if birth and not (birth + 15 <= graduation <= birth + 65):
            reasons.append(
                f"năm tốt nghiệp {graduation} không hợp lý với năm sinh {birth}")
        if reasons:
            _append_review(candidate, "Năm tốt nghiệp",
                           "Mâu thuẫn logic: " + "; ".join(reasons))
            if birth:
                _append_review(
                    candidate, "Năm sinh",
                    f"Cần đối chiếu vì xung đột với năm tốt nghiệp {graduation}")

    qt_reasons = []
    education_end_years = []
    for index, row in enumerate(candidate.groups.get("QT", []), 1):
        start, end = _year(row.get("Quá trình_Từ")), _year(row.get("Quá trình_Đến"))
        unit_and_role = norm(
            f"{row.get('Quá trình_Đơn vị/Trường/Cơ quan', '')} "
            f"{row.get('Quá trình_Ngành/Vị trí/Nội dung', '')}")
        if end and any(marker in unit_and_role for marker in (
                "DAI HOC", "CAO DANG", "HOC VIEN", "SINH VIEN")):
            education_end_years.append(end)
        if start and end and start > end:
            qt_reasons.append(f"dòng {index}: năm bắt đầu {start} > năm kết thúc {end}")
        if birth:
            for label, year_value in (("bắt đầu", start), ("kết thúc", end)):
                if year_value and year_value < birth + 5:
                    qt_reasons.append(
                        f"dòng {index}: năm {label} {year_value} quá sớm "
                        f"so với năm sinh {birth}")
    if qt_reasons:
        _append_review(candidate, "QT",
                       "Mâu thuẫn logic: " + "; ".join(dict.fromkeys(qt_reasons)))
    if graduation and education_end_years and all(
            abs(graduation - end) > 1 for end in education_end_years):
        _append_review(
            candidate, "Năm tốt nghiệp",
            f"Mâu thuẫn logic: năm {graduation} không khớp năm kết thúc "
            f"đào tạo {', '.join(map(str, sorted(set(education_end_years))))}")
        _append_review(candidate, "QT",
                       "Cần đối chiếu với trường Năm tốt nghiệp")

    family_reasons = []
    for index, row in enumerate(candidate.groups.get("GD", []), 1):
        family_year = _year(row.get("Gia đình_Năm sinh"))
        if not family_year:
            continue
        relation = str(row.get("Gia đình_Quan hệ", ""))
        problem = None
        if not (now - 110 <= family_year <= now):
            problem = f"năm sinh phải nằm trong khoảng {now - 110}–{now}"
        elif birth:
            problem = _family_year_problem(relation, family_year, birth)
        if problem:
            # An impossible four-digit year is more harmful than an abstention.
            # Keep the person and all other cells; clear only the untrusted year.
            row["Gia đình_Năm sinh"] = ""
            family_reasons.append(
                f"dòng {index} ({relation or 'không rõ quan hệ'}): "
                f"đã bỏ năm {family_year} vì {problem}")
    if family_reasons:
        _append_review(candidate, "GD",
                       "Mâu thuẫn logic: " + "; ".join(family_reasons))


_VIET_SURNAMES = {
    "NGUYEN", "TRAN", "LE", "PHAM", "HO", "HOANG", "HUYNH", "PHAN",
    "VU", "VO", "DANG", "BUI", "DO", "NGO", "DUONG", "LY", "THAI",
}


def _looks_like_person_name(value: str) -> bool:
    words = norm(value).split()
    return 2 <= len(words) <= 8 and words[0] in _VIET_SURNAMES


def _grounded(value: str, page_text: str, min_ratio: float = .5) -> bool:
    """Giá trị VLM có được OCR của CHÍNH trang đó xác nhận không?

    Chỉ dùng cho vùng chữ IN (trang CV): ở đó Tesseract đọc tốt HƠN nemotron
    (đã đo: OCR ra đúng 'Sắc thu', VLM ra 'Hội thám thảo Sắc thức'), nên OCR
    là căn cứ đối chiếu hợp lệ. KHÔNG áp cho bảng lý lịch viết tay — ở đó OCR
    thất bại nên thiếu căn cứ sẽ loại oan giá trị VLM đọc đúng."""
    tokens = re.findall(r"[A-Z0-9]{4,}", norm(str(value)))
    if not tokens:
        return True
    haystack = norm(page_text)
    return sum(t in haystack for t in tokens) / len(tokens) >= min_ratio


def _crop_page(crop_id: str) -> int | None:
    match = re.search(r"_p(\d+)$", str(crop_id))
    return int(match.group(1)) if match else None


# Nội dung KHÔNG phải hoạt động ngoại khoá nhưng cùng nằm trên trang CV nên
# hay bị hút vào cột NK. Prompt đã cấm, model vẫn vi phạm (đã đo: đổ cả 6 dòng
# "Bệnh viện ... thực tập" vào NK) -> chặn bằng code.
_NK_REJECT = ("BENH VIEN", "KY NANG", "MUC TIEU", "GPA", "GMAIL", "EMAIL",
              "DIEN THOAI", "THUC TAP", "LOAI HINH DAO TAO", "CHUYEN NGANH",
              "TRUONG HOC", "DAI HOC", "CAO DANG", "THPT", "THCS")
# ... trừ khi hàng đó thật sự nói về một hoạt động/thành tích (VD "Chiến sĩ
# Mùa hè xanh do Huyện đoàn ... trao tặng" có chữ "trao tặng"/"chiến dịch").
_NK_ACCEPT = ("TINH NGUYEN", "NGOAI KHOA", "MUA HE XANH", "CHIEN DICH",
              "HIEN MAU", "SINH VIEN 5 TOT", "DANH HIEU", "KHEN THUONG",
              "GIAI THUONG", "GIAY KHEN", "NGHIEN CUU", "HOI THAO", "CLB",
              "CAU LAC BO", "DOAN", "HOI SINH VIEN", "BAN CHAP HANH", "BTC",
              "TRAO TANG", "THANH TICH", "TINH NGUYEN VIEN")


def _looks_like_activity(row: dict) -> bool:
    text = norm(" ".join(str(v) for k, v in row.items() if not k.startswith("_")))
    if any(x in text for x in _NK_ACCEPT):
        return True
    return not any(x in text for x in _NK_REJECT)


def _canonical(field: str, value: str) -> str:
    value = value.strip()
    if field == "Xếp loại tốt nghiệp":
        return re.sub(r"^\s*(?:Xếp loại|Tốt nghiệp loại)\s*:\s*", "",
                      value, flags=re.I).strip()
    if field == "Khoa dự kiến tuyển dụng":
        target = re.sub(r"\W+", "", norm(value))
        matches = [x for x in KHOA if re.sub(r"\W+", "", norm(x)) in target]
        return "; ".join(dict.fromkeys(matches)) if matches else value
    if field == "Ngày sơ vấn":
        m = re.fullmatch(
            r"\s*(0?[1-9]|[12]\d|3[01])[/.\-](0?[1-9]|1[0-2])[/.\-]((?:19|20)\d{2})\s*",
            value)
        return f"{int(m.group(1)):02d}/{int(m.group(2)):02d}/{m.group(3)}" if m else value
    if field == "Sức khoẻ_Kết luận/Phân loại":
        m = re.fullmatch(r"\s*(I|II|III|IV|V)\s*[.)]?\s*", value, re.I)
        return m.group(1).upper() if m else value
    if field == "Sức khoẻ_Bệnh lý kèm theo/Khuyến nghị":
        # OCR continuation pages often append location/date/stamp text after
        # the medical recommendation. It is not part of the requested value.
        value = re.split(
            r"\n\s*(?:Thành phố|TPHCM|NGƯỜI KẾT LUẬN|ET LUẬN)\b",
            value, maxsplit=1, flags=re.I)[0]
        return value.strip(" \n`«—-")
    return value


def resolve(observations: list[Observation], groups: dict[str, list[dict]],
            page_text: dict[int, str] | None = None) -> Candidate:
    candidate = Candidate()
    by_field: dict[str, list[Observation]] = defaultdict(list)
    for item in observations:
        if item.value.strip():
            item.value = _canonical(item.field, item.value)
            by_field[item.field].append(item)
    for field, items in by_field.items():
        by_value: dict[str, list[Observation]] = defaultdict(list)
        for item in items:
            by_value[norm(item.value)].append(item)
        ranked = sorted(
            by_value.values(),
            key=lambda xs: (sum(x.confidence + (.08 if x.source == "ocr_print" else 0)
                               for x in xs),
                            max(x.confidence for x in xs), len(xs)),
            reverse=True,
        )
        winner_group = ranked[0]
        winner = max(winner_group, key=lambda x: x.confidence)
        strong_agreement = [x for x in winner_group if x.confidence >= .75]
        agreement_bonus = .06 if len(strong_agreement) >= 2 else 0
        confidence = min(.99, winner.confidence + agreement_bonus)
        conflict = any(max(x.confidence for x in group) >= .72 for group in ranked[1:])
        if conflict:
            confidence = min(confidence, .84)
        candidate.single[field] = winner.value
        candidate.confidence[field] = round(confidence, 3)
        candidate.status[field] = "white" if confidence >= .90 and not conflict else "yellow"
        candidate.provenance[field] = [x.to_dict() for x in items]
        if candidate.status[field] == "yellow":
            alternatives = [max(x, key=lambda y: y.confidence).value for x in ranked[1:]]
            candidate.review[field] = (
                f"Độ tin cậy {confidence:.2f}; nguồn {winner.source}/{winner.crop_id}"
                + (f"; giá trị khác: {', '.join(alternatives)}" if alternatives else "")
            )
    for group in ("QT", "GD", "NK"):
        clean = []
        yellow = False
        seen: set[str] = set()
        for row in groups.get(group, []):
            visible = {k: v for k, v in row.items() if not k.startswith("_")}
            # Chốt chặn chống bịa, chạy TRƯỚC mọi luật riêng của từng nhóm:
            # cắt tiền tố nhãn in, và xoá hẳn ô chỉ chứa nhãn in.
            for key, value in list(visible.items()):
                if not str(value).strip():
                    continue
                # Cột Quan hệ là ngoại lệ: giá trị hợp lệ của nó CHÍNH LÀ nhãn
                # in của khối ("Cha", "Con", "Anh/chị/em ruột"...) nên không
                # được áp blacklist nhãn, nếu không sẽ xoá oan.
                if key == "Gia đình_Quan hệ":
                    continue
                stripped = _strip_label(value)
                if not stripped or _is_printed_label(stripped):
                    visible[key] = ""
                    yellow = True
                else:
                    visible[key] = stripped
            if not any(str(v).strip() for v in visible.values()):
                continue
            if group == "QT":
                if not (re.fullmatch(r"(?:19|20)\d{2}", str(
                        visible.get("Quá trình_Từ", "")))
                        and re.fullmatch(r"(?:19|20)\d{2}", str(
                            visible.get("Quá trình_Đến", "")))
                        and visible.get("Quá trình_Đơn vị/Trường/Cơ quan")):
                    yellow = True
                    continue
                unit = norm(str(visible["Quá trình_Đơn vị/Trường/Cơ quan"]))
                if any(x in unit for x in ("DAI HOC", "CAO DANG")) \
                        and not visible.get("Quá trình_Ngành/Vị trí/Nội dung"):
                    visible["Quá trình_Ngành/Vị trí/Nội dung"] = "Sinh viên"
                elif any(x in unit for x in ("THCS", "THPT", "TRUONG")) \
                        and not visible.get("Quá trình_Ngành/Vị trí/Nội dung"):
                    visible["Quá trình_Ngành/Vị trí/Nội dung"] = "Học sinh"
            if group == "GD":
                year = str(visible.get("Gia đình_Năm sinh", ""))
                if year and not re.fullmatch(r"(?:19|20)\d{2}", year):
                    # Ô ghi ngày đầy đủ thì rút về năm; rác thật thì bỏ trống
                    # (giữ nguyên rác vào cột Năm sinh chỉ gây hiểu nhầm).
                    visible["Gia đình_Năm sinh"] = _year_only(year)
                    yellow = True
                relation = norm(str(visible.get("Gia đình_Quan hệ", "")))
                if candidate.single.get("Tình trạng hôn nhân") == "Độc thân" \
                        and relation in {"CHONG", "VO", "VO CHONG"}:
                    visible["Gia đình_Quan hệ"] = ""
                    yellow = True
                # Hàng người thân KHÔNG có họ tên thì vô nghĩa (chỉ còn nhãn/
                # địa chỉ lẻ) — đúng dấu hiệu model bịa hàng cho khối bị gạch
                # chéo. Bỏ hàng, tô vàng để người dùng tự nhập nếu cần.
                if not str(visible.get("Gia đình_Họ tên", "")).strip():
                    yellow = True
                    continue
                family_name = str(visible.get("Gia đình_Họ tên", ""))
                if not _looks_like_person_name(family_name):
                    yellow = True
                    continue
                candidate_name = candidate.single.get("Họ tên", "")
                if candidate_name and __import__("difflib").SequenceMatcher(
                        None, norm(family_name), norm(candidate_name)).ratio() >= .78:
                    # Model từng chép tên ứng viên sang một hàng Cha giả.
                    yellow = True
                    continue
            if group == "NK":
                if not _looks_like_activity(visible):
                    yellow = True
                    continue
                if page_text:
                    # Trang CV là chữ IN -> đối chiếu OCR được. Nội dung không
                    # có căn cứ trong OCR trang đó = bịa hoặc sai nặng tới mức
                    # vô dụng -> bỏ hàng thay vì đổ rác vào Excel.
                    page = _crop_page(row.get("_crop_id", ""))
                    source = page_text.get(page, "") if page else ""
                    if source and not _grounded(
                            visible.get("Ngoại khoá_Nội dung hoạt động", ""), source):
                        yellow = True
                        continue
            # Chống lặp. Với người thân, chữ ký BỎ QUA cột Quan hệ: đã đo model
            # trả cùng 1 người 2 lần, lần sau để trống Quan hệ -> chữ ký đầy đủ
            # coi là 2 hàng khác nhau nên lọt lưới.
            signature = (_row_signature(
                {k: v for k, v in visible.items() if k != "Gia đình_Quan hệ"})
                if group == "GD" else _row_signature(visible))
            if signature in seen:
                yellow = True
                continue
            seen.add(signature)
            yellow |= row.get("_certainty") in {"low", "unreadable"} \
                or bool(row.get("_uncertain_fields"))
            clean.append(visible)
        candidate.groups[group] = clean
        if clean:
            # Repeating groups currently come from one VLM packet; until a
            # second structural reader confirms every row they remain yellow.
            yellow = True
            candidate.status[group] = "yellow"
            candidate.confidence[group] = .72 if yellow else .90
            if yellow:
                candidate.review[group] = "Có ô/hàng VLM chưa đọc chắc; giữ giá trị và tô vàng"
    # Người sơ vấn: 1 tên lẻ là gây hiểu nhầm -> bỏ, tô vàng trống. Nhưng danh
    # sách >=2 tên (thường từ footer reread nét cao) thì GIỮ lại + tô vàng để
    # người dùng kiểm — thà điền đủ 5 tên có thể lệch 1 tên còn hơn để trống.
    nsv = candidate.single.get("Người sơ vấn", "")
    n_names = len([x for x in re.split(r"[,;\n]+", nsv) if x.strip()])
    if nsv:
        # Danh sách nhiều tên/con dấu không được nâng trắng chỉ vì hai lượt
        # VLM cùng bỏ sót đúng những người giống nhau. Luôn yêu cầu review.
        candidate.status["Người sơ vấn"] = "yellow"
        candidate.confidence["Người sơ vấn"] = min(
            candidate.confidence.get("Người sơ vấn", .84), .84)
    if candidate.status.get("Người sơ vấn") == "yellow" and n_names < 2:
        candidate.single.pop("Người sơ vấn", None)
        candidate.review["Người sơ vấn"] = (
            "Danh sách tên chưa được xác nhận đầy đủ; để trống và tô vàng")
    _apply_temporal_consistency(candidate)
    return candidate


def finalize_payload(payload: dict) -> dict:
    """Apply final output policy to stored candidates without another VLM run."""
    single = payload.get("single", {})
    if "Xếp loại tốt nghiệp" in single:
        single["Xếp loại tốt nghiệp"] = _canonical(
            "Xếp loại tốt nghiệp", single["Xếp loại tốt nghiệp"])
    health = "Sức khoẻ_Bệnh lý kèm theo/Khuyến nghị"
    if health in single:
        single[health] = _canonical(health, single[health])
    if "Người sơ vấn" in single:
        payload.setdefault("status", {})["Người sơ vấn"] = "yellow"
        payload.setdefault("review", {})["Người sơ vấn"] = (
            "Danh sách nhiều người luôn cần đối chiếu con dấu/tên in")
    # Stored batches created before the strong-consensus fix must not retain a
    # white VLM-only value when the second read was weak/invalid.
    for field, status in list(payload.get("status", {}).items()):
        if status != "white" or field not in single:
            continue
        items = payload.get("provenance", {}).get(field, [])
        matching = [
            x for x in items
            if norm(str(x.get("value", ""))) == norm(str(single[field]))
            and float(x.get("confidence", 0)) >= .75
        ]
        has_print = any(x.get("source") in {"ocr_print", "filename"}
                        and float(x.get("confidence", 0)) >= .9 for x in matching)
        if not has_print and len(matching) < 2:
            payload["status"][field] = "yellow"
            payload.setdefault("review", {})[field] = (
                "Chỉ có một lượt VLM đủ mạnh; cần kiểm tra")
    return payload
