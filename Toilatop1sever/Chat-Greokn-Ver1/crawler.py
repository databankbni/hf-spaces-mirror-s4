"""
Bước 3: Cào nội dung từ URL đã qua vòng robots.txt, strip HTML -> text thô.

Bỏ qua: PDF, DOC/DOCX, ảnh, video, và các content-type không phải text/html.

Phần lọc noise (nav/sidebar/quảng cáo) học theo cách crawl4ai làm:
loại tag theo tên (nav/footer/...) VÀ loại thêm theo pattern trong
class/id (sidebar, ads, comment, promo, social-share...) vì nhiều site
nhét menu/quảng cáo vào <div class="..."> chứ không dùng semantic tag.
"""

import re
import json
import time
import random
import urllib.parse
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from bs4.element import Tag

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; MyResearchBot/1.0; "
                  "+personal-project-non-commercial)"
}

# Đuôi file cần bỏ qua (tài liệu, ảnh, media)
SKIP_EXTENSIONS = (
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".bmp",
    ".mp3", ".mp4", ".avi", ".mov", ".wav", ".zip", ".rar", ".exe",
)

# Tag HTML không mang nội dung chính -> loại bỏ trước khi lấy text
NOISE_TAGS = ["script", "style", "nav", "header", "footer", "form",
              "noscript", "iframe", "svg", "button", "aside"]

# Pattern class/id thường gặp ở menu/quảng cáo/bình luận/social share
# (tham khảo từ crawl4ai content_filter_strategy.py)
NEGATIVE_PATTERN = re.compile(
    r"nav|footer|header|sidebar|ads|advert|comment|promo|"
    r"social|share|banner|widget|popup|cookie|breadcrumb",
    re.IGNORECASE,
)


def should_skip_url(url: str) -> bool:
    path = urllib.parse.urlparse(url).path.lower()
    return path.endswith(SKIP_EXTENSIONS)


def remove_noise_by_class_id(soup: BeautifulSoup):
    """Xóa các thẻ mà class/id khớp NEGATIVE_PATTERN (menu, ads, comment...)."""
    for tag in soup.find_all(True):
        # find_all(True) đôi khi lẫn Comment/NavigableString không có .attrs
        # (không phải Tag thật) -> phải check trước khi gọi .get()
        if not isinstance(tag, Tag):
            continue
        try:
            class_list = tag.get("class") or []
            id_str = tag.get("id") or ""
            attrs_text = " ".join([" ".join(class_list), id_str])
        except (AttributeError, TypeError):
            continue
        if attrs_text and NEGATIVE_PATTERN.search(attrs_text):
            tag.decompose()


def extract_text_from_html(html: str) -> tuple[str, str]:
    """Trả về (title, clean_text) từ HTML thô."""
    soup = BeautifulSoup(html, "html.parser")

    for tag in soup(NOISE_TAGS):
        tag.decompose()

    remove_noise_by_class_id(soup)

    title_tag = soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag else ""

    # Ưu tiên lấy nội dung trong <article> hoặc <main> nếu có, fallback body
    main = soup.find("article") or soup.find("main") or soup.body or soup
    text = main.get_text(separator="\n", strip=True)

    # Gộp nhiều dòng trắng liên tiếp
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    clean_text = "\n".join(lines)

    return title, clean_text


def crawl_one(url: str, min_length: int = 200) -> dict | None:
    """Cào 1 URL, trả về dict record hoặc None nếu fail/không đạt yêu cầu."""
    if should_skip_url(url):
        print(f"[skip] Bỏ qua file media/tài liệu: {url}")
        return None

    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"[!] Lỗi crawl {url}: {e}")
        return None

    content_type = resp.headers.get("Content-Type", "")
    if "text/html" not in content_type:
        print(f"[skip] Không phải HTML ({content_type}): {url}")
        return None

    try:
        title, text = extract_text_from_html(resp.text)
    except Exception as e:
        print(f"[!] Lỗi parse HTML {url}: {e}")
        return None

    if len(text) < min_length:
        print(f"[skip] Nội dung quá ngắn ({len(text)} ký tự): {url}")
        return None

    return {
        "url": url,
        "title": title,
        "text": text,
        "length": len(text),
    }


# ----------------------------------------------------------------------
# Crawl song song nhiều URL, nhưng vẫn giới hạn tốc độ theo TỪNG DOMAIN
# ----------------------------------------------------------------------
# Ý tưởng: domain khác nhau crawl đồng thời thoải mái (tăng tốc thật sự),
# nhưng 2 URL CÙNG domain thì vẫn phải cách nhau tối thiểu DOMAIN_DELAY_SEC
# giây -> không bao giờ spam dồn dập vào 1 web, dù tổng luồng chạy nhiều.
import threading
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed

DOMAIN_DELAY_SEC = (1.0, 2.0)  # khoảng nghỉ tối thiểu giữa 2 request cùng domain

_domain_locks: dict[str, threading.Lock] = defaultdict(threading.Lock)
_domain_last_hit: dict[str, float] = {}
_domain_locks_guard = threading.Lock()  # bảo vệ chính 2 dict trên khỏi race condition


def _get_domain_lock(domain: str) -> threading.Lock:
    with _domain_locks_guard:
        return _domain_locks[domain]


def _throttled_crawl_one(url: str, min_length: int) -> dict | None:
    """Wrapper quanh crawl_one(): đảm bảo mỗi domain chỉ có 1 request tại
    1 thời điểm, và luôn nghỉ đủ lâu trước khi request tiếp theo cùng domain."""
    domain = urllib.parse.urlparse(url).netloc
    lock = _get_domain_lock(domain)

    with lock:  # domain này đang có request khác chạy thì chờ ở đây
        with _domain_locks_guard:
            last_hit = _domain_last_hit.get(domain, 0)
        wait = random.uniform(*DOMAIN_DELAY_SEC) - (time.time() - last_hit)
        if wait > 0:
            time.sleep(wait)

        result = crawl_one(url, min_length=min_length)

        with _domain_locks_guard:
            _domain_last_hit[domain] = time.time()

    return result


def crawl_many(urls: list[str], min_length: int = 200, max_workers: int = 8):
    """
    Crawl nhiều URL song song (nhiều domain khác nhau chạy cùng lúc), nhưng
    vẫn tôn trọng delay tối thiểu giữa 2 request CÙNG domain (an toàn, không
    spam 1 web dù tổng tốc độ nhanh hơn nhiều so với crawl tuần tự).

    Trả về generator (url, result) theo thứ tự HOÀN THÀNH (không phải thứ
    tự input) -> caller có thể xử lý/ghi buffer ngay khi có kết quả, không
    cần đợi toàn bộ batch xong.
    """
    if not urls:
        return

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_url = {
            executor.submit(_throttled_crawl_one, url, min_length): url
            for url in urls
        }
        for future in as_completed(future_to_url):
            url = future_to_url[future]
            try:
                result = future.result()
            except Exception as e:
                print(f"[!] Lỗi không lường trước khi crawl {url}: {e}")
                result = None
            yield url, result
