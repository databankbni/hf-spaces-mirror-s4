"""
Check robots.txt của từng domain, LOẠI những URL bị Disallow. (v2)

Thay đổi so với bản cũ: KHÔNG tự sync cache lên repo nữa (không còn
maybe_sync_up/sync_up tự commit riêng). Thay vào đó expose
get_cache_local_path() để caller (app.py) đưa vào CommitBatch chung của
vòng xử lý hiện tại -> gộp 1 commit với các thay đổi khác.

Cache robots.txt (TTL 7 ngày) lưu bằng SyncedSQLite, tự tải bản mới nhất
từ Dataset repo lúc khởi động -> Space restart/sleep không mất cache.
"""

import time
import urllib.parse
from urllib.robotparser import RobotFileParser

import requests

from hf_repo_store import SyncedSQLite

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; MyResearchBot/1.0; "
                  "+personal-project-non-commercial)"
}

USER_AGENT_TOKEN = "*"
CACHE_TTL_SECONDS = 7 * 24 * 60 * 60

_ROBOTS_INIT_SQL = """
CREATE TABLE IF NOT EXISTS robots_cache (
    domain TEXT PRIMARY KEY,
    rules TEXT NOT NULL,
    fetch_time INTEGER NOT NULL
);
"""

_robots_cache: dict[str, RobotFileParser] = {}  # cache RAM cho tiến trình hiện tại
_db: SyncedSQLite | None = None


def _get_db() -> SyncedSQLite:
    global _db
    if _db is None:
        _db = SyncedSQLite("robots_cache.db", _ROBOTS_INIT_SQL)
    return _db


def get_robot_parser(domain: str) -> RobotFileParser:
    """Lấy RobotFileParser cho 1 domain, ưu tiên cache SQLite trước khi fetch mới."""
    if domain in _robots_cache:
        return _robots_cache[domain]

    db = _get_db()
    cur = db.conn.execute(
        "SELECT rules, fetch_time FROM robots_cache WHERE domain = ?", (domain,)
    )
    row = cur.fetchone()
    rules, is_fresh = None, False
    if row:
        rules, fetch_time = row
        is_fresh = (time.time() - fetch_time) < CACHE_TTL_SECONDS

    if not is_fresh:
        robots_url = f"https://{domain}/robots.txt"
        try:
            resp = requests.get(robots_url, headers=HEADERS, timeout=10)
            rules = resp.text if resp.status_code == 200 else ""
        except requests.RequestException:
            rules = rules or ""
        db.execute(
            "INSERT OR REPLACE INTO robots_cache (domain, rules, fetch_time) VALUES (?, ?, ?)",
            (domain, rules, int(time.time())),
        )

    rp = RobotFileParser()
    rp.set_url(f"https://{domain}/robots.txt")
    rp.parse((rules or "").splitlines())

    _robots_cache[domain] = rp
    return rp


def is_allowed(url: str) -> bool:
    """True nếu robots.txt cho phép crawl URL này."""
    parsed = urllib.parse.urlparse(url)
    domain = parsed.netloc
    if not domain:
        return False
    rp = get_robot_parser(domain)
    try:
        return rp.can_fetch(USER_AGENT_TOKEN, url)
    except Exception:
        return True


def get_cache_local_path() -> str | None:
    """
    Trả về đường dẫn local của robots_cache.db (đã checkpoint WAL), sẵn sàng
    đưa vào CommitBatch.add_file() của caller. None nếu cache chưa được
    khởi tạo (chưa có domain nào được check).
    """
    if _db is None:
        return None
    return _db.checkpoint_and_get_path()
