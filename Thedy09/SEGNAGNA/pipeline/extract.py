"""Extraction du texte des PDFs sources vers data/processed/{slug}.txt.

Utilise `pdftotext` (poppler) : son mode par défaut reconstruit l'ordre de
lecture, ce qui gère correctement les Journaux officiels en deux colonnes.
"""

from __future__ import annotations

import re
import subprocess
import sys

from .config import AMENDMENT_SOURCES, PROCESSED_DIR, SOURCES, Source

# Lignes de bruit récurrentes (en-têtes/pieds de page des JO et de droit-afrique)
_NOISE_PATTERNS = [
    re.compile(r"^\s*JOURNAL OFFICIEL DE LA REPUBLIQUE TOGOLAISE\s*$", re.I),
    re.compile(r"^\s*www\.droit.afrique\.com\s*$", re.I),
    re.compile(r"^\s*Togo\s*$"),
    re.compile(r"^\s*\d+\s*$"),                      # numéros de page isolés
    re.compile(r"^\s*\d{1,2}\s+\w+\s+\d{4}\s*$"),    # dates d'édition isolées
    re.compile(r"^\s*NUMERO SPECIAL\s*$", re.I),
    re.compile(r"^\s*\d+e?\s*Ann[ée]e\s+N[°o].*$", re.I),
    re.compile(r"^\s*Code .{3,60} \d+/\d+\s*$"),     # pied de page droit-afrique "Code x 12/99"
]


def pdf_to_text(source: Source) -> str:
    """Extrait le texte brut d'un PDF via pdftotext (stdout).

    Les sources .txt (sorties OCR de pipeline.ocr) sont lues telles quelles.
    """
    if not source.path.exists():
        raise FileNotFoundError(f"PDF introuvable : {source.path}")
    if source.path.suffix == ".txt":
        return source.path.read_text(encoding="utf-8").replace("\f", "\n")
    cmd = ["pdftotext", "-enc", "UTF-8"]
    if source.first_page:
        cmd += ["-f", str(source.first_page)]
    if source.last_page:
        cmd += ["-l", str(source.last_page)]
    result = subprocess.run(
        cmd + [str(source.path), "-"],
        capture_output=True,
        check=True,
    )
    return result.stdout.decode("utf-8", errors="replace")


def clean_text(text: str) -> str:
    """Supprime en-têtes/pieds de page et normalise les espaces."""
    lines = []
    for line in text.splitlines():
        if any(p.match(line) for p in _NOISE_PATTERNS):
            continue
        # Césures de fin de ligne : "consti-\ntution" -> "constitution"
        lines.append(line.rstrip())
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"(\w)-\n(\w)", r"\1\2", cleaned)        # césures
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)              # lignes vides en excès
    cleaned = cleaned.replace("\u00ad", "")                   # soft hyphens
    return cleaned.strip()


def article_count(text: str) -> int:
    """Compte approximatif de têtes d'articles, pour contrôle qualité."""
    pattern = re.compile(
        r"^\s*(Art(?:icle)?\.?\s+(?:premier|1er|\d+)|Article premier)", re.I | re.M
    )
    return len(pattern.findall(text))


def run() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    failures: list[str] = []
    for source in SOURCES + AMENDMENT_SOURCES:
        try:
            raw = pdf_to_text(source)
            cleaned = clean_text(raw)
            if source.start_marker:
                pos = cleaned.find(source.start_marker)
                if pos >= 0:
                    cleaned = cleaned[pos + len(source.start_marker):]
            out = PROCESSED_DIR / f"{source.slug}.txt"
            out.write_text(cleaned, encoding="utf-8")
            n_chars = len(cleaned)
            n_art = article_count(cleaned)
            print(f"[OK]   {source.slug:<28} {n_chars:>9,} caractères | ~{n_art:>4} articles")
            if n_chars < 5_000:
                failures.append(f"{source.slug}: texte suspectement court ({n_chars} caractères)")
        except Exception as exc:  # noqa: BLE001 - on veut un rapport complet
            failures.append(f"{source.slug}: {exc}")
            print(f"[FAIL] {source.slug}: {exc}", file=sys.stderr)

    if failures:
        print("\nProblèmes détectés :", file=sys.stderr)
        for f in failures:
            print(f"  - {f}", file=sys.stderr)
        sys.exit(1)
    print("\nExtraction terminée sans erreur.")


if __name__ == "__main__":
    run()
