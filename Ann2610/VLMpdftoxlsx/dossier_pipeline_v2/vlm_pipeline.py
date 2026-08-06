"""
Pipeline VLM đầy đủ (1 file duy nhất) — thay toàn bộ tesseract classify +
nemotron extract cũ. Model (mặc định meta/llama-4-maverick-17b-128e-instruct
qua NVIDIA NIM) tự đọc từng trang, tự quyết định loại trang, và nếu loại đó
cần trích xuất thì trả luôn dữ liệu JSON theo schema tương ứng trong CÙNG 1
lượt gọi. Không xuất ảnh trung gian ra đĩa — chạy thẳng PDF -> Excel.

Chống bịa: system prompt yêu cầu model trả "Cần kiểm tra" cho field không
chắc chắn/khó đọc thay vì đoán — chuỗi này được ghi thẳng vào ô Excel tương
ứng để người duyệt biết cần xem lại bằng mắt.

Dùng:
    VLM_API_KEY=... python vlm_pipeline.py <file.pdf> \\
        --template Template.xlsx --output KetQua.xlsx
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import os
import random
import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import fitz  # PyMuPDF
import requests
from PIL import Image

import writer

# ============================================================== CẤU HÌNH

API_BASE = os.environ.get("VLM_API_BASE", "https://integrate.api.nvidia.com/v1")
API_KEY = os.environ.get("VLM_API_KEY", "")
MODEL = os.environ.get("VLM_MODEL", "meta/llama-4-maverick-17b-128e-instruct")
# Model dự phòng: cùng catalog NVIDIA NIM, hỗ trợ ảnh (vision) — dùng khi model
# chính không phản hồi ở check_api_reachable() (xem lý do trong README, mục
# sự cố API treo). CHƯA được kiểm chứng độ chính xác đọc chữ viết tay bằng
# model chính — chỉ dùng để job vẫn chạy được thay vì treo hoàn toàn, không
# phải lựa chọn "tốt ngang" model chính. Đặt rỗng để tắt hẳn cơ chế dự phòng.
FALLBACK_MODEL = os.environ.get(
    "VLM_FALLBACK_MODEL", "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning")

MAX_RETRIES = 2           # xem CIRCUIT-BREAKER bên dưới — cố tình để thấp,
                          # không phải "thử càng nhiều càng chắc": nếu API
                          # thật sự treo (đã gặp thực tế: HF Space ngủ lâu
                          # ngày, model cần "khởi động lại" ở lượt gọi đầu),
                          # dừng sớm 1 trang RỒI DỪNG CẢ FILE (circuit
                          # breaker) tốt hơn hẳn mỗi trang tự thử lại nhiều
                          # lần rồi mới bỏ cuộc — 1 hồ sơ 30 trang có thể
                          # "treo" hàng giờ nếu không có 2 lớp phòng thủ này.
REQUEST_TIMEOUT = 90
MAX_CONSECUTIVE_API_FAILURES = int(os.environ.get("MAX_CONSECUTIVE_API_FAILURES", "3"))
WARMUP_TIMEOUT = 150      # timeout riêng, dài hơn hẳn REQUEST_TIMEOUT, cho
                          # lượt "đánh thức" API trước khi nhận job — chịu
                          # được cold-start thật (không retry, chỉ 1 lượt).
MAX_OUTPUT_TOKENS = 4000

RENDER_DPI = 300         # đủ đọc chữ viết tay
API_LONG_EDGE = 2000      # cạnh dài ảnh sau resize, giữ ngân sách token/lượt gọi

CROSS_CHECK_FIELDS = ["Năm sinh"]  # dùng làm chốt đối chiếu chéo
# "Họ tên" TỪNG nằm trong danh sách này — đã bỏ theo yêu cầu người dùng: cờ
# cảnh báo "Họ tên lệch" xuất hiện quá nhiều trên các hồ sơ thật (đa phần là
# nhiễu chính tả do đọc chữ viết tay ở nhiều trang khác nhau, không phải lỗi
# thật), gây khó chịu hơn là hữu ích. Giờ "Họ tên" xử lý như field đơn bình
# thường: giá trị ĐẦU TIÊN đọc được (thường từ trang 1) được khoá lại, các
# trang sau KHÔNG hỏi/xét lại nữa (xem CandidateRecord.still_needs() trong
# process_pdf) — khớp đúng thực tế trang 1 luôn có sẵn tên ứng viên rõ ràng.

# --------------------------------------------------------- giới hạn tốc độ
# Đo thực tế (2026-07-02) với key/model đang dùng: bắn 20 request đồng thời
# -> 3 request bị lỗi 429; thử lại ở mức 4-10 request đồng thời vẫn dính 429
# không đều -> API không công bố ngưỡng chính xác (không có header
# X-RateLimit-*/Retry-After), có vẻ giới hạn cả theo SỐ REQUEST ĐANG CHẠY
# ĐỒNG THỜI lẫn TẦN SUẤT. Áp cả 2 loại giới hạn cùng lúc cho AN TOÀN, dùng
# CHUNG 1 instance cho toàn bộ app (nhiều PDF, nhiều job/người dùng cùng lúc
# đều đi qua đúng 1 "cổng" này) — chỉnh qua env nếu tài khoản NVIDIA có hạn
# mức khác.
VLM_MAX_CONCURRENT = int(os.environ.get("VLM_MAX_CONCURRENT", "3"))
VLM_MIN_INTERVAL_SEC = float(os.environ.get("VLM_MIN_INTERVAL_SEC", "0.5"))  # ~2 req/s


class RateLimiter:
    """Token-bucket (giãn cách tối thiểu giữa các lượt gọi) + semaphore (số
    lượt đang chạy đồng thời) — thread-safe, dùng chung cho MỌI lượt gọi VLM
    trong cả process, bất kể bao nhiêu PDF/job xử lý song song."""

    def __init__(self, max_concurrent: int, min_interval_sec: float):
        self._sem = threading.Semaphore(max_concurrent)
        self._lock = threading.Lock()
        self._next_slot = time.monotonic()
        self._min_interval = min_interval_sec

    def __enter__(self):
        self._sem.acquire()
        with self._lock:
            now = time.monotonic()
            wait = max(0.0, self._next_slot - now)
            self._next_slot = max(now, self._next_slot) + self._min_interval
        if wait > 0:
            time.sleep(wait)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self._sem.release()
        return False


_rate_limiter = RateLimiter(VLM_MAX_CONCURRENT, VLM_MIN_INTERVAL_SEC)

# Model THẬT SỰ dùng cho mọi lượt gọi trong tiến trình (call_vlm + 3 hàm
# reread_*) — mặc định = MODEL (model chính), có thể bị check_api_reachable()
# đổi sang FALLBACK_MODEL nếu model chính không phản hồi lúc nhận job. Toàn
# process dùng chung 1 giá trị (khớp phạm vi RateLimiter ở trên) — 1 lần
# check_api_reachable() quyết định model cho các job xử lý sau đó, không phải
# quyết định lại mỗi trang.
_active_model_lock = threading.Lock()
_active_model = MODEL


def _set_active_model(model: str) -> None:
    global _active_model
    with _active_model_lock:
        if _active_model != model:
            print(f"⚠ Chuyển model VLM đang dùng: {_active_model} -> {model}")
        _active_model = model


def get_active_model() -> str:
    with _active_model_lock:
        return _active_model


# ------------------------------------------------------------ render ảnh

def render_page(doc: fitz.Document, page_index: int, dpi: int = RENDER_DPI) -> Image.Image:
    page = doc[page_index]
    pix = page.get_pixmap(dpi=dpi, colorspace=fitz.csRGB)
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def prepare_for_api(img: Image.Image, long_edge: int = API_LONG_EDGE) -> bytes:
    w, h = img.size
    scale = long_edge / max(w, h)
    if scale < 1:
        img = img.resize((round(w * scale), round(h * scale)), Image.LANCZOS)
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=85, optimize=True)
    return buf.getvalue()


def _encode_image(image_bytes: bytes) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(image_bytes).decode()


# \u ĐÚNG 4 ký tự hex — model đôi khi tự escape unicode tay và gõ sai 1 ký tự
# hex (VD "\u00em" thay vì "ê" khi định viết "ê"), làm json.loads crash
# hoàn toàn dù phần còn lại hợp lệ -> mất sạch dữ liệu cả trang. Dò các "\u"
# KHÔNG theo sau bởi 4 hex hợp lệ để tự sửa (escape luôn dấu \, JSON sẽ coi
# là text thường thay vì cố (và crash khi) hiểu nhầm là unicode escape).
_BAD_U_ESCAPE_RE = re.compile(r"\\u(?![0-9a-fA-F]{4})")


def _try_parse_json(text: str) -> dict | list | None:
    """1 lượt thử parse: json.loads thẳng -> raw_decode (bỏ qua rác/thừa
    ngoặc phía sau) -> cắt chuỗi theo rfind cũ. Trả None nếu cả 3 đều fail."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    starts = [i for i in (text.find("{"), text.find("[")) if i != -1]
    if not starts:
        return None
    start = min(starts)
    try:
        obj, _ = json.JSONDecoder().raw_decode(text, start)
        return obj
    except json.JSONDecodeError:
        pass
    end = max(text.rfind("}"), text.rfind("]"))
    if end < start:
        return None
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None


def _extract_json(text: str) -> dict | list:
    """Đo thực tế gặp 2 kiểu JSON hỏng từ model (không phải giả định):
    (1) THỪA 1 dấu đóng ngoặc ở cuối (nội dung dài, model đếm nhầm độ sâu) —
    json.loads thẳng báo "Extra data" dù phần JSON thật sự hợp lệ ->
    raw_decode() parse đúng 1 JSON value đầu, bỏ qua rác thừa phía sau.
    (2) Escape \\uXXXX hỏng (gõ sai 1 ký tự hex) -> json.loads/raw_decode
    đều crash ngay tại chỗ đó -> thử lại sau khi tự sửa escape hỏng."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?", "", text).strip()
    text = re.sub(r"```$", "", text).strip()

    result = _try_parse_json(text)
    if result is not None:
        return result

    sanitized = _BAD_U_ESCAPE_RE.sub(r"\\\\u", text)
    if sanitized != text:
        result = _try_parse_json(sanitized)
        if result is not None:
            return result

    raise ValueError(f"Không tìm thấy JSON trong phản hồi: {text[:200]!r}")


# ========================================================= SCHEMA TRƯỜNG

@dataclass
class FieldSpec:
    key: str
    hint: str


DOC_TYPE_DESCRIPTIONS: dict[str, str] = {
    "danh_gia_so_tuyen": "Bảng đánh giá ứng viên sơ tuyển / phân cấp năng lực "
                         "nhân viên (bảng điểm nhiều mục, có ô 'TỔNG ĐIỂM')",
    "checklist": "Checklist hồ sơ (bảng ~15 dòng có/thiếu giấy tờ) kèm "
                 "'VỊ TRÍ DỰ TUYỂN' và 'LỊCH SƠ VẤN'",
    "ly_lich": "Lý lịch ứng viên / sơ yếu lý lịch — kể cả trang tiếp diễn "
               "không có tiêu đề chính nhưng có bảng 'Tóm tắt quá trình bản "
               "thân' hoặc 'Thông tin gia đình'",
    "bang_cap": "Văn bằng chuyên môn (đại học/cao đẳng/thạc sĩ/tiến sĩ...) — "
                "KHÔNG phải bằng tốt nghiệp THPT",
    "cc_ngoai_ngu": "Chứng chỉ ngoại ngữ (TOEIC/IELTS/TOEFL/Aptis/Linguaskill...)",
    "cc_tin_hoc": "Chứng chỉ ứng dụng CNTT cơ bản/nâng cao",
    "cv": "CV/sơ yếu lý lịch tự thiết kế CÓ CẤU TRÚC rõ ràng (ảnh chân dung + "
          "các mục như 'Kinh nghiệm', 'Hoạt động xã hội', 'Kỹ năng', "
          "'Thành tích'...) — KHÔNG áp dụng cho đơn xin việc/thư ngỏ viết tay "
          "dạng văn xuôi (loại đó xếp vào 'khac')",
    "kham_suc_khoe_ket_luan": "Trang khám sức khỏe CÓ IN RÕ tiêu đề mục "
                              "'IV. KẾT LUẬN' ngay trên chính trang này — các "
                              "trang khác của cùng bộ hồ sơ khám sức khỏe "
                              "(bìa, khám lâm sàng, xét nghiệm...) KHÔNG có "
                              "mục này thì xếp vào 'khac'",
    "khac": "Mọi loại khác: CCCD, giấy khai sinh, đơn đăng ký dự tuyển, đơn "
            "xin việc/thư ngỏ viết tay, bằng tốt nghiệp THPT, bảng điểm, "
            "trang bìa/trắng, các trang khám sức khỏe KHÔNG có mục kết luận, "
            "văn bản hành chính khác",
}
DOC_TYPES = list(DOC_TYPE_DESCRIPTIONS.keys())

SINGLE_FIELD_SPECS: dict[str, list[FieldSpec]] = {
    "danh_gia_so_tuyen": [
        FieldSpec("Họ tên", "họ tên viết tay ngay sau nhãn 'Họ và tên'/'Họ tên' "
                   "ở đầu bảng — TUYỆT ĐỐI không lấy tên bất kỳ ai xuất hiện "
                   "trong khối CHỮ KÝ (Ban Sơ Tuyển, Trưởng Phòng...) dù trông "
                   "giống tên người; nếu trang này không có nhãn 'Họ tên' ứng "
                   "viên rõ ràng, trả null"),
        FieldSpec("Năm sinh", "năm sinh 4 chữ số ngay sau nhãn 'Năm sinh' ở đầu "
                   "bảng — nếu trang này không có nhãn đó, trả null, đừng đoán"),
        # "Khoa dự kiến tuyển dụng" VÀ "Người sơ vấn" KHÔNG hỏi ở đây — cả 2
        # đều nằm ở cuối trang, chữ viết tay/chữ ký khó đọc trên ảnh cả trang
        # đã nén. "Khoa dự kiến tuyển dụng" còn bị nhiễu bởi chữ "chăm sóc"
        # lặp lại nhiều lần trong bảng chấm điểm phía trên (đã xác nhận thực
        # tế: ảnh gốc ghi "Khám bệnh", model trả "chăm sóc"). Xem
        # reread_danh_gia_footer(): 1 lượt gọi RIÊNG, crop bỏ hẳn bảng điểm
        # phía trên, đọc CẢ 2 field cùng lúc ở độ phân giải cao hơn hẳn.
        FieldSpec("Năm tốt nghiệp", "năm tốt nghiệp 4 chữ số, gần năm sinh — một số "
                   "mẫu/vị trí không in trường này trên trang, khi đó trả null, "
                   "không suy đoán"),
        FieldSpec("Kết quả sơ vấn", "số 'TỔNG ĐIỂM' khoanh tròn hoặc in cuối bảng"),
        FieldSpec("Ngày sơ vấn",
                   "ngày ký ghi ở dòng 'TPHCM, ngày ... tháng ... năm ...' ngay "
                   "phía trên/cạnh chữ ký khối 'TRƯỞNG PHÒNG' cuối trang — chép "
                   "đúng số ngày/tháng/năm viết tay ở đúng dòng này, trả về theo "
                   "định dạng DD/MM/YYYY. KHÔNG lấy ngày từ bất kỳ trang nào khác."),
    ],
    "checklist": [
        FieldSpec("Họ tên", "họ tên ứng viên ghi ở đầu bảng checklist"),
        FieldSpec("Vị trí tuyển dụng", "ô đã tick ở dòng 'VỊ TRÍ DỰ TUYỂN'"),
        # "Thông tin ứng viên" KHÔNG hỏi ở đây — chữ viết tay ghi chú nội bộ,
        # nhiều viết tắt, chỉ chiếm 1 góc nhỏ trang nên đọc trên ảnh cả trang
        # (đã nén xuống API_LONG_EDGE) hay sai. Xem reread_checklist_note():
        # crop riêng vùng này gửi lượt gọi RIÊNG ở độ phân giải cao hơn hẳn.
    ],
    "ly_lich": [
        FieldSpec("Tình trạng hôn nhân",
                   "ô đã tick trong 'Tình trạng cá nhân': Độc thân / Đã kết hôn / Ly hôn / Khác"),
    ],
    "bang_cap": [
        FieldSpec("Bằng cấp chuyên môn", "tên đầy đủ của bằng/chứng chỉ chuyên môn đọc "
                   "trực tiếp trên văn bằng (loại bằng + tên ngành)"),
        FieldSpec("Xếp loại tốt nghiệp", "Xuất sắc/Giỏi/Khá/Trung bình, ghi ở 'Hạng tốt nghiệp' hoặc 'Degree classification'"),
        FieldSpec("Nơi đào tạo", "tên trường cấp bằng"),
    ],
    "cc_ngoai_ngu": [
        FieldSpec("Ngoại ngữ",
                   "ghép 'tên ngôn ngữ' + 'bậc/trình độ/điểm số thật đọc được trên "
                   "CHÍNH ảnh này' thành 1 chuỗi ngắn — mỗi ứng viên có ngôn ngữ và "
                   "điểm số khác nhau, đọc đúng số thật trên ảnh, KHÔNG dùng lại "
                   "điểm số đã thấy ở lượt gọi khác"),
    ],
    "cc_tin_hoc": [
        FieldSpec("Vi tính",
                   "'Cơ bản' hoặc 'Nâng cao' suy từ tên chứng chỉ ứng dụng CNTT cơ bản/nâng cao"),
    ],
    # "Sức khoẻ_Kết luận/Phân loại" và "Sức khoẻ_Bệnh lý kèm theo/Khuyến nghị"
    # KHÔNG hỏi ở đây nữa — đã xác nhận thực tế NHIỀU LẦN: lượt phân loại
    # gộp 9 loại đôi khi gắn nhầm nhãn kham_suc_khoe_ket_luan cho trang
    # KHÔNG có mục "IV. KẾT LUẬN" (VD trang "Câu hỏi khác"/"Tiền sử thai
    # sản"), và trang sai đó không phải lúc nào cũng hiền lành trả "Cần
    # kiểm tra" — có lần trích nhầm hẳn nội dung khác (ngày ký, chữ ký) làm
    # câu trả lời "thật", khoá mất câu trả lời đúng của trang thật. Xem
    # reread_kham_suc_khoe_ket_luan(): lượt gọi RIÊNG, CHỈ làm 1 việc duy
    # nhất là tự xác minh trang có thật sự chứa "IV. KẾT LUẬN" hay không
    # trước khi trích xuất — tách biệt khỏi việc phân loại 9 loại khác nên
    # đáng tin cậy hơn hẳn.
    "kham_suc_khoe_ket_luan": [],
}

# 2 cột CHỈ được phép chứa SỐ NĂM 4 CHỮ SỐ dạng text (VD "2013") — Template.xlsx
# có sẵn number_format kiểu ngày (mm/yyyy) trên 2 cột này, nếu ghi vào dạng số
# (int/float) Excel sẽ tự hiểu thành serial-date và hiển thị ngày rác. Luôn ép
# kiểu str khi merge (xem CandidateRecord.apply_group) để không bao giờ dính lỗi
# này, bất kể model trả int hay str.
YEAR_ONLY_COLUMNS = {"Quá trình_Từ", "Quá trình_Đến"}

REPEATING_GROUPS: dict[str, dict] = {
    "QT": {
        "doc_types": {"ly_lich"},
        "columns": ["Quá trình_Loại", "Quá trình_Từ", "Quá trình_Đến",
                    "Quá trình_Đơn vị/Trường/Cơ quan", "Quá trình_Ngành/Vị trí/Nội dung"],
        "hint": ("Bảng 'Tóm tắt quá trình bản thân' — mỗi dòng học tập/công tác là "
                 "1 phần tử. Quá trình_Loại = 'Học tập' hoặc 'Làm việc' suy từ chức "
                 "danh. Quá trình_Từ/Quá trình_Đến = CHỈ SỐ NĂM 4 CHỮ SỐ dạng chuỗi "
                 "văn bản (VD \"2013\"), TUYỆT ĐỐI KHÔNG kèm tháng/ngày, không dùng "
                 "định dạng ngày tháng nào khác."),
    },
    "GD": {
        "doc_types": {"ly_lich"},
        "columns": ["Gia đình_Quan hệ", "Gia đình_Họ tên", "Gia đình_Năm sinh",
                    "Gia đình_Nghề nghiệp", "Gia đình_Địa chỉ"],
        "hint": ("Mục 'Thông tin gia đình' — mỗi thành viên (Cha, Mẹ, Anh/chị/em "
                 "ruột...) là 1 phần tử. Cột nghề nghiệp chia 2 ô con 'Trước 1975' "
                 "và 'Sau 1975' — Gia đình_Nghề nghiệp lấy NỘI DUNG CHỮ THẬT ghi "
                 "trong ô 'Sau 1975' nếu ô đó có chữ, không thì lấy nội dung ô "
                 "'Trước 1975'. 'Trước 1975'/'Sau 1975' CHỈ là tên 2 ô con để bạn "
                 "biết ô nào cần đọc — TUYỆT ĐỐI không trả lại đúng 2 chữ đó, phải "
                 "là nghề nghiệp thật viết trong ô (VD 'Công nhân viên', 'Sinh "
                 "viên...'); nếu cả 2 ô đều trống thì trả null."),
    },
    "NK": {
        "doc_types": {"cv"},
        "columns": ["Ngoại khoá_Thời gian", "Ngoại khoá_Nội dung hoạt động",
                    "Ngoại khoá_Vai trò/Kết quả"],
        "hint": ("Liệt kê ĐẦY ĐỦ, KHÔNG bỏ sót, TỪNG gạch đầu dòng/mục riêng lẻ "
                 "trong các phần 'Kinh nghiệm lâm sàng', 'Hoạt động xã hội', "
                 "'Thành tích', 'Tình nguyện' của CV — mỗi gạch đầu dòng LÀ 1 "
                 "phần tử trong mảng, KHÔNG gộp nhiều gạch đầu dòng lại thành 1 "
                 "câu tóm tắt, KHÔNG bỏ sót mục nào dù ngắn. Ngoại khoá_Thời gian "
                 "lấy đúng mốc thời gian in kèm mục đó nếu có (VD '08/2023 - "
                 "05/2025'), để null nếu mục đó không ghi rõ năm."),
    },
}

# Field suy ra từ transcript dòng tiêu đề, KHÔNG hỏi model trực tiếp (xem lý do
# trong PLAN_VLM_CLASSIFY lịch sử: hỏi thẳng "vị trí là gì" dễ khiến model
# phán đoán sai / bịa — chép nguyên văn rồi tách bằng luật Python đáng tin cậy hơn).
HEADER_DERIVED_FIELDS: dict[str, str] = {"danh_gia_so_tuyen": "Vị trí tuyển dụng"}
HEADER_LINES_SCHEMA_KEY = "_dong_chu_tieu_de"
HEADER_LINES_INSTRUCTION = (
    f'\n  "{HEADER_LINES_SCHEMA_KEY}": ["...", "..."],  // chép NGUYÊN VĂN '
    "từng dòng chữ IN ở nửa trên ảnh, từ mép trên đến hết dòng tiêu đề chữ to "
    "nhất và dòng NGAY SAU nó (nếu có), đúng thứ tự trên xuống, tối đa 5 dòng"
)


def _parse_position_from_header_lines(lines) -> str | None:
    def _is_boilerplate(s: str) -> bool:
        u = s.upper().strip()
        if not u:
            return True
        if "BỆNH VIỆN" in u or "PHÒNG" in u or "PHỔNG" in u:
            return True
        return u.startswith(("HỌ", "HO ", "NĂM", "NAM "))

    if not isinstance(lines, list):
        return None
    for i, line in enumerate(lines[:6]):
        if not isinstance(line, str) or _is_boilerplate(line):
            continue
        matches = list(re.finditer(r"tuy[eêể]n", line, flags=re.IGNORECASE))
        if not matches:
            continue
        rest = line[matches[-1].end():].strip(" :-.")
        if rest:
            return rest
        for nxt in lines[i + 1:6]:
            if isinstance(nxt, str) and not _is_boilerplate(nxt):
                return nxt.strip()
        return None
    return None


def _is_pure_column_label_echo(value) -> bool:
    if not isinstance(value, str) or "1975" not in value:
        return False
    stripped = re.sub(r"\s+", " ", value.upper()).strip()
    residual = re.sub(r"\b(TRUOC|SAU|1975|TRƯỚC)\b", "", stripped).strip()
    return residual == ""


ABBREVIATION_GLOSSARY = (
    "Một số từ viết tắt tiếng Việt hay gặp trong ghi chú nội bộ nhân sự bệnh "
    "viện — dùng để NHẬN DIỆN đúng chữ viết tay thay vì đoán mò từng ký tự: "
    "ĐD=Điều Dưỡng, ĐH=Đại Học, CĐ=Cao Đẳng, CNTT=Công Nghệ Thông Tin, "
    "GMHS=Gây Mê Hồi Sức, HSTC=Hồi Sức Tích Cực, DVCSNB=Dịch Vụ Chăm Sóc "
    "Người Bệnh, HH=Hô Hấp, TM=Tim Mạch, TN=Tiết Niệu, NgTK=Ngoại Thần Kinh, "
    "CĐHA=Chẩn Đoán Hình Ảnh, PHCN=Phục Hồi Chức Năng, XN=Xét Nghiệm, "
    "HL=Hộ Lý, HS=Hộ Sinh, GMHS=Gây Mê Hồi Sức, Vb/Vợ=vợ, Ck=chồng. Đây chỉ là "
    "gợi ý các từ THƯỜNG gặp, KHÔNG có nghĩa mọi chữ viết tắt trên ảnh đều nằm "
    "trong danh sách này — vẫn phải đọc đúng chữ thật trên ảnh."
)

ANTI_HALLUCINATION = (
    "TUYỆT ĐỐI KHÔNG được bịa, suy đoán hay tự nghĩ ra bất kỳ giá trị nào. "
    "Nếu một trường CÓ xuất hiện trên trang nhưng chữ viết tay mờ/khó đọc/"
    "không chắc chắn đọc đúng, hoặc không thể ép về đúng định dạng yêu cầu "
    "(VD thiếu năm để ghép ngày DD/MM/YYYY), hãy trả về ĐÚNG CHUỖI "
    '"Cần kiểm tra" cho trường đó (không phải null, không tự bịa thêm phần '
    "còn thiếu) để người duyệt biết cần xem lại bằng mắt. Chỉ trả null khi "
    "trường đó THỰC SỰ không xuất hiện trên trang này."
)

JSON_OUTPUT_RULE = (
    "Khi trả JSON: viết TRỰC TIẾP ký tự tiếng Việt có dấu trong chuỗi (VD "
    "\"ê\", \"Đ\", \"ọ\"...), TUYỆT ĐỐI KHÔNG tự mã hoá thành escape "
    "\\uXXXX — dễ gõ sai 1 ký tự hex (VD \\u00em thay vì \\u00ea) làm hỏng "
    "toàn bộ JSON. Chỉ đóng ĐÚNG SỐ dấu ngoặc nhọn cần thiết, không thừa "
    "dấu `}` nào ở cuối."
)

SYSTEM_PROMPT = (
    "Bạn là trợ lý đọc ảnh scan hồ sơ tuyển dụng nhân sự y tế tiếng Việt, làm "
    "2 việc trong CÙNG 1 lượt: (1) xác định loại trang, (2) nếu loại trang "
    "thuộc danh sách cần trích xuất, đọc kỹ ảnh (kể cả chữ viết tay) và trả "
    "dữ liệu đúng theo schema của ĐÚNG loại đó. " + ANTI_HALLUCINATION +
    " " + JSON_OUTPUT_RULE
)


def _build_page_prompt() -> str:
    lines = ["Bước 1 — Xác định LOẠI TRANG, chọn đúng 1 mã trong danh sách sau:"]
    for dt, desc in DOC_TYPE_DESCRIPTIONS.items():
        lines.append(f'  "{dt}": {desc}')
    lines.append("")
    lines.append(
        "Bước 2 — Nếu loại trang là \"khac\", trả JSON: "
        '{"doc_type": "khac", "data": {}}. Nếu là 1 trong các loại còn lại, '
        "điền \"data\" theo ĐÚNG schema tương ứng loại đó dưới đây (chỉ điền "
        "field/khối lặp thuộc đúng doc_type bạn vừa chọn, bỏ qua các schema "
        "khác không liên quan):"
    )
    for dt in DOC_TYPES:
        if dt == "khac":
            continue
        specs = SINGLE_FIELD_SPECS.get(dt, [])
        groups = {gk: g for gk, g in REPEATING_GROUPS.items() if dt in g["doc_types"]}
        if not specs and not groups:
            continue
        lines.append(f'\nSchema cho doc_type="{dt}":')
        lines.append("{")
        for s in specs:
            lines.append(f'  "{s.key}": null,  // {s.hint}')
        if dt in HEADER_DERIVED_FIELDS:
            lines.append(HEADER_LINES_INSTRUCTION)
        for gk, g in groups.items():
            cols_sample = ", ".join(f'"{c}": null' for c in g["columns"])
            lines.append(
                f'  "{gk}": [ {{{cols_sample}}} ],  // {g["hint"]} — CHỈ điền '
                f"nếu bảng này THẬT SỰ xuất hiện trên CHÍNH trang này, không "
                f"thì trả []."
            )
        lines.append("}")

    lines.append(
        "\nTrả về ĐÚNG 1 object JSON duy nhất dạng "
        '{"doc_type": "<mã loại đã chọn>", "data": {...theo schema của loại '
        'đó...}}, không thêm lời dẫn, không markdown.'
    )
    return "\n".join(lines)


_PAGE_PROMPT = _build_page_prompt()


# ============================================================ TRẠNG THÁI

@dataclass
class CandidateRecord:
    single: dict[str, str | None] = field(default_factory=dict)
    locked: set[str] = field(default_factory=set)
    QT: list[dict] = field(default_factory=list)
    GD: list[dict] = field(default_factory=list)
    NK: list[dict] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    log: list[dict] = field(default_factory=list)

    def still_needs(self, key: str) -> bool:
        """True nếu field chưa có giá trị THẬT (chưa khoá, hoặc đang khoá
        bằng "Cần kiểm tra" — vẫn còn cơ hội được 1 trang khác trả lời tốt
        hơn). Dùng thay cho "key not in self.locked" ở mọi nơi gọi
        apply_single/reread — "Cần kiểm tra" không được tính là đã xong."""
        return key not in self.locked or self.single.get(key) == "Cần kiểm tra"

    def apply_single(self, key: str, value, source_page: int) -> None:
        """Khoá theo giá trị ĐẦU TIÊN đọc được, NGOẠI TRỪ 1 trường hợp: giá
        trị đang khoá là "Cần kiểm tra" (model không chắc ở 1 trang trước) —
        khi đó CHO PHÉP 1 câu trả lời thật (khác "Cần kiểm tra") từ trang sau
        ghi đè lên. KHÔNG cho chiều ngược lại (không hạ cấp 1 câu trả lời
        thật thành "Cần kiểm tra"). Lý do: 1 doc_type (VD kham_suc_khoe_ket_luan)
        có thể khớp NHIỀU trang thật (model phân loại không hoàn hảo 100%) —
        đã xác nhận thực tế 1 trang không phải "IV. KẾT LUẬN" nhưng vẫn bị
        gắn nhãn này và trả "Cần kiểm tra", khoá mất field trước khi trang
        kết luận thật (có nội dung) kịp trả lời."""
        value = (value or "").strip() if isinstance(value, str) else value
        if not value:
            return
        if key in CROSS_CHECK_FIELDS and key in self.single:
            if str(self.single[key]).strip().lower() != str(value).strip().lower():
                self.flags.append(
                    f"[Trang {source_page}] {key} lệch: "
                    f"đã có '{self.single[key]}', trang này đọc '{value}'")
            return
        if key in self.locked:
            if self.single.get(key) == "Cần kiểm tra" and value != "Cần kiểm tra":
                self.single[key] = value
            return
        self.single[key] = value
        self.locked.add(key)

    def apply_group(self, group_key: str, rows: list[dict], source_page: int) -> None:
        target = getattr(self, group_key)
        for row in rows:
            cleaned = {k: (v.strip() if isinstance(v, str) else v)
                       for k, v in row.items()}
            for col in YEAR_ONLY_COLUMNS:
                if col in cleaned and cleaned[col] is not None:
                    cleaned[col] = str(cleaned[col]).strip()
            if isinstance(cleaned.get("Gia đình_Nghề nghiệp"), str) and \
                    _is_pure_column_label_echo(cleaned["Gia đình_Nghề nghiệp"]):
                cleaned["Gia đình_Nghề nghiệp"] = None
            if not any(cleaned.values()):
                continue
            if cleaned in target:
                continue
            target.append(cleaned)

    def to_dict(self) -> dict:
        return {"single": self.single, "QT": self.QT, "GD": self.GD, "NK": self.NK,
                "flags": self.flags}


# ================================================================ CLIENT

def _post_chat_completion(payload: dict) -> str:
    """Gửi 1 lượt /chat/completions qua RateLimiter dùng chung, trả về
    content text thô. Retry có backoff — 429 (đã đo thực tế: dính khi nhiều
    lượt gọi chạy đồng thời) chờ lâu hơn hẳn lỗi khác + có jitter để tránh
    nhiều luồng cùng retry đúng 1 thời điểm (thundering herd)."""
    if not API_KEY:
        raise RuntimeError("Thiếu VLM_API_KEY (đặt biến môi trường trước khi chạy).")
    headers = {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}

    last_err = None
    for attempt in range(1, MAX_RETRIES + 2):
        try:
            with _rate_limiter:
                resp = requests.post(f"{API_BASE}/chat/completions", headers=headers,
                                      json=payload, timeout=REQUEST_TIMEOUT)
            if resp.status_code == 429:
                raise requests.HTTPError("429 Too Many Requests", response=resp)
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"]
        except Exception as e:  # noqa: BLE001 — muốn bắt mọi lỗi để retry
            last_err = e
            if attempt <= MAX_RETRIES:
                is_429 = isinstance(e, requests.HTTPError) and \
                    getattr(e.response, "status_code", None) == 429
                base = 3.0 if is_429 else 1.5
                time.sleep(base * attempt + random.uniform(0, 1.0))
                continue
    raise RuntimeError(f"Gọi VLM thất bại sau {MAX_RETRIES + 1} lần: {last_err}")


def _ping_model(model: str) -> tuple[bool, str | None]:
    headers = {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}
    payload = {
        "model": model, "temperature": 0, "max_tokens": 5,
        "messages": [{"role": "user", "content": "ping"}],
    }
    try:
        with _rate_limiter:
            resp = requests.post(f"{API_BASE}/chat/completions", headers=headers,
                                  json=payload, timeout=WARMUP_TIMEOUT)
        resp.raise_for_status()
        return True, None
    except Exception as e:  # noqa: BLE001
        return False, str(e)


FALLBACK_PING_FAST_FAIL_SEC = 15  # xem _ping_fallback_with_retry


def _ping_fallback_with_retry(model: str, retries: int = 2,
                               retry_gap: float = 1.5) -> tuple[bool, str | None]:
    """Thử lại tối đa `retries` lần CHỈ khi lỗi đến NHANH (< FALLBACK_PING_
    FAST_FAIL_SEC giây — lỗi HTTP tức thì kiểu 503, khác cold-start thật) —
    đã gặp thực tế: model dự phòng thỉnh thoảng trả lỗi thoáng qua (503
    Service Unavailable) trong ~1.5s rồi lượt gọi NGAY SAU lại bình thường.
    _ping_model() (dùng cho model CHÍNH) cố tình KHÔNG có retry — nhưng nếu
    model dự phòng cũng không retry, 1 lượt lỗi thoáng qua sẽ làm hỏng cả cơ
    chế dự phòng (job bị từ chối dù model dự phòng THẬT SỰ đang hoạt động
    bình thường). Nếu lỗi đến GẦN hết WARMUP_TIMEOUT (giống cold-start thật,
    không phải lỗi thoáng qua) thì KHÔNG thử lại — tránh cộng dồn chờ quá
    lâu cho người dùng."""
    last_ok, last_err = False, None
    for attempt in range(retries + 1):
        t0 = time.monotonic()
        ok, err = _ping_model(model)
        if ok:
            return True, None
        elapsed = time.monotonic() - t0
        last_ok, last_err = ok, err
        if elapsed > FALLBACK_PING_FAST_FAIL_SEC or attempt == retries:
            break
        time.sleep(retry_gap)
    return last_ok, last_err


def check_api_reachable() -> tuple[bool, str | None, bool]:
    """Gọi thử 1 lượt NHẸ (không ảnh, không retry) với timeout dài
    (WARMUP_TIMEOUT) để xác nhận API còn phản hồi TRƯỚC khi nhận job —
    tránh nhận PDF rồi mới phát hiện API treo sau nhiều phút xử lý dở dang.
    Timeout dài hơn hẳn REQUEST_TIMEOUT bình thường vì đã gặp thực tế: sau
    khi HF Space ngủ lâu ngày rồi khởi động lại, lượt gọi ĐẦU TIÊN tới model
    có thể cần thời gian "khởi động lại" phía NVIDIA lâu hơn 90s bình
    thường — cho lượt kiểm tra này thời gian chờ rộng rãi, KHÔNG retry (chỉ
    cần biết có phản hồi hay không, không cần vội).

    Thử model CHÍNH trước; nếu không phản hồi và có cấu hình FALLBACK_MODEL,
    thử tiếp model dự phòng — nếu dự phòng phản hồi được thì các job xử lý
    SAU lượt gọi này sẽ dùng model dự phòng (xem get_active_model()/
    _set_active_model()). Ngược lại (model chính sống), luôn quay lại dùng
    model chính — tự "hồi phục" mỗi lần có job mới, không cần khởi động lại
    server thủ công khi NVIDIA hết sự cố.

    Trả (ok, err, used_fallback)."""
    if not API_KEY:
        return False, "Thiếu VLM_API_KEY", False

    ok, err = _ping_model(MODEL)
    if ok:
        _set_active_model(MODEL)
        return True, None, False

    if not FALLBACK_MODEL or FALLBACK_MODEL == MODEL:
        return False, err, False

    ok_fb, err_fb = _ping_fallback_with_retry(FALLBACK_MODEL)
    if ok_fb:
        _set_active_model(FALLBACK_MODEL)
        return True, err, True

    return False, f"model chính ({MODEL}): {err}; model dự phòng ({FALLBACK_MODEL}): {err_fb}", False


def call_vlm(image_bytes: bytes) -> dict:
    payload = {
        "model": get_active_model(),
        "temperature": 0,
        "max_tokens": MAX_OUTPUT_TOKENS,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": [
                {"type": "text", "text": _PAGE_PROMPT},
                {"type": "image_url", "image_url": {"url": _encode_image(image_bytes)}},
            ]},
        ],
    }
    content = _post_chat_completion(payload)
    return _extract_json(content)


# "THÔNG TIN ỨNG VIÊN" luôn nằm dưới mốc này trên mẫu checklist hiện tại —
# crop riêng vùng này thay vì dùng chung ảnh cả trang (đã nén xuống
# API_LONG_EDGE) để tăng mật độ điểm ảnh hiệu dụng cho đúng dòng chữ viết tay
# khó đọc/nhiều viết tắt này.
CHECKLIST_NOTE_CROP_TOP_FRAC = 0.55
NOTE_LONG_EDGE = 1600  # crop đã nhỏ sẵn nên gần như giữ nguyên độ nét gốc


def reread_checklist_note(img: Image.Image) -> str | None:
    """Gọi VLM RIÊNG 1 lượt, chỉ để đọc khung 'THÔNG TIN ỨNG VIÊN' ở độ phân
    giải cao hơn hẳn ảnh cả trang, kèm bảng từ viết tắt thường gặp."""
    w, h = img.size
    crop = img.crop((0, int(h * CHECKLIST_NOTE_CROP_TOP_FRAC), w, h))
    crop_bytes = prepare_for_api(crop, long_edge=NOTE_LONG_EDGE)

    system_prompt = (
        "Bạn là trợ lý đọc chữ viết tay tiếng Việt trong ghi chú nội bộ nhân "
        "sự bệnh viện. " + ANTI_HALLUCINATION + " " + JSON_OUTPUT_RULE +
        " " + ABBREVIATION_GLOSSARY
    )
    user_prompt = (
        "Ảnh này là phần dưới của 1 trang checklist hồ sơ ứng tuyển, chứa "
        "khung có tiêu đề in 'THÔNG TIN ỨNG VIÊN' — đây là ghi chú nội bộ của "
        "nhân sự (có thể là từ viết tắt, tên khoa, quan hệ nhân thân...). "
        "Chép lại ĐÚNG NGUYÊN VĂN toàn bộ nội dung viết tay trong khung này, "
        "kể cả viết tắt, không diễn giải hay thêm chữ, không lấy họ tên ứng "
        "viên nếu vô tình còn sót trong ảnh. Nếu ảnh không có khung 'THÔNG "
        "TIN ỨNG VIÊN' nào hoặc khung đó trống, trả null. Trả về ĐÚNG 1 "
        'object JSON: {"thong_tin_ung_vien": "..." hoặc null}, không thêm '
        "lời dẫn, không markdown."
    )
    payload = {
        "model": get_active_model(),
        "temperature": 0,
        "max_tokens": 500,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": [
                {"type": "text", "text": user_prompt},
                {"type": "image_url", "image_url": {"url": _encode_image(crop_bytes)}},
            ]},
        ],
    }
    content = _post_chat_completion(payload)
    result = _extract_json(content)
    return result.get("thong_tin_ung_vien") if isinstance(result, dict) else None


# "Khoa dự kiến tuyển dụng" luôn nằm ở khoảng dưới cùng trang danh_gia_so_tuyen
# (sau khối chữ ký) — crop từ mốc này xuống hết trang để LOẠI HẲN bảng chấm
# điểm phía trên (chứa chữ "chăm sóc" lặp lại rất nhiều lần, dễ gây nhiễu).
DANH_GIA_KHOA_CROP_TOP_FRAC = 0.65
# Crop này vẫn gần bằng chiều rộng cả trang (~2475px ở 300 DPI) — nếu resize
# xuống NOTE_LONG_EDGE=1600 như checklist thì gần như KHÔNG tăng độ phân giải
# hiệu dụng so với ảnh cả trang (đã thử, vẫn đọc sai). Dùng long_edge cao hơn
# hẳn kích thước crop thật để prepare_for_api KHÔNG resize xuống — giữ nguyên
# độ nét gốc 300 DPI cho riêng lượt gọi này.
KHOA_LONG_EDGE = 3000


def reread_danh_gia_footer(img: Image.Image) -> dict:
    """Gọi VLM RIÊNG 1 lượt, đọc CẢ 2 field ở cuối trang 'danh_gia_so_tuyen'
    (Khoa dự kiến tuyển dụng + Người sơ vấn) từ CÙNG 1 crop độ phân giải gốc
    (không resize) — cả 2 đều nằm trong cùng vùng cuối trang (khối chữ ký +
    dòng khoa), gộp 1 lượt gọi để tiết kiệm mà vẫn giữ đúng độ nét cần thiết,
    KHÔNG kèm bảng chấm điểm phía trên (nguồn gây nhiễu đã xác nhận thực tế:
    model chép nhầm "chăm sóc" — từ lặp lại nhiều lần trong bảng điểm — thay
    vì đọc đúng chữ viết tay thật ở dòng Khoa dự kiến tuyển dụng)."""
    w, h = img.size
    crop = img.crop((0, int(h * DANH_GIA_KHOA_CROP_TOP_FRAC), w, h))
    crop_bytes = prepare_for_api(crop, long_edge=KHOA_LONG_EDGE)

    system_prompt = (
        "Bạn là trợ lý đọc chữ viết tay tiếng Việt trong biểu mẫu đánh giá "
        "nhân sự bệnh viện. " + ANTI_HALLUCINATION + " " + JSON_OUTPUT_RULE
    )
    user_prompt = (
        "Ảnh này là phần dưới của 1 trang 'BẢNG ĐÁNH GIÁ ỨNG VIÊN SƠ TUYỂN', "
        "đọc CẢ 2 thông tin sau:\n"
        "1. \"khoa_du_kien_tuyen_dung\": tìm dòng in sẵn 'Khoa dự kiến tuyển "
        "dụng:' và chép lại ĐÚNG NGUYÊN VĂN chữ viết tay ngay sau dấu hai "
        "chấm trên đúng dòng đó — đây LÀ TÊN 1 KHOA/PHÒNG BAN cụ thể của "
        "bệnh viện (VD 'Khám bệnh', 'Gây mê Hồi sức', 'Ngoại thần kinh', "
        "'Chẩn đoán hình ảnh'...). Ảnh có thể còn sót vài dòng cuối bảng "
        "chấm điểm phía trên chứa các cụm từ như 'chăm sóc', 'chất lượng "
        "chăm sóc' — đó là tiêu đề mục chấm điểm, TUYỆT ĐỐI KHÔNG phải tên "
        "khoa, đừng lấy nhầm chữ từ đó. LƯU Ý QUAN TRỌNG (đã đọc sai thực "
        "tế nhiều lần): chữ viết tay 'Chẩn đoán hình ảnh' rất dễ bị đọc "
        "nhầm thành 'Chăm sóc hình ảnh' vì từ 'chăm sóc' xuất hiện quá "
        "nhiều trên trang này — nếu bạn định trả lời có chữ 'chăm sóc', "
        "hãy NHÌN LẠI THẬT KỸ nét chữ đầu tiên trước khi kết luận (có phải "
        "thật sự là 'Chăm' hay là 'Chẩn'/'Chẩn đoán' bị đọc nhầm); nếu vẫn "
        "không chắc chắn 100%, trả \"Cần kiểm tra\" thay vì đoán liều theo "
        "'chăm sóc'.\n"
        "2. \"nguoi_so_van\": ĐẾM VÀ ĐỌC HẾT từng chữ ký/tên trong TOÀN BỘ "
        "khối 'BAN SƠ TUYỂN' — khối này có thể có NHIỀU HƠN 2 người ký dù "
        "chỉ in sẵn 2 nhãn 'Thành viên 1'/'Thành viên 2' (có thể có người ký "
        "thêm không nằm dưới nhãn nào), đừng dừng lại ở đúng 2 tên — CỘNG "
        "THÊM tên người ký khối 'TRƯỞNG PHÒNG'. Nối TẤT CẢ tên tìm được bằng "
        "dấu phẩy, đúng thứ tự trái sang phải rồi đến Trưởng Phòng — lấy TÊN "
        "NGƯỜI thật (chữ in hoặc chữ ký kèm tên đọc được, có tiền tố như "
        "'CNĐD.'/'CNGM.' thì bỏ tiền tố chỉ giữ tên), KHÔNG trả nhãn chức "
        "danh như 'Trưởng phòng'/'Thành viên 1'. Đây là dòng chữ ký, đọc kỹ "
        "từng nét chữ ký để không bỏ sót người nào.\n"
        "Nếu ảnh này không có đủ 2 mục trên (VD không có dòng 'Khoa dự kiến "
        "tuyển dụng' hoặc không có khối chữ ký), trả null cho đúng mục bị "
        "thiếu. Trả về ĐÚNG 1 object JSON: "
        '{"khoa_du_kien_tuyen_dung": "..." hoặc null, '
        '"nguoi_so_van": "..." hoặc null}, không thêm lời dẫn, không markdown.'
    )
    payload = {
        "model": get_active_model(),
        "temperature": 0,
        "max_tokens": 500,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": [
                {"type": "text", "text": user_prompt},
                {"type": "image_url", "image_url": {"url": _encode_image(crop_bytes)}},
            ]},
        ],
    }
    content = _post_chat_completion(payload)
    result = _extract_json(content)
    return result if isinstance(result, dict) else {}


def reread_kham_suc_khoe_ket_luan(img: Image.Image) -> dict | None:
    """Gọi VLM RIÊNG 1 lượt, CHỈ làm đúng 1 việc: tự xác minh trang này có
    THẬT SỰ chứa mục 'IV. KẾT LUẬN' hay không trước khi trích xuất — không
    dùng ảnh crop (vị trí mục Kết luận không cố định giữa các hồ sơ, không
    thể crop theo % chiều cao như đã làm cho Khoa dự kiến tuyển dụng), mà
    dùng nguyên ảnh cả trang nhưng tách khỏi lượt phân loại gộp 9 loại — chỉ
    làm 1 việc duy nhất nên đáng tin cậy hơn hẳn (đã xác nhận thực tế: lượt
    gộp đôi khi gắn nhầm nhãn cho trang không có mục này, trả về nội dung
    sai không phải lúc nào cũng là "Cần kiểm tra" nên không tự lộ ra là sai).
    Trả None nếu trang này KHÔNG thật sự có mục "IV. KẾT LUẬN"."""
    img_bytes = prepare_for_api(img)

    system_prompt = (
        "Bạn là trợ lý xác minh + đọc ảnh scan tiếng Việt. " + ANTI_HALLUCINATION +
        " " + JSON_OUTPUT_RULE
    )
    user_prompt = (
        "Nhìn kỹ TOÀN BỘ ảnh này (đây là 1 trang trong bộ hồ sơ khám sức "
        "khỏe, có thể là bìa, khám lâm sàng, xét nghiệm, câu hỏi khác, hoặc "
        "trang kết luận — bạn cần tự xác định).\n"
        "Câu hỏi: trang này có THẬT SỰ in rõ tiêu đề mục 'IV. KẾT LUẬN' hay "
        "không? CHỈ trả lời có nếu bạn THẬT SỰ nhìn thấy đúng dòng chữ in "
        "'IV. KẾT LUẬN' trên ảnh này — TUYỆT ĐỐI không suy đoán từ ngữ cảnh "
        "(VD trang có chữ ký/ngày tháng/câu hỏi về tiền sử bệnh/thai sản "
        "nhưng KHÔNG có dòng 'IV. KẾT LUẬN' thì vẫn tính là KHÔNG).\n"
        "Nếu KHÔNG có mục này trên trang: trả "
        '{"co_ket_luan": false, "phan_loai": null, "benh_ly": null}.\n'
        "Nếu CÓ, trả:\n"
        '{"co_ket_luan": true, '
        '"phan_loai": "<số La Mã ở dòng \'1. Phân loại sức khỏe\'>", '
        '"benh_ly": "<TOÀN BỘ nội dung chép nguyên văn TỪ dòng \'IV. KẾT '
        'LUẬN\' trở xuống đến hết trang, gồm mục 2. Các bệnh tật, 3. Đề '
        'nghị khám chuyên khoa, 4. Tư vấn nếu có>"}\n'
        "Không thêm lời dẫn, không markdown, chỉ trả đúng 1 object JSON."
    )
    payload = {
        "model": get_active_model(),
        "temperature": 0,
        "max_tokens": 1200,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": [
                {"type": "text", "text": user_prompt},
                {"type": "image_url", "image_url": {"url": _encode_image(img_bytes)}},
            ]},
        ],
    }
    content = _post_chat_completion(payload)
    result = _extract_json(content)
    if not isinstance(result, dict) or not result.get("co_ket_luan"):
        return None
    return result


# =============================================================== RUNNER

def _circuit_break_message(page_no: int, total_pages: int, streak: int) -> str:
    remaining = total_pages - page_no
    return (f"Dừng xử lý sớm sau {streak} lượt gọi API liên tiếp thất bại — "
            f"API có vẻ đang gặp sự cố/không phản hồi (VD sau thời gian dài "
            f"không dùng, model cần \"khởi động lại\"). Còn {remaining} trang "
            f"chưa xử lý — thử tải lại file này sau ít phút.")


def process_pdf(pdf_path: str) -> CandidateRecord:
    """CIRCUIT BREAKER: nếu MAX_CONSECUTIVE_API_FAILURES lượt gọi API LIÊN
    TIẾP đều thất bại (đã hết retry), dừng xử lý hẳn phần còn lại của PDF
    này thay vì để mỗi trang tự thử lại rồi mới bỏ cuộc — đã gặp thực tế:
    không có cơ chế này, 1 hồ sơ 30 trang có thể "treo" hàng giờ nếu API
    thật sự gặp sự cố (mỗi trang tự chờ hết MAX_RETRIES lần x REQUEST_TIMEOUT
    giây trước khi bỏ cuộc, cộng dồn lại rất lớn)."""
    doc = fitz.open(pdf_path)
    rec = CandidateRecord()

    print(f"{'Trang':>5}  {'Loại (VLM tự chọn)':<26} Kết quả")
    t0 = time.time()
    consecutive_failures = 0
    for i in range(len(doc)):
        img = render_page(doc, i)
        img_bytes = prepare_for_api(img)

        try:
            result = call_vlm(img_bytes)
            consecutive_failures = 0
        except Exception as e:  # noqa: BLE001
            consecutive_failures += 1
            rec.log.append({"page": i + 1, "error": str(e)})
            print(f"{i + 1:>5}  {'?':<26} LỖI: {e}")
            if consecutive_failures >= MAX_CONSECUTIVE_API_FAILURES:
                msg = _circuit_break_message(i + 1, len(doc), consecutive_failures)
                rec.log.append({"page": i + 1, "error": msg})
                print(f"⚠ {msg}")
                break
            continue

        doc_type = result.get("doc_type", "khac") if isinstance(result, dict) else "khac"
        data = result.get("data", {}) if isinstance(result, dict) else {}
        if not isinstance(data, dict):
            data = {}

        single_keys = {s.key for s in SINGLE_FIELD_SPECS.get(doc_type, [])}
        for k in single_keys:
            if k in data and (k in CROSS_CHECK_FIELDS or rec.still_needs(k)):
                rec.apply_single(k, data.get(k), i + 1)

        header_field = HEADER_DERIVED_FIELDS.get(doc_type)
        if header_field and rec.still_needs(header_field) and HEADER_LINES_SCHEMA_KEY in data:
            derived = _parse_position_from_header_lines(data.get(HEADER_LINES_SCHEMA_KEY))
            rec.apply_single(header_field, derived, i + 1)

        for gk, g in REPEATING_GROUPS.items():
            if doc_type in g["doc_types"] and gk in data:
                rows = data.get(gk) or []
                if isinstance(rows, list):
                    rec.apply_group(gk, rows, i + 1)

        circuit_break = False

        note_reread = None
        if doc_type == "checklist" and rec.still_needs("Thông tin ứng viên"):
            try:
                note_reread = reread_checklist_note(img)
                rec.apply_single("Thông tin ứng viên", note_reread, i + 1)
                consecutive_failures = 0
            except Exception as e:  # noqa: BLE001
                consecutive_failures += 1
                rec.log.append({"page": i + 1, "error": f"đọc lại ghi chú checklist: {e}"})
                circuit_break = consecutive_failures >= MAX_CONSECUTIVE_API_FAILURES

        footer_reread = None
        need_khoa = rec.still_needs("Khoa dự kiến tuyển dụng")
        need_nsv = rec.still_needs("Người sơ vấn")
        if not circuit_break and doc_type == "danh_gia_so_tuyen" and (need_khoa or need_nsv):
            try:
                footer_reread = reread_danh_gia_footer(img)
                if need_khoa:
                    rec.apply_single("Khoa dự kiến tuyển dụng",
                                      footer_reread.get("khoa_du_kien_tuyen_dung"), i + 1)
                if need_nsv:
                    rec.apply_single("Người sơ vấn", footer_reread.get("nguoi_so_van"), i + 1)
                consecutive_failures = 0
            except Exception as e:  # noqa: BLE001
                consecutive_failures += 1
                rec.log.append({"page": i + 1, "error": f"đọc lại cuối trang đánh giá sơ tuyển: {e}"})
                circuit_break = consecutive_failures >= MAX_CONSECUTIVE_API_FAILURES

        ksk_reread = None
        need_phan_loai = rec.still_needs("Sức khoẻ_Kết luận/Phân loại")
        need_benh_ly = rec.still_needs("Sức khoẻ_Bệnh lý kèm theo/Khuyến nghị")
        if not circuit_break and doc_type == "kham_suc_khoe_ket_luan" and (need_phan_loai or need_benh_ly):
            try:
                ksk_reread = reread_kham_suc_khoe_ket_luan(img)
                if ksk_reread:
                    if need_phan_loai:
                        rec.apply_single("Sức khoẻ_Kết luận/Phân loại", ksk_reread.get("phan_loai"), i + 1)
                    if need_benh_ly:
                        rec.apply_single("Sức khoẻ_Bệnh lý kèm theo/Khuyến nghị",
                                          ksk_reread.get("benh_ly"), i + 1)
                consecutive_failures = 0
            except Exception as e:  # noqa: BLE001
                consecutive_failures += 1
                rec.log.append({"page": i + 1, "error": f"xác minh mục kết luận khám sức khỏe: {e}"})
                circuit_break = consecutive_failures >= MAX_CONSECUTIVE_API_FAILURES

        if circuit_break:
            msg = _circuit_break_message(i + 1, len(doc), consecutive_failures)
            rec.log.append({"page": i + 1, "error": msg})
            print(f"⚠ {msg}")
            break

        rec.log.append({"page": i + 1, "doc_type": doc_type, "raw_response": result,
                         **({"thong_tin_ung_vien_reread": note_reread} if note_reread else {}),
                         **({"danh_gia_footer_reread": footer_reread} if footer_reread else {}),
                         **({"ksk_reread": ksk_reread} if ksk_reread else {})})
        shown = sorted(set(data.keys()) - {HEADER_LINES_SCHEMA_KEY})
        if note_reread:
            shown.append("Thông tin ứng viên (đọc lại)")
        if footer_reread:
            shown.append("Khoa/Người sơ vấn (đọc lại)")
        if ksk_reread:
            shown.append("Kết luận sức khỏe (đã xác minh)")
        elif doc_type == "kham_suc_khoe_ket_luan" and (need_phan_loai or need_benh_ly):
            shown.append("(xác minh: KHÔNG có mục IV. KẾT LUẬN thật trên trang này)")
        print(f"{i + 1:>5}  {doc_type:<26} {shown}")

    elapsed = time.time() - t0
    errors = [entry for entry in rec.log if "error" in entry]
    print(f"\nXong: {len(doc)} trang, {elapsed:.1f}s")
    if errors:
        print(f"⚠ {len(errors)} trang LỖI:")
        for e in errors:
            print(f" - Trang {e['page']}: {e['error']}")
    if rec.flags:
        print("⚠ Cờ nghi vấn cần người duyệt kiểm tra:")
        for f in rec.flags:
            print(" -", f)
    return rec


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, help="File PDF hồ sơ ứng viên")
    parser.add_argument("--template", type=Path, default=Path("Template.xlsx"))
    parser.add_argument("--output", type=Path, default=Path("KetQua.xlsx"))
    parser.add_argument("--json-out", type=Path, default=None,
                         help="Nếu đặt, ghi thêm candidate.json (debug) ra đường dẫn này")
    args = parser.parse_args()

    rec = process_pdf(str(args.pdf))
    candidate = rec.to_dict()

    if args.json_out:
        args.json_out.write_text(json.dumps(candidate, ensure_ascii=False, indent=2),
                                  encoding="utf-8")
        print(f"Đã ghi {args.json_out}")

    if not args.output.exists() and not args.template.exists():
        raise SystemExit(f"Không tìm thấy template: {args.template}")

    wb, ws = writer._open_or_create(args.output, args.template)
    col_index = writer._load_column_index(ws)
    row = writer._next_free_row(ws, col_index)
    stt = writer._next_stt(ws, col_index)
    writer.write_candidate(ws, col_index, candidate, row, stt)
    wb.save(args.output)
    print(f"\nXong: 1 ứng viên -> {args.output}")


if __name__ == "__main__":
    main()
