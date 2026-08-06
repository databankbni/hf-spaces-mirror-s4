# -*- coding: utf-8 -*-
"""
02_puente_analizado_a_libros.py
Rellena el campo "es" de libros/<Libro>.json con una traduccion literal
(interlineal) armada palabra por palabra desde analizado/<Libro>.json,
usando dictionary_hebrew_spanish.json ("translation_es" si existe, si no
cae a "translation" en ingles y por ultimo al numero Strong).

Coloca este script en la carpeta pdf-reader/ (debe contener analizado/,
libros/ y dictionary_hebrew_spanish.json como subcarpetas/archivos).

Uso:
    python 02_puente_analizado_a_libros.py                 # solo versiculos con "es" vacio
    python 02_puente_analizado_a_libros.py --force          # sobreescribe todo
    python 02_puente_analizado_a_libros.py --solo Genesis Exodus
"""
import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).parent
ANALIZADO_DIR = BASE_DIR / "analizado"
LIBROS_DIR = BASE_DIR / "libros"
DICT_PATH = BASE_DIR / "dictionary_hebrew_spanish.json"

# Traduccion aproximada de prefijos gramaticales (no llevan concordancia,
# es una simplificacion util para lectura interlineal).
PREFIJOS = {
    "c": "y",
    "b": "en",
    "k": "como",
    "l": "para",
    "m": "de",
    "d": "el",
    "i": "¿",
}


def cargar_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def guardar_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def palabra_a_es(palabra, dic):
    strongs = palabra.get("s") or []
    if not strongs:
        return ""
    clave = f"H{strongs[0]}"
    entry = dic.get(clave)
    if entry:
        texto = entry.get("translation_es")
        if texto is None or texto.strip() == "":
            texto = ""  # ej. H853 (particula de objeto directo): no se traduce
    else:
        texto = clave  # se deja visible el numero Strong para detectarlo a simple vista

    prefijos_txt = " ".join(PREFIJOS[p] for p in palabra.get("pre", []) if p in PREFIJOS)
    return f"{prefijos_txt} {texto}".strip() if prefijos_txt else texto


def traducir_verso(palabras, dic):
    return " ".join(filter(None, (palabra_a_es(p, dic) for p in palabras)))


def main():
    args = sys.argv[1:]
    force = "--force" in args
    solo = None
    if "--solo" in args:
        idx = args.index("--solo")
        solo = set(args[idx + 1:])

    dic = cargar_json(DICT_PATH)
    faltantes_strong = set()
    libros_tocados = 0
    versos_llenados = 0

    for analizado_path in sorted(ANALIZADO_DIR.glob("*.json")):
        nombre = analizado_path.stem
        if solo and nombre not in solo:
            continue

        libro_path = LIBROS_DIR / f"{nombre}.json"
        if not libro_path.exists():
            print(f"  ! No existe libros/{nombre}.json, se salta")
            continue

        analizado = cargar_json(analizado_path)
        libro = cargar_json(libro_path)
        cambiado = False

        for cap, versos_an in analizado.get("capitulos", {}).items():
            versos_lib = libro.get("capitulos", {}).get(cap)
            if versos_lib is None:
                continue
            por_n = {v["n"]: v for v in versos_lib}

            for va in versos_an:
                vl = por_n.get(va["n"])
                if vl is None:
                    continue
                if vl.get("es") and not force:
                    continue

                traduccion = traducir_verso(va["palabras"], dic)
                vl["es"] = traduccion
                cambiado = True
                versos_llenados += 1

                for w in va["palabras"]:
                    for s in (w.get("s") or []):
                        if f"H{s}" not in dic:
                            faltantes_strong.add(f"H{s}")

        if cambiado:
            guardar_json(libro_path, libro)
            libros_tocados += 1
            print(f"  {nombre}: actualizado")

    print(f"\nListo. Libros actualizados: {libros_tocados}. Versiculos rellenados: {versos_llenados}")
    if faltantes_strong:
        print(f"Numeros Strong sin entrada en el diccionario: {len(faltantes_strong)}")
        print("(apareceran como 'H####' en el texto; se pueden completar a mano despues)")


if __name__ == "__main__":
    main()
