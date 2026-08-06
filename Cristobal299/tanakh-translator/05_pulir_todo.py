# -*- coding: utf-8 -*-
"""
05_pulir_todo.py — pulido final SIN IA (instantáneo).
1. Aplica properly_es.json (las 370 traducidas a mano) al diccionario.
2. Arregla את (H853) -> vacío  y  אלהים (H430) -> "Dios".
3. Regenera los 39 libros con el puente 02 (--force).
Requiere en la carpeta: dictionary_hebrew_spanish.json, properly_es.json,
02_puente_analizado_a_libros.py, y las carpetas analizado/ y libros/.
"""
import json, subprocess, sys
from pathlib import Path

BASE = Path(__file__).parent
DIC = BASE / "dictionary_hebrew_spanish.json"
PROP = BASE / "properly_es.json"

d = json.load(open(DIC, encoding="utf-8"))
prop = json.load(open(PROP, encoding="utf-8"))

# 1) aplicar las 370 correcciones
n = 0
for k, es in prop.items():
    if k in d:
        d[k]["translation_es"] = es
        n += 1
print(f"370 correcciones aplicadas: {n}")

# 2) arreglos fijos
if "H853" in d:                       # את = marca de objeto directo, no se traduce
    d["H853"]["translation_es"] = ""
if "H430" in d:                       # אלהים = Dios
    d["H430"]["translation_es"] = "Dios"
print("את vaciado · אלהים -> Dios")

json.dump(d, open(DIC, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("Diccionario pulido guardado.")

# 3) regenerar los libros con el diccionario limpio
print("Regenerando los 39 libros (puente 02 --force)...")
r = subprocess.run([sys.executable, str(BASE / "02_puente_analizado_a_libros.py"), "--force"])
print("Listo." if r.returncode == 0 else "El puente terminó con avisos; revisa arriba.")
