"""Collecte des fiches démarches du portail officiel service-public.gouv.tg.

Énumère les catégories depuis la page d'accueil, puis chaque fiche service,
et écrit data/guides/guides.jsonl (un enregistrement par démarche, schéma
identique aux articles de loi pour l'indexation hybride).

Usage : python -m pipeline.guides_scraper
Résumable : les fiches déjà présentes (même id) sont conservées et sautées.
"""

from __future__ import annotations

import json
import re
import time
import urllib.request
from datetime import date

from bs4 import BeautifulSoup

from .config import DATA_DIR

BASE = "https://service-public.gouv.tg"
OUT = DATA_DIR / "guides" / "guides.jsonl"
UA = {"User-Agent": "Mozilla/5.0 (SEGNAGNA corpus builder; contact: projet citoyen)"}


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=45) as r:
        return r.read().decode("utf-8", "replace")


def service_links() -> dict[str, str]:
    """{url_fiche: catégorie} pour toutes les fiches du portail."""
    home = fetch(BASE)
    cats = sorted(set(re.findall(r'href="(/category/[^"]+)"', home)))
    links: dict[str, str] = {}
    for cat in cats:
        cat_name = cat.split("/")[2]
        try:
            page = fetch(BASE + cat)
        except Exception:
            continue
        for href in set(re.findall(r'href="(/service/[^"]+)"', page)):
            links[BASE + href] = cat_name
        time.sleep(0.3)
    return links


def page_to_text(html: str) -> tuple[str, str]:
    """(titre, texte propre) d'une fiche service."""
    # Le <h1> est la bannière du site : le titre fiable est dans og:title.
    m = re.search(r'property="og:title" content="([^"]+)"', html)
    title = __import__("html").unescape(m.group(1).strip()) if m else ""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()
    main = soup.find("main") or soup.body or soup
    text = main.get_text("\n", strip=True)
    # compactage : lignes vides multiples, miettes de navigation
    lines = [l for l in (l.strip() for l in text.splitlines()) if len(l) > 1]
    return title, "\n".join(lines)


def run() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    existing: dict[str, dict] = {}
    if OUT.exists():
        for line in OUT.open(encoding="utf-8"):
            rec = json.loads(line)
            existing[rec["id"]] = rec

    links = service_links()
    print(f"{len(links)} fiches recensées sur le portail")
    today = date.today().strftime("%d/%m/%Y")
    done = skipped = failed = 0
    for url, cat in sorted(links.items()):
        sid = url.split("/service/")[1].split("/")[0]
        rid = f"guide:{sid}"
        if rid in existing:
            skipped += 1
            continue
        try:
            title, text = page_to_text(fetch(url))
            if not title or len(text) < 200:
                raise ValueError("page vide")
            existing[rid] = {
                "id": rid,
                "code": "guides_pratiques",
                "code_title": "Guide pratique des démarches",
                "law_ref": f"Fiche officielle service-public.gouv.tg ({cat}), consultée le {today}",
                "article": title,
                "hierarchy": {"categorie": cat},
                "text": text[:6000],
                "citation": f"Guide pratique : {title}",
                "source_url": url,
            }
            done += 1
            print(f"[OK {done}] {title[:70]}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"[FAIL] {url[:80]}: {exc}")
        time.sleep(0.4)

    with OUT.open("w", encoding="utf-8") as f:
        for rec in existing.values():
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"\n{len(existing)} guides dans {OUT} ({done} nouveaux, {skipped} déjà là, {failed} échecs)")


if __name__ == "__main__":
    run()
