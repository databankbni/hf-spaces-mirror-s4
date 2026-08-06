# -*- coding: utf-8 -*-
"""
curar_experto.py — Cura los huecos del diccionario con el EXPERTO EN HEBREO.

El "experto" NO es el aprendiz (el chat que predicaba). Es tu léxico estático
`lexico_hebreo.json`, que ya trae translation_es para casi todos los Strong.
Este módulo es 100% determinista: no llama a ninguna IA, no inventa nada.

  1) saca los huecos REALES del Tanaj (los mismos que ves con
     `ensamblar.py huecos`),
  2) para cada uno propone la palabra que el experto ya tiene,
  3) te la deja en una lista para que la revises y edites,
  4) y solo cuando tú apruebas, la escribe en tu diccionario
     (con copia .bak, y SIN pisar nunca un Strong que ya curaste).
"""
import os
import io
import json
import glob
import shutil
from collections import Counter

import ensamblar as ENS

RUTA_LEXICO = os.environ.get("RUTA_LEXICO", "lexico_hebreo.json")
PROPUESTA_PATH = "curado_propuesto.json"


def _cargar_lexico():
    with io.open(RUTA_LEXICO, encoding="utf-8") as f:
        return json.load(f)


def _huecos_reales():
    """[(strong, hebreo_muestra, veces)] por frecuencia — igual que el
    informe de ensamblar.py huecos."""
    contador, muestra = Counter(), {}
    for ruta in sorted(glob.glob(os.path.join(ENS.CARPETA, "*.json"))):
        with io.open(ruta, encoding="utf-8") as f:
            libro = json.load(f)
        for _cap, versos in libro.get("capitulos", {}).items():
            for verso in versos:
                _, huecos = ENS.montar_verso(verso)
                for heb, s in huecos:
                    contador[s] += 1
                    muestra.setdefault(s, heb)
    return [(s, muestra[s], v) for s, v in contador.most_common()]


def proponer():
    """Devuelve (texto_editable, resumen). NO toca el diccionario."""
    try:
        lex = _cargar_lexico()
    except Exception as e:
        return "", f"No pude leer el léxico del experto ({RUTA_LEXICO}): {e}"
    huecos = _huecos_reales()
    lineas, sin_experto, propuestas = [], [], {}
    for s, heb, veces in huecos:
        e = lex.get(f"H{s}") or {}
        palabra = (e.get("translation_es") or "").strip()
        if palabra:
            propuestas[f"H{s}"] = palabra
            lineas.append(f"H{s} = {palabra}   # {heb}  ({veces}x)")
        else:
            sin_experto.append(f"H{s}")
    try:
        with io.open(PROPUESTA_PATH, "w", encoding="utf-8") as f:
            json.dump(propuestas, f, ensure_ascii=False, indent=2)
    except Exception:
        pass
    if not lineas:
        return "", "No hay huecos con palabra del experto. Puede que ya esté todo curado."
    resumen = (f"**{len(propuestas)} huecos** con palabra del experto, listos para revisar. "
               "Edita o borra las líneas que no quieras y pulsa **Guardar**.")
    if sin_experto:
        resumen += (f"\n\n{len(sin_experto)} sin palabra en el experto "
                    f"(se quedan como están): {', '.join(sin_experto[:15])}"
                    + ("…" if len(sin_experto) > 15 else ""))
    return "\n".join(lineas), resumen


def _parsear(texto):
    res = {}
    for linea in (texto or "").splitlines():
        linea = linea.split("#", 1)[0].strip()   # quita el comentario (hebreo/veces)
        if "=" not in linea:
            continue
        izq, der = linea.split("=", 1)
        s = izq.strip().upper()
        palabra = der.strip()
        if s.startswith("H") and s[1:].isdigit() and palabra:
            res[s] = palabra
    return res


def curar_automatico():
    """
    Curación 100% automática y determinista: junta 'proponer' + 'guardar'
    en un solo paso, SIN pasar por ninguna IA (ni aprendiz, ni cascada).

    Se usa desde:
      - la Capa 13 (botón "Curar automático con el Experto"), y
      - el paso de confirmación del Círculo Sagrado, que la vuelve a
        correr sobre lo que quede después de repetir 7,8,9,11,12.

    Devuelve (informe_texto, pendientes) donde `pendientes` es la lista
    de Strong que el experto TAMPOCO tiene (huecos reales, para que la
    Capa 15 -manual, opcional- o la Capa 12 los resuelvan a mano si hace
    falta).
    """
    lineas, resumen = proponer()
    if not lineas:
        return resumen or "Nada que curar: el experto no tiene huecos nuevos.", []
    informe_guardado = guardar(lineas)
    # Los que quedaron fuera de 'lineas' son los que el experto no ficha.
    huecos = _huecos_reales()
    lex = {}
    try:
        lex = _cargar_lexico()
    except Exception:
        pass
    pendientes = [
        f"H{s}" for s, _heb, _v in huecos
        if not (lex.get(f"H{s}", {}).get("translation_es") or "").strip()
    ]
    informe = (
        f"🩹 **Curado automático (solo Experto, sin IA)**\n\n{informe_guardado}\n\n"
        + (f"Quedan **{len(pendientes)}** Strong sin ficha en el experto "
           f"(pásalos por la Capa 12 o la Capa 15 si quieres resolverlos a mano): "
           + ", ".join(pendientes[:20]) + ("…" if len(pendientes) > 20 else "")
           if pendientes else "✅ El experto cubrió **todos** los huecos reales.")
    )
    return informe, pendientes


def guardar(texto):
    """Escribe en el diccionario SOLO los Strong que sigan vacíos. Copia .bak
    antes de tocar nada. Devuelve un informe."""
    aprobados = _parsear(texto)
    if not aprobados:
        return "No hay líneas válidas para guardar (formato: `H#### = palabra`)."
    ruta = ENS.DICCIONARIO
    if not os.path.exists(ruta):
        return f"No encuentro el diccionario '{ruta}'. Ajusta DICCIONARIO."
    shutil.copyfile(ruta, ruta + ".bak")
    with io.open(ruta, encoding="utf-8") as f:
        dic = json.load(f)
    escritos, saltados = 0, 0
    for s, palabra in aprobados.items():
        ent = dic.get(s)
        if ent is None:
            dic[s] = {"translation_es": palabra}
            escritos += 1
        elif not (ent.get("translation_es") or "").strip():
            ent["translation_es"] = palabra
            escritos += 1
        else:
            saltados += 1   # ya curado por ti: NO se pisa
    with io.open(ruta, "w", encoding="utf-8") as f:
        json.dump(dic, f, ensure_ascii=False, indent=1)
    return (f"✅ Guardados **{escritos}** en {os.path.basename(ruta)} "
            f"(copia en {os.path.basename(ruta)}.bak). "
            f"**{saltados}** ya estaban curados y no se tocaron.\n\n"
            "Vuelve a montar / re-subir (capa 17) para propagarlo al Tanaj.")
