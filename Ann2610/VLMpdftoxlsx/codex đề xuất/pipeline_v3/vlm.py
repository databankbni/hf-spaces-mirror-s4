from __future__ import annotations

import base64
import io
import json
import os
import re
import threading
import time
from dataclasses import dataclass, field
from typing import Any

import requests
from PIL import Image

from .model import Observation


API_BASE = os.environ.get("VLM_API_BASE", "https://integrate.api.nvidia.com/v1")
DEFAULT_MODEL = os.environ.get(
    "VLM_MODEL", "nvidia/nemotron-nano-12b-v2-vl").strip()
VLM_RETRIES = max(0, int(os.environ.get("VLM_RETRIES", "1")))
VLM_RETRY_BACKOFF_SEC = max(
    0.0, float(os.environ.get("VLM_RETRY_BACKOFF_SEC", "1.5")))

# Đo thực tế trong dossier_pipeline_v2 (2026-07-02): bắn >4-10 lượt đồng thời
# hay dính 429. pipeline_v3 ban đầu KHÔNG có rate limit — an toàn khi chạy
# CLI tuần tự 1 hồ sơ/lần, nhưng webapp xử lý NHIỀU PDF song song
# (MAX_PDF_WORKERS) qua nhiều thread cùng import module này -> phải giới
# hạn tốc độ CHUNG cho cả process, không phải mỗi Client instance/file.
VLM_MAX_CONCURRENT = int(os.environ.get("VLM_MAX_CONCURRENT", "3"))
VLM_MIN_INTERVAL_SEC = float(os.environ.get("VLM_MIN_INTERVAL_SEC", "0.5"))


class RateLimiter:
    """Token-bucket (giãn cách tối thiểu) + semaphore (số lượt đồng thời) —
    thread-safe, 1 instance module-level dùng chung cho MỌI Client/thread
    trong cùng process, bất kể bao nhiêu PDF xử lý song song."""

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


@dataclass
class Stats:
    calls: int = 0
    successes: int = 0
    timeouts: int = 0
    http_503: int = 0
    http_429: int = 0
    errors: int = 0
    retries: int = 0
    latency: list[float] = field(default_factory=list)


def _image_url(image: Image.Image, long_edge: int = 3800) -> str:
    scale = min(1, long_edge / max(image.size))
    if scale < 1:
        image = image.resize((round(image.width * scale), round(image.height * scale)),
                             Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    image.convert("RGB").save(buf, "JPEG", quality=90, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def _json(text: str) -> dict:
    value = text.replace("```json", "").replace("```", "").strip()
    start = value.find("{")
    if start < 0:
        raise ValueError("Không có JSON object")
    decoded, _ = json.JSONDecoder().raw_decode(value[start:])
    if not isinstance(decoded, dict):
        raise ValueError("Kết quả không phải object")
    return decoded


PACKET_PROMPTS = {
    "identity_education": """
Đọc các crop giấy tờ/chứng chỉ. Trả:
{"single": {"Họ tên": FIELD, "Năm sinh": FIELD, "Vị trí tuyển dụng": FIELD,
"Năm tốt nghiệp": FIELD, "Xếp loại tốt nghiệp": FIELD,
"Bằng cấp chuyên môn": FIELD, "Nơi đào tạo": FIELD,
"Ngoại ngữ": FIELD, "Vi tính": FIELD, "Tình trạng hôn nhân": FIELD}}
FIELD={"value":string|null,"raw_evidence":string|null,"crop_id":string|null,
"certainty":"high"|"medium"|"low"|"unreadable"}.
Chỉ nhận chứng chỉ ngoại ngữ từ crop giấy chứng chỉ, không từ phiếu đánh giá.
""",
    "interview": """
Đọc các crop phiếu sơ tuyển. Trả:
{"single":{"Khoa dự kiến tuyển dụng":FIELD,"Người sơ vấn":FIELD,
"Ngày sơ vấn":FIELD,"Kết quả sơ vấn":FIELD,"Thông tin ứng viên":FIELD}}.
FIELD={"value":string|null,"raw_evidence":string|null,"crop_id":string|null,
"certainty":"high"|"medium"|"low"|"unreadable"}.
Khoa lấy ở dòng Khoa dự kiến tuyển dụng, không lấy tiêu đề trang.
Người sơ vấn lấy mọi tên IN hoặc con dấu tên nhìn rõ trong khối ký tên; không đoán chữ ký.
Tên người sơ vấn phải liệt kê đầy đủ, phân cách dấu phẩy; một crop có nhiều con dấu
tên thì không được chỉ lấy một tên.
Ngày chuẩn dd/mm/yyyy. Kết quả là số cạnh TỔNG ĐIỂM, không lấy điểm thành phần.
Nếu đọc được có khả năng đúng nhưng chưa hoàn toàn chắc, vẫn trả value và certainty=low.
""",
    # QUY TẮC CHỐNG BỊA (dùng chung cho 3 prompt nhóm lặp bên dưới). Đã đo
    # thực tế các kiểu bịa: (1) hàng Cha/Mẹ/Vợ để trống + gạch chéo mà model
    # vẫn dựng ra "Chồng / Nguyễn Văn Nam / 1995"; (2) chép chính nhãn in của
    # mẫu ("Trước 1975", "Địa chỉ thường trú") làm giá trị; (3) lặp lại cùng
    # 1 hàng 4 lần. Phải nói TƯỜNG MINH từng kiểu, nói chung chung không đủ.
    "resume_history": """
Ảnh là bảng "Tóm tắt quá trình bản thân" trong lý lịch (chữ viết tay điền vào
bảng in sẵn). Chỉ đọc bảng này. Trả:
{"QT":[{"Loại":"Học tập"|"Làm việc"|null,"Từ":string|null,"Đến":string|null,
"Đơn vị":string|null,"Nội dung":string|null,"crop_id":"CROP","certainty":LEVEL}]}
LEVEL=high|medium|low|unreadable.
QUY TẮC BẮT BUỘC:
- CHỈ xuất hàng CÓ chữ viết/in thật trong hàng đó. Hàng trống, hàng bị gạch
  chéo (dấu \\ hoặc /), hàng chỉ có nhãn in sẵn -> BỎ QUA, không xuất.
- KHÔNG bịa: đọc không ra tên trường thì để null, TUYỆT ĐỐI không thay bằng
  tên trường/tên người phổ biến mà bạn suy đoán.
- KHÔNG lấy chữ IN của mẫu ("Năm bắt đầu", "Năm kết thúc", "Tên Trường, cơ
  quan công tác", "Chức danh, làm gì, nội dung công việc") làm giá trị.
- MỖI hàng xuất ĐÚNG 1 LẦN. Không lặp lại hàng đã xuất.
- Mỗi hàng chỉ lấy dữ liệu nằm trong chính hàng đó, không kéo từ hàng khác.
""",
    # Schema KHOÁ THEO QUAN HỆ, không phải mảng. Đây là điểm mấu chốt chống
    # bịa, đã đo A/B trên cùng 1 ảnh: với {"GD":[{...}]} cả nemotron-12b LẪN
    # llama-3.2-90b đều gán sai quan hệ (lấy tên 2 em ruột gắn thành Cha/Mẹ)
    # — vì mảng phá vỡ liên kết hàng<->nhãn in, model buộc phải tự gán Quan
    # hệ. Khoá cố định thì quan hệ do KHOÁ quyết định, model chỉ còn việc đọc
    # chữ. Lưu ý phải giữ ĐỦ CẢ 2 CHIỀU của lời nhắc: bản chỉ nhấn "đừng bịa"
    # làm model trả null cho mọi khối (mất luôn 2 em ruột có thật).
    "family": """
Ảnh là phần "Thông tin gia đình" của lý lịch, gồm các khối IN SẴN:
Cha, Mẹ, Vợ(Chồng), Con, Anh/chị/em ruột. Trả ĐÚNG JSON theo khoá cố định
sau, không thêm/bớt khoá:
{"Cha":X,"Mẹ":X,"Vợ_Chồng":X,"Con":[X],"Anh_chị_em_ruột":[X]}
X = {"Họ tên":string,"Năm sinh":string,"Nghề nghiệp":string,"Địa chỉ":string}
Năm sinh chỉ 4 chữ số. Chỉ trả JSON.
QUAN TRỌNG - cân bằng 2 chiều:
- Khối CÓ chữ viết tay -> BẮT BUỘC chép ra đầy đủ, không được bỏ sót. Khối
  "Anh/chị/em ruột" thường CÓ người, hãy đọc kỹ từng dòng của khối đó.
- Khối để trống hoặc bị gạch chéo -> null (với Con và Anh_chị_em_ruột thì []).
- Không bịa tên cho khối trống, nhưng cũng KHÔNG được trả null cho khối có chữ.
- KHÔNG lấy nhãn in của mẫu làm giá trị ("Họ và tên", "Năm sinh", "Nghề nghiệp
  và Nơi công tác", "Địa chỉ thường trú", "Trước 1975", "Sau 1975").
""",
    "cv_activity": """
Ảnh là 1 trang CV/hồ sơ cá nhân (chữ IN, nét rõ). Trả:
{"NK":[{"Thời gian":string|null,"Hoạt động":string|null,
"Vai trò/Kết quả":string|null,"crop_id":"CROP","certainty":LEVEL}]}
LEVEL=high|medium|low|unreadable.
QUY TẮC BẮT BUỘC:
- NK chỉ gồm hoạt động ngoại khoá, tình nguyện, nghiên cứu, giải thưởng/danh
  hiệu. KHÔNG lấy trường/ngành học, danh sách bệnh viện thực tập, kỹ năng,
  email, điện thoại, địa chỉ, mục tiêu nghề nghiệp, GPA.
- Trang không có mục hoạt động ngoại khoá/thành tích -> trả "NK":[]. Mảng
  rỗng là câu trả lời ĐÚNG, không cần bịa cho có.
- CHÉP NGUYÊN VĂN tên chương trình, kể cả trong dấu ngoặc kép. Chữ trên trang
  này in rõ nên phải khớp từng ký tự; KHÔNG đoán lại theo trí nhớ.
- MỖI hoạt động xuất ĐÚNG 1 LẦN. Không lặp lại cùng 1 hoạt động nhiều hàng.
""",
    "health": """
Chỉ đọc crop IV KẾT LUẬN sức khỏe. Trả:
{"single":{"Sức khoẻ_Kết luận/Phân loại":FIELD,
"Sức khoẻ_Bệnh lý kèm theo/Khuyến nghị":FIELD}}.
FIELD={"value":string|null,"raw_evidence":string|null,"crop_id":string|null,
"certainty":"high"|"medium"|"low"|"unreadable"}.
Sức khỏe chỉ lấy từ mục IV KẾT LUẬN; giữ nguyên mã bệnh và khuyến nghị.
""",
    "footer": """
Ảnh này là phần dưới 1 trang 'BẢNG ĐÁNH GIÁ ỨNG VIÊN SƠ TUYỂN', độ nét cao.
Đọc CHÍNH XÁC 2 thông tin viết tay:
{"single":{"Khoa dự kiến tuyển dụng":FIELD,"Người sơ vấn":FIELD}}.
FIELD={"value":string|null,"raw_evidence":string|null,"crop_id":"footer",
"certainty":"high"|"medium"|"low"|"unreadable"}.
Khoa dự kiến: chép NGUYÊN VĂN chữ viết tay ngay sau dòng in 'Khoa dự kiến
tuyển dụng:' — đây là TÊN 1 KHOA cụ thể (VD 'Gây mê - Hồi sức', 'Chẩn đoán
hình ảnh', 'Khám bệnh'). LƯU Ý: chữ 'Chẩn đoán' rất dễ đọc nhầm thành 'Chăm
sóc' vì bảng điểm phía trên đầy chữ 'chăm sóc' — nhìn kỹ nét đầu.
Người sơ vấn: khối 'BAN SƠ TUYỂN' thường có NHIỀU chữ ký, chia dưới các nhãn
in sẵn 'Thành viên 1' và 'Thành viên 2' — MỖI nhãn có thể có HƠN 1 chữ ký
(đã gặp thực tế: 2-3 người ký dưới cùng 1 nhãn). ĐẾM và đọc HẾT từng chữ ký
kèm tên in bên dưới trong CẢ 2 cột, KHÔNG dừng lại khi mới thấy 1 tên/cột.
Sau đó CỘNG THÊM tên người ký khối 'TRƯỞNG PHÒNG' riêng bên phải. Bỏ tiền tố
CNĐD/CNGM/BS, chỉ giữ tên người. Liệt kê ĐỦ theo thứ tự trái sang phải, trên
xuống dưới, phân cách dấu phẩy — thiếu 1 tên là SAI. Không đoán chữ ký
nguệch ngoạc không kèm tên in đi cùng. Nếu đọc được nhưng chưa chắc, vẫn trả
value + certainty=low. Chỉ trả JSON.
""",
    "verify": """
Chỉ kiểm tra lại các trường được liệt kê trong yêu cầu. Trả
{"single":{"Tên trường":FIELD}} với FIELD={"value":string|null,
"raw_evidence":string|null,"crop_id":string|null,
"certainty":"high"|"medium"|"low"|"unreadable"}.
Không trả trường ngoài danh sách. Đọc độc lập từ crop, không mặc nhiên đồng ý
với giá trị lần đầu. Nếu có khả năng đúng vẫn giữ value và đánh dấu low.
""",
}


# Gợi ý phân biệt field DỄ NHẦM khi model đọc nhanh 1 trang có nhiều mốc thời
# gian/nhãn gần nhau (VD 1 văn bằng có cả Ngày sinh + Ngày cấp bằng + Khóa
# học). Đã gặp thực tế: completeness pass lấy nhầm "Ngày sinh: 16/12/2003"
# thành "Năm tốt nghiệp" = 2003. Chỉ thêm hint cho field nào được hỏi.
FIELD_HINTS = {
    "Năm tốt nghiệp": (
        "Năm tốt nghiệp: PHẢI lấy từ dòng ghi ngày CẤP BẰNG/CÔNG NHẬN TỐT "
        "NGHIỆP hoặc 'Khóa học: YYYY-YYYY' (lấy năm SAU) — TUYỆT ĐỐI không "
        "lấy từ dòng 'Ngày sinh'."),
    "Năm sinh": "Năm sinh: lấy từ dòng 'Ngày sinh', không lấy ngày cấp giấy tờ.",
    "Ngoại ngữ": (
        "Ngoại ngữ: PHẢI là tên ngôn ngữ + trình độ/điểm (VD 'TOEIC 700', "
        "'IELTS 6.0') — KHÔNG lấy 'Hệ đào tạo' (chính quy/tại chức) hay "
        "'Bậc đào tạo', đó là trường khác."),
    "Kết quả sơ vấn": "Kết quả sơ vấn: số cạnh chữ TỔNG ĐIỂM, không phải điểm thành phần.",
}


def complete_prompt(fields: list[str]) -> str:
    """Prompt động cho completeness pass — chỉ hỏi ĐÚNG các field còn thiếu
    trên 1 ảnh trang gốc (không qua text OCR đã garble). Dùng khi field vẫn
    trống sau mọi packet/reread khác — best-effort, kết quả sẽ tô XANH LÁ
    trong Excel để người dùng biết đây là giá trị "cố đổ thêm", không phải
    luồng chính đọc được."""
    schema = ",".join(f'"{f}":FIELD' for f in fields)
    hints = "\n".join(FIELD_HINTS[f] for f in fields if f in FIELD_HINTS)
    return f"""
Ảnh này là 1 trang hồ sơ ứng tuyển. Các trường sau CHƯA đọc được bằng luồng
chính (OCR/VLM trước) — cố đọc lại thật kỹ trên ảnh gốc, kể cả chữ mờ/viết
tay/đóng dấu. Trả:
{{"single":{{{schema}}}}}.
FIELD={{"value":string|null,"raw_evidence":string|null,"crop_id":null,
"certainty":"high"|"medium"|"low"|"unreadable"}}.
Nếu trang này THẬT SỰ không chứa 1 trường nào đó, trả value=null cho trường
đó — đừng bịa. Nếu đọc được dù không chắc 100%, vẫn trả value (không null)
và đánh dấu certainty phù hợp.
{hints}
Chỉ trả JSON, không lời dẫn.
"""


class Client:
    def __init__(self, model: str = DEFAULT_MODEL, timeout: float = 30,
                 deadline: float | None = None):
        self.model, self.timeout, self.deadline = model, timeout, deadline
        self.key = os.environ.get("VLM_API_KEY", "")
        self.stats = Stats()

    def call(self, image: Image.Image, packet: str, extra_prompt: str = "",
             prompt_override: str | None = None) -> dict:
        if not self.key:
            raise RuntimeError("Thiếu VLM_API_KEY")
        text = prompt_override if prompt_override is not None else (
            PACKET_PROMPTS[packet] + "\n" + extra_prompt)
        # max_tokens=6000: 3000 từng cắt ngang JSON của packet "cv" khi hồ sơ
        # có nhiều hoạt động ngoại khoá — model chưa đóng xong chuỗi/mảng thì
        # đã hết token, response trả về không phải JSON hợp lệ (lỗi khác hẳn
        # timeout: request đã xong, chỉ là output bị cắt cụt).
        payload = {
            "model": self.model, "temperature": 0, "max_tokens": 6000,
            "messages": [
                {"role": "system", "content":
                 "Bạn trích xuất hồ sơ tiếng Việt từ contact sheet có crop_id. "
                 "Ưu tiên độ chính xác. Không suy diễn giữa các crop. Nếu đọc được "
                 "một giá trị có khả năng đúng thì vẫn trả value nhưng đánh dấu low; "
                 "chỉ null khi hoàn toàn không đọc được. Chỉ trả JSON."},
                {"role": "user", "content": [
                    {"type": "text", "text": text},
                    {"type": "image_url", "image_url": {"url": _image_url(image)}},
                ]},
            ],
        }
        last_error: Exception | None = None
        for attempt in range(VLM_RETRIES + 1):
            remaining = (
                self.deadline - time.monotonic()
                if self.deadline else self.timeout)
            if remaining < 8:
                raise TimeoutError("Hết ngân sách hồ sơ") from last_error
            timeout = min(self.timeout, max(6, remaining - 3))
            self.stats.calls += 1
            started = time.monotonic()
            try:
                with _rate_limiter:
                    response = requests.post(
                        f"{API_BASE}/chat/completions",
                        headers={"Authorization": f"Bearer {self.key}",
                                 "Content-Type": "application/json"},
                        json=payload, timeout=timeout,
                    )
                if response.status_code == 503:
                    self.stats.http_503 += 1
                if response.status_code == 429:
                    self.stats.http_429 += 1
                response.raise_for_status()
                result = _json(response.json()["choices"][0]["message"]["content"])
                self.stats.successes += 1
                return result
            except requests.Timeout as exc:
                self.stats.timeouts += 1
                self.stats.errors += 1
                last_error = exc
            except (requests.ConnectionError, requests.HTTPError, ValueError,
                    KeyError, TypeError) as exc:
                self.stats.errors += 1
                last_error = exc
                if isinstance(exc, requests.HTTPError):
                    status = exc.response.status_code if exc.response is not None else 0
                    if status and status not in {408, 429, 500, 502, 503, 504}:
                        raise
            finally:
                self.stats.latency.append(round(time.monotonic() - started, 3))
            if attempt >= VLM_RETRIES:
                break
            self.stats.retries += 1
            remaining = (
                self.deadline - time.monotonic()
                if self.deadline else self.timeout)
            wait = min(VLM_RETRY_BACKOFF_SEC * (2 ** attempt), max(0, remaining - 7))
            if wait <= 0:
                break
            time.sleep(wait)
        assert last_error is not None
        raise last_error


WARMUP_TIMEOUT = 150  # timeout riêng cho lượt "đánh thức" API trước khi nhận
                      # job trên web — dài hơn hẳn timeout gọi bình thường,
                      # chịu được cold-start thật (không retry, chỉ 1 lượt).
                      # Xem lý do trong dossier_pipeline_v2/vlm_pipeline.py.


def check_api_reachable(model: str = DEFAULT_MODEL) -> tuple[bool, str | None]:
    """Gọi thử 1 lượt NHẸ (không ảnh, không retry) trước khi webapp nhận
    upload — tránh nhận PDF rồi mới phát hiện API treo sau nhiều phút xử lý
    dở dang. pipeline_v3 dùng model nhanh/ổn định hơn hẳn model chính cũ của
    dossier_pipeline_v2 (đã đo thực tế: ping <1s bình thường) nên KHÔNG cần
    cơ chế model dự phòng phức tạp — chỉ cần biết API còn sống hay không."""
    key = os.environ.get("VLM_API_KEY", "")
    if not key:
        return False, "Thiếu VLM_API_KEY"
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    payload = {"model": model, "temperature": 0, "max_tokens": 5,
              "messages": [{"role": "user", "content": "ping"}]}
    try:
        with _rate_limiter:
            resp = requests.post(f"{API_BASE}/chat/completions", headers=headers,
                                 json=payload, timeout=WARMUP_TIMEOUT)
        resp.raise_for_status()
        return True, None
    except Exception as e:  # noqa: BLE001
        return False, str(e)


def _valid_field(field: str, value: str) -> str:
    from .document import norm
    if field in {"Năm sinh", "Năm tốt nghiệp"}:
        years = re.findall(r"\b((?:19|20)\d{2})\b", value)
        return years[-1] if years else ""
    if field == "Ngày sơ vấn":
        numeric = re.fullmatch(
            r"\s*(?:0?[1-9]|[12]\d|3[01])[/.-](?:0?[1-9]|1[0-2])[/.-](?:19|20)\d{2}\s*",
            value)
        if numeric:
            return value
        textual = re.search(
            r"(?:NGAY\s*)?(\d{1,2})\s*THANG\s*(\d{1,2})\s*NAM\s*((?:19|20)\d{2})",
            norm(value))
        return (f"{int(textual.group(1)):02d}/{int(textual.group(2)):02d}/"
                f"{textual.group(3)}") if textual else ""
    if field == "Kết quả sơ vấn":
        return value if re.fullmatch(r"\s*\d{1,3}\s*", value) else ""
    if field == "Sức khoẻ_Kết luận/Phân loại":
        return value if re.fullmatch(r"\s*(?:I|II|III|IV|V)\s*", value, re.I) else ""
    if field == "Khoa dự kiến tuyển dụng":
        allowed = ("CHAN DOAN HINH ANH", "GAY ME", "HOI SUC", "SAN PHU KHOA",
                   "KHAM BENH", "DIEU DUONG", "HO SINH")
        return value if any(x in norm(value) for x in allowed) else ""
    if field == "Vị trí tuyển dụng":
        return value if any(x in norm(value) for x in (
            "HINH ANH Y HOC", "XET NGHIEM Y HOC", "PHUC HOI CHUC NANG",
            "DIEU DUONG", "HO SINH", "HO LY")) else ""
    if field == "Bằng cấp chuyên môn":
        return value if any(x in norm(value) for x in (
            "CU NHAN", "CAO DANG", "TRUNG CAP", "SO CAP")) else ""
    if field == "Vi tính":
        # Chỉ nhận năng lực/chứng chỉ CNTT có căn cứ; đã gặp model điền
        # "Đơn thân", "Việt Nam" vào cột này vì đọc lệch hàng.
        return value if any(x in norm(value) for x in (
            "CONG NGHE THONG TIN", "TIN HOC", "MICROSOFT", "OFFICE",
            "MOS", "PHOTOSHOP", "ILLUSTRATOR", "ADOBE", "CO BAN",
        )) else ""
    if field == "Ngoại ngữ":
        return value if any(x in norm(value) for x in (
            "TIENG ANH", "IELTS", "TOEIC", "VSTEP", "JLPT", "TOPIK",
            "HSK", "DELF", "KHUNG NLNN",
        )) else ""
    if field == "Thông tin ứng viên":
        # Checklist giấy tờ bắt buộc nằm sát vùng ghi chú, model từng chép
        # cả "bản sao CMND/hộ khẩu có công chứng" làm thông tin ứng viên.
        generic = ("BAN SAO", "CMND", "CCCD", "HO KHAU", "GIAY KHAI SINH")
        signal = ("GPA", "NGUYEN VONG", "CCHN", "CHUNG CHI HANH NGHE",
                  "THUC TAP", "HOC VIEN", "BV ", "BENH VIEN", "CNDD",
                  "CNHD", "IELTS", "TOEIC")
        nv = norm(value)
        if sum(x in nv for x in generic) >= 2 and not any(x in nv for x in signal):
            return ""
    return value


# Khoá JSON của prompt "family" -> nhãn Quan hệ ghi ra Excel. Quan hệ lấy từ
# KHOÁ (tức nhãn in trên mẫu), KHÔNG lấy từ giá trị model tự gán — xem lý do
# trong comment của PACKET_PROMPTS["family"].
FAMILY_KEYS = {
    "Cha": "Cha", "Mẹ": "Mẹ", "Me": "Mẹ",
    "Vợ_Chồng": "Vợ/Chồng", "Vo_Chong": "Vợ/Chồng",
    "Con": "Con",
    "Anh_chị_em_ruột": "Anh/chị/em ruột", "Anh_chi_em_ruot": "Anh/chị/em ruột",
}


def _family_rows(result: dict, crop_id: str) -> list[dict]:
    """Đọc JSON khoá-theo-quan-hệ của packet family thành các hàng GD."""
    rows = []
    for key, relation in FAMILY_KEYS.items():
        if key not in result:
            continue
        entries = result[key]
        if entries is None:
            continue
        for entry in (entries if isinstance(entries, list) else [entries]):
            if not isinstance(entry, dict):
                continue
            # Khối "Anh/chị/em ruột" gộp nhiều người với quan hệ cụ thể khác
            # nhau (Em ruột / Anh ruột / Chị ruột) — nếu model có đọc được thì
            # dùng, còn không thì lấy nhãn chung của khối.
            own = str(entry.get("Quan hệ") or "").strip()
            rows.append({
                "Gia đình_Quan hệ": own or relation,
                "Gia đình_Họ tên": str(entry.get("Họ tên") or "").strip(),
                "Gia đình_Năm sinh": str(entry.get("Năm sinh") or "").strip(),
                "Gia đình_Nghề nghiệp": str(entry.get("Nghề nghiệp") or "").strip(),
                "Gia đình_Địa chỉ": str(entry.get("Địa chỉ") or "").strip(),
                "_uncertain_fields": entry.get("uncertain_fields") or [],
                "_crop_id": crop_id,
            })
    return rows


def observations(result: dict, packet: str,
                 valid_crop_ids: set[str] | None = None
                 ) -> tuple[list[Observation], dict[str, list[dict]]]:
    obs = []
    for field, item in (result.get("single") or {}).items():
        if not isinstance(item, dict):
            continue
        value = item.get("value")
        if not isinstance(value, str) or not value.strip():
            continue
        value = _valid_field(field, value.strip())
        if not value:
            continue
        certainty = item.get("certainty", "low")
        confidence = {"high": .91, "medium": .80, "low": .64}.get(certainty, .55)
        if confidence >= .9:
            # A single VLM read is never white by itself. It becomes white only
            # after OCR agreement or an independent verifier read.
            confidence = .86
        evidence = item.get("raw_evidence") or ""
        crop_id = item.get("crop_id") or packet
        # Missing evidence never becomes white/high-confidence, but the value
        # is retained as yellow per product policy.
        if not evidence and confidence >= .9:
            confidence, certainty = .78, "medium"
        if valid_crop_ids is not None and crop_id not in valid_crop_ids:
            confidence, certainty = min(confidence, .66), "low"
        if field == "Người sơ vấn" and len(
                [x for x in re.split(r"[,;\\n]+", value) if x.strip()]) < 2:
            confidence, certainty = min(confidence, .78), "medium"
        obs.append(Observation(field, value.strip(), "vlm_packet", crop_id,
                               confidence, str(evidence), certainty))
    groups = {"QT": [], "GD": [], "NK": []}
    for raw in result.get("QT") or []:
        if not isinstance(raw, dict):
            continue
        groups["QT"].append({
            "Quá trình_Loại": raw.get("Loại") or "",
            "Quá trình_Từ": raw.get("Từ") or "",
            "Quá trình_Đến": raw.get("Đến") or "",
            "Quá trình_Đơn vị/Trường/Cơ quan": raw.get("Đơn vị") or "",
            "Quá trình_Ngành/Vị trí/Nội dung": raw.get("Nội dung") or "",
            "_certainty": raw.get("certainty", "low"),
            "_crop_id": raw.get("crop_id", packet),
        })
    # GD: định dạng chuẩn giờ là JSON khoá-theo-quan-hệ (xem _family_rows).
    # Vẫn đọc được dạng mảng "GD" cũ để không vỡ dữ liệu/packet đã lưu trước.
    if any(key in result for key in FAMILY_KEYS):
        groups["GD"].extend(_family_rows(result, packet))
    for raw in result.get("GD") or []:
        if not isinstance(raw, dict):
            continue
        groups["GD"].append({
            "Gia đình_Quan hệ": raw.get("Quan hệ") or "",
            "Gia đình_Họ tên": raw.get("Họ tên") or "",
            "Gia đình_Năm sinh": raw.get("Năm sinh") or "",
            "Gia đình_Nghề nghiệp": raw.get("Nghề nghiệp") or "",
            "Gia đình_Địa chỉ": raw.get("Địa chỉ") or "",
            "_uncertain_fields": raw.get("uncertain_fields") or [],
            "_crop_id": raw.get("crop_id", packet),
        })
    for raw in result.get("NK") or []:
        if not isinstance(raw, dict) or not raw.get("Hoạt động"):
            continue
        groups["NK"].append({
            "Ngoại khoá_Thời gian": raw.get("Thời gian") or "",
            "Ngoại khoá_Nội dung hoạt động": raw.get("Hoạt động") or "",
            "Ngoại khoá_Vai trò/Kết quả": raw.get("Vai trò/Kết quả") or "",
            "_certainty": raw.get("certainty", "low"),
            "_crop_id": raw.get("crop_id", packet),
        })
    return obs, groups
