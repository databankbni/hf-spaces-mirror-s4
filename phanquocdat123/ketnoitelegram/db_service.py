"""
db_service.py
==============
Module này CHỈ chịu trách nhiệm lưu trữ dữ liệu (SQLite + đồng bộ HF Dataset Hub).

Vì ổ đĩa của HF Space là TẠM THỜI (mất hết khi Space restart/rebuild),
file notes.db được:
  1. Tải về từ HF Dataset Hub lúc Space khởi động (nếu đã tồn tại)
  2. Ghi/đọc bình thường bằng SQLite trong lúc Space đang chạy
  3. Upload lại lên HF Dataset Hub sau mỗi lần ghi mới (để không mất dữ liệu)

Cần 2 secret trong HF Space Settings:
  HF_TOKEN         : Access Token của Hugging Face (quyền Write) - lấy tại
                      https://huggingface.co/settings/tokens
  HF_DATASET_REPO  : tên repo dataset, dạng "username/tên-dataset"
                      (tạo trước 1 dataset rỗng trên huggingface.co/new-dataset)
"""

import os
import sqlite3
import logging
from datetime import datetime, timezone

from huggingface_hub import HfApi, hf_hub_download
from huggingface_hub.utils import EntryNotFoundError

import config

logger = logging.getLogger("db_service")

DB_LOCAL_PATH = "/app/data/notes.db"
DB_FILENAME_IN_REPO = "notes.db"

_api = HfApi(token=config.HF_TOKEN) if config.HF_TOKEN else None


# ============================================
# ĐỒNG BỘ VỚI HF DATASET HUB
# ============================================
def download_db_from_hub():
    """Tải notes.db từ HF Dataset Hub về local (gọi lúc Space khởi động)."""
    os.makedirs(os.path.dirname(DB_LOCAL_PATH), exist_ok=True)

    if not config.HF_TOKEN or not config.HF_DATASET_REPO:
        logger.warning("Chưa cấu hình HF_TOKEN/HF_DATASET_REPO - dùng DB local trống, KHÔNG bền vững.")
        return

    try:
        downloaded_path = hf_hub_download(
            repo_id=config.HF_DATASET_REPO,
            filename=DB_FILENAME_IN_REPO,
            repo_type="dataset",
            token=config.HF_TOKEN,
        )
        # Copy về đúng đường dẫn local mình dùng
        import shutil
        shutil.copy(downloaded_path, DB_LOCAL_PATH)
        logger.info(f"Đã tải notes.db từ HF Dataset Hub ({config.HF_DATASET_REPO}) về {DB_LOCAL_PATH}")
    except EntryNotFoundError:
        logger.info("Chưa có notes.db trên Dataset Hub - sẽ tạo mới khi có ghi chú đầu tiên.")
    except Exception as e:
        logger.error(f"Lỗi khi tải notes.db từ Hub: {e}")


def upload_db_to_hub():
    """Upload notes.db hiện tại lên HF Dataset Hub (gọi sau mỗi lần ghi dữ liệu)."""
    if not _api or not config.HF_DATASET_REPO:
        logger.warning("Chưa cấu hình HF_TOKEN/HF_DATASET_REPO - bỏ qua upload, dữ liệu sẽ mất khi restart!")
        return

    try:
        _api.upload_file(
            path_or_fileobj=DB_LOCAL_PATH,
            path_in_repo=DB_FILENAME_IN_REPO,
            repo_id=config.HF_DATASET_REPO,
            repo_type="dataset",
        )
        logger.info("Đã upload notes.db lên HF Dataset Hub.")
    except Exception as e:
        logger.error(f"Lỗi khi upload notes.db lên Hub: {e}")


# ============================================
# KHỞI TẠO DATABASE
# ============================================
def init_db():
    """
    Tạo bảng notes nếu chưa có, và tự động thêm cột mới nếu bảng cũ còn thiếu
    (migration an toàn - không xóa dữ liệu cũ).
    Gọi 1 lần lúc Space khởi động, SAU khi download_db_from_hub().
    """
    os.makedirs(os.path.dirname(DB_LOCAL_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_LOCAL_PATH)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'general',
            note_type TEXT NOT NULL DEFAULT 'note',
            is_done INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)

    # Migration: nếu bảng đã tồn tại từ trước (thiếu cột mới), tự thêm vào
    existing_columns = {row[1] for row in conn.execute("PRAGMA table_info(notes)").fetchall()}

    migrations = {
        "category": "ALTER TABLE notes ADD COLUMN category TEXT NOT NULL DEFAULT 'general'",
        "note_type": "ALTER TABLE notes ADD COLUMN note_type TEXT NOT NULL DEFAULT 'note'",
        "is_done": "ALTER TABLE notes ADD COLUMN is_done INTEGER NOT NULL DEFAULT 0",
        "updated_at": "ALTER TABLE notes ADD COLUMN updated_at TEXT",
    }

    for column, alter_sql in migrations.items():
        if column not in existing_columns:
            conn.execute(alter_sql)
            logger.info(f"Migration: đã thêm cột '{column}' vào bảng notes.")

    # Với các dòng cũ chưa có updated_at, gán tạm bằng created_at
    conn.execute("UPDATE notes SET updated_at = created_at WHERE updated_at IS NULL")

    conn.execute("CREATE INDEX IF NOT EXISTS idx_notes_chat_id ON notes(chat_id)")
    conn.commit()
    conn.close()
    logger.info("Đã khởi tạo/migrate bảng notes trong SQLite.")


# ============================================
# CÁC HÀM THAO TÁC DỮ LIỆU
# ============================================
def save_note(chat_id: int, content: str, category: str = "general", note_type: str = "note") -> int:
    """Lưu 1 ghi chú mới, trả về id vừa tạo."""
    now = datetime.now(timezone.utc).isoformat()
    conn = sqlite3.connect(DB_LOCAL_PATH)
    cursor = conn.execute(
        """INSERT INTO notes (chat_id, content, category, note_type, is_done, created_at, updated_at)
           VALUES (?, ?, ?, ?, 0, ?, ?)""",
        (chat_id, content, category, note_type, now, now)
    )
    note_id = cursor.lastrowid
    conn.commit()
    conn.close()

    # Đồng bộ ngay lên Hub để không mất dữ liệu nếu Space restart bất ngờ
    upload_db_to_hub()

    return note_id


def mark_done(chat_id: int, note_id: int) -> bool:
    """Đánh dấu 1 ghi chú (thường là task) là đã hoàn thành. Trả về True nếu tìm thấy và cập nhật được."""
    now = datetime.now(timezone.utc).isoformat()
    conn = sqlite3.connect(DB_LOCAL_PATH)
    cursor = conn.execute(
        "UPDATE notes SET is_done = 1, updated_at = ? WHERE id = ? AND chat_id = ?",
        (now, note_id, chat_id)
    )
    updated = cursor.rowcount > 0
    conn.commit()
    conn.close()

    if updated:
        upload_db_to_hub()

    return updated


def get_recent_notes(chat_id: int, limit: int = 5):
    """Lấy N ghi chú gần nhất của 1 chat_id."""
    conn = sqlite3.connect(DB_LOCAL_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        """SELECT id, content, category, note_type, is_done, created_at, updated_at
           FROM notes WHERE chat_id = ? ORDER BY id DESC LIMIT ?""",
        (chat_id, limit)
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def search_notes(chat_id: int, keyword: str, limit: int = 10):
    """Tìm ghi chú chứa từ khóa (tìm kiếm đơn giản bằng LIKE, chưa phải semantic search)."""
    conn = sqlite3.connect(DB_LOCAL_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        """SELECT id, content, category, note_type, is_done, created_at, updated_at
           FROM notes WHERE chat_id = ? AND content LIKE ? ORDER BY id DESC LIMIT ?""",
        (chat_id, f"%{keyword}%", limit)
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_note_by_id(chat_id: int, note_id: int):
    """Lấy 1 ghi chú cụ thể theo id (chỉ trong phạm vi chat_id đó). Trả về None nếu không có."""
    conn = sqlite3.connect(DB_LOCAL_PATH)
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        """SELECT id, content, category, note_type, is_done, created_at, updated_at
           FROM notes WHERE id = ? AND chat_id = ?""",
        (note_id, chat_id)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def delete_note(chat_id: int, note_id: int) -> bool:
    """Xóa 1 ghi chú theo id. Trả về True nếu xóa thành công (tìm thấy và xóa được)."""
    conn = sqlite3.connect(DB_LOCAL_PATH)
    cursor = conn.execute(
        "DELETE FROM notes WHERE id = ? AND chat_id = ?",
        (note_id, chat_id)
    )
    deleted = cursor.rowcount > 0
    conn.commit()
    conn.close()

    if deleted:
        upload_db_to_hub()

    return deleted


def count_notes(chat_id: int) -> int:
    conn = sqlite3.connect(DB_LOCAL_PATH)
    count = conn.execute("SELECT COUNT(*) FROM notes WHERE chat_id = ?", (chat_id,)).fetchone()[0]
    conn.close()
    return count