# -*- coding: utf-8 -*-
"""
exportar_properly.py — saca a un archivo las palabras que quedaron como
"correctamente" (las del patron "properly"), para traducirlas a mano (sin IA).
Genera: properly.json  (subeselo a Claude y te lo devuelve traducido)
"""
import json
from pathlib import Path

DIC = Path("dictionary_hebrew_spanish.json")
d = json.load(open(DIC, encoding="utf-8"))

malas = {}
for k, v in d.items():
    if (v.get("translation_es") or "").strip().lower() in {"correctamente", "propiamente"}:
        malas[k] = {
            "lemma": v.get("lemma", ""),
            "definition_en": v.get("definition_en", ""),
        }

json.dump(malas, open("properly.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print(f"Exportadas {len(malas)} palabras a properly.json")
