"""
Web app: upload nhiều PDF hồ sơ ứng tuyển -> pipeline_v3 (OCR-first + VLM chỉ
lấp chỗ khó) -> 1 file Excel tổng hợp tải về -> xoá dữ liệu trên server.

Không có đăng nhập — job_id (chuỗi ngẫu nhiên) đóng vai trò link bí mật.
Không public URL này ra ngoài nếu không muốn người khác đoán/truy cập job.

Chạy dev:
    VLM_API_KEY=nvapi-... uvicorn app:app --reload --port 8000

Chạy prod (LUÔN --workers 1, xem lý do bên dưới):
    VLM_API_KEY=nvapi-... uvicorn app:app --host 0.0.0.0 --port 8000 --workers 1

QUAN TRỌNG — chỉ chạy 1 uvicorn worker process: RateLimiter trong
pipeline_v3/vlm.py (chặn lỗi 429 khi gọi API VLM) là in-process (dùng
threading.Lock/Semaphore trong bộ nhớ), nhiều worker process sẽ KHÔNG chia sẻ
chung giới hạn tốc độ -> mất tác dụng.

Env:
    VLM_API_KEY        bắt buộc — xem pipeline_v3/vlm.py
    VLM_MODEL, VLM_MAX_CONCURRENT, VLM_MIN_INTERVAL_SEC   tuỳ chọn, xem pipeline_v3/vlm.py
    JOBS_DIR            thư mục lưu PDF upload + Excel kết quả (mặc định ./jobs)
    TEMPLATE_PATH        Template.xlsx dùng chung (mặc định ./template/Template.xlsx)
    MAX_PDF_WORKERS      số PDF xử lý song song trong 1 lần (mặc định 1)
    PV3_DEADLINE_SEC     ngân sách thời gian tối đa/hồ sơ (mặc định 420s)
"""

from __future__ import annotations

import os
import shutil
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from starlette.concurrency import run_in_threadpool

BASE_DIR = Path(__file__).resolve().parent
# Local dev: pipeline_v3 nằm trong "codex đề xuất/" (tên có dấu + khoảng
# trắng). Docker (xem Dockerfile gốc repo): copy ra /app/pipeline_v3 (đường
# dẫn sạch, tránh rủi ro với tool build/git của HF) -> dò cả 2 vị trí.
_PIPELINE_CANDIDATES = [BASE_DIR.parent / "codex đề xuất", BASE_DIR.parent]
PIPELINE_DIR = next(
    (p for p in _PIPELINE_CANDIDATES if (p / "pipeline_v3").is_dir()),
    _PIPELINE_CANDIDATES[0],
)
sys.path.insert(0, str(PIPELINE_DIR))
from pipeline_v3 import vlm as pv3_vlm  # noqa: E402
from pipeline_v3 import excel as pv3_excel  # noqa: E402
from pipeline_v3.model import Candidate, REPEATING_GROUPS  # noqa: E402
from pipeline_v3.pipeline import process_pdf as pv3_process_pdf  # noqa: E402

JOBS_DIR = Path(os.environ.get("JOBS_DIR", BASE_DIR / "jobs"))
TEMPLATE_PATH = Path(os.environ.get("TEMPLATE_PATH", BASE_DIR / "template" / "Template.xlsx"))
MAX_PDF_WORKERS = int(os.environ.get("MAX_PDF_WORKERS", "1"))
# 260s: nâng cùng lúc với trần timeout/lượt gọi VLM (28s -> 90s, xem
# pipeline_v3/pipeline.py) để packet "cv" (Ngoại khoá, JSON trả dài nhất) có
# đủ thời gian generate xong thay vì luôn bị cắt ở deadline cũ.
PV3_DEADLINE_SEC = float(os.environ.get("PV3_DEADLINE_SEC", "420"))

JOBS_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Trích xuất hồ sơ ứng tuyển")

_executor = ThreadPoolExecutor(max_workers=MAX_PDF_WORKERS)
_jobs: dict[str, "Job"] = {}
_jobs_lock = Lock()


# ================================================================= MODEL

@dataclass
class FileStatus:
    filename: str
    status: str = "pending"  # pending | processing | done | error
    error: str | None = None
    candidate: dict | None = None  # single/QT/GD/NK/flags — sửa được trước khi xuất Excel
    _original: Candidate | None = None  # kết quả pipeline THÔ, chưa qua sửa tay —
    # giữ riêng để biết field nào người dùng đã thật sự sửa lúc /finalize (xem
    # _rebuild_for_finalize()); KHÔNG gửi ra API, chỉ dùng nội bộ.


@dataclass
class Job:
    id: str
    output_path: Path
    files: dict[str, FileStatus] = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)
    write_lock: Lock = field(default_factory=Lock)
    finalized: bool = False
    warning: str | None = None

    @property
    def status(self) -> str:
        statuses = [f.status for f in self.files.values()]
        if not statuses:
            return "pending"
        if any(s in ("pending", "processing") for s in statuses):
            return "processing"
        if any(s == "error" for s in statuses):
            return "done_with_errors"
        return "done"


# ============================================================== ADAPTER
# pipeline_v3.Candidate <-> dict mà frontend (index.html) hiểu — frontend
# vốn được viết cho dossier_pipeline_v2 (CandidateRecord.to_dict() trả
# {single, QT, GD, NK, flags}), không biết khái niệm status/confidence/review
# của pipeline_v3. Adapter này giữ đúng shape cũ cho web review/edit, còn màu
# trắng/vàng/xanh CHỈ áp dụng lúc xuất Excel (pipeline_v3.excel.write), dựa
# trên Candidate GỐC (trước khi người dùng sửa) + so khớp với bản đã sửa.

def _candidate_to_payload(candidate: Candidate) -> dict:
    logic_flags = [
        f"{field}: {reason}" for field, reason in candidate.review.items()
        if "Mâu thuẫn logic:" in reason or "Cần đối chiếu vì xung đột" in reason
    ]
    return {
        "single": dict(candidate.single),
        "QT": list(candidate.groups.get("QT", [])),
        "GD": list(candidate.groups.get("GD", [])),
        "NK": list(candidate.groups.get("NK", [])),
        "flags": logic_flags,
        "_status": dict(candidate.status),
        "_review": dict(candidate.review),
    }


def _strip_internal_keys(rows: list[dict]) -> list[dict]:
    return [{k: v for k, v in row.items() if not k.startswith("_")} for row in rows]


def _rebuild_for_finalize(original: Candidate, edited: dict) -> Candidate:
    """Ghép giá trị NGƯỜI DÙNG ĐÃ SỬA (edited: single/QT/GD/NK) vào Candidate
    gốc, đồng thời quyết định màu: field nào giá trị khác với lúc pipeline
    mới trích xuất -> coi là người dùng đã tự xác nhận/sửa, bỏ trạng thái
    vàng/xanh (hiển thị bình thường, không tô màu, không comment). Field nào
    y hệt bản gốc thì GIỮ NGUYÊN status ban đầu — người dùng lướt qua không
    có nghĩa là đã đối chiếu kỹ, nên vẫn giữ cảnh báo cho lần xem Excel sau."""
    new_single = dict(edited.get("single") or {})
    new_groups = {
        "QT": _strip_internal_keys(edited.get("QT") or []),
        "GD": _strip_internal_keys(edited.get("GD") or []),
        "NK": _strip_internal_keys(edited.get("NK") or []),
    }
    new_status = dict(original.status)
    for field, value in new_single.items():
        if original.single.get(field) != value:
            new_status.pop(field, None)
    original_groups_clean = {
        gk: _strip_internal_keys(original.groups.get(gk, [])) for gk in ("QT", "GD", "NK")
    }
    for gk in ("QT", "GD", "NK"):
        if new_groups[gk] != original_groups_clean[gk]:
            new_status.pop(gk, None)
    return Candidate(
        single=new_single, groups=new_groups, confidence=dict(original.confidence),
        status=new_status, review=dict(original.review), provenance=original.provenance,
    )


# =============================================================== WORKER

def _process_one(job: Job, pdf_path: Path, filename: str) -> None:
    """Chỉ trích xuất dữ liệu, KHÔNG ghi Excel ngay — người dùng xem/sửa trên
    web trước, Excel chỉ sinh ra khi gọi /finalize (xem route bên dưới)."""
    fs = job.files[filename]
    fs.status = "processing"
    try:
        out_dir = pdf_path.parent / "_pv3" / pdf_path.stem
        candidate, _metrics = pv3_process_pdf(
            pdf_path, out_dir, use_vlm=True, deadline_sec=PV3_DEADLINE_SEC)
        fs._original = candidate
        fs.candidate = _candidate_to_payload(candidate)
        fs.status = "done"
    except Exception as e:  # noqa: BLE001 — muốn ghi lỗi vào job thay vì crash worker
        fs.status = "error"
        fs.error = str(e)


# =============================================================== ROUTES

@app.get("/", response_class=HTMLResponse)
async def index():
    return (BASE_DIR / "static" / "index.html").read_text(encoding="utf-8")


@app.get("/api/health")
async def health():
    return {
        "ok": True,
        "vlm_api_key_set": bool(os.environ.get("VLM_API_KEY")),
        "vlm_model": pv3_vlm.DEFAULT_MODEL,
        "pdf_workers": MAX_PDF_WORKERS,
        "deadline_sec": PV3_DEADLINE_SEC,
        "build_commit": os.environ.get("BUILD_COMMIT", "local"),
    }


@app.post("/api/jobs")
async def create_job(files: list[UploadFile] = File(...)):
    if not os.environ.get("VLM_API_KEY"):
        raise HTTPException(500, "Server chưa cấu hình VLM_API_KEY")
    if not TEMPLATE_PATH.exists():
        raise HTTPException(500, f"Không tìm thấy Template.xlsx tại {TEMPLATE_PATH}")

    # Kiểm tra API còn phản hồi TRƯỚC khi nhận upload — đã gặp thực tế: sau
    # khi Space ngủ lâu ngày, API cần "khởi động lại" và có thể mất nhiều
    # phút mới nhận ra nếu để lộ ra giữa chừng lúc xử lý PDF. Chạy trong
    # threadpool vì đây là lượt gọi CHẶN (blocking, dùng requests), không
    # được chặn thẳng event loop async (server chỉ chạy 1 worker). pipeline_v3
    # dùng model nhanh/ổn định hơn hẳn model chính cũ (đo thực tế: ping <1s
    # bình thường) và chỉ gọi VLM ~5-8 lượt/hồ sơ (OCR lo phần còn lại) nên
    # KHÔNG cần cơ chế model dự phòng phức tạp như trước.
    ok, err = await run_in_threadpool(pv3_vlm.check_api_reachable)
    if not ok:
        raise HTTPException(
            503,
            "API xử lý PDF hiện không phản hồi (có thể do vừa hết thời gian "
            f"nghỉ, cần vài chục giây để \"khởi động lại\") — thử tải lại "
            f"sau khoảng 1-2 phút. Chi tiết: {err}",
        )
    warning = None

    pdfs = [f for f in files if f.filename.lower().endswith(".pdf")]
    if not pdfs:
        raise HTTPException(400, "Chưa chọn file PDF nào hợp lệ")

    job_id = uuid.uuid4().hex[:12]
    job_dir = JOBS_DIR / job_id
    job_dir.mkdir(parents=True)
    job = Job(id=job_id, output_path=job_dir / "KetQua.xlsx", warning=warning)

    saved: list[tuple[Path, str]] = []
    for f in pdfs:
        dest = job_dir / f.filename
        with dest.open("wb") as out:
            shutil.copyfileobj(f.file, out)
        job.files[f.filename] = FileStatus(filename=f.filename)
        saved.append((dest, f.filename))

    with _jobs_lock:
        _jobs[job_id] = job

    # MAX_PDF_WORKERS giới hạn số PDF xử lý ĐỒNG THỜI (mặc định 2) — nộp hết
    # task vào executor, nó tự lấy task tiếp theo ngay khi có 1 slot trống,
    # không cần đợi CẢ 2 xong mới bắt đầu cặp kế (tận dụng tối đa, không lãng
    # phí thời gian chờ file chậm hơn trong cùng cặp).
    for dest, filename in saved:
        _executor.submit(_process_one, job, dest, filename)

    return {"job_id": job_id, "files": len(saved), "warning": warning}


def _get_job(job_id: str) -> Job:
    job = _jobs.get(job_id)
    if not job:
        raise HTTPException(404, "Không tìm thấy job")
    return job


@app.get("/api/jobs/{job_id}")
async def get_job(job_id: str):
    job = _get_job(job_id)
    return {
        "job_id": job.id,
        "status": job.status,
        "warning": job.warning,
        "files": [
            {"filename": fs.filename, "status": fs.status, "error": fs.error}
            for fs in job.files.values()
        ],
        "download_ready": job.output_path.exists(),
    }


@app.get("/api/group-columns")
async def group_columns():
    """Tên cột của 3 khối lặp (Quá trình/Gia đình/Ngoại khoá) — lấy trực tiếp
    từ pipeline_v3.model để frontend dựng bảng sửa đúng khớp cột thật, không
    phải chép tay 2 nơi dễ lệch nhau."""
    return REPEATING_GROUPS


@app.get("/api/jobs/{job_id}/candidates")
async def get_candidates(job_id: str):
    """Dữ liệu đã trích xuất của từng file (đã xong) để hiển thị bảng xem/sửa
    trên web trước khi xuất Excel."""
    job = _get_job(job_id)
    return {
        fname: fs.candidate
        for fname, fs in job.files.items()
        if fs.status == "done" and fs.candidate is not None
    }


@app.put("/api/jobs/{job_id}/candidates/{filename:path}")
async def update_candidate(job_id: str, filename: str, payload: dict):
    """Ghi đè dữ liệu 1 ứng viên sau khi người dùng sửa trên web — CHƯA đụng
    tới file Excel, chỉ cập nhật trong bộ nhớ. Gọi /finalize để thực sự sinh
    Excel từ dữ liệu (đã sửa) này."""
    job = _get_job(job_id)
    fs = job.files.get(filename)
    if not fs or fs.candidate is None:
        raise HTTPException(404, "Không tìm thấy ứng viên này trong job")
    fs.candidate = payload
    return {"ok": True}


@app.post("/api/jobs/{job_id}/finalize")
async def finalize_job(job_id: str):
    """Sinh (hoặc sinh LẠI từ đầu — idempotent) file Excel tổng hợp từ dữ
    liệu hiện có của mọi ứng viên đã xong (kể cả đã sửa tay). Ghi lại từ đầu
    mỗi lần gọi để tránh trùng dòng nếu người dùng sửa rồi xác nhận lại."""
    job = _get_job(job_id)
    done_files = [fs for fs in job.files.values()
                 if fs.status == "done" and fs.candidate is not None]
    if not done_files:
        raise HTTPException(400, "Chưa có ứng viên nào xử lý xong để xuất Excel")
    if not TEMPLATE_PATH.exists():
        raise HTTPException(500, f"Không tìm thấy Template.xlsx tại {TEMPLATE_PATH}")

    # Ghép giá trị đã sửa tay vào Candidate gốc — field nào khác bản gốc thì
    # bỏ tô màu (coi như người dùng đã xác nhận/sửa), field nào y hệt thì giữ
    # nguyên trắng/vàng/xanh ban đầu (xem _rebuild_for_finalize()).
    candidates = [
        _rebuild_for_finalize(fs._original, fs.candidate) if fs._original is not None
        else Candidate(single=fs.candidate.get("single", {}), groups={
            gk: fs.candidate.get(gk, []) for gk in ("QT", "GD", "NK")})
        for fs in done_files
    ]

    with job.write_lock:
        if job.output_path.exists():
            job.output_path.unlink()
        pv3_excel.write(candidates, TEMPLATE_PATH, job.output_path)
    job.finalized = True
    return {"ok": True, "download_ready": True}


@app.get("/api/jobs/{job_id}/download")
async def download_job(job_id: str):
    job = _get_job(job_id)
    if not job.output_path.exists():
        raise HTTPException(404, "Chưa có file kết quả (job chưa xong hoặc mọi file đều lỗi)")
    return FileResponse(
        job.output_path,
        filename=f"KetQua_{job_id}.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@app.delete("/api/jobs/{job_id}")
async def delete_job(job_id: str):
    """Xoá toàn bộ PDF đã upload + Excel kết quả của job này khỏi server."""
    _get_job(job_id)
    job_dir = JOBS_DIR / job_id
    shutil.rmtree(job_dir, ignore_errors=True)
    with _jobs_lock:
        _jobs.pop(job_id, None)
    return {"ok": True}
