"""Découpage des textes extraits en articles avec métadonnées hiérarchiques.

Deux conventions typographiques coexistent dans le corpus :
- droit-afrique : « Art.12.- texte... », hiérarchie « Titre 1 - ... »
- Journal officiel / Assemblée nationale : « Art. 12 : texte... »,
  « Article premier : ... », hiérarchie « TITRE I ... »

Sortie : data/final_dataset/articles.jsonl, un enregistrement par article.
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from dataclasses import dataclass, field

from .config import AMENDMENT_SOURCES, FINAL_DIR, PROCESSED_DIR, SOURCES, Source

# Tirets unicode (U+2010..U+2015) -> tiret ASCII
_DASHES_RE = re.compile(r"[\u2010-\u2015\u2212]")

# Entrée de table des matières : ligne finissant par des pointillés + n° de page
_TOC_LINE_RE = re.compile(r"\.{4,}\s*\d*\s*$")

# Têtes de hiérarchie (les deux conventions)
_HIERARCHY_RE = re.compile(
    r"^\s*(?P<level>LIVRE|TITRE|SOUS-TITRE|CHAPITRE|SECTION|PARAGRAPHE)\s*"
    r"(?P<num>[IVXLCD]+|\d+|PRELIMINAIRE|PREMIER|UNIQUE)?\s*[:\-]?\s*(?P<label>.*)$",
    re.IGNORECASE,
)

# Tête d'article, après normalisation des tirets. Tolère les variantes OCR :
#   « Art.12.- », « Art. 12 : », « .Art. 2 : », « Art: 24 : », « Art. 44·: »,
#   « Article premier : », « 4Art. 43 : » (numéro de page collé, PDF OTR)
_ARTICLE_RE = re.compile(
    r"^\s*(?:\d{1,3})?\s*[.,;·]?\s*Art(?:icle)?s?\s*[.:,]?\s*"
    r"(?P<num>premier|1er|\d+(?:\s*(?:bis|ter|quater|quinquies))?)\s*"
    r"(?:nouveau)?\s*"
    r"·?\s*[:.\-]\s*(?P<rest>.*)$",
    re.IGNORECASE,
)

# Au-delà de cette borne, un numéro d'article est un artefact d'OCR
_MAX_PLAUSIBLE_NUM = 1300

# Fin du dispositif : formule de promulgation
_END_RE = re.compile(r"^\s*Fait à Lomé", re.IGNORECASE)

_LEVEL_KEYS = {
    "livre": "livre",
    "titre": "titre",
    "sous-titre": "sous_titre",
    "chapitre": "chapitre",
    "section": "section",
    "paragraphe": "paragraphe",
}
# Ordre hiérarchique : entrer dans un niveau réinitialise les niveaux inférieurs
_LEVEL_ORDER = ["livre", "titre", "sous_titre", "chapitre", "section", "paragraphe"]


@dataclass
class Article:
    code: str
    code_title: str
    law_ref: str
    num: str
    text: str
    hierarchy: dict[str, str] = field(default_factory=dict)

    @property
    def article_id(self) -> str:
        return f"{self.code}:art_{self.num.replace(' ', '_')}"

    def to_record(self) -> dict:
        return {
            "id": self.article_id,
            "code": self.code,
            "code_title": self.code_title,
            "law_ref": self.law_ref,
            "article": self.num,
            "hierarchy": {k: v for k, v in self.hierarchy.items() if v},
            "text": self.text.strip(),
            "citation": f"Article {self.num}, {self.code_title}",
        }


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    return _DASHES_RE.sub("-", text)


def _normalize_num(raw: str) -> str:
    raw = raw.strip().lower()
    if raw in ("premier", "1er"):
        return "1"
    return re.sub(r"\s+", " ", raw)


def parse_source(source: Source) -> list[Article]:
    """Découpe le texte extrait d'une source en articles."""
    path = PROCESSED_DIR / f"{source.slug}.txt"
    text = _normalize(path.read_text(encoding="utf-8"))

    hierarchy: dict[str, str] = {}
    articles: list[Article] = []
    current: Article | None = None
    buffer: list[str] = []
    ended = False

    def flush() -> None:
        nonlocal current
        if current is not None:
            current.text = "\n".join(buffer).strip()
            articles.append(current)
            current = None
        buffer.clear()

    for line in text.splitlines():
        if _TOC_LINE_RE.search(line):
            continue
        if _END_RE.match(line):
            flush()
            ended = True
            continue
        if ended:
            # Un nouvel article après « Fait à Lomé » = loi suivante dans le même JO
            if _ARTICLE_RE.match(line):
                ended = False
            else:
                continue

        m_art = _ARTICLE_RE.match(line)
        if m_art:
            flush()
            current = Article(
                code=source.slug,
                code_title=source.title,
                law_ref=source.law_ref,
                num=_normalize_num(m_art.group("num")),
                text="",
                hierarchy=dict(hierarchy),
            )
            rest = m_art.group("rest").strip()
            if rest:
                buffer.append(rest)
            continue

        m_h = _HIERARCHY_RE.match(line)
        if m_h and len(line) < 120 and m_h.group("num"):
            # Tête de hiérarchie autonome (entre articles ou en début de section) :
            # clôt l'article en cours et met à jour le contexte courant.
            level = _LEVEL_KEYS[m_h.group("level").lower()]
            label = " ".join(p for p in (m_h.group("num"), m_h.group("label")) if p).strip()
            flush()
            hierarchy[level] = f"{m_h.group('level').title()} {label}".strip()
            for lower in _LEVEL_ORDER[_LEVEL_ORDER.index(level) + 1:]:
                hierarchy.pop(lower, None)
            continue

        if current is not None:
            buffer.append(line)

    flush()
    return _deduplicate(articles)


def _deduplicate(articles: list[Article]) -> list[Article]:
    """Garde la version la plus longue par numéro (élimine les restes de sommaire)."""
    best: dict[str, Article] = {}
    for art in articles:
        if len(art.text) < 25:
            continue
        m = re.match(r"(\d+)", art.num)
        if m and int(m.group(1)) > _MAX_PLAUSIBLE_NUM:
            continue
        kept = best.get(art.num)
        if kept is None or len(art.text) > len(kept.text):
            best[art.num] = art

    def sort_key(a: Article) -> tuple[int, str]:
        m = re.match(r"(\d+)", a.num)
        return (int(m.group(1)) if m else 0, a.num)

    return sorted(best.values(), key=sort_key)


def quality_report(source: Source, articles: list[Article]) -> str:
    nums = []
    for a in articles:
        m = re.match(r"(\d+)$", a.num)
        if m:
            nums.append(int(m.group(1)))
    gaps: list[int] = []
    if nums:
        expected = set(range(1, max(nums) + 1))
        gaps = sorted(expected - set(nums))
    gap_info = f", manquants: {gaps[:10]}{'...' if len(gaps) > 10 else ''}" if gaps else ""
    max_info = f", max n°{max(nums)}" if nums else ""
    return f"{len(articles):>5} articles{max_info}{gap_info}"


def run() -> None:
    FINAL_DIR.mkdir(parents=True, exist_ok=True)
    out_path = FINAL_DIR / "articles.jsonl"
    total = 0
    with out_path.open("w", encoding="utf-8") as f:
        for source in SOURCES + AMENDMENT_SOURCES:
            articles = parse_source(source)
            for art in articles:
                f.write(json.dumps(art.to_record(), ensure_ascii=False) + "\n")
            total += len(articles)
            print(f"{source.slug:<28} {quality_report(source, articles)}")
    print(f"\n{total} articles écrits dans {out_path}")
    if total < 3000:
        print("ATTENTION : total inférieur à l'attendu (~4000+)", file=sys.stderr)


if __name__ == "__main__":
    run()
