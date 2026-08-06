# -*- coding: utf-8 -*-
"""
ensamblar.py — Monta el texto del Tanaj DESDE la fuente, palabra por palabra.

La idea del puzzle: NO parchear el literal con leyes, sino RECONSTRUIR cada
versículo desde su alineación real (analizado/) usando TU diccionario. Así,
cuando curas una palabra en el diccionario, se arregla en TODOS los versículos
donde aparece. Determinista: la IA no decide nada, solo encaja tus piezas.

Cadena por palabra:
  1) Strong (campo 's' del analizado)  ->  translation_es de tu diccionario
  2) prefijos (campo 'pre': b, l, c, d...)  ->  su partícula en español
  3) si el diccionario NO trae translation_es  ->  se marca como HUECO
     (con su hebreo y su Strong) para que lo cures en la pestaña experto

Este script NO escribe en ninguna base de datos. Solo monta y te enseña:
  - el versículo montado
  - la lista de HUECOS (lo único que te queda por curar)

USO
---
   python ensamblar.py                 # demo: Génesis capítulo 1
   python ensamblar.py Exodus 3        # otro libro/capítulo
   python ensamblar.py Genesis todo    # Génesis entero
   python ensamblar.py huecos          # informe de huecos de TODO el Tanaj
"""

import os
import re
import sys
import glob
import json

# ==========================================================================
#  CONFIG  —  lo único que quizá tengas que tocar
# ==========================================================================
# Tu diccionario curado (el que lleva los translation_es). Si el bueno es el
# otro, cambia SOLO esta línea. Pista: si al montar salen huecos por todos
# lados, es que este no es el diccionario curado -> prueba el otro.
DICCIONARIO = os.environ.get("DICCIONARIO", "dictionary_hebrew_spanish.json")

CARPETA = os.environ.get("ANALIZADO", "analizado")

# Prefijos hebreos (letras del campo 'pre') -> su partícula en español.
# Son los estándar. El artículo 'd' (el/la) se deja en "el"; el género fino
# se afina después con tus leyes. Un código que no esté aquí se marca ⟨así⟩.
PREFIJOS = {
    "b": "en ", "l": "a ", "k": "como ", "m": "de ",
    "c": "y ", "d": "", "š": "que ", "s": "que ", "r": "que ", "h": "", "i": "acaso ",
}


# ==========================================================================
#  Diccionario
# ==========================================================================
_DIC = None

def _cargar_diccionario():
    global _DIC
    if _DIC is not None:
        return
    if not os.path.exists(DICCIONARIO):
        print(f"⚠️ No encuentro el diccionario '{DICCIONARIO}'. Ajusta DICCIONARIO.")
        _DIC = {}
        return
    with open(DICCIONARIO, encoding="utf-8") as f:
        _DIC = json.load(f)


def _traducir_strong(s: str):
    """Strong (p.ej. '430') -> su translation_es.
    Devuelve None SOLO si el Strong no está o no tiene el campo (hueco de verdad).
    Devuelve "" si el campo está pero vacío A PROPÓSITO (palabra que se omite,
    como את, la marca de objeto directo) — eso NO es un hueco."""
    _cargar_diccionario()
    entrada = _DIC.get(f"H{s}") or _DIC.get(s)
    if not isinstance(entrada, dict) or "translation_es" not in entrada:
        return None
    return (entrada["translation_es"] or "").strip()


# ==========================================================================
#  Montaje palabra -> verso
# ==========================================================================
def montar_palabra(palabra: dict):
    """Devuelve (texto_es, hueco). hueco=None si tradujo; si no, (hebreo, strong)."""
    strongs = palabra.get("s") or []
    pre = palabra.get("pre") or []
    heb = palabra.get("t", "")

    prefijo = "".join(PREFIJOS.get(c, f"⟨{c}⟩") for c in pre)

    # El primer Strong es la palabra principal (los prefijos ya van en 'pre').
    strong = strongs[0] if strongs else None
    if strong is None:
        return (prefijo.strip() or heb), None

    es = _traducir_strong(strong)
    if es is None:
        # HUECO de verdad: el Strong no está o no tiene translation_es.
        return (f"{prefijo}⟨{heb}/H{strong}⟩", (heb, strong))
    # es puede ser "" a propósito (palabra que se omite, p.ej. את): se cae,
    # queda solo el prefijo si lo hubiera. No es hueco.
    return ((prefijo + es).strip(), None)


def montar_verso(verso: dict):
    """Devuelve (texto_montado, lista_de_huecos)."""
    partes, huecos = [], []
    for palabra in verso.get("palabras", []):
        texto, hueco = montar_palabra(palabra)
        partes.append(texto)
        if hueco:
            huecos.append(hueco)
    linea = " ".join(partes)
    linea = re.sub(r"\s+", " ", linea).strip()
    return linea, huecos


# ==========================================================================
#  Recorrer libros
# ==========================================================================
def _cargar_libro(nombre_libro: str):
    ruta = os.path.join(CARPETA, f"{nombre_libro}.json")
    if not os.path.exists(ruta):
        # tolerante: busca ignorando mayúsculas
        for r in glob.glob(os.path.join(CARPETA, "*.json")):
            if os.path.splitext(os.path.basename(r))[0].lower() == nombre_libro.lower():
                ruta = r
                break
    if not os.path.exists(ruta):
        return None
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def mostrar_capitulo(libro_id="Genesis", cap="1"):
    libro = _cargar_libro(libro_id)
    if not libro:
        print(f"No encuentro {libro_id} en {CARPETA}/.")
        return
    caps = libro.get("capitulos", {})
    if cap not in caps:
        print(f"{libro_id} no tiene el capítulo {cap}. Tiene: {', '.join(list(caps)[:10])}...")
        return
    print(f"\n===== {libro.get('es', libro_id)} {cap} (montado desde la fuente) =====\n")
    todos_huecos = []
    for verso in caps[cap]:
        n = verso.get("n", "?")
        linea, huecos = montar_verso(verso)
        print(f"{n}. {linea}\n")
        todos_huecos.extend(huecos)
    _informe_huecos(todos_huecos, ambito=f"{libro_id} {cap}")


def _limpiar_teamim(t: str) -> str:
    """Quita solo la cantilación (teamim) para mostrar la palabra más limpia."""
    return re.sub(r"[\u0591-\u05AF]", "", t or "")


def _informe_huecos(huecos, ambito=""):
    from collections import Counter
    print("----- HUECOS (palabras sin translation_es en tu diccionario) -----")
    if not huecos:
        print("¡Ninguno! Todo lo de aquí sale del diccionario. 🎯")
        return
    # OJO: se cuenta por STRONG, no por forma escrita. La misma palabra (p.ej.
    # יהוה = H3068) aparece con decenas de vocalizaciones/cantilaciones, pero
    # se cura UNA sola vez en el diccionario. Los Strongs distintos = tu lista real.
    por_strong = Counter()
    muestra = {}
    for heb, s in huecos:
        por_strong[s] += 1
        muestra.setdefault(s, _limpiar_teamim(heb))
    print(f"{len(huecos)} apariciones sin traducir en {ambito}, "
          f"pero solo {len(por_strong)} Strongs DISTINTOS.")
    print("Ese segundo número es tu lista real: cada Strong se cura una vez "
          "y queda arreglado en todas sus apariciones.\n")
    for s, veces in por_strong.most_common(40):
        print(f"  {veces:>6}x  H{s:<6} {muestra[s]}")
    print("\nCura cada Strong en la pestaña experto (busca su H####), pon su "
          "translation_es, y vuelve a montar.")


def informe_tanaj():
    """Recorre TODOS los libros de analizado/ y saca los huecos globales."""
    from collections import Counter
    rutas = sorted(glob.glob(os.path.join(CARPETA, "*.json")))
    total_versos = 0
    huecos = []
    for ruta in rutas:
        with open(ruta, encoding="utf-8") as f:
            libro = json.load(f)
        for cap, versos in libro.get("capitulos", {}).items():
            for verso in versos:
                total_versos += 1
                _, hs = montar_verso(verso)
                huecos.extend(hs)
    print(f"\n===== INFORME DE HUECOS · TODO EL TANAJ =====")
    print(f"Versículos recorridos: {total_versos}")
    versos_ok = total_versos  # informativo; el detalle real es por palabra
    _informe_huecos(huecos, ambito="todo el Tanaj")


# ==========================================================================
def main():
    args = sys.argv[1:]
    if args and args[0].lower() == "huecos":
        informe_tanaj()
        return
    libro = args[0] if len(args) >= 1 else "Genesis"
    cap = args[1] if len(args) >= 2 else "1"
    if cap.lower() == "todo":
        lib = _cargar_libro(libro)
        if lib:
            for c in lib.get("capitulos", {}):
                mostrar_capitulo(libro, c)
    else:
        mostrar_capitulo(libro, cap)


if __name__ == "__main__":
    main()
