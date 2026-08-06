"""
Search keyword bằng ddgs (tên mới của duckduckgo-search, xem
https://pypi.org/project/ddgs/). Package cũ `duckduckgo_search` giờ chỉ là
một lớp tương thích ngược đã bị coi là lỗi thời, dễ trả về kết quả rỗng
hoặc kém ổn định -> đây là nguyên nhân chính khiến bot ra 0 URL liên tục.
"""
import json, time, random
from pathlib import Path

try:
    from ddgs import DDGS
except ImportError:
    # fallback nếu môi trường chưa kịp cài lại requirements.txt
    from duckduckgo_search import DDGS


def _try_search(keyword: str, region: str, max_results: int, backend: str):
    """Thử 1 lần search với 1 region/backend cụ thể. Ném lỗi ra ngoài nếu fail."""
    urls = []
    with DDGS() as ddgs:
        for r in ddgs.text(keyword, region=region, max_results=max_results, backend=backend):
            href = r.get("href") or r.get("url")
            if href and href not in urls:
                urls.append(href)
            if len(urls) >= max_results:
                break
    return urls


def search_one_keyword(keyword: str, max_results: int = 10, lang: str = "vn-vi"):
    """
    Search 1 keyword, có retry + fallback để tránh bị 0 URL âm thầm:
      1) thử region tiếng Việt (vn-vi) với backend html trước (ổn định hơn auto/lite
         khi chạy liên tục nhiều request, ít bị DDG chặn/rate-limit hơn)
      2) nếu vẫn 0 URL hoặc lỗi -> retry 1 lần sau khi nghỉ
      3) nếu vẫn 0 -> fallback sang region toàn cầu wt-wt (nhiều trang index tốt
         hơn, kể cả cho query tiếng Việt)
    """
    attempts = [
        (lang, "html"),
        (lang, "html"),   # retry cùng cấu hình 1 lần (DDG hay bị lỗi tạm thời/429)
        ("wt-wt", "html"),  # fallback region toàn cầu
    ]

    last_error = None
    for i, (region, backend) in enumerate(attempts):
        try:
            urls = _try_search(keyword, region, max_results, backend)
            if urls:
                return urls
            print(f"[!] '{keyword}' region={region} backend={backend} -> 0 URL, thử tiếp...")
        except Exception as e:
            last_error = e
            print(f"[!] Lỗi search '{keyword}' (region={region}, backend={backend}): {e}")

        if i < len(attempts) - 1:
            time.sleep(random.uniform(2.0, 4.0))

    if last_error:
        print(f"[!!!] '{keyword}' fail hoàn toàn sau {len(attempts)} lần thử. Lỗi cuối: {last_error}")
    return []


def search_keywords(keywords: list[str], max_results_per_kw: int = 10, out_path: str = "urls.jsonl", delay_range=(1.5, 3.5)):
    out_path = Path(out_path)
    seen = set()
    count = 0
    with out_path.open("a", encoding="utf-8") as f:
        for kw in keywords:
            urls = search_one_keyword(kw, max_results_per_kw)
            for u in urls:
                if u in seen:
                    continue
                seen.add(u)
                f.write(json.dumps({"keyword": kw, "url": u}, ensure_ascii=False) + "\n")
                count += 1
            print(f"[+] '{kw}': {len(urls)} URL")
            time.sleep(random.uniform(*delay_range))
    print(f"✅ Tổng cộng lưu {count} URL vào {out_path}")
    return count


if __name__ == "__main__":
    search_keywords(["ẩm thực Việt Nam", "du lịch Đà Lạt"], 5)
