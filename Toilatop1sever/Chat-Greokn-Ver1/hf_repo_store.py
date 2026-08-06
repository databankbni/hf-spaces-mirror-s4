"""
hf_repo_store.py — Module dùng chung cho Space 1 (crawler) và Space 2 (cleaner).

Thiết kế lại (v2) rút kinh nghiệm từ các bug đã gặp:
  1. GỘP COMMIT: mọi thay đổi (xoá batch raw/, ghi batch clean/, cập nhật
     state .db, cập nhật keyword_position.json...) trong 1 "vòng xử lý" được
     gom vào MỘT commit duy nhất qua CommitScheduler/create_commit(), thay vì
     mỗi thao tác nhỏ là 1 commit riêng -> tránh chạm rate-limit 128 commit/giờ.
  2. MỌI HÀM GHI TRẢ VỀ True/False rõ ràng, không nuốt lỗi im lặng.
  3. RESUME TỰ ĐỘNG: mọi state đọc lại đúng từ repo lúc khởi động.
  4. LOG RÕ RÀNG ở mọi bước ghi/đọc/lỗi.

Yêu cầu biến môi trường (HF Space -> Settings -> Repository secrets):
  HF_TOKEN        = write token cho Dataset repo
  DATASET_REPO_ID = "Toilatop1sever/Crawl_data" (mặc định nếu không set)
"""

import os
import time
import json
import shutil
import sqlite3
from pathlib import Path

from huggingface_hub import (
    HfApi, hf_hub_download, list_repo_files,
    CommitOperationAdd, CommitOperationDelete,
)
from huggingface_hub.utils import EntryNotFoundError

DATASET_REPO_ID = os.environ.get("DATASET_REPO_ID", "Toilatop1sever/Crawl_data")

HF_TOKEN = os.environ.get("HF_TOKEN")
if not HF_TOKEN:
    _token_file = Path(__file__).parent / "token.txt"
    if _token_file.exists():
        HF_TOKEN = _token_file.read_text(encoding="utf-8").strip()

if not HF_TOKEN:
    print("[!!!] CẢNH BÁO: chưa có HF_TOKEN. Set biến môi trường HF_TOKEN "
          "(HF Space -> Settings -> Repository secrets), hoặc tạo file "
          "token.txt cạnh script (chỉ dùng local, KHÔNG commit lên git).")

LOCAL_CACHE_DIR = Path("./local_cache")
try:
    LOCAL_CACHE_DIR.mkdir(parents=True, exist_ok=True)
except PermissionError as e:
    print(f"[!!!] Không thể tạo {LOCAL_CACHE_DIR.resolve()}: {e}\n"
          "Nếu chạy Docker Space: kiểm tra Dockerfile đã mkdir + chown "
          "local_cache cho user không phải root chưa.")
    raise

_api = HfApi(token=HF_TOKEN)


# ============================================================================
# Khởi tạo repo
# ============================================================================
def ensure_repo_structure():
    """Đảm bảo Dataset repo tồn tại và có sẵn folder cần thiết. An toàn gọi nhiều lần."""
    try:
        _api.repo_info(repo_id=DATASET_REPO_ID, repo_type="dataset")
    except Exception:
        print(f"[+] Tạo Dataset repo mới: {DATASET_REPO_ID}")
        _api.create_repo(repo_id=DATASET_REPO_ID, repo_type="dataset", private=True)

    existing_files = set(list_repo_files(DATASET_REPO_ID, repo_type="dataset", token=HF_TOKEN))

    ops = []
    for folder in ["state", "raw", "clean"]:
        keep_path = f"{folder}/.gitkeep"
        if keep_path not in existing_files:
            ops.append(CommitOperationAdd(path_in_repo=keep_path, path_or_fileobj=b""))

    if "keywords.txt" not in existing_files:
        sample = (
            "ẩm thực Việt Nam\ndu lịch Đà Lạt\nlịch sử Việt Nam\n"
            "công nghệ AI\nsức khỏe dinh dưỡng\n"
        ).encode("utf-8")
        ops.append(CommitOperationAdd(path_in_repo="keywords.txt", path_or_fileobj=sample))

    if ops:
        _api.create_commit(
            repo_id=DATASET_REPO_ID, repo_type="dataset",
            operations=ops, commit_message="init repo structure",
        )
        print(f"[+] Khởi tạo {len(ops)} file cấu trúc ban đầu.")


# ============================================================================
# Download / list file
# ============================================================================
def download_file(path_in_repo: str, local_path: str = None) -> Path | None:
    """Tải 1 file từ repo về local. None nếu file chưa tồn tại."""
    local_path = local_path or str(LOCAL_CACHE_DIR / Path(path_in_repo).name)
    try:
        downloaded = hf_hub_download(
            repo_id=DATASET_REPO_ID, repo_type="dataset", filename=path_in_repo,
            token=HF_TOKEN, local_dir=str(LOCAL_CACHE_DIR / "_hf_cache"),
        )
        shutil.copy(downloaded, local_path)
        return Path(local_path)
    except EntryNotFoundError:
        return None
    except Exception as e:
        print(f"[!] Lỗi tải {path_in_repo}: {e}")
        return None


def list_folder(folder: str) -> list[str]:
    """Liệt kê file trong 1 folder của repo (vd 'raw', 'clean')."""
    try:
        all_files = list_repo_files(DATASET_REPO_ID, repo_type="dataset", token=HF_TOKEN)
        return sorted(f for f in all_files if f.startswith(f"{folder}/") and not f.endswith(".gitkeep"))
    except Exception as e:
        print(f"[!] Lỗi list_folder({folder}): {e}")
        return []


# ============================================================================
# CommitBatch — gộp NHIỀU thay đổi (add/delete) thành MỘT commit duy nhất
# ============================================================================
class CommitBatch:
    """
    Gom nhiều thao tác ghi/xoá file lại, đẩy lên repo trong ĐÚNG 1 commit khi
    gọi .flush(). Đây là cách chính để tránh chạm rate-limit 128 commit/giờ:
    thay vì mỗi lần push batch / xoá file / sync state DB là 1 commit riêng,
    toàn bộ thay đổi trong 1 "vòng xử lý" (vd xử lý xong 1 batch raw/) được
    gom lại rồi flush 1 lần.

    Cách dùng:
        cb = CommitBatch()
        cb.add_bytes(b"...", "clean/batch_x.jsonl")
        cb.delete("raw/batch_x.jsonl")
        cb.add_file("./local_cache/seen_hashes.db", "state/seen_hashes.db")
        ok = cb.flush("process batch x")   # <-- CHỈ 1 COMMIT cho tất cả ở trên
    """

    def __init__(self):
        self._ops: list = []

    def add_bytes(self, data: bytes, path_in_repo: str):
        self._ops.append(CommitOperationAdd(path_in_repo=path_in_repo, path_or_fileobj=data))

    def add_file(self, local_path: str, path_in_repo: str):
        self._ops.append(CommitOperationAdd(path_in_repo=path_in_repo, path_or_fileobj=local_path))

    def delete(self, path_in_repo: str):
        self._ops.append(CommitOperationDelete(path_in_repo=path_in_repo))

    def is_empty(self) -> bool:
        return len(self._ops) == 0

    def flush(self, commit_message: str, max_retries: int = 3) -> bool:
        """Đẩy toàn bộ thao tác đã gom lên repo trong 1 commit. Trả về True/False.
        Có retry vì lỗi mạng/rate-limit thoáng qua. Xoá sạch buffer sau khi
        flush THÀNH CÔNG; nếu thất bại, buffer được GIỮ NGUYÊN để caller có
        thể quyết định thử lại hoặc huỷ (gọi .clear())."""
        if self.is_empty():
            return True

        for attempt in range(1, max_retries + 1):
            try:
                _api.create_commit(
                    repo_id=DATASET_REPO_ID, repo_type="dataset",
                    operations=self._ops, commit_message=commit_message,
                )
                n = len(self._ops)
                self._ops = []
                print(f"[commit] {n} thao tác -> 1 commit: {commit_message}")
                return True
            except Exception as e:
                print(f"[!] Lỗi commit '{commit_message}' (lần {attempt}/{max_retries}): {e}")
                if attempt < max_retries:
                    time.sleep(5 * attempt)

        print(f"[!!!] Bỏ cuộc commit '{commit_message}' sau {max_retries} lần thử. "
              f"{len(self._ops)} thao tác vẫn còn trong buffer, sẽ thử lại ở lượt sau.")
        return False

    def clear(self):
        self._ops = []


# ============================================================================
# SQLite state đồng bộ 2 chiều
# ============================================================================
class SyncedSQLite:
    """
    Wrapper cho 1 file SQLite state, tự tải bản mới nhất từ repo lúc khởi tạo.
    KHÔNG tự commit — caller chủ động gọi .checkpoint_and_get_path() để lấy
    đường dẫn local rồi đưa vào CommitBatch.add_file(), gộp chung với các
    thay đổi khác trong cùng 1 commit.
    """

    def __init__(self, db_name: str, init_sql: str):
        self.db_name = db_name
        self.repo_path = f"state/{db_name}"
        self.local_path = LOCAL_CACHE_DIR / db_name

        downloaded = download_file(self.repo_path, str(self.local_path))
        if downloaded is None:
            print(f"[+] {db_name} chưa có trên repo, tạo mới.")

        self.conn = sqlite3.connect(str(self.local_path))
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.executescript(init_sql)
        self.conn.commit()

    def execute(self, sql: str, params=()):
        cur = self.conn.execute(sql, params)
        self.conn.commit()
        return cur

    def checkpoint_and_get_path(self) -> str:
        """Gọi trước khi đưa file vào CommitBatch, đảm bảo WAL đã được ghi
        vào file .db chính (nếu không, file trên repo có thể thiếu dữ liệu
        mới nhất còn nằm trong file -wal)."""
        self.conn.execute("PRAGMA wal_checkpoint(FULL)")
        return str(self.local_path)


# ============================================================================
# Batch JSONL helper (đọc/ghi nội dung, KHÔNG tự commit)
# ============================================================================
def read_jsonl_bytes(data: bytes) -> list[dict]:
    records = []
    for line in data.decode("utf-8").splitlines():
        line = line.strip()
        if line:
            records.append(json.loads(line))
    return records


def records_to_jsonl_bytes(records: list[dict]) -> bytes:
    lines = [json.dumps(r, ensure_ascii=False) for r in records]
    return ("\n".join(lines) + "\n").encode("utf-8")


def make_batch_filename(space_id: str) -> str:
    """Tên file batch: batch_<timestamp>_<space_id an toàn>.jsonl.
    space_id thường chứa '/' (vd "user/space-name") -> thay bằng '_' để
    tránh Python/git hiểu nhầm thành thư mục con."""
    ts = int(time.time() * 1000)  # millisecond để tránh trùng tên khi tạo nhiều batch/giây
    safe_space_id = space_id.replace("/", "_").replace("\\", "_")
    return f"batch_{ts}_{safe_space_id}.jsonl"


def pull_batches(folder: str, max_batches: int = 5) -> list[tuple[str, list[dict]]]:
    """Lấy tối đa `max_batches` file jsonl từ 1 folder, đã sort theo tên
    (= theo thời gian). Trả về list (repo_path, records). KHÔNG tự xoá."""
    files = list_folder(folder)
    result = []
    for repo_path in files[:max_batches]:
        local_path = download_file(repo_path)
        if local_path is None:
            continue
        try:
            records = read_jsonl_bytes(local_path.read_bytes())
            result.append((repo_path, records))
        except Exception as e:
            print(f"[!] Lỗi đọc {repo_path}: {e}")
    return result
