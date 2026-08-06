#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
batch_translate_tanaj.py – Traducción masiva de libros del Tanaj.

Recorre todos los archivos JSON de una carpeta de libros "analizados"
(con números Strong y morfología por palabra) y genera, para cada uno,
un archivo con la traducción al español usando el mismo motor que la
app Gradio (tanaj_core.translate_book_json).

Uso:
    python batch_translate_tanaj.py --input /analizado --output /traducidos
    python batch_translate_tanaj.py --input /analizado --output /traducidos --format json
    python batch_translate_tanaj.py --input /analizado/Genesis.json --output /traducidos

Formatos de salida soportados: txt (por defecto) y json.
En JSON se guarda la traducción completa más los números Strong sin
traducción para poder revisarlos.
"""

import argparse
import json
import logging
import sys
from pathlib import Path

from tanaj_core import is_book_json, translate_book_json, DICTIONARY

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger("batch_translate_tanaj")


def find_book_files(input_path: Path):
    """Devuelve la lista de archivos .json a procesar: si input_path es un
    archivo, lo devuelve solo a él; si es una carpeta, todos los .json
    dentro (recursivo)."""
    if input_path.is_file():
        return [input_path]
    if input_path.is_dir():
        return sorted(input_path.rglob("*.json"))
    raise FileNotFoundError(f"No existe: {input_path}")


def translate_one_book(path: Path):
    """Carga y traduce un archivo de libro analizado.
    Devuelve (translated_str, missing_strong_list) o None si el archivo
    no tiene forma de 'libro analizado' (se salta con aviso)."""
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not is_book_json(data):
        log.warning("Saltando %s: no parece un archivo de libro analizado (sin 'palabras')", path.name)
        return None

    return translate_book_json(data)


def write_output(out_dir: Path, book_name: str, translated: str, missing: list, fmt: str):
    out_dir.mkdir(parents=True, exist_ok=True)
    if fmt == "json":
        out_path = out_dir / f"{book_name}.json"
        payload = {"translation": translated, "missing_strong_numbers": sorted(set(missing))}
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
    else:  # txt
        out_path = out_dir / f"{book_name}.txt"
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(translated)
    return out_path


def main():
    parser = argparse.ArgumentParser(description="Traducción masiva de libros del Tanaj (analizado -> español).")
    parser.add_argument("--input", "-i", required=True, help="Carpeta /analizado o archivo .json individual")
    parser.add_argument("--output", "-o", required=True, help="Carpeta donde escribir las traducciones")
    parser.add_argument("--format", "-f", choices=["txt", "json"], default="txt", help="Formato de salida (default: txt)")
    args = parser.parse_args()

    input_path = Path(args.input)
    output_path = Path(args.output)

    if not DICTIONARY:
        log.warning("El diccionario hebreo-español está vacío o no se pudo cargar (revisa DICTIONARY_PATH). "
                    "La traducción va a salir llena de números Strong sin resolver.")

    try:
        book_files = find_book_files(input_path)
    except FileNotFoundError as e:
        log.error(str(e))
        sys.exit(1)

    if not book_files:
        log.error("No se encontraron archivos .json en %s", input_path)
        sys.exit(1)

    log.info("Procesando %d archivo(s)...", len(book_files))

    total_ok, total_skipped, total_errors = 0, 0, 0
    all_missing = set()

    for path in book_files:
        book_name = path.stem
        try:
            result = translate_one_book(path)
        except Exception as e:
            log.error("Error procesando %s: %s", path.name, e)
            total_errors += 1
            continue

        if result is None:
            total_skipped += 1
            continue

        translated, missing = result
        all_missing.update(missing)
        out_path = write_output(output_path, book_name, translated, missing, args.format)
        log.info("OK: %s -> %s (%d Strong sin traducción)", path.name, out_path.name, len(set(missing)))
        total_ok += 1

    log.info(
        "Listo. Traducidos: %d, saltados: %d, con error: %d. Strong numbers sin traducción (total distintos): %d",
        total_ok, total_skipped, total_errors, len(all_missing)
    )
    if all_missing:
        missing_report = output_path / "_missing_strong_numbers.json"
        with open(missing_report, "w", encoding="utf-8") as f:
            json.dump(sorted(all_missing), f, ensure_ascii=False, indent=2)
        log.info("Reporte de Strong numbers faltantes: %s", missing_report)


if __name__ == "__main__":
    main()
