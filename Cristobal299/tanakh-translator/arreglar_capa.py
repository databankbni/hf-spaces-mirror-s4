# -*- coding: utf-8 -*-
"""
arreglar_capa.py — Arregla las DOS cosas que impiden que ia_encuadrado.py
haga nada. No añade funciones nuevas: solo repara lo que está roto.

FALLO 1 — nombres de libro en español
  TANAKH_39_BOOKS tiene "Génesis", "Éxodo", "Josué", "1 Samuel"...
  pero en Supabase la columna `libro` guarda "Genesis", "Exodus",
  "Joshua", "I_Samuel". Al consultar `libro=eq.Génesis` no devuelve
  ninguna fila, así que el motor salta TODOS los libros y no procesa nada.
  → Se ponen los nombres tal cual están en la base.

FALLO 2 — se salta lo ya guardado
  `if n in ya: continue` descarta todo versículo que ya exista en
  modo='encuadrado'. Como ese modo ya está lleno, se salta el 100% y
  la capa nunca se aplica.
  → Se respeta ese salto por defecto (para poder reanudar), pero ahora
    se puede reprocesar poniendo la variable FORZAR=1.

USO:
    python arreglar_capa.py                    # arregla ia_encuadrado.py
    FICHERO=otro_nombre.py python arreglar_capa.py

Después, para que la capa se aplique de verdad sobre lo ya guardado,
arranca el proceso con FORZAR=1 en los Secrets/entorno del Space.

Hace copia de seguridad (.bak) antes de tocar nada.
"""

import os
import re
import shutil

FICHERO = os.environ.get("FICHERO", "ia_encuadrado.py")

# Los 39 libros EXACTAMENTE como están escritos en su Supabase.
LIBROS_REALES = '''TANAKH_39_BOOKS = [
    "Genesis", "Exodus", "Leviticus", "Numbers", "Deuteronomy",
    "Joshua", "Judges", "Ruth", "I_Samuel", "II_Samuel",
    "I_Kings", "II_Kings", "I_Chronicles", "II_Chronicles",
    "Ezra", "Nehemiah", "Esther", "Job", "Psalms",
    "Proverbs", "Ecclesiastes", "Song_of_Songs", "Isaiah",
    "Jeremiah", "Lamentations", "Ezekiel", "Daniel",
    "Hosea", "Joel", "Amos", "Obadiah", "Jonah", "Micah",
    "Nahum", "Habakkuk", "Zephaniah", "Haggai", "Zechariah", "Malachi",
]'''

VIEJO_SALTO = """            ya = cache_leer_capitulo(lid, cap, MODO)"""
NUEVO_SALTO = """            # FORZAR=1 -> reprocesa aunque ya esté guardado en 'encuadrado'.
            ya = {} if os.environ.get("FORZAR") == "1" else cache_leer_capitulo(lid, cap, MODO)"""


def main():
    if not os.path.exists(FICHERO):
        print(f"No encuentro {FICHERO} aquí.")
        print("Si tiene otro nombre:  FICHERO=tu_fichero.py python arreglar_capa.py")
        return

    s = open(FICHERO, encoding="utf-8").read()
    bak = FICHERO + ".bak"
    if not os.path.exists(bak):
        shutil.copy(FICHERO, bak)
        print(f"Copia de seguridad: {bak}")

    # FALLO 1
    s2, n1 = re.subn(r"TANAKH_39_BOOKS = \[.*?\n\]", LIBROS_REALES, s, count=1, flags=re.S)
    print("✅ Fallo 1 (nombres de libro) arreglado." if n1
          else "⚠️ Fallo 1: no encontré TANAKH_39_BOOKS.")

    # FALLO 2
    if NUEVO_SALTO.strip() in s2:
        print("=  Fallo 2: ya estaba arreglado.")
        n2 = 1
    else:
        s2, n2 = re.subn(re.escape(VIEJO_SALTO), NUEVO_SALTO, s2, count=1)
        print("✅ Fallo 2 (se saltaba lo ya guardado) arreglado." if n2
              else "⚠️ Fallo 2: no encontré la línea de cache_leer_capitulo.")

    if not (n1 or n2):
        print("No he tocado nada.")
        return

    open(FICHERO, "w", encoding="utf-8").write(s2)
    print(f"\nListo. Sube {FICHERO} al Space.")
    print("Para reprocesar lo ya guardado, pon FORZAR=1 en los Secrets del Space.")


if __name__ == "__main__":
    main()
