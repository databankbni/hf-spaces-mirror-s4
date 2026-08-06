# -*- coding: utf-8 -*-
"""
nombres_frecuentes.py — Lista los NOMBRES del Tanaj ordenados por cuántas veces
aparecen, con su Strong, su hebreo y su translation_es ACTUAL en tu diccionario.

Es tu lista de curado del artículo: curas de arriba abajo (los que más salen
primero) y cada minuto cunde al máximo. Cada palabra se cura UNA vez y queda
bien en todos los capítulos.

Usa la morfología (campo 'm' del analizado): cuenta solo nombres — comunes (Nc)
y propios (Np) —, no verbos ni partículas.

USO
---
   DICCIONARIO=dictionary_hebrew_spanish.json python nombres_frecuentes.py
        # muestra el top y escribe nombres_para_curar.txt

   N=300 DICCIONARIO=dictionary_hebrew_spanish.json python nombres_frecuentes.py
        # cuántos mostrar (por defecto 150)

Luego curas con:  python curar.py H776 "la tierra"
"""

import os
import re
import json
import glob
from collections import Counter

CARPETA = os.environ.get("ANALIZADO", "analizado")
DICCIONARIO = os.environ.get("DICCIONARIO", "dictionary_hebrew_spanish.json")
N = int(os.environ.get("N", "150"))
SALIDA = "nombres_para_curar.txt"

_TEAMIM = re.compile(r"[\u0591-\u05AF]")


def _limpiar(t):
    return _TEAMIM.sub("", t or "")


def _es_nombre(m):
    """True si la morfología marca un nombre (común Nc o propio Np)."""
    return "Nc" in (m or "") or "Np" in (m or "")


def main():
    dic = {}
    if os.path.exists(DICCIONARIO):
        with open(DICCIONARIO, encoding="utf-8") as f:
            dic = json.load(f)
    else:
        print(f"⚠️ No encuentro {DICCIONARIO}; mostraré sin el translation_es actual.")

    conteo = Counter()
    muestra = {}
    rutas = sorted(glob.glob(os.path.join(CARPETA, "*.json")))
    if not rutas:
        print(f"No hay libros en {CARPETA}/. ¿Estás en ~/pdf-reader?")
        return

    for ruta in rutas:
        with open(ruta, encoding="utf-8") as f:
            libro = json.load(f)
        for cap, versos in libro.get("capitulos", {}).items():
            for v in versos:
                for w in v.get("palabras", []):
                    if not _es_nombre(w.get("m", "")):
                        continue
                    for s in (w.get("s") or []):
                        conteo[s] += 1
                        muestra.setdefault(s, _limpiar(w.get("t", "")))

    lineas = []
    for s, veces in conteo.most_common(N):
        entrada = dic.get(f"H{s}") or dic.get(s) or {}
        es = (entrada.get("translation_es") or "").strip()
        marca = "  ← VACÍO" if not es else ""
        lineas.append(f'{veces:>6}x  H{s:<6} {muestra.get(s, ""):<14} es="{es}"{marca}')

    cabecera = (f"Los {len(lineas)} nombres más frecuentes del Tanaj "
                f"(de {len(conteo)} distintos). Cura de arriba abajo:\n")
    texto = cabecera + "\n".join(lineas)
    print(texto)

    with open(SALIDA, "w", encoding="utf-8") as f:
        f.write(texto + "\n")
    print(f"\n(Guardado también en {SALIDA} para que lo tengas a mano.)")
    print('Cura cada uno con:  python curar.py H776 "la tierra"')


if __name__ == "__main__":
    main()
