# -*- coding: utf-8 -*-
"""
tanaj_core.py – Motor de traducción del Tanaj (núcleo puro).

Contiene toda la lógica de traducción palabra-por-palabra basada en
números Strong y morfología OSHB, sin dependencias de SQLite, Gradio,
ni extracción de archivos (PDF/TXT/JSON de entrada). Tanto app.py
(interfaz Gradio) como batch_translate_tanaj.py (script de traducción
masiva) importan este módulo para compartir el mismo motor.
"""

import os
import json
import logging
import re as _re
from pathlib import Path

# ----------------------------------------------------------------------
# Paths & constants
# ----------------------------------------------------------------------
BASE_DIR = Path(__file__).parent
DICTIONARY_PATH = os.environ.get(
    "DICTIONARY_PATH",
    str(BASE_DIR / "dictionary_hebrew_spanish.json")
)

# ----------------------------------------------------------------------
# Diccionario estático (clave = número Strong)
# ----------------------------------------------------------------------
def _normalize_strong(code: str) -> str:
    """Normaliza un número Strong a dígitos puros, p.ej. 'H7218' -> '7218',
    '7218' -> '7218'. Así las búsquedas funcionan sin importar el formato
    de origen."""
    if not code:
        return code
    code = str(code).strip().upper()
    if code and code[0] in ("H", "G") and code[1:].isdigit():
        return code[1:]
    return code


def load_dictionary(path: str = None) -> dict:
    """Carga el diccionario hebreo-español desde JSON.

    El archivo está indexado por número Strong, p.ej.:
        {"H8611": {"lemma": "...", "translation_es": "golpe", ...}, ...}

    Las claves se normalizan (sin prefijo H/G) para que la búsqueda
    funcione tenga o no el código que llama el prefijo.
    """
    dict_path = path or DICTIONARY_PATH
    try:
        with open(dict_path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        data = {_normalize_strong(k): v for k, v in raw.items()}
        logging.info("Dictionary loaded with %d entries", len(data))
        return data
    except Exception as e:
        logging.error("Failed to load dictionary: %s", e)
        return {}


def lookup_strong(strong_code: str, dictionary: dict = None):
    """Busca una entrada del diccionario por número Strong, con o sin
    prefijo H/G."""
    d = dictionary if dictionary is not None else DICTIONARY
    return d.get(_normalize_strong(strong_code))


def entry_translation(entry: dict) -> str:
    """Prefiere el campo de traducción en español, con fallback al inglés."""
    if not entry:
        return ""
    return entry.get("translation_es") or entry.get("translation") or ""


DICTIONARY = load_dictionary()

# ----------------------------------------------------------------------
# Partículas prefijo hebreas (campo "pre" en los objetos de palabra)
# ----------------------------------------------------------------------
PREFIX_TRANSLATIONS = {
    "b": "en",
    "k": "como",
    "l": "para",
    "m": "de",
    "c": "y",     # vav conjunctive
    "w": "y",     # vav conjunctive (alt. code)
    # NOTA: "d" (artículo definido) lo maneja spanish_article() con
    # concordancia real de género/número, en vez de un "el" plano.
}

# ----------------------------------------------------------------------
# Parseo de morfología (códigos estilo OpenScriptures/OSHB, p.ej. "HC/Vqw3ms")
# Permite aplicar concordancia gramatical real en vez de glosa literal.
# ----------------------------------------------------------------------
def parse_morph(morph_code: str):
    """
    Parsea un código de morfología como 'HNcmsc' o 'HC/Vqw3ms' (compuesto,
    prefijo + palabra principal) en una lista de dicts con pos/gender/
    number/etc. Tolerante a piezas faltantes/desconocidas — los campos sin
    match quedan en None.
    """
    if not morph_code:
        return []
    code = morph_code[1:] if morph_code.startswith("H") else morph_code
    parsed = []
    for part in code.split("/"):
        if not part:
            continue
        pos = part[0]
        rest = part[1:]
        info = {"pos": pos, "raw": part}
        if pos == "N":
            m = _re.match(r'^([cgp])?([mfbc])?([sdp])?([acd])?$', rest)
            if m:
                info.update(type=m.group(1), gender=m.group(2), number=m.group(3), state=m.group(4))
        elif pos == "A":
            m = _re.match(r'^a?([mfbc])?([sdp])?([acd])?$', rest)
            if m:
                info.update(gender=m.group(1), number=m.group(2), state=m.group(3))
        elif pos == "V":
            m = _re.match(r'^([a-zA-Z])([pqiwhjvrsa])([123])?([mfc])?([sdp])?$', rest)
            if m:
                info.update(stem=m.group(1), aspect=m.group(2), person=m.group(3),
                            gender=m.group(4), number=m.group(5))
        elif pos == "S":
            m = _re.match(r'^p?([123])([mfc])?([sdp])?$', rest)
            if m:
                info.update(person=m.group(1), gender=m.group(2), number=m.group(3))
        elif pos == "T":
            info["subtype"] = rest
        elif pos == "P":
            m = _re.match(r'^p?([123])?([mfc])?([sdp])?$', rest)
            if m:
                info.update(person=m.group(1), gender=m.group(2), number=m.group(3))
        parsed.append(info)
    return parsed


def spanish_article(gender, number):
    """Artículo definido en español que concuerda con género/número hebreo
    ('b'/'c'/None por defecto masculino, 'd'=dual cuenta como plural)."""
    g = "f" if gender == "f" else "m"
    n = "p" if number in ("p", "d") else "s"
    return {("m", "s"): "el", ("m", "p"): "los",
            ("f", "s"): "la", ("f", "p"): "las"}[(g, n)]


# Sufijo pronominal -> adjetivo posesivo ("su casa" = his/her/their house;
# los posesivos en español no inflectan por género del poseedor, solo por
# número, aproximado aquí de forma simple para tú/vosotros).
SUFFIX_POSSESSIVE = {
    ("1", "s"): "mi", ("1", "p"): "nuestro",
    ("2", "s"): "tu", ("2", "p"): "vuestro",
    ("3", "s"): "su", ("3", "p"): "su",
}

# Sufijo pronominal -> pronombre objeto de preposición ("con él" = with him)
SUFFIX_OBJECT_PRONOUN = {
    ("1", None, "s"): "mí", ("2", None, "s"): "ti",
    ("3", "m", "s"): "él", ("3", "f", "s"): "ella", ("3", None, "s"): "él",
    ("1", None, "p"): "nosotros", ("2", None, "p"): "vosotros",
    ("3", "m", "p"): "ellos", ("3", "f", "p"): "ellas", ("3", None, "p"): "ellos",
}

# ----------------------------------------------------------------------
# Núcleo de traducción
# ----------------------------------------------------------------------
def pluralize_es(word: str) -> str:
    """Pluralización básica en español para una glosa que vino singular
    del diccionario pero cuya morfología hebrea marca plural."""
    if not word:
        return word
    if word.endswith("z"):
        return word[:-1] + "ces"
    if word[-1] in "aeiouAEIOU":
        return word + "s"
    return word + "es"


def translate_word(palabra: dict):
    """
    Traduce un objeto de palabra analizada, p.ej.:
        {"t": "בְּבָבֶֽל", "s": ["894"], "pre": ["b"], "m": "HR/Np"}
    Aplica gramática española básica (concordancia de artículo, marcador de
    objeto silencioso, pronombre relativo, sufijos posesivos/pronombre
    objeto) usando el código de morfología. Devuelve
    (translated_str, missing_strong_list, main_morph) donde main_morph es
    la info morfológica parseada del sustantivo/adjetivo/verbo principal
    (usada por translate_book_json para insertar "de" en cadenas constructas).
    """
    missing = []
    morph_parts = parse_morph(palabra.get("m", ""))
    main_morph = next((p for p in reversed(morph_parts) if p["pos"] in ("N", "A", "V", "P")), None)
    suffix_morph = next((p for p in morph_parts if p["pos"] == "S"), None)
    particle_morph = next((p for p in morph_parts if p["pos"] == "T"), None)
    strongs = palabra.get("s", []) or []

    # --- prefijos: conjunción/preposición/artículo definido ---
    prefix_words = []
    for p in palabra.get("pre", []) or []:
        if p == "d" and main_morph and main_morph["pos"] in ("N", "A"):
            prefix_words.append(spanish_article(main_morph.get("gender"), main_morph.get("number")))
        else:
            prefix_words.append(PREFIX_TRANSLATIONS.get(p, p))

    # --- partículas: marcador de objeto (silencioso) / pronombre relativo ('que') ---
    # Tienen prioridad sobre la búsqueda en diccionario aunque traigan un
    # número Strong, porque no tienen traducción léxica independiente.
    if particle_morph:
        subtype = particle_morph.get("subtype", "")
        if subtype == "o":       # marcador de objeto (את) — silencioso en español
            return " ".join(prefix_words), [], main_morph
        if subtype == "r":       # pronombre relativo (אשר) — "que"
            return " ".join(prefix_words + ["que"]), [], main_morph

    # --- palabras de solo sufijo (p.ej. sufijo pronominal separado "לו" = "to him") ---
    if suffix_morph and not strongs:
        key = (suffix_morph.get("person"), suffix_morph.get("gender"), suffix_morph.get("number"))
        pronoun = SUFFIX_OBJECT_PRONOUN.get(key) or SUFFIX_OBJECT_PRONOUN.get(
            (suffix_morph.get("person"), None, suffix_morph.get("number"))) or "él"
        return " ".join(prefix_words + [pronoun]), missing, main_morph

    # --- búsqueda principal en diccionario ---
    if strongs:
        translated_strongs = []
        for s in strongs:
            entry = lookup_strong(s)
            if entry:
                t = entry_translation(entry)
                if t:
                    translated_strongs.append(t)
                else:
                    translated_strongs.append(palabra.get("t", s))
                    missing.append(s)
            else:
                translated_strongs.append(palabra.get("t", s))
                missing.append(s)
        word_translation = " ".join(translated_strongs)
        # Pluraliza una glosa singular del diccionario cuando la morfología
        # hebrea marca este sustantivo/adjetivo como plural (se omite si va
        # a llevar sufijo, ese camino ya devuelve su propia frase).
        if (not missing and not suffix_morph and main_morph
                and main_morph["pos"] in ("N", "A") and main_morph.get("number") == "p"):
            word_translation = pluralize_es(word_translation)
    else:
        word_translation = palabra.get("t", "")

    # --- adjunta el sufijo a la misma palabra: posesivo antes de un
    # sustantivo/adjetivo ("su trono" = his throne), pronombre objeto
    # después de una preposición/verbo ("con él" = with him). El sufijo
    # completa la frase, así que devolvemos main_morph=None: el llamador
    # NO debe tratarlo también como cadena constructa abierta que necesita
    # un "de" después (se duplicaría). ---
    if suffix_morph and strongs:
        carrier_morph = next((p for p in morph_parts if p["pos"] in ("R", "N", "A", "V", "P")), None)
        person, gender, number = suffix_morph.get("person"), suffix_morph.get("gender"), suffix_morph.get("number")
        if carrier_morph and carrier_morph["pos"] in ("N", "A"):
            poss = SUFFIX_POSSESSIVE.get((person, number)) or "su"
            return " ".join(prefix_words + [poss, word_translation]), missing, None
        else:
            pronoun = SUFFIX_OBJECT_PRONOUN.get((person, gender, number)) or SUFFIX_OBJECT_PRONOUN.get(
                (person, None, number)) or "él"
            return " ".join(prefix_words + [word_translation, pronoun]), missing, None

    return " ".join(w for w in prefix_words + [word_translation] if w), missing, main_morph


def _iter_verses(node, chapter=None):
    """
    Recorre recursivamente una estructura JSON de 'libro analizado' y
    devuelve dicts de versículo (cualquier dict que contenga una lista
    'palabras'), sin importar cuán anidados estén bajo capitulos/versiculos/
    etc. Devuelve (chapter, verse_dict).
    """
    if isinstance(node, dict):
        next_chapter = node.get("capitulo", chapter)
        if "palabras" in node and isinstance(node["palabras"], list):
            yield next_chapter, node
        else:
            for value in node.values():
                yield from _iter_verses(value, next_chapter)
    elif isinstance(node, list):
        for item in node:
            yield from _iter_verses(item, chapter)


def is_book_json(data) -> bool:
    """Detecta si un JSON parseado parece un archivo 'libro analizado'
    (es decir, contiene al menos un versículo con una lista 'palabras')."""
    for _ in _iter_verses(data):
        return True
    return False


def translate_book_json(data):
    """
    Traduce una estructura JSON completa de 'libro analizado'.
    Devuelve (translated_str, missing_strong_list) donde translated_str
    tiene una línea por versículo, prefijada con capítulo:versículo cuando
    está disponible.
    """
    lines = []
    missing_all = []

    for chapter, verse in _iter_verses(data):
        verse_words = []
        palabras = verse.get("palabras", [])
        for idx, palabra in enumerate(palabras):
            translated_word, missing, main_morph = translate_word(palabra)
            missing_all.extend(missing)
            if not translated_word:
                continue
            # Cadena constructa hebrea ("melek yehuda" = "king of Judah"):
            # si esta palabra es un sustantivo/adjetivo en estado constructo
            # y sigue otra palabra, se inserta "de" para que se lea natural
            # en español.
            if (main_morph and main_morph.get("state") == "c"
                    and main_morph["pos"] in ("N", "A")
                    and idx + 1 < len(palabras)):
                translated_word = f"{translated_word} de"
            verse_words.append(translated_word)

        verse_text = " ".join(w for w in verse_words if w)
        n = verse.get("n")
        if chapter is not None and n is not None:
            lines.append(f"{chapter}:{n} {verse_text}")
        elif n is not None:
            lines.append(f"{n}. {verse_text}")
        else:
            lines.append(verse_text)

    return "\n".join(lines), missing_all


def regenerate_legacy_translations(legacy_data, analizado_data):
    """
    Corrige un archivo de libro traducido antiguo (lista de {"n","he","es"}
    versículos, donde "es" venía de una búsqueda de diccionario rota, llena
    de relleno como "correctamente"/"cercanía"/"sí mismo") regenerando el
    "es" de cada versículo a partir de la entrada correspondiente en el
    archivo analizado (que tiene números Strong y morfología reales por
    palabra), emparejados por número de versículo.

    Devuelve (fixed_legacy_data, stats) donde stats trae los conteos de
    versículos emparejados/sin emparejar y la lista combinada de números
    Strong sin traducción.
    """
    # Indexa versículos del analizado por (capítulo, n) y por n solo como respaldo
    analizado_by_key = {}
    analizado_by_n = {}
    for chapter, verse in _iter_verses(analizado_data):
        n = verse.get("n")
        if n is None:
            continue
        analizado_by_key[(chapter, n)] = verse
        analizado_by_n.setdefault(n, verse)

    def _fix_verse_list(verses, chapter=None):
        matched, unmatched = 0, 0
        missing_all = []
        for v in verses:
            if not isinstance(v, dict) or "n" not in v:
                continue
            n = v.get("n")
            analizado_verse = analizado_by_key.get((chapter, n)) or analizado_by_n.get(n)
            if analizado_verse is None:
                unmatched += 1
                continue
            missing = []
            words = []
            palabras = analizado_verse.get("palabras", [])
            for idx, palabra in enumerate(palabras):
                tw, miss, main_morph = translate_word(palabra)
                missing.extend(miss)
                if not tw:
                    continue
                if (main_morph and main_morph.get("state") == "c"
                        and main_morph["pos"] in ("N", "A") and idx + 1 < len(palabras)):
                    tw = f"{tw} de"
                words.append(tw)
            v["es"] = " ".join(words)
            matched += 1
            missing_all.extend(missing)
        return matched, unmatched, missing_all

    total_matched, total_unmatched, missing_all = 0, 0, []

    if isinstance(legacy_data, list):
        m, u, miss = _fix_verse_list(legacy_data)
        total_matched += m
        total_unmatched += u
        missing_all.extend(miss)
    elif isinstance(legacy_data, dict):
        # Recorre la estructura buscando listas de versículos {"n","he","es"}
        def _walk(node, chapter=None):
            nonlocal total_matched, total_unmatched, missing_all
            if isinstance(node, dict):
                next_chapter = node.get("capitulo", chapter)
                for v in node.values():
                    _walk(v, next_chapter)
            elif isinstance(node, list):
                if node and isinstance(node[0], dict) and "es" in node[0] and "n" in node[0]:
                    m, u, miss = _fix_verse_list(node, chapter)
                    total_matched += m
                    total_unmatched += u
                    missing_all.extend(miss)
                else:
                    for item in node:
                        _walk(item, chapter)
        _walk(legacy_data)

    stats = {"matched": total_matched, "unmatched": total_unmatched, "missing_strong": sorted(set(missing_all))}
    return legacy_data, stats


def translate_text(raw_text: str):
    """
    Traduce texto hebreo en formato de tokens planos.
    Formato de token esperado: PALABRA|STRONG o solo STRONG.
    Devuelve:
        translated_str (str), missing_strong (list)

    NOTA (fix): antes buscaba directamente en DICTIONARY.get(strong) sin
    normalizar el código (así que "H7218" nunca coincidía con la clave
    normalizada "7218") y usaba entry["translation"] en vez de preferir
    translation_es. Ahora usa lookup_strong()/entry_translation() igual
    que translate_word(), consistente con el resto del motor.
    """
    tokens = raw_text.split()
    translated = []
    missing = []

    for token in tokens:
        # Separa el posible patrón PALABRA|STRONG
        if "|" in token:
            _, strong = token.rsplit("|", 1)
        else:
            strong = token

        entry = lookup_strong(strong)
        if entry:
            t = entry_translation(entry)
            if t:
                translated.append(t)
            else:
                translated.append(token)
                missing.append(strong)
        else:
            # fallback: conserva el token original para visibilidad
            translated.append(token)
            missing.append(strong)

    return " ".join(translated), missing
