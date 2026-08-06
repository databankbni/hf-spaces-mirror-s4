import argparse
import csv
import hashlib
import json
import logging
import mimetypes
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


BASE_URL = "https://www.herbalreality.com"
DEFAULT_OUTPUT_DIR = Path("data/herbal_reality")
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36 GreenCureDatasetBot/1.0"
)

SKIP_LINK_PREFIXES = (
    "mailto:",
    "tel:",
    "#",
    "javascript:",
)

NOISE_HEADINGS = {
    "sign up to our newsletter",
    "mission statement",
    "about herbal reality",
    "follow us",
    "we are fundraising to continue our work!",
}

logger = logging.getLogger("herbal_reality_scraper")


@dataclass
class ScrapedPage:
    page_type: str
    title: str
    url: str
    slug: str
    summary: str = ""
    botanical_name: str = ""
    family: str = ""
    last_reviewed: str = ""
    sections: Dict[str, str] = field(default_factory=dict)
    images: List[Dict[str, str]] = field(default_factory=list)
    related_herbs: List[str] = field(default_factory=list)
    related_conditions: List[str] = field(default_factory=list)
    source: str = "Herbal Reality"

    def to_row(self) -> Dict[str, str]:
        return {
            "page_type": self.page_type,
            "title": self.title,
            "botanical_name": self.botanical_name,
            "family": self.family,
            "url": self.url,
            "slug": self.slug,
            "summary": self.summary,
            "last_reviewed": self.last_reviewed,
            "sections_json": json.dumps(self.sections, ensure_ascii=False),
            "images_json": json.dumps(self.images, ensure_ascii=False),
            "related_herbs": "; ".join(self.related_herbs),
            "related_conditions": "; ".join(self.related_conditions),
            "source": self.source,
        }


def slugify(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    return value.strip("-") or hashlib.sha1(value.encode("utf-8")).hexdigest()[:12]


def clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def normalise_url(url: str, base_url: str = BASE_URL) -> str:
    absolute = urljoin(base_url, url)
    parsed = urlparse(absolute)
    return parsed._replace(fragment="", query="").geturl().rstrip("/") + "/"


def same_domain(url: str, base_url: str = BASE_URL) -> bool:
    return urlparse(url).netloc == urlparse(base_url).netloc


def build_driver(headless: bool, page_load_timeout: int) -> webdriver.Chrome:
    options = Options()
    if headless:
        options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--no-sandbox")
    options.add_argument("--window-size=1440,1200")
    options.add_argument(f"--user-agent={USER_AGENT}")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)

    driver = webdriver.Chrome(service=Service(), options=options)
    driver.set_page_load_timeout(page_load_timeout)
    return driver


def get_page(driver: webdriver.Chrome, url: str, wait_seconds: int) -> BeautifulSoup:
    logger.info("Opening %s", url)
    try:
        driver.get(url)
    except TimeoutException:
        logger.warning("Page load timed out; continuing with current DOM: %s", url)

    close_cookie_banner(driver)
    WebDriverWait(driver, wait_seconds).until(
        EC.presence_of_element_located((By.TAG_NAME, "body"))
    )
    return BeautifulSoup(driver.page_source, "html.parser")


def close_cookie_banner(driver: webdriver.Chrome) -> None:
    for label in ("Accept all", "Confirm choice"):
        try:
            button = WebDriverWait(driver, 2).until(
                EC.element_to_be_clickable(
                    (By.XPATH, f"//button[contains(normalize-space(), '{label}')]")
                )
            )
            button.click()
            return
        except Exception:
            continue


def collect_links(soup: BeautifulSoup, prefixes: Sequence[str]) -> List[str]:
    links = []
    for anchor in soup.select("a[href]"):
        href = anchor.get("href", "").strip()
        if not href or href.startswith(SKIP_LINK_PREFIXES):
            continue
        url = normalise_url(href)
        if not same_domain(url):
            continue
        path = urlparse(url).path
        if any(path.startswith(prefix) for prefix in prefixes):
            links.append(url)
    return sorted(set(links))


def discover_herb_links(driver: webdriver.Chrome, base_url: str, wait_seconds: int) -> List[str]:
    soup = get_page(driver, normalise_url("/herbs/", base_url), wait_seconds)
    links = collect_links(soup, ("/herb/",))
    logger.info("Discovered %s herb pages", len(links))
    return links


def discover_condition_links(driver: webdriver.Chrome, base_url: str, wait_seconds: int) -> List[str]:
    start_urls = [
        normalise_url("/conditions/", base_url),
        normalise_url("/", base_url),
    ]
    condition_links = set()
    category_links = set()

    for url in start_urls:
        soup = get_page(driver, url, wait_seconds)
        condition_links.update(collect_links(soup, ("/condition/",)))
        category_links.update(collect_links(soup, ("/conditions/",)))

    for url in sorted(category_links):
        if url.rstrip("/") == normalise_url("/conditions/", base_url).rstrip("/"):
            continue
        soup = get_page(driver, url, wait_seconds)
        condition_links.update(collect_links(soup, ("/condition/",)))

    logger.info("Discovered %s condition pages", len(condition_links))
    return sorted(condition_links)


def main_content(soup: BeautifulSoup) -> BeautifulSoup:
    for selector in ("main", "article", ".entry-content", ".content"):
        found = soup.select_one(selector)
        if found:
            return found
    return soup.body or soup


def extract_title(soup: BeautifulSoup, content: BeautifulSoup) -> str:
    heading = content.find("h1") or soup.find("h1")
    if heading:
        return clean_text(heading.get_text(" "))
    if soup.title:
        return clean_text(soup.title.get_text(" ").split("|")[0])
    return "Untitled"


def extract_summary(content: BeautifulSoup, title: str) -> str:
    for paragraph in content.find_all(["p", "div"], recursive=True):
        text = clean_text(paragraph.get_text(" "))
        if text and len(text) > 40 and text.lower() != title.lower():
            return text
    return ""


def extract_last_reviewed(content: BeautifulSoup) -> str:
    text = clean_text(content.get_text(" "))
    match = re.search(r"Last reviewed\s+([0-9]{1,2}/[0-9]{1,2}/[0-9]{4})", text)
    return match.group(1) if match else ""


def extract_herb_identity(content: BeautifulSoup, title: str) -> Dict[str, str]:
    h1 = content.find("h1")
    lines = [
        clean_text(node.get_text(" "))
        for node in content.find_all(["p", "div", "span"], recursive=True)
        if clean_text(node.get_text(" "))
    ]
    result = {"botanical_name": "", "family": ""}
    if not h1:
        return result

    botanical_pattern = re.compile(
        r"\b[A-Z][a-z-]+\s+[a-z-]+(?:\s+(?:[A-Z][a-z.]*|DC\.|L\.|Mill\.|Willd\.))*\b"
    )
    after_h1 = []
    for sibling in h1.find_all_next(["p", "div", "span"], limit=10):
        text = clean_text(sibling.get_text(" "))
        if text and text not in after_h1:
            after_h1.append(text)

    candidates = after_h1 or lines
    for text in candidates:
        if text.lower() in {title.lower(), "herb overview"}:
            continue
        if not result["botanical_name"]:
            match = botanical_pattern.search(text)
            if match:
                result["botanical_name"] = match.group(0).strip()
                continue
        if (
            result["botanical_name"]
            and not result["family"]
            and len(text.split()) <= 4
            and text.lower() != result["botanical_name"].lower()
            and not botanical_pattern.search(text)
        ):
            result["family"] = text
            continue
    return result


def extract_sections(content: BeautifulSoup) -> Dict[str, str]:
    sections: Dict[str, List[str]] = {}
    current = "overview"

    for node in content.find_all(["h2", "h3", "h4", "p", "li"]):
        text = clean_text(node.get_text(" "))
        if not text:
            continue
        name = node.name.lower()
        if name in {"h2", "h3", "h4"}:
            heading = text.strip("# ").lower()
            if heading in NOISE_HEADINGS:
                current = "__skip__"
            else:
                current = clean_text(text)
                sections.setdefault(current, [])
            continue
        if current == "__skip__":
            continue
        sections.setdefault(current, []).append(text)

    return {
        heading: "\n".join(dict.fromkeys(parts))
        for heading, parts in sections.items()
        if parts and heading.lower() not in NOISE_HEADINGS
    }


def extract_related_links(content: BeautifulSoup, prefix: str) -> List[str]:
    related = []
    for anchor in content.select("a[href]"):
        href = normalise_url(anchor.get("href", ""))
        text = clean_text(anchor.get_text(" "))
        if text and urlparse(href).path.startswith(prefix):
            related.append(text)
    return sorted(set(related))


def image_candidates(
    soup: BeautifulSoup,
    base_url: str,
    title: str,
    page_type: str,
    max_images: int,
) -> List[Dict[str, str]]:
    images = []
    seen = set()
    title_words = {word.lower() for word in re.findall(r"[a-zA-Z]{4,}", title)}
    for img in soup.select("main img, article img, .entry-content img, img"):
        src = (
            img.get("src")
            or img.get("data-src")
            or img.get("data-lazy-src")
            or img.get("data-original")
        )
        srcset = img.get("srcset") or img.get("data-srcset")
        if srcset:
            src = srcset.split(",")[-1].strip().split(" ")[0]
        if not src:
            continue
        url = urljoin(base_url, src)
        parsed = urlparse(url)
        if parsed.scheme == "data" or url in seen:
            continue
        lower_url = url.lower()
        if any(piece in lower_url for piece in ("icon", "logo", "avatar", "author", "newsletter")):
            continue
        seen.add(url)
        alt = clean_text(img.get("alt", ""))
        alt_words = {word.lower() for word in re.findall(r"[a-zA-Z]{4,}", alt)}
        url_words = {word.lower() for word in re.findall(r"[a-zA-Z]{4,}", parsed.path)}
        is_relevant = bool(title_words & alt_words) or bool(title_words & url_words)
        if page_type == "condition" and not images:
            is_relevant = True
        if is_relevant:
            images.append({"url": url, "alt": alt})
        if len(images) >= max_images:
            break
    return images


def download_image(url: str, output_dir: Path, stem: str, index: int) -> Optional[str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    request = Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urlopen(request, timeout=30) as response:
            content_type = response.headers.get("Content-Type", "").split(";")[0]
            ext = mimetypes.guess_extension(content_type) or Path(urlparse(url).path).suffix
            if ext.lower() not in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
                ext = ".jpg"
            filename = f"{stem}-{index:02d}{ext}"
            path = output_dir / filename
            path.write_bytes(response.read())
            return str(path)
    except Exception as exc:
        logger.warning("Failed to download image %s: %s", url, exc)
        return None


def scrape_detail_page(
    driver: webdriver.Chrome,
    url: str,
    page_type: str,
    output_dir: Path,
    wait_seconds: int,
    download_images: bool,
    max_images: int,
) -> ScrapedPage:
    soup = get_page(driver, url, wait_seconds)
    content = main_content(soup)
    title = extract_title(soup, content)
    slug = slugify(Path(urlparse(url).path.rstrip("/")).name or title)
    sections = extract_sections(content)
    identity = extract_herb_identity(content, title) if page_type == "herb" else {}

    images = []
    for index, image in enumerate(
        image_candidates(content, BASE_URL, title, page_type, max_images),
        start=1,
    ):
        record = dict(image)
        if download_images:
            local_path = download_image(
                image["url"],
                output_dir / "images" / page_type,
                slug,
                index,
            )
            if local_path:
                record["local_path"] = local_path
        images.append(record)

    return ScrapedPage(
        page_type=page_type,
        title=title,
        url=url,
        slug=slug,
        summary=extract_summary(content, title),
        botanical_name=identity.get("botanical_name", ""),
        family=identity.get("family", ""),
        last_reviewed=extract_last_reviewed(content),
        sections=sections,
        images=images,
        related_herbs=extract_related_links(content, "/herb/"),
        related_conditions=extract_related_links(content, "/condition/"),
    )


def write_jsonl(path: Path, pages: Iterable[ScrapedPage]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for page in pages:
            handle.write(json.dumps(page.__dict__, ensure_ascii=False) + "\n")


def write_csv(path: Path, pages: Sequence[ScrapedPage]) -> None:
    fieldnames = list(ScrapedPage(page_type="", title="", url="", slug="").to_row().keys())
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for page in pages:
            writer.writerow(page.to_row())


def write_rag_documents(path: Path, pages: Sequence[ScrapedPage]) -> None:
    path.mkdir(parents=True, exist_ok=True)
    for page in pages:
        lines = [
            f"Title: {page.title}",
            f"Type: {page.page_type}",
            f"URL: {page.url}",
        ]
        if page.botanical_name:
            lines.append(f"Botanical name: {page.botanical_name}")
        if page.family:
            lines.append(f"Family: {page.family}")
        if page.summary:
            lines.append(f"Summary: {page.summary}")
        for heading, text in page.sections.items():
            lines.extend(["", f"## {heading}", text])
        (path / f"{page.page_type}-{page.slug}.txt").write_text(
            "\n".join(lines).strip() + "\n",
            encoding="utf-8",
        )


def scrape_collection(
    driver: webdriver.Chrome,
    links: Sequence[str],
    page_type: str,
    output_dir: Path,
    wait_seconds: int,
    delay: float,
    limit: Optional[int],
    download_images: bool,
    max_images: int,
) -> List[ScrapedPage]:
    pages = []
    selected_links = list(links[:limit] if limit else links)
    for position, url in enumerate(selected_links, start=1):
        logger.info("Scraping %s %s/%s: %s", page_type, position, len(selected_links), url)
        try:
            pages.append(
                scrape_detail_page(
                    driver=driver,
                    url=url,
                    page_type=page_type,
                    output_dir=output_dir,
                    wait_seconds=wait_seconds,
                    download_images=download_images,
                    max_images=max_images,
                )
            )
        except WebDriverException as exc:
            logger.exception("Selenium failed on %s: %s", url, exc)
        except Exception as exc:
            logger.exception("Failed to scrape %s: %s", url, exc)
        time.sleep(delay)
    return pages


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Scrape Herbal Reality herbs and conditions into RAG-ready datasets."
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--base-url", default=BASE_URL)
    parser.add_argument("--delay", type=float, default=1.0)
    parser.add_argument("--wait-seconds", type=int, default=15)
    parser.add_argument("--page-load-timeout", type=int, default=45)
    parser.add_argument("--limit", type=int, default=None, help="Scrape only N herbs and N conditions.")
    parser.add_argument("--max-images", type=int, default=5, help="Maximum images to save per page.")
    parser.add_argument("--skip-images", action="store_true", help="Do not download images.")
    parser.add_argument("--no-headless", action="store_true", help="Show Chrome while scraping.")
    parser.add_argument(
        "--only",
        choices=("all", "herbs", "conditions"),
        default="all",
        help="Choose which dataset to scrape.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args.output_dir.mkdir(parents=True, exist_ok=True)

    driver = build_driver(
        headless=not args.no_headless,
        page_load_timeout=args.page_load_timeout,
    )

    try:
        all_pages: List[ScrapedPage] = []
        manifest = {
            "source": "Herbal Reality",
            "base_url": args.base_url,
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "collections": {},
        }

        if args.only in {"all", "herbs"}:
            herb_links = discover_herb_links(driver, args.base_url, args.wait_seconds)
            herbs = scrape_collection(
                driver=driver,
                links=herb_links,
                page_type="herb",
                output_dir=args.output_dir,
                wait_seconds=args.wait_seconds,
                delay=args.delay,
                limit=args.limit,
                download_images=not args.skip_images,
                max_images=args.max_images,
            )
            write_jsonl(args.output_dir / "herbs.jsonl", herbs)
            write_csv(args.output_dir / "herbs.csv", herbs)
            all_pages.extend(herbs)
            manifest["collections"]["herbs"] = {"discovered": len(herb_links), "scraped": len(herbs)}

        if args.only in {"all", "conditions"}:
            condition_links = discover_condition_links(driver, args.base_url, args.wait_seconds)
            conditions = scrape_collection(
                driver=driver,
                links=condition_links,
                page_type="condition",
                output_dir=args.output_dir,
                wait_seconds=args.wait_seconds,
                delay=args.delay,
                limit=args.limit,
                download_images=not args.skip_images,
                max_images=args.max_images,
            )
            write_jsonl(args.output_dir / "conditions.jsonl", conditions)
            write_csv(args.output_dir / "conditions.csv", conditions)
            all_pages.extend(conditions)
            manifest["collections"]["conditions"] = {
                "discovered": len(condition_links),
                "scraped": len(conditions),
            }

        write_jsonl(args.output_dir / "all_pages.jsonl", all_pages)
        write_csv(args.output_dir / "all_pages.csv", all_pages)
        write_rag_documents(args.output_dir / "rag_documents", all_pages)
        (args.output_dir / "manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        logger.info("Done. Dataset saved in %s", args.output_dir)
    finally:
        driver.quit()


if __name__ == "__main__":
    main()
