# -*- coding: utf-8 -*-
"""
preparar_diccionario_base.py — Paso 0.5 del Círculo.

ANTES: había que CONSEGUIR hebrew_dictionary_complete.json en otro lado
(indexado por palabra hebrea) y SUBIRLO a mano en la Capa 1.

AHORA: este paso lo arma solo, a partir de `lexico_hebreo.json` (el
Experto en hebreo que ya tienes, el mismo que usan curar_experto.py y
consultar_aprendi_http.py). Así la Capa 1 solo LEE el archivo que este
paso deja listo — sin botón de subida.

hebrew_dictionary_complete.json queda indexado por la PALABRA HEBREA
(que es lo que espera convertir_diccionario.py), con esta forma por
entrada:

    {
      "<palabra_hebrea>": {
          "strong": "H####",
          "translit": "...",
          "raiz": "...",
          "translation": "<gloss_en>",   # inglés, tal cual el léxico
          "translation_es": "<translation_es o vacío>"
      },
      ...
    }

Si el mismo hebreo aparece con varios Strong, se guarda el PRIMERO y el
resto se saltan (se resuelven después por Strong con las Capas 12/13/15
de curado — no se pierden, solo no entran acá).

⚠️ NOTA para Cristóbal: esto asume que `lexico_hebreo.json` es una
fuente suficiente para reconstruir hebrew_dictionary_complete.json. Si
la fuente original de ese archivo trae algo que el léxico del experto
no tiene (por ejemplo, más de una acepción por palabra), avisame y lo
ajustamos — no tengo a la vista convertir_diccionario.py para confirmar
al 100% el esquema que espera.
"""
import io
import json
import os
from pathlib import Path

BASE_DIR = Path(__file__).parent
RUTA_LEXICO = os.environ.get("RUTA_LEXICO", str(BASE_DIR / "lexico_hebreo.json"))
DESTINO = os.environ.get(
    "HEBREW_DICT_COMPLETE_PATH", str(BASE_DIR / "hebrew_dictionary_complete.json")
)


def _cargar_lexico():
    with io.open(RUTA_LEXICO, encoding="utf-8") as f:
        return json.load(f)


def _campo(entrada, *nombres):
    for n in nombres:
        v = entrada.get(n)
        if v:
            return v
    return ""


def construir():
    """Arma hebrew_dictionary_complete.json desde el léxico del experto.
    Devuelve (ruta, resumen)."""
    lex = _cargar_lexico()
    dic = {}
    saltadas = 0
    for strong, entrada in lex.items():
        if not isinstance(entrada, dict):
            continue
        heb = _campo(entrada, "hebreo", "heb", "word")
        if not heb:
            continue
        if heb in dic:
            saltadas += 1
            continue
        clave_strong = strong if str(strong).upper().startswith("H") else f"H{strong}"
        dic[heb] = {
            "strong": clave_strong,
            "translit": _campo(entrada, "translit", "transliteracion"),
            "raiz": _campo(entrada, "raiz", "root"),
            "translation": _campo(entrada, "gloss_en", "translation", "en"),
            "translation_es": _campo(entrada, "translation_es"),
        }
    with io.open(DESTINO, "w", encoding="utf-8") as f:
        json.dump(dic, f, ensure_ascii=False, indent=1)
    resumen = (
        f"completado: hebrew_dictionary_complete.json generado con {len(dic)} "
        f"palabras hebreas (desde {os.path.basename(RUTA_LEXICO)}). "
        f"{saltadas} formas repetidas se saltaron (mismo hebreo, otro Strong; "
        "se resuelven por Strong más adelante)."
    )
    return DESTINO, resumen


def main():
    try:
        ruta, resumen = construir()
    except FileNotFoundError:
        print(f"--- ERROR --- No encuentro el léxico del experto en {RUTA_LEXICO}.")
        return
    except Exception as e:  # pragma: no cover
        print(f"--- ERROR --- No pude armar el diccionario base: {e}")
        return
    print(resumen)
    print(f"Guardado en: {ruta}")


if __name__ == "__main__":
    main()
