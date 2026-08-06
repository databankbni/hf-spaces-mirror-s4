# -*- coding: utf-8 -*-
"""
convertir_diccionario.py
Convierte hebrew_dictionary_complete.json (indexado por lemma hebreo, con
"strong": "H###" adentro de cada entrada) al formato que esperan los demas
scripts: dictionary_hebrew_castellano.json indexado por clave "H###".

Uso (parado en pdf-reader/, con el archivo original en la misma carpeta):
    python convertir_diccionario.py hebrew_dictionary_complete.json
"""
import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).parent
SALIDA = BASE_DIR / "dictionary_hebrew_castellano.json"


def main():
    if len(sys.argv) < 2:
        print("Uso: python convertir_diccionario.py <archivo_original.json>")
        sys.exit(1)

    origen = Path(sys.argv[1])
    with open(origen, "r", encoding="utf-8") as f:
        data = json.load(f)

    convertido = {}
    sin_strong = 0
    for lemma, entry in data.items():
        strong = entry.get("strong")
        if not strong:
            sin_strong += 1
            continue
        nueva = dict(entry)
        nueva["lemma"] = lemma
        nueva.pop("strong", None)
        convertido[strong] = nueva

    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump(convertido, f, ensure_ascii=False, indent=2)

    print(f"Entradas originales: {len(data)}")
    print(f"Entradas convertidas (indexadas por Strong): {len(convertido)}")
    if sin_strong:
        print(f"Entradas sin campo 'strong' (se salta): {sin_strong}")
    print(f"Guardado en: {SALIDA}")


if __name__ == "__main__":
    main()
