"""OCR local des PDFs scannés du corpus (Tesseract 5, langue française).

Gratuit, hors quota Gemini, résumable : un PDF déjà océrisé (fichier .txt
présent et non vide dans data/ocr_texts/) est sauté. Conçu pour tourner des
heures en arrière-plan sur les 600+ scans du corpus.

Usage :
    python -m pipeline.ocr                    # tout le backlog (audit CSV)
    python -m pipeline.ocr motif1 motif2 ...  # seulement les chemins contenant un motif
    OCR_DPI=300 python -m pipeline.ocr ...    # qualité supérieure (défaut 200)

Sortie : data/ocr_texts/<chemin relatif>.txt (séparateur de page \f conservé).
L'intégration au pipeline articles se fait ensuite via config.py (Source
pointant vers le .txt — voir extract.py) ou une passe dédiée.
"""

from __future__ import annotations

import csv
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .config import DATA_DIR

RAW_DIR = DATA_DIR / "raw"
OCR_DIR = DATA_DIR / "ocr_texts"
AUDIT_CSV = OCR_DIR / "_audit.csv"
DPI = int(os.environ.get("OCR_DPI", "200"))


def scanned_pdfs() -> list[Path]:
    """PDFs marqués 'scanned' dans l'audit, plus gros d'abord exclus (JO en dernier)."""
    if not AUDIT_CSV.exists():
        sys.exit("Audit manquant : data/ocr_texts/_audit.csv (relancer l'audit).")
    rows = list(csv.DictReader(AUDIT_CSV.open()))
    pdfs = [
        (RAW_DIR / r["path"], int(r["pages"] or 0))
        for r in rows
        if r["status"] == "scanned"
    ]
    # Petits documents d'abord : maximise le nombre de textes finis tôt.
    return [p for p, _ in sorted(pdfs, key=lambda x: x[1])]


def out_path(pdf: Path) -> Path:
    return OCR_DIR / pdf.relative_to(RAW_DIR).with_suffix(".txt")


def ocr_pdf(pdf: Path) -> str:
    """PDF scanné → texte (pages séparées par \f)."""
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(
            ["pdftoppm", "-r", str(DPI), "-gray", "-png", str(pdf), f"{tmp}/p"],
            check=True,
            capture_output=True,
        )
        pages = sorted(Path(tmp).glob("p*.png"))
        texts = []
        for img in pages:
            r = subprocess.run(
                ["tesseract", str(img), "-", "-l", "fra", "--psm", "1"],
                capture_output=True,
            )
            texts.append(r.stdout.decode("utf-8", "replace"))
        return "\f".join(texts)


def run(patterns: list[str]) -> None:
    todo = scanned_pdfs()
    if patterns:
        todo = [p for p in todo if any(m.lower() in str(p).lower() for m in patterns)]
    done = skipped = failed = 0
    print(f"{len(todo)} PDFs scannés à traiter (DPI {DPI})")
    for pdf in todo:
        out = out_path(pdf)
        if out.exists() and out.stat().st_size > 200:
            skipped += 1
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        t0 = time.time()
        try:
            text = ocr_pdf(pdf)
            out.write_text(text, encoding="utf-8")
            done += 1
            print(f"[OK {done}] {pdf.name[:70]} ({len(text):,} car., {time.time()-t0:.0f}s)")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"[FAIL] {pdf.name[:70]}: {exc}", file=sys.stderr)
    print(f"\nOCR terminé : {done} faits, {skipped} déjà présents, {failed} échecs.")


if __name__ == "__main__":
    run(sys.argv[1:])
