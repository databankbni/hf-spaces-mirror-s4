# -*- coding: utf-8 -*-
"""
curar.py — Pone el translation_es de un Strong en tu diccionario, sin editar a mano.

Hace copia de seguridad antes de tocar nada (dictionary_hebrew_spanish.json.bak).

USO
---
   python curar.py H853 ""                 # את = marca de objeto: sin palabra
   python curar.py H3068 "Jehová"          # el Nombre, como tú decidas
   python curar.py H1234 "palabra"         # cualquier hueco que quieras curar

Después vuelve a montar para ver el efecto:
   DICCIONARIO=dictionary_hebrew_spanish.json python ensamblar.py huecos
"""

import os
import sys
import json
import shutil

DICCIONARIO = os.environ.get("DICCIONARIO", "dictionary_hebrew_spanish.json")


def main():
    if len(sys.argv) < 3:
        print('Uso: python curar.py H853 "traducción"   (usa "" para dejarla vacía)')
        return

    strong = sys.argv[1].strip()
    if not strong.upper().startswith("H"):
        strong = "H" + strong
    strong = "H" + strong[1:].lstrip("0") if strong[1:].lstrip("0") else strong
    valor = sys.argv[2]

    if not os.path.exists(DICCIONARIO):
        print(f"⚠️ No encuentro {DICCIONARIO} aquí.")
        return

    with open(DICCIONARIO, encoding="utf-8") as f:
        dic = json.load(f)

    nuevo = False
    if strong not in dic:
        # tolerante: prueba sin/ con ceros
        alt = next((k for k in dic if k.lstrip("H").lstrip("0") == strong.lstrip("H").lstrip("0")), None)
        if alt:
            strong = alt
        else:
            # No estaba: se crea la entrada (es tu diccionario, la añadimos).
            dic[strong] = {}
            nuevo = True

    anterior = dic[strong].get("translation_es", "")

    # Copia de seguridad (solo la primera vez, para no pisar el original bueno)
    bak = DICCIONARIO + ".bak"
    if not os.path.exists(bak):
        shutil.copy(DICCIONARIO, bak)
        print(f"Copia de seguridad creada: {bak}")

    dic[strong]["translation_es"] = valor
    with open(DICCIONARIO, "w", encoding="utf-8") as f:
        json.dump(dic, f, ensure_ascii=False, indent=2)

    lemma = dic[strong].get("lemma", "")
    etiqueta = " (nuevo)" if nuevo else ""
    print(f"✅ {strong}{etiqueta} ({lemma}): translation_es  '{anterior}'  ->  '{valor}'")
    print("Ahora vuelve a montar:")
    print("   DICCIONARIO=dictionary_hebrew_spanish.json python ensamblar.py huecos")


if __name__ == "__main__":
    main()
