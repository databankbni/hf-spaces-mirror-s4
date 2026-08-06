# -*- coding: utf-8 -*-
"""
diag_strong_faltantes.py
Compara los Strong usados en analizado/ contra dictionary_hebrew_spanish.json
y muestra exactamente cuales faltan (y cuantas veces aparecen), para saber
si vale la pena completarlos a mano.

Uso (parado en pdf-reader/, DESPUES de correr 00_completar_diccionario.py):
    python diag_strong_faltantes.py
"""
import json
from collections import Counter
from pathlib import Path

BASE_DIR = Path(__file__).parent
ANALIZADO_DIR = BASE_DIR / "analizado"
DICT_PATH = BASE_DIR / "dictionary_hebrew_spanish.json"


def main():
    with open(DICT_PATH, "r", encoding="utf-8") as f:
        dic = json.load(f)

    contador = Counter()
    for path in sorted(ANALIZADO_DIR.glob("*.json")):
        data = json.load(open(path, "r", encoding="utf-8"))
        for versos in data.get("capitulos", {}).values():
            for v in versos:
                for palabra in v.get("palabras", []):
                    for s in (palabra.get("s") or []):
                        contador[f"H{s}"] += 1

    faltantes = {k: n for k, n in contador.items() if k not in dic}

    print(f"Strong distintos usados en el corpus: {len(contador)}")
    print(f"Strong presentes en el diccionario: {len(dic)}")
    print(f"Strong SIN entrada tras el 00: {len(faltantes)}\n")

    if faltantes:
        print("Top 30 mas frecuentes que faltan (clave: veces que aparece):")
        for k, n in sorted(faltantes.items(), key=lambda x: -x[1])[:30]:
            print(f"  {k}: {n}")


if __name__ == "__main__":
    main()
