"""
keyword_source.py — Quản lý nguồn keyword cho Space 1 (crawler). (v2)

Thay đổi so với bản cũ:
  - _save_position() KHÔNG tự commit riêng nữa. Thay vào đó, get_next_keyword_batch()
    trả về (batch_keywords, position_local_path) và caller (app.py) chịu trách
    nhiệm đưa position_local_path vào CommitBatch chung của vòng xử lý hiện tại
    -> gộp chung 1 commit với các thay đổi khác (xoá batch cũ, ghi batch mới...).
  - Đọc keywords.txt + position MỘT LẦN lúc khởi động Space (module-level state),
    không tải lại từ repo mỗi lần gọi -> giảm số lần download, giúp resume
    nhanh và ổn định hơn.
"""

import os
import json
import threading
import requests

from hf_repo_store import download_file, LOCAL_CACHE_DIR

MISTRAL_API_KEY = os.environ.get("MISTRAL_API_KEY")
MISTRAL_MODEL = "mistral-small-latest"
MISTRAL_URL = "https://api.mistral.ai/v1/chat/completions"

KEYWORDS_REPO_PATH = "keywords.txt"
POSITION_REPO_PATH = "state/keyword_position.json"
POSITION_LOCAL_PATH = LOCAL_CACHE_DIR / "keyword_position.json"
KEYWORDS_LOCAL_PATH = LOCAL_CACHE_DIR / "keywords.txt"

_lock = threading.Lock()  # bảo vệ state module-level khỏi nhiều thread gọi cùng lúc
_keywords: list[str] = []
_position: int = 0
_initialized = False


def _load_state_from_repo():
    """Tải keywords.txt + position từ repo về, gọi 1 lần lúc khởi động."""
    global _keywords, _position, _initialized

    local_kw = download_file(KEYWORDS_REPO_PATH, str(KEYWORDS_LOCAL_PATH))
    if local_kw is None:
        _keywords = []
        print("[keyword] Chưa có keywords.txt trên repo.")
    else:
        with local_kw.open("r", encoding="utf-8") as f:
            _keywords = [line.strip() for line in f if line.strip()]
        print(f"[keyword] Đã tải {len(_keywords)} keyword từ repo.")

    local_pos = download_file(POSITION_REPO_PATH, str(POSITION_LOCAL_PATH))
    if local_pos is None:
        _position = 0
        print("[keyword] Chưa có keyword_position.json trên repo, bắt đầu từ 0.")
    else:
        try:
            data = json.loads(local_pos.read_text(encoding="utf-8"))
            _position = data.get("position", 0)
            print(f"[keyword] Resume từ position={_position} (trên tổng {len(_keywords)} keyword).")
        except Exception as e:
            print(f"[!] Lỗi đọc keyword_position.json, bắt đầu từ 0: {e}")
            _position = 0

    _initialized = True


def _append_keywords_local(new_keywords: list[str]):
    """Nối keyword mới vào state trong RAM + ghi đè file local (chưa commit
    lên repo -> caller sẽ đưa KEYWORDS_LOCAL_PATH vào CommitBatch chung)."""
    global _keywords
    _keywords = _keywords + new_keywords
    KEYWORDS_LOCAL_PATH.write_text("\n".join(_keywords) + "\n", encoding="utf-8")


def expand_keywords_with_mistral(existing_keywords: list[str], n_new: int = 200) -> list[str]:
    """Gọi Mistral sinh thêm keyword tiếng Việt mới, lọc trùng với danh sách cũ."""
    if not MISTRAL_API_KEY:
        print("[!] Chưa set MISTRAL_API_KEY, không thể tự sinh thêm keyword. "
              "Sẽ quay vòng đọc lại danh sách hiện có khi hết.")
        return []

    sample_existing = existing_keywords[-30:] if existing_keywords else []

    prompt = f"""Bạn là trợ lý sinh từ khoá tìm kiếm tiếng Việt cho một dự án
thu thập dữ liệu web đa chủ đề (ẩm thực, du lịch, khoa học, công nghệ, sức khoẻ,
lịch sử, văn hoá, giáo dục, đời sống...).

Đây là {len(sample_existing)} từ khoá gần nhất đã dùng (KHÔNG lặp lại các từ này
hoặc quá giống về nghĩa):
{chr(10).join(sample_existing)}

Hãy sinh {n_new} từ khoá tìm kiếm tiếng Việt MỚI, đa dạng chủ đề, mỗi từ khoá
2-5 từ, cụ thể (không chung chung kiểu "tin tức"). Chỉ trả về danh sách, mỗi
từ khoá 1 dòng, KHÔNG đánh số, KHÔNG giải thích thêm."""

    try:
        resp = requests.post(
            MISTRAL_URL,
            headers={"Authorization": f"Bearer {MISTRAL_API_KEY}", "Content-Type": "application/json"},
            json={"model": MISTRAL_MODEL, "messages": [{"role": "user", "content": prompt}], "temperature": 0.9},
            timeout=60,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
    except Exception as e:
        print(f"[!] Lỗi gọi Mistral API: {e}")
        return []

    new_lines = [ln.strip("-• \t") for ln in content.splitlines() if ln.strip()]
    existing_set = set(k.lower() for k in existing_keywords)
    unique_new = []
    for kw in new_lines:
        if kw and kw.lower() not in existing_set:
            unique_new.append(kw)
            existing_set.add(kw.lower())

    print(f"[+] Mistral sinh {len(unique_new)} keyword mới (đã lọc trùng).")
    return unique_new


def get_next_keyword_batch(batch_size: int = 30) -> tuple[list[str], bool]:
    """
    Lấy `batch_size` keyword tiếp theo.

    Trả về (batch, position_changed):
      - batch: list keyword lấy được
      - position_changed: True nếu state (position và/hoặc keywords.txt) đã
        thay đổi trong RAM và local file -> caller PHẢI đưa
        POSITION_LOCAL_PATH (và KEYWORDS_LOCAL_PATH nếu có bơm thêm) vào
        CommitBatch của vòng xử lý hiện tại để lưu lên repo.

    Việc lưu lên repo (commit) KHÔNG xảy ra trong hàm này -> caller kiểm
    soát khi nào gộp chung với các thay đổi khác thành 1 commit.
    """
    global _position

    with _lock:
        if not _initialized:
            _load_state_from_repo()

        state_changed = False

        remaining = len(_keywords) - _position
        if remaining < max(20, batch_size):
            new_kw = expand_keywords_with_mistral(_keywords)
            if new_kw:
                _append_keywords_local(new_kw)
                state_changed = True

        if _position >= len(_keywords):
            if len(_keywords) == 0:
                print("[!] Không có keyword nào cả (repo trống, Mistral cũng fail). "
                      "Trả về batch rỗng.")
                return [], False
            print("[!] Hết keyword và không bơm thêm được. Quay lại đọc từ đầu danh sách.")
            _position = 0

        batch = _keywords[_position:_position + batch_size]
        _position += len(batch)
        state_changed = True

        POSITION_LOCAL_PATH.write_text(json.dumps({"position": _position}), encoding="utf-8")

        return batch, state_changed


def get_current_position() -> int:
    """Vị trí đọc hiện tại (để hiển thị debug/log)."""
    return _position
