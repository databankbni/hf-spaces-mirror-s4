"""Tầng VLM fallback: OCR/rule đã lo phần chữ IN chắc chắn (xem extractors.py),
tầng này CHỈ gọi VLM cho đúng phần OCR bó tay — mấy ô viết tay khó và 3 bảng
lặp (Quá trình/Gia đình/Ngoại khoá). Nhờ vậy 1 hồ sơ 24 trang chỉ còn ~3-6
lượt gọi VLM thay vì ~24-30 như pipeline cũ → ít chạm mặt lỗi 503/429/timeout
hơn hẳn, và QUAN TRỌNG NHẤT: nếu VLM chết, field vẫn nằm nguyên trong review
và pipeline vẫn trả kết quả OCR — không bao giờ tắc hoàn toàn.

Tái dùng nguyên các hàm đọc-lại đã tinh chỉnh kỹ trong dossier_pipeline_v2/
vlm_pipeline.py (reread_danh_gia_footer, reread_checklist_note) + call_vlm cho
bảng — kèm sẵn RateLimiter, retry có backoff, và cơ chế model dự phòng."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import fitz

# Dùng lại toàn bộ hạ tầng gọi VLM của pipeline production (rate limit, retry,
# model dự phòng, các hàm reread đã tinh chỉnh) thay vì viết lại từ đầu.
_PIPELINE_DIR = Path(__file__).resolve().parents[1] / "dossier_pipeline_v2"
if str(_PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(_PIPELINE_DIR))
import vlm_pipeline as vp  # noqa: E402

from .classifier import normalize  # noqa: E402
from .models import Evidence, PageResult, ReviewItem  # noqa: E402

# Mỏ neo OCR định vị ĐÚNG trang chứa footer (dòng "Khoa dự kiến tuyển dụng" +
# khối chữ ký) trong số nhiều trang danh_gia_so_tuyen. Đã gặp thực tế: 1 hồ
# sơ có 2 trang danh_gia — trang bảng điểm KHÔNG có khối chữ ký, crop cuối
# trang đó vẫn nằm trong bảng chấm điểm (đầy chữ "chăm sóc") khiến VLM chép
# nhầm "Năng lực thực hành chăm sóc..." vào Khoa dự kiến. OCR không đọc nổi
# nhãn "Khoa dự kiến" viết mờ, NHƯNG đọc được tiêu đề in "BAN SƠ TUYỂN" của
# khối chữ ký — chỉ trang footer thật mới có. Dùng nó để lọc.
_FOOTER_ANCHOR = "BAN SO TUYEN"

# Model mặc định cho tầng VLM của hybrid — chọn bằng test thực tế trên đúng
# 2 crop khó nhất (footer chữ ký + ghi chú viết tay), ưu tiên nhanh + ít
# 503/429/timeout. Đổi qua env HYBRID_VLM_MODEL nếu muốn thử model khác.
HYBRID_VLM_MODEL = os.environ.get(
    "HYBRID_VLM_MODEL", "nvidia/nemotron-nano-12b-v2-vl")

# Field viết tay ở CUỐI trang danh_gia_so_tuyen — 1 lượt reread đọc cả 2.
_FOOTER_FIELDS = {"Khoa dự kiến tuyển dụng", "Người sơ vấn"}
# Field viết tay trong khung "THÔNG TIN ỨNG VIÊN" trên trang checklist.
_NOTE_FIELDS = {"Thông tin ứng viên"}
# Field đơn OCR đọc KHÔNG nổi (số khoanh tay, ngày viết tay) nhưng full-page
# call_vlm đọc tốt — lấy từ 1 lượt gọi cả trang trên đúng loại trang. Tách
# khỏi footer crop (chuyên trị Khoa/Người sơ vấn + chống nhiễu "chăm sóc")
# vì 2 field này không nằm gọn trong vùng footer.
_PAGE_VLM_SINGLES = {"danh_gia_so_tuyen": ["Kết quả sơ vấn", "Ngày sơ vấn"]}
# Bảng lặp: điền qua 1 lượt call_vlm cả trang trên đúng loại trang tương ứng.
_TABLE_DOC_TYPES = {"ly_lich": ("QT", "GD"), "cv": ("NK",)}


def select_footer_pages(pages: list[PageResult], reviews: list[ReviewItem]) -> list[int]:
    """Chọn trang để gọi footer reread: CHỈ trang vừa có review footer VỪA có
    mỏ neo OCR _FOOTER_ANCHOR (khối chữ ký thật) — tránh gọi nhầm trang bảng
    điểm rồi khóa phải đáp án "chăm sóc" sai. Nếu OCR không thấy mỏ neo ở
    trang nào (đọc sót), lùi về thử tất cả trang có review footer (thà gọi
    thừa còn hơn bỏ sót dữ liệu thật)."""
    anchored = {p.page for p in pages if _FOOTER_ANCHOR in normalize(p.text)}
    review_pages = {r.page for r in reviews if r.field in _FOOTER_FIELDS}
    return sorted(review_pages & anchored) or sorted(review_pages)


def _page_image(doc: fitz.Document, page_no: int) -> "vp.Image.Image":
    """Render RGB độ phân giải cao (RENDER_DPI của production) cho VLM — KHÁC
    ảnh xám 200 DPI mà OCR dùng; VLM đọc chữ viết tay cần nét + màu."""
    return vp.render_page(doc, page_no - 1)


_CV_NK_SYSTEM = (
    "Bạn là trợ lý đọc CV/sơ yếu lý lịch tự thiết kế tiếng Việt. "
    + vp.ANTI_HALLUCINATION + " " + vp.JSON_OUTPUT_RULE
)
_CV_NK_USER = (
    "Ảnh này là 1 trang CV cá nhân (có ảnh chân dung, bố cục tự thiết kế). "
    "Bỏ qua thông tin liên hệ (email/SĐT/địa chỉ). Liệt kê ĐẦY ĐỦ từng mục "
    "trong các phần 'Kinh nghiệm', 'Kinh nghiệm lâm sàng/thực tập', 'Hoạt "
    "động xã hội', 'Hoạt động ngoại khoá', 'Thành tích', 'Tình nguyện' — mỗi "
    "gạch đầu dòng là 1 phần tử riêng, KHÔNG gộp lại. Trả về ĐÚNG 1 object "
    'JSON: {"NK": [{"Ngoại khoá_Thời gian": "..." hoặc null, "Ngoại khoá_Nội '
    'dung hoạt động": "...", "Ngoại khoá_Vai trò/Kết quả": "..." hoặc null}, '
    '...]}. Nếu không có mục nào, trả {"NK": []}. Không lời dẫn, không markdown.'
)


def reread_cv_ngoai_khoa(img: "vp.Image.Image") -> list[dict]:
    """Trích riêng bảng Ngoại khoá (NK) từ trang CV — dùng prompt CV chuyên
    biệt thay vì lượt classify+extract gộp, vì model hay phân loại nhầm trang
    CV thiết kế thành ly_lich rồi bỏ sót NK. max_tokens cao (CV nhiều mục,
    tránh cắt cụt JSON). Trả [] khi lỗi/không có — CV thiết kế là phần khó
    nhất, chấp nhận best-effort, không có thì để field ở lại review."""
    img_bytes = vp.prepare_for_api(img, long_edge=2200)
    payload = {
        "model": vp.get_active_model(), "temperature": 0, "max_tokens": 4000,
        "messages": [
            {"role": "system", "content": _CV_NK_SYSTEM},
            {"role": "user", "content": [
                {"type": "text", "text": _CV_NK_USER},
                {"type": "image_url", "image_url": {"url": vp._encode_image(img_bytes)}},
            ]},
        ],
    }
    content = vp._post_chat_completion(payload)
    result = vp._extract_json(content)
    nk = result.get("NK") if isinstance(result, dict) else None
    return nk if isinstance(nk, list) else []


def fill_reviews(pdf_path: Path, pages: list[PageResult], reviews: list[ReviewItem],
                 candidate: dict, model: str | None = None, verbose: bool = False) -> dict:
    """Gọi VLM lấp các chỗ OCR bỏ trống, GHI THẲNG vào candidate (giữ nguyên
    giá trị OCR đã có, chỉ thêm cái còn thiếu). Trả về dict thống kê:
    {"vlm_calls", "filled", "failed", "vlm_evidence"}. KHÔNG raise khi 1 lượt
    VLM lỗi — ghi vào log và để field ở lại review."""
    model = model or HYBRID_VLM_MODEL
    vp._set_active_model(model)

    doc = fitz.open(pdf_path)
    stats = {"vlm_calls": 0, "filled": [], "failed": [], "vlm_evidence": []}
    single = candidate.setdefault("single", {})

    def _log(msg: str) -> None:
        if verbose:
            print(msg)

    try:
        # --- 1) Footer danh_gia: Khoa dự kiến + Người sơ vấn (crop chống nhiễu),
        #        và Kết quả sơ vấn + Ngày sơ vấn (full-page, OCR đọc không nổi) ---
        footer_pages = select_footer_pages(pages, reviews)
        singles_da = _PAGE_VLM_SINGLES["danh_gia_so_tuyen"]
        for page_no in footer_pages:
            img = _page_image(doc, page_no)
            # 1a) footer crop → Khoa dự kiến + Người sơ vấn
            if any(f not in single for f in _FOOTER_FIELDS):
                stats["vlm_calls"] += 1
                try:
                    res = vp.reread_danh_gia_footer(img)
                    _fill_single(single, "Khoa dự kiến tuyển dụng",
                                 res.get("khoa_du_kien_tuyen_dung"), page_no, stats)
                    _fill_single(single, "Người sơ vấn",
                                 res.get("nguoi_so_van"), page_no, stats)
                except Exception as e:  # noqa: BLE001
                    stats["failed"].append({"page": page_no, "fields": sorted(_FOOTER_FIELDS),
                                            "error": str(e)})
                    _log(f"  VLM footer trang {page_no} LỖI: {e}")
            # 1b) full-page → Kết quả sơ vấn + Ngày sơ vấn (số khoanh tay/ngày viết tay)
            if any(f not in single for f in singles_da):
                stats["vlm_calls"] += 1
                try:
                    result = vp.call_vlm(vp.prepare_for_api(img))
                    data = result.get("data", {}) if isinstance(result, dict) else {}
                    for f in singles_da:
                        v = data.get(f)
                        _fill_single(single, f, str(v) if v is not None else None,
                                     page_no, stats)
                except Exception as e:  # noqa: BLE001
                    stats["failed"].append({"page": page_no, "fields": list(singles_da),
                                            "error": str(e)})
                    _log(f"  VLM danh_gia full-page trang {page_no} LỖI: {e}")

        # --- 2) Ghi chú checklist: Thông tin ứng viên ---
        note_pages = sorted({r.page for r in reviews if r.field in _NOTE_FIELDS})
        for page_no in note_pages:
            if "Thông tin ứng viên" in single:
                continue
            img = _page_image(doc, page_no)
            stats["vlm_calls"] += 1
            try:
                note = vp.reread_checklist_note(img)
                _fill_single(single, "Thông tin ứng viên", note, page_no, stats)
            except Exception as e:  # noqa: BLE001
                stats["failed"].append({"page": page_no, "fields": ["Thông tin ứng viên"],
                                        "error": str(e)})
                _log(f"  VLM ghi chú trang {page_no} LỖI: {e}")

        # --- 3) Bảng lặp QT/GD/NK trên đúng loại trang ---
        for page in pages:
            groups = _TABLE_DOC_TYPES.get(page.doc_type)
            if not groups:
                continue
            if all(candidate.get(gk) for gk in groups):
                continue  # đã có dữ liệu bảng từ trang trước
            img = _page_image(doc, page.page)
            stats["vlm_calls"] += 1
            try:
                if page.doc_type == "cv":
                    # CV thiết kế hay bị classify nhầm -> dùng prompt NK riêng.
                    rows = _clean_group_rows("NK", reread_cv_ngoai_khoa(img))
                    grouped = {"NK": rows}
                else:
                    result = vp.call_vlm(vp.prepare_for_api(img))
                    data = result.get("data", {}) if isinstance(result, dict) else {}
                    grouped = {gk: _clean_group_rows(gk, data.get(gk) or [])
                               for gk in groups if isinstance(data.get(gk), list)}
                for gk, cleaned in grouped.items():
                    if cleaned:
                        candidate.setdefault(gk, [])
                        _extend_unique(candidate[gk], cleaned)
                        stats["filled"].append({"page": page.page, "field": gk,
                                                "count": len(cleaned)})
            except Exception as e:  # noqa: BLE001
                stats["failed"].append({"page": page.page, "fields": list(groups),
                                        "error": str(e)})
                _log(f"  VLM bảng trang {page.page} ({page.doc_type}) LỖI: {e}")
    finally:
        doc.close()

    return stats


def _fill_single(single: dict, field: str, value, page_no: int, stats: dict) -> None:
    if not isinstance(value, str):
        return
    value = value.strip()
    if not value or value == "Cần kiểm tra":
        return
    if field in single and single[field] not in ("", "Cần kiểm tra"):
        return  # OCR/lượt trước đã có giá trị thật, không đè
    single[field] = value
    stats["filled"].append({"page": page_no, "field": field})
    stats["vlm_evidence"].append(
        Evidence(field, value, page_no, "vlm_crop", "hybrid", 0.75).to_dict())


def _clean_group_rows(group_key: str, rows: list) -> list[dict]:
    """Dùng lại đúng luật làm sạch của production (ép năm về text, bỏ ô echo
    nhãn '1975', bỏ dòng rỗng) để dữ liệu bảng khớp writer.py."""
    rec = vp.CandidateRecord()
    rec.apply_group(group_key, [r for r in rows if isinstance(r, dict)], 0)
    return getattr(rec, group_key)


def _extend_unique(target: list[dict], rows: list[dict]) -> None:
    for row in rows:
        if row not in target:
            target.append(row)
