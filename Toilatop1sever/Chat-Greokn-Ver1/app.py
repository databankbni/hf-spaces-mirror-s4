"""
Space 1 — Crawler (Producer) (v2)

Thay đổi lớn so với bản cũ:
  1. GỘP COMMIT: mỗi vòng xử lý (1 batch keyword -> search -> crawl -> push)
     chỉ tạo ĐÚNG 1 commit lên Dataset repo, gồm: batch mới ở raw/,
     keyword_position.json, keywords.txt (nếu có bơm thêm), seen_urls.db,
     robots_cache.db — tất cả gộp qua CommitBatch.flush() 1 lần.
  2. Resume tự động hoàn toàn: keyword position, seen_urls, robots cache đều
     tự đọc lại đúng từ repo lúc khởi động, không phụ thuộc RAM.
  3. Log rõ từng bước, mọi lỗi ghi rõ nguyên nhân, không nuốt exception.

Gradio UI hiện log real-time + giữ Space "sống".
"""

import os
import time
import random
import threading
from collections import deque
from concurrent.futures import ThreadPoolExecutor, as_completed

import gradio as gr

from hf_repo_store import (
    ensure_repo_structure, SyncedSQLite, CommitBatch,
    make_batch_filename, records_to_jsonl_bytes,
)
from keyword_source import get_next_keyword_batch, POSITION_LOCAL_PATH, KEYWORDS_LOCAL_PATH
from search_urls import search_one_keyword
from check_robots import is_allowed, get_cache_local_path
from crawler import crawl_many

SPACE_ID = os.environ.get("SPACE_ID", f"crawler-{random.randint(1000,9999)}")

# ----------------------------------------------------------------------
# Cấu hình runtime
# ----------------------------------------------------------------------
RESULTS_PER_KEYWORD = 10
KEYWORD_BATCH_SIZE = 30           # batch lớn -> ít vòng lặp -> ít commit
MIN_TEXT_LENGTH = 200
SEARCH_MAX_WORKERS = 5
CRAWL_MAX_WORKERS = 10
LOOP_EMPTY_SLEEP_SEC = 60         # nghỉ nếu không lấy được keyword nào

_SEEN_URLS_INIT_SQL = """
CREATE TABLE IF NOT EXISTS seen_urls (
    url TEXT PRIMARY KEY,
    crawled_at INTEGER NOT NULL
);
"""

# ----------------------------------------------------------------------
# State chia sẻ với Gradio UI
# ----------------------------------------------------------------------
log_lines = deque(maxlen=300)
_log_lock = threading.Lock()
stats = {"searched_kw": 0, "found_urls": 0, "blocked_robots": 0,
         "already_seen": 0, "crawled_ok": 0, "crawled_fail": 0,
         "pushed_batches": 0, "commits_ok": 0, "commits_failed": 0}
_stats_lock = threading.Lock()

run_event = threading.Event()
run_event.set()


def log(msg: str):
    ts = time.strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    with _log_lock:
        log_lines.append(line)


def _bump(key: str, amount: int = 1):
    with _stats_lock:
        stats[key] += amount


def _search_all_keywords(keywords: list[str]) -> dict[str, list[str]]:
    """Search nhiều keyword song song (search engine không phải domain crawl target)."""
    results: dict[str, list[str]] = {}
    with ThreadPoolExecutor(max_workers=SEARCH_MAX_WORKERS) as executor:
        future_to_kw = {
            executor.submit(search_one_keyword, kw, RESULTS_PER_KEYWORD): kw
            for kw in keywords
        }
        for future in as_completed(future_to_kw):
            kw = future_to_kw[future]
            try:
                urls = future.result()
            except Exception as e:
                log(f"[!] Lỗi search '{kw}': {e}")
                urls = []
            results[kw] = urls
            _bump("searched_kw")
            _bump("found_urls", len(urls))
            log(f"🔍 '{kw}' -> {len(urls)} URL")
    return results


def crawler_loop():
    ensure_repo_structure()
    seen_urls_db = SyncedSQLite("seen_urls.db", _SEEN_URLS_INIT_SQL)

    log(f"🚀 Space 1 (crawler) v2 khởi động, SPACE_ID={SPACE_ID}")

    # Nếu 1 vòng commit thất bại, record crawl được của vòng đó KHÔNG được
    # vứt bỏ -> gộp vào buffer này, để lần commit kế tiếp (dù thành công
    # hay thất bại nữa) luôn cố gắng đẩy CẢ record cũ lẫn record mới.
    carry_over_records: list[dict] = []

    while True:
        if not run_event.is_set():
            log("⏸️ Đã dừng. Bấm 'Chạy tiếp' để tiếp tục.")
            run_event.wait()
            log("▶️ Tiếp tục chạy.")

        try:
            # ----------------------------------------------------------
            # 1) Lấy batch keyword (resume tự động từ vị trí đã lưu)
            # ----------------------------------------------------------
            keywords, position_changed = get_next_keyword_batch(batch_size=KEYWORD_BATCH_SIZE)
            if not keywords:
                log(f"⚠️ Không lấy được keyword nào (repo trống?), chờ {LOOP_EMPTY_SLEEP_SEC}s.")
                time.sleep(LOOP_EMPTY_SLEEP_SEC)
                continue

            log(f"📖 Lấy {len(keywords)} keyword (vị trí hiện tại: {_read_position_for_log()})")

            # ----------------------------------------------------------
            # 2) Search song song
            # ----------------------------------------------------------
            kw_to_urls = _search_all_keywords(keywords)

            # ----------------------------------------------------------
            # 3) Lọc: đã crawl chưa? robots.txt cho phép không?
            # ----------------------------------------------------------
            to_crawl: list[str] = []
            url_to_kw: dict[str, str] = {}
            newly_blocked: list[str] = []  # URL bị robots chặn, cần ghi vào seen_urls

            for kw, urls in kw_to_urls.items():
                for url in urls:
                    cur = seen_urls_db.conn.execute(
                        "SELECT 1 FROM seen_urls WHERE url = ?", (url,)
                    )
                    if cur.fetchone():
                        _bump("already_seen")
                        continue

                    if not is_allowed(url):
                        _bump("blocked_robots")
                        log(f"🤖 Bị robots.txt chặn: {url}")
                        newly_blocked.append(url)
                        continue

                    to_crawl.append(url)
                    url_to_kw[url] = kw

            for url in newly_blocked:
                seen_urls_db.execute(
                    "INSERT OR IGNORE INTO seen_urls (url, crawled_at) VALUES (?, ?)",
                    (url, int(time.time())),
                )

            # ----------------------------------------------------------
            # 4) Crawl song song (rate-limit theo domain trong crawler.py)
            # ----------------------------------------------------------
            crawled_records = list(carry_over_records)  # gộp record chưa commit được từ vòng trước
            if to_crawl:
                log(f"⚙️ Crawl song song {len(to_crawl)} URL (tối đa {CRAWL_MAX_WORKERS} luồng)...")

            for url, result in crawl_many(to_crawl, min_length=MIN_TEXT_LENGTH,
                                           max_workers=CRAWL_MAX_WORKERS):
                seen_urls_db.execute(
                    "INSERT OR IGNORE INTO seen_urls (url, crawled_at) VALUES (?, ?)",
                    (url, int(time.time())),
                )
                if result:
                    result["keyword"] = url_to_kw.get(url, "")
                    result["space_id"] = SPACE_ID
                    crawled_records.append(result)
                    _bump("crawled_ok")
                    log(f"✅ ({result['length']} ký tự) {url}")
                else:
                    _bump("crawled_fail")

            # ----------------------------------------------------------
            # 5) GỘP TẤT CẢ thay đổi của vòng này thành 1 COMMIT DUY NHẤT
            # ----------------------------------------------------------
            cb = CommitBatch()

            if crawled_records:
                batch_filename = make_batch_filename(SPACE_ID)
                cb.add_bytes(records_to_jsonl_bytes(crawled_records), f"raw/{batch_filename}")

            if position_changed:
                cb.add_file(str(POSITION_LOCAL_PATH), "state/keyword_position.json")
                if KEYWORDS_LOCAL_PATH.exists():
                    cb.add_file(str(KEYWORDS_LOCAL_PATH), "keywords.txt")

            cb.add_file(seen_urls_db.checkpoint_and_get_path(), "state/seen_urls.db")

            robots_path = get_cache_local_path()
            if robots_path:
                cb.add_file(robots_path, "state/robots_cache.db")

            if not cb.is_empty():
                commit_msg = (f"vòng crawl: +{len(crawled_records)} record, "
                              f"{len(keywords)} keyword đã dùng")
                ok = cb.flush(commit_msg)
                if ok:
                    _bump("commits_ok")
                    carry_over_records = []  # đã lên repo thành công, xoá buffer
                    if crawled_records:
                        _bump("pushed_batches")
                        log(f"📤 Commit thành công: {len(crawled_records)} record -> raw/")
                    else:
                        log("📤 Commit thành công (chỉ cập nhật state, không có record mới).")
                else:
                    _bump("commits_failed")
                    carry_over_records = crawled_records  # giữ lại, gộp tiếp ở vòng sau
                    log(f"❌ Commit thất bại sau khi retry. {len(crawled_records)} record "
                        f"và các thay đổi state của vòng này vẫn còn trong local_cache "
                        f"(chưa lên repo), sẽ được gộp lại và thử commit tiếp ở vòng crawl kế "
                        f"tiếp cùng dữ liệu mới. URL trong vòng này sẽ không bị crawl lại vì "
                        f"đã ghi nhận trong seen_urls.db local.")

        except Exception as e:
            import traceback
            tb = traceback.format_exc()
            log(f"❌ Lỗi vòng lặp chính: {e}")
            log(f"Traceback:\n{tb}")
            print(tb)
            time.sleep(30)


def _read_position_for_log() -> str:
    try:
        import json
        data = json.loads(POSITION_LOCAL_PATH.read_text(encoding="utf-8"))
        return str(data.get("position", "?"))
    except Exception:
        return "?"


def get_status_text():
    return (
        f"Space ID: {SPACE_ID}\n\n"
        f"Keyword đã search: {stats['searched_kw']}\n"
        f"URL tìm thấy: {stats['found_urls']}\n"
        f"URL đã crawl trước đây (skip): {stats['already_seen']}\n"
        f"URL bị robots.txt chặn: {stats['blocked_robots']}\n"
        f"Crawl thành công: {stats['crawled_ok']}\n"
        f"Crawl thất bại/bỏ qua: {stats['crawled_fail']}\n"
        f"Số batch đã đẩy lên raw/: {stats['pushed_batches']}\n"
        f"Commit thành công: {stats['commits_ok']} | thất bại: {stats['commits_failed']}\n"
        f"Vị trí đọc keyword hiện tại: {_read_position_for_log()}\n"
    )


def get_logs_text():
    return "\n".join(log_lines)


def get_run_state_text():
    return "🟢 Đang chạy" if run_event.is_set() else "🔴 Đã dừng"


def pause_crawler():
    if run_event.is_set():
        run_event.clear()
        log("⏸️ Người dùng bấm Dừng, sẽ dừng ở điểm an toàn tiếp theo...")
    return get_run_state_text(), get_status_text(), get_logs_text()


def resume_crawler():
    if not run_event.is_set():
        run_event.set()
        log("▶️ Người dùng bấm Chạy tiếp.")
    return get_run_state_text(), get_status_text(), get_logs_text()


_worker_thread = threading.Thread(target=crawler_loop, daemon=True)
_worker_thread.start()

with gr.Blocks(title="Space 1 - Crawler") as demo:
    gr.Markdown("# 🕷️ Space 1 — Crawler (chạy nền liên tục)")
    gr.Markdown("Search keyword -> lọc robots.txt/trùng -> crawl song song -> "
                "gộp mọi thay đổi thành 1 commit -> đẩy raw/.")

    run_state_box = gr.Textbox(label="Trạng thái", lines=1, interactive=False)

    with gr.Row():
        pause_btn = gr.Button("⏸️ Dừng", variant="stop")
        resume_btn = gr.Button("▶️ Chạy tiếp", variant="primary")
        refresh_btn = gr.Button("🔄 Refresh")

    status_box = gr.Textbox(label="Thống kê", lines=10, interactive=False)
    logs_box = gr.Textbox(label="Log gần nhất", lines=20, interactive=False)

    def refresh():
        return get_run_state_text(), get_status_text(), get_logs_text()

    pause_btn.click(fn=pause_crawler, outputs=[run_state_box, status_box, logs_box])
    resume_btn.click(fn=resume_crawler, outputs=[run_state_box, status_box, logs_box])
    refresh_btn.click(fn=refresh, outputs=[run_state_box, status_box, logs_box])
    demo.load(fn=refresh, outputs=[run_state_box, status_box, logs_box])

    timer = gr.Timer(5)
    timer.tick(fn=refresh, outputs=[run_state_box, status_box, logs_box])

if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0", server_port=7860)
