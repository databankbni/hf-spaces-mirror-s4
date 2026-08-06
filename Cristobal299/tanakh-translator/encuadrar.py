# -*- coding: utf-8 -*-
"""
fluidez.py
Motor de fluidez para el español del Tanaj.
No cambia el significado; solo mejora la lectura.
"""

import re

REGLAS_FLUIDEZ = [

    # Génesis 1
    (r"\ben el primero\b", "en el principio"),
    (r"\bcielo y la tierra\b", "los cielos y la tierra"),
    (r"\bhubo desolación y vacío\b", "estaba desolada y vacía"),
    (r"\bviento Dios\b", "Espíritu de Dios"),
    (r"\baletear\b", "se movía"),
    (r"\bfaz agua\b", "la superficie de las aguas"),

    (r"\bhubo luz\b", "haya luz"),
    (r"\bque bueno\b", "que era bueno"),

    (r"\bdividir entre\b", "separó entre"),

    (r"\ba la oscuridad llamó a bien\b",
     "a las tinieblas llamó noche"),

    (r"\bexpansión\b", "firmamento"),
    (r"\bhubo expansión\b", "haya un firmamento"),

    (r"\ben medio agua\b",
     "en medio de las aguas"),

    (r"\bentre agua a agua\b",
     "entre las aguas y las aguas"),

    (r"\bde fondo\b", "debajo de"),
    (r"\bde sobre\b", "encima de"),

    (r"\breunir agua\b",
     "júntense las aguas"),

    (r"\bvio tierra seca\b",
     "aparezca lo seco"),

    (r"\btierra seca\b", "tierra"),

    (r"\breunión agua\b",
     "conjunto de las aguas"),

    (r"\bmar\b", "mares"),

    (r"\bbrotar la tierra\b",
     "produzca la tierra"),

    (r"\bhierba sembrar semilla\b",
     "hierba que da semilla"),

    (r"\bárbol fruta\b",
     "árbol frutal"),

    (r"\bhizo fruta\b",
     "que da fruto"),

    (r"\ba especie\b",
     "según su especie"),

]
# ------------------------------------------------------------
# Correcciones generales de español
# ------------------------------------------------------------

def _limpiar(texto):

    texto = re.sub(r"\s+", " ", texto)

    texto = re.sub(r"\s+([,.;:!?])", r"\1", texto)

    texto = texto.strip()

    return texto


def _articulos(texto):

    reglas = [

        (r"\bcielo\b", "el cielo"),
        (r"\btierra\b", "la tierra"),
        (r"\bluz\b", "la luz"),
        (r"\boscuridad\b", "la oscuridad"),
        (r"\babismo\b", "el abismo"),
        (r"\bagua\b", "las aguas"),
        (r"\bmar\b", "el mar"),
        (r"\bmares\b", "los mares"),
        (r"\bsol\b", "el sol"),
        (r"\bluna\b", "la luna"),
        (r"\bestrella\b", "las estrellas"),

    ]

    for patron, reemplazo in reglas:
        texto = re.sub(patron, reemplazo, texto)

    return texto


def _verbos(texto):

    reglas = [

        (r"\by dijo Dios haya\b",
         "Y dijo Dios: «Haya"),

        (r"\by dijo Dios haya un\b",
         "Y dijo Dios: «Haya un"),

        (r"\by hubo\b",
         "», y hubo"),

        (r"\by vio Dios\b",
         "Y vio Dios"),

        (r"\by llamó Dios\b",
         "Y llamó Dios"),

    ]

    for patron, reemplazo in reglas:
        texto = re.sub(
            patron,
            reemplazo,
            texto,
            flags=re.IGNORECASE
        )

    return texto


def _orden(texto):

    reglas = [

        (r"\bDios hizo\b", "Dios hizo"),
        (r"\bDios creó\b", "Dios creó"),
        (r"\bDios dijo\b", "Dios dijo"),
        (r"\bDios vio\b", "Dios vio"),

        (r"\bser sobre\b",
         "alumbrar sobre"),

        (r"\ben pez mar\b",
         "sobre los peces del mar"),

        (r"\ben ave cielo\b",
         "sobre las aves del cielo"),

        (r"\ben todo la tierra\b",
         "sobre toda la tierra"),

    ]

    for patron, reemplazo in reglas:
        texto = re.sub(
            patron,
            reemplazo,
            texto,
            flags=re.IGNORECASE
        )

    return texto
# ------------------------------------------------------------
# Motor principal de fluidez
# ------------------------------------------------------------

def dar_fluidez(texto):

    if not texto:
        return ""

    texto = texto.strip()

    # 1. Reglas específicas
    for patron, reemplazo in REGLAS_FLUIDEZ:
        texto = re.sub(
            patron,
            reemplazo,
            texto,
            flags=re.IGNORECASE
        )

    # 2. Orden gramatical
    texto = _orden(texto)

    # 3. Verbos
    texto = _verbos(texto)

    # 4. Artículos
    texto = _articulos(texto)

    # 5. Limpieza
    texto = _limpiar(texto)

    # 6. Mayúscula inicial
    if texto:
        texto = texto[0].upper() + texto[1:]

    return texto


# ------------------------------------------------------------
# leyes_extra.py: reglas generales de español, aparte de las
# específicas de Génesis 1. Import defensivo: si no está el
# fichero junto a este, el motor sigue funcionando igual.
# ------------------------------------------------------------
try:
    from leyes_extra import LEYES_EXTRA
except Exception:
    LEYES_EXTRA = []


def _aplicar_leyes_extra(texto):
    for patron, reemplazo in LEYES_EXTRA:
        texto = re.sub(patron, reemplazo, texto, flags=re.IGNORECASE)
    return texto


def encuadrar(texto, libro=None, cap=None):
    """Punto de entrada que esperan otros scripts (p.ej. subir_ensamblado.py,
    con la firma encuadrar(texto, libro, cap)). libro/cap se aceptan por
    compatibilidad y para el día que haya reglas específicas por libro o
    capítulo; hoy no cambian el resultado, se aplican las mismas reglas a
    todo el Tanaj. Es dar_fluidez() + leyes_extra.py encima."""
    texto = dar_fluidez(texto)
    texto = _aplicar_leyes_extra(texto)
    return texto

