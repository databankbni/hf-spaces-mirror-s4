# -*- coding: utf-8 -*-
"""
subir_ensamblado.py — Sube el Tanaj MONTADO a Supabase, con red de seguridad.

Reusa TU misma vía (pretraducir.cache_guardar) y escribe en la tabla
`traducciones` con un MODO NUEVO ("ensamblado"), sin tocar tu sin_ia ni tu
encuadrado. Nada se pisa.

Por defecto NO escribe: primero REVISA todo el Tanaj y te dice si el montaje
está limpio (sin ningún ⟨...⟩ de prefijo sin mapear o palabra sin traducir).
Grabar el texto sagrado se hace una vez y sobre algo limpio; por eso el paso
de escribir es explícito.

USO (en Termux, en ~/pdf-reader)
--------------------------------
   export SUPABASE_URL="https://....supabase.co"
   export SUPABASE_KEY="tu-service-role-key"

   DICCIONARIO=dictionary_hebrew_spanish.json python subir_ensamblado.py
        # REVISA los 39 libros. NO escribe. Lista cualquier ⟨...⟩ que falte.

   DICCIONARIO=dictionary_hebrew_spanish.json python subir_ensamblado.py subir
        # ESCRIBE en traducciones, modo="ensamblado" (literal, fiel).

   DICCIONARIO=dictionary_hebrew_spanish.json python subir_ensamblado.py subir leyes
        # Igual, pero pasando tus leyes (encuadrar.py) antes -> más legible.
"""

import os
import re
import sys
import glob
import json
from collections import Counter

from ensamblar import montar_verso, CARPETA
from pretraducir import cache_guardar, SUPABASE_URL, SUPABASE_KEY

MODO = "ensamblado"
_MARCA = re.compile(r"⟨([^⟩]*)⟩")


def _con_leyes(texto, libro, cap):
    from encuadrar import encuadrar
    return encuadrar(texto, libro, cap)


def main():
    args = [a.lower() for a in sys.argv[1:]]
    escribir = "subir" in args
    usar_leyes = "leyes" in args

    if escribir and not (SUPABASE_URL and SUPABASE_KEY):
        print("Para subir necesitas exportar SUPABASE_URL y SUPABASE_KEY primero.")
        return

    rutas = sorted(glob.glob(os.path.join(CARPETA, "*.json")))
    if not rutas:
        print(f"No hay libros en {CARPETA}/. ¿Estás en ~/pdf-reader?")
        return

    total = 0
    marcas = Counter()
    ejemplo = {}
    libros_hechos = 0

    for ruta in rutas:
        with open(ruta, encoding="utf-8") as f:
            libro = json.load(f)
        lid = libro.get("id") or os.path.splitext(os.path.basename(ruta))[0]
        for cap, versos in libro.get("capitulos", {}).items():
            montados = {}
            for i, v in enumerate(versos):
                n = v.get("n", i + 1)
                texto, _ = montar_verso(v)
                if usar_leyes:
                    texto = _con_leyes(texto, lid, cap)
                total += 1
                for m in _MARCA.findall(texto):
                    marcas[m] += 1
                    ejemplo.setdefault(m, f"{lid} {cap}:{n}")
                montados[n] = texto
            if escribir:
                cache_guardar(lid, cap, MODO, montados)
        if escribir:
            libros_hechos += 1
            print(f"  {lid}: subido.")

    print(f"\nVersículos montados: {total}")
    if marcas:
        print(f"⚠️ Quedan {sum(marcas.values())} marcas ⟨...⟩ sin resolver "
              f"({len(marcas)} distintas). Conviene limpiarlas antes de grabar:")
        for m, veces in marcas.most_common(30):
            print(f"  {veces:>6}x  ⟨{m}⟩   ej. {ejemplo[m]}")
        print("\nSon prefijos sin mapear (como ⟨i⟩) o palabras sin translation_es. "
              "Dime cuáles salen y las afinamos.")
    else:
        print("✅ Montaje limpio: ni un solo ⟨⟩ en todo el Tanaj.")

    if escribir:
        print(f"\n✅ Subidos {libros_hechos} libros a `traducciones`, modo='{MODO}'. "
              f"Tu sin_ia y tu encuadrado siguen intactos.")
    else:
        print("\n(Esto ha sido solo REVISIÓN — no se ha escrito nada. "
              "Cuando esté limpio, añade 'subir' al comando.)")


if __name__ == "__main__":
    main()
