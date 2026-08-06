# -*- coding: utf-8 -*-
"""
Tanakh Translator – Gradio interface with Supabase integration.
"""

import html
import os
import json
import logging
import re
import shutil
import sys
import tempfile
import threading
import time
import unicodedata
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

import gradio as gr

# PDF extraction – primary library, fallback to PyPDF2 if needed
try:
    from pdfminer.high_level import extract_text as pdf_extract_text
except Exception:  # pragma: no cover
    def pdf_extract_text(file_path: str) -> str:
        """Fallback PDF extraction using PyPDF2."""
        from PyPDF2 import PdfReader

        reader = PdfReader(file_path)
        text = ""
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text
        return text

# PDF generation
from weasyprint import HTML as WeasyHTML

# Generación de PDFs por libro (estilo antiguo, letras doradas)
from generar_pdfs_tanaj import (
    iniciar_generacion_pdfs,
    consultar_estado_pdf,
    obtener_zip_disponible,
)

# Local theme utilities
from gradio_theme_fenix import apply_fenix_theme, FENIX_CSS, fenix_header, fenix_footer
from reino_puertas import (
    estado_inicial as _reino_estado_inicial,
    render_puertas as _reino_render,
    abrir_puerta as _reino_abrir_puerta,
    iluminar_reino_dorado as _reino_iluminar_dorado,
    generar_audio_oracion as _reino_generar_audio,
)

# Voz del Círculo: genera el audio desde el texto que TÚ escribes.
from circulo_audio import generar_audio_circulo
# Tribus reales para pintar la puerta que le toca a cada capa.
from reino_puertas import TRIBUS as _TRIBUS_CAPAS
import curar_experto as _curar_exp  # curar huecos con el léxico del experto (sin IA)
import preparar_diccionario_base as _dic05  # Paso 0.5: arma hebrew_dictionary_complete.json solo, sin subida manual

# Motor de encaje gramatical IA en cascada (NVIDIA NIM + Cerebras de respaldo).
# Import opcional: si falta el módulo o sus dependencias, el resto del app
# sigue funcionando igual y esa sección solo muestra un aviso.
try:
    import ia_encuadrado
    _IA_ENCUADRADO_OK = True
    _IA_ENCUADRADO_ERROR = None
except Exception as _e:  # pragma: no cover
    ia_encuadrado = None
    _IA_ENCUADRADO_OK = False
    _IA_ENCUADRADO_ERROR = str(_e)

# Supabase client
from supabase import create_client, Client

# ----------------------------------------------------------------------
# Logging configuration
# ----------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("app.log", encoding="utf-8")
    ]
)

# ----------------------------------------------------------------------
# Paths & constants
# ----------------------------------------------------------------------
BASE_DIR = Path(__file__).parent
UPLOAD_DIR = Path("/tmp/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Supabase configuration (read from environment)
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")
if not SUPABASE_URL or not SUPABASE_KEY:
    logging.error("Supabase credentials not set in environment.")
    raise RuntimeError("Supabase URL and KEY must be set as environment variables.")
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# ----------------------------------------------------------------------
# Lista maestra: los 39 libros del Tanaj, en orden canónico.
# Se usa para que el desplegable SIEMPRE muestre los 39, aunque un libro
# todavía no tenga filas cargadas en Supabase (en cuyo caso "Cargar texto"
# mostrará el error correspondiente en vez de fallar en silencio).
# ----------------------------------------------------------------------
TANAKH_39_BOOKS = [
    "Génesis", "Éxodo", "Levítico", "Números", "Deuteronomio",
    "Josué", "Jueces", "Rut", "1 Samuel", "2 Samuel",
    "1 Reyes", "2 Reyes", "1 Crónicas", "2 Crónicas",
    "Esdras", "Nehemías", "Ester", "Job", "Salmos",
    "Proverbios", "Eclesiastés", "Cantares", "Isaías",
    "Jeremías", "Lamentaciones", "Ezequiel", "Daniel",
    "Oseas", "Joel", "Amós", "Abdías", "Jonás", "Miqueas",
    "Nahúm", "Habacuc", "Sofonías", "Hageo", "Zacarías", "Malaquías",
]

# ----------------------------------------------------------------------
# Alias por libro: nombres en inglés, variantes sin tilde, abreviaturas,
# etc. Esto cubre los restos de "English leakage" que pudieron quedar
# guardados en Supabase (p. ej. "Ecclesiastes" en vez de "Eclesiastés",
# "Esther" en vez de "Ester"). La comparación ya ignora tildes/mayúsculas
# (ver _normalize_book_name), así que aquí no hace falta poner tildes.
# ----------------------------------------------------------------------
BOOK_ALIASES = {
    "Génesis": ["genesis"],
    "Éxodo": ["exodo", "exodus"],
    "Levítico": ["levitico", "leviticus"],
    "Números": ["numeros", "numbers"],
    "Deuteronomio": ["deuteronomy"],
    "Josué": ["josue", "joshua"],
    "Jueces": ["judges"],
    "Rut": ["ruth"],
    "1 Samuel": ["i samuel", "primero samuel", "primer samuel"],
    "2 Samuel": ["ii samuel", "segundo samuel"],
    "1 Reyes": ["1 kings", "i reyes", "i kings", "primero reyes"],
    "2 Reyes": ["2 kings", "ii reyes", "ii kings", "segundo reyes"],
    "1 Crónicas": ["1 cronicas", "1 chronicles", "i cronicas", "i chronicles"],
    "2 Crónicas": ["2 cronicas", "2 chronicles", "ii cronicas", "ii chronicles"],
    "Esdras": ["ezra"],
    "Nehemías": ["nehemias", "nehemiah"],
    "Ester": ["esther"],
    "Job": ["job"],
    "Salmos": ["salmo", "psalms", "psalm"],
    "Proverbios": ["proverbs"],
    "Eclesiastés": ["eclesiastes", "ecclesiastes", "qohelet", "qoheleth"],
    "Cantares": ["cantar de los cantares", "song of songs", "song of solomon", "canticles"],
    "Isaías": ["isaias", "isaiah"],
    "Jeremías": ["jeremias", "jeremiah"],
    "Lamentaciones": ["lamentations"],
    "Ezequiel": ["ezekiel"],
    "Daniel": [],
    "Oseas": ["hosea"],
    "Joel": [],
    "Amós": ["amos"],
    "Abdías": ["abdias", "obadiah"],
    "Jonás": ["jonas", "jonah"],
    "Miqueas": ["micah"],
    "Nahúm": ["nahum"],
    "Habacuc": ["habakkuk"],
    "Sofonías": ["sofonias", "zephaniah"],
    "Hageo": ["haggai"],
    "Zacarías": ["zacarias", "zechariah"],
    "Malaquías": ["malaquias", "malachi"],
}

# ----------------------------------------------------------------------
# Helper functions
# ----------------------------------------------------------------------
def log_history(source_type: str, source_length: int, output_format: str):
    """Insert a new record into the Supabase 'history' table."""
    try:
        supabase.table("history").insert({
            "timestamp": datetime.utcnow().isoformat(),
            "source_type": source_type,
            "source_length": source_length,
            "output_format": output_format
        }).execute()
        logging.info(
            "Logged translation to Supabase: %s, %d chars, format %s",
            source_type, source_length, output_format
        )
    except Exception as e:
        logging.error("Failed to log to Supabase: %s", e)

def extract_text_from_file(file_path: str):
    """Extract plain text from .txt, .pdf or .json files."""
    ext = Path(file_path).suffix.lower()
    if ext == ".txt":
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()
    if ext == ".pdf":
        try:
            return pdf_extract_text(file_path)
        except Exception as e:
            logging.error("PDF extraction error: %s", e)
            raise ValueError("Error extracting text from PDF")
    if ext == ".json":
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and "translation" in data:
                return {"__literal_json__": data}
            if isinstance(data, dict) and "text" in data:
                return data["text"]
            raise ValueError("JSON structure not recognized")
        except Exception as e:
            logging.error("JSON extraction error: %s", e)
            raise ValueError("Error extracting text from JSON")
    raise ValueError("Unsupported file type")

def load_static_dictionary():
    """Load the static dictionary from the path defined in env var."""
    dict_path = os.environ.get(
        "DICTIONARY_PATH",
        str(BASE_DIR / "diccionario_hebrew_spanish.json")
    )
    try:
        with open(dict_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logging.error("Failed to load dictionary: %s", e)
        return {}

STATIC_DICT = load_static_dictionary()

def translate_word(word: str):
    """Return the Spanish translation and note for a Hebrew word (o número de Strong)."""
    entry = STATIC_DICT.get(word)
    if entry:
        # El diccionario trae "translation" (inglés) y "translation_es" (español).
        # La app es hebreo -> español, así que usamos translation_es; si alguna
        # entrada no la trajera, caemos a "translation" para no perder la palabra.
        es = entry.get("translation_es") or entry.get("translation", "")
        # Igual con la nota: "note_es" (español, generada con traducir_notas.py)
        # si existe; si no, cae al "note" original en inglés.
        nota = entry.get("note_es") or entry.get("note", "")
        return es, nota
    return "", ""

def translate_text_literal(text: str):
    """
    Translate word‑by‑word using the static dictionary.
    Returns translated text and a list of words that were not found.
    """
    missing = []
    translated_words = []
    for token in text.split():
        trans, _ = translate_word(token)
        if trans:
            translated_words.append(trans)
        else:
            missing.append(token)
            translated_words.append(token)  # keep original for visibility
    return " ".join(translated_words), missing

def apply_faithful_logic(translated: str):
    """Ya no se fuerza ningún nombre. El texto fluye tal como sale del
    hebreo, sin sustituir títulos por nombres propuestos. Se mantiene la
    función para no romper las llamadas existentes."""
    return translated

_PAZ_CONTEXT_TRIGGERS = ("unión", "union", "plenitud", "retorno")

def _replace_paz_with_shalom(text: str) -> str:
    """
    Sustituye "paz" por "Shalom" solo dentro de las frases donde también
    aparece "unión", "plenitud" o "retorno" — Shalom implica la paz
    total/plenitud, no cualquier mención suelta de "paz".
    """
    # Se divide en frases conservando los separadores para reconstruir
    # el texto exacto (puntos, comas, punto y coma, dos puntos, saltos).
    parts = re.split(r"([.,;:\n]+)", text)
    for i in range(0, len(parts), 2):
        phrase = parts[i]
        low = phrase.lower()
        if "paz" in low and any(trigger in low for trigger in _PAZ_CONTEXT_TRIGGERS):
            parts[i] = re.sub(r"\bpaz\b", "Shalom", phrase, flags=re.IGNORECASE)
    return "".join(parts)

_DOUBLE_ARTICLE_PATTERN = re.compile(r"\b(el|los|la|las)\s+(el|los|la|las)\b", re.IGNORECASE)

def fix_double_articles(text: str) -> str:
    """
    Corrige el error recurrente del diccionario palabra-por-palabra donde
    queda un artículo suelto pegado a otro artículo ya correcto del
    sustantivo siguiente, p. ej. "el la tierra" -> "la tierra",
    "la el hombre" -> "el hombre", "el el cielo" -> "el cielo".

    Se conserva el SEGUNDO artículo (el que va pegado al sustantivo, con
    el género/número correctos) y se descarta el primero, preservando la
    mayúscula inicial si la frase empezaba ahí. Se repite hasta que no
    queden pares duplicados (por si acaso llegan tres seguidos).
    """
    def _repl(m):
        primero, segundo = m.group(1), m.group(2)
        if primero[0].isupper():
            return segundo[0].upper() + segundo[1:]
        return segundo

    result = text
    anterior = None
    while result != anterior:
        anterior = result
        result = _DOUBLE_ARTICLE_PATTERN.sub(_repl, result)
    return result


    """
    Create a temporary file with the requested output format.
    Returns the absolute path to the file.
    """
    tmp_dir = tempfile.mkdtemp()
    filename = f"translation.{output_format.lower()}"
    file_path = os.path.join(tmp_dir, filename)

    if output_format == "TXT":
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(translated)

    elif output_format == "JSON":
        payload = {"translation": translated, "missing_words": missing}
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    elif output_format == "PDF":
        translated_html_body = translated.replace("\n", "<br>")
        html_content = f"""
        <html>
        <head>
            <style>
                @page {{ margin: 0; }}
                body {{
                    font-family: Georgia, 'Times New Roman', serif;
                    margin: 0;
                    background: #00FFFF;
                }}
                /* Doble fondo turquesa: dos tonos a modo de marco */
                .marco-exterior {{
                    background: #00FFFF;
                    padding: 22px;
                }}
                .marco-interior {{
                    background: linear-gradient(180deg, #00e0e0 0%, #00FFFF 100%);
                    border: 3px solid #7A6789;
                    border-radius: 16px;
                    padding: 26px;
                }}
                .hoja {{
                    background: #FFFDF5;
                    border: 2px solid #9A7125;
                    border-radius: 10px;
                    padding: 40px;
                }}
                h2 {{
                    color: #9A7125;
                    text-align: center;
                    margin-top: 0;
                }}
                p {{
                    color: #3a2f45;
                    line-height: 1.7;
                    font-size: 14px;
                }}
                .missing {{ color: #7A6789; font-weight: bold; }}
            </style>
        </head>
        <body>
            <div class="marco-exterior">
                <div class="marco-interior">
                    <div class="hoja">
                        <h2>Traducción</h2>
                        <p>{translated_html_body}</p>
                    </div>
                </div>
            </div>
        </body>
        </html>
        """
        weasy_html = WeasyHTML(string=html_content)
        weasy_html.write_pdf(file_path)

    else:
        raise ValueError("Unsupported output format")

    return file_path

def _normalize_book_name(name: str) -> str:
    """Lowercase, strip accents, and turn '_'/'-' into spaces, so
    'Amós', 'Amos', 'I_Chronicles' and 'i-chronicles' all compare equal."""
    if not name:
        return ""
    decomposed = unicodedata.normalize("NFKD", name)
    without_accents = "".join(c for c in decomposed if not unicodedata.combining(c))
    without_separators = re.sub(r"[_\-]+", " ", without_accents)
    collapsed = re.sub(r"\s+", " ", without_separators)
    return collapsed.strip().lower()

def fetch_texts_from_db():
    """
    Build the dropdown choices for the 39 books of the Tanakh.
    The list ALWAYS shows all 39, in canonical order, regardless of which
    ones already have rows in the Supabase 'traducciones' table.

    Matching against what's actually stored in the 'libro' column is done
    ignoring accents/case (Supabase may have "Amos" while our canonical
    label is "Amós"), but the dropdown VALUE always keeps the exact raw
    string from Supabase, so "Cargar texto" queries with .eq("libro", ...)
    still match correctly.
    """
    raw_books = set()
    try:
        # Rápido: pide a Postgres el DISTINCT ya calculado (1 sola petición),
        # en vez de bajar la tabla entera fila por fila. Requiere esta función
        # en el SQL editor de Supabase:
        #
        #   create or replace function libros_distintos()
        #   returns table(libro text) language sql stable as
        #   $$ select distinct libro from traducciones order by libro; $$
        resp = supabase.rpc("libros_distintos", {}).execute()
        for rec in (resp.data or []):
            libro = rec.get("libro")
            if libro:
                raw_books.add(libro)
    except Exception as e:
        logging.warning("RPC 'libros_distintos' no disponible (%s); usando paginado de respaldo.", e)
        # Respaldo: el método viejo, paginado, por si aún no creaste la función RPC.
        try:
            batch_size = 1000
            offset = 0
            while True:
                resp = (
                    supabase.table("traducciones")
                    .select("libro")
                    .order("libro")
                    .range(offset, offset + batch_size - 1)
                    .execute()
                )
                rows = resp.data or []
                if not rows:
                    break
                for rec in rows:
                    libro = rec.get("libro")
                    if libro:
                        raw_books.add(libro)
                if len(rows) < batch_size:
                    break
                offset += batch_size
        except Exception as e2:
            logging.error("Exception while fetching texts: %s", e2)
            raw_books = set()

    # Mapa: nombre normalizado (sin tildes, minúsculas) -> valor exacto en Supabase
    normalized_to_raw = {_normalize_book_name(b): b for b in raw_books}

    choices = []
    matched_normalized = set()
    for libro in TANAKH_39_BOOKS:
        candidatos = [libro] + BOOK_ALIASES.get(libro, [])
        raw_value = None
        matched_norm = None
        for candidato in candidatos:
            norm = _normalize_book_name(candidato)
            if norm in normalized_to_raw:
                raw_value = normalized_to_raw[norm]
                matched_norm = norm
                break
        if raw_value is not None:
            choices.append((f"✅ {libro}", raw_value))
            matched_normalized.add(matched_norm)
        else:
            choices.append((f"⛔ {libro} (sin datos)", libro))

    # Libros en Supabase que no coinciden (ni por tilde/mayúscula/alias) con
    # ningún nombre de la lista estándar: se muestran igual, al final.
    for norm, raw_value in sorted(normalized_to_raw.items()):
        if norm not in matched_normalized:
            choices.append((f"✅ {raw_value} (fuera de lista estándar)", raw_value))

    return choices

def load_text_by_id(libro: str):
    """
    Retrieve the full 'encuadrado' text (the user's latest, careful
    translation) for the given book from the 'traducciones' table,
    ordered by chapter and verse, and joined into a single text block
    with "capitulo:verso" references.

    Paginated in batches, since books like Salmos can have well over
    1000 rows and Supabase/PostgREST caps a single response's row count
    regardless of the .limit() requested.
    """
    try:
        records = []
        batch_size = 1000
        offset = 0
        while True:
            resp = (
                supabase.table("traducciones")
                .select("capitulo, verso, es")
                .eq("libro", libro)
                .eq("modo", "encuadrado")
                .order("capitulo")
                .order("verso")
                .range(offset, offset + batch_size - 1)
                .execute()
            )
            rows = resp.data or []
            records.extend(rows)
            if len(rows) < batch_size:
                break
            offset += batch_size

        if not records:
            raise ValueError(f"No se encontró el modo 'encuadrado' para {libro}")
        lines = [
            f"{rec['capitulo']}:{rec['verso']} {rec.get('es', '')}"
            for rec in records
        ]
        return "\n".join(lines)
    except Exception as e:
        logging.error("Exception while loading text: %s", e)
        raise ValueError("Error loading text from database")

# ----------------------------------------------------------------------
# Buscador de palabra: encuentra todas las frases (versículos) guardadas
# en modo 'encuadrado' que contienen una palabra dada, las muestra en una
# tabla editable, y permite guardar los cambios de vuelta en Supabase.
# ----------------------------------------------------------------------
def search_phrases(palabra: str, libro_filtro: str):
    """
    Busca en la tabla 'traducciones' (modo='encuadrado') todas las filas
    cuyo texto ('es') contenga la palabra dada (sin distinguir mayúsculas/
    minúsculas). Si se indica libro_filtro, limita la búsqueda a libros
    cuyo nombre contenga ese texto (también sin distinguir mayúsculas).
    Devuelve una lista de filas [libro, capitulo, verso, texto] lista
    para un gr.Dataframe, más un mensaje de estado.
    """
    if not palabra or not palabra.strip():
        return [], "⚠️ Escribe una palabra para buscar."
    palabra = palabra.strip()

    try:
        rows_out = []
        batch_size = 1000
        offset = 0
        while True:
            query = (
                supabase.table("traducciones")
                .select("libro, capitulo, verso, es")
                .eq("modo", "encuadrado")
                .ilike("es", f"%{palabra}%")
                .order("libro")
                .order("capitulo")
                .order("verso")
                .range(offset, offset + batch_size - 1)
            )
            if libro_filtro and libro_filtro.strip():
                query = query.ilike("libro", f"%{libro_filtro.strip()}%")
            resp = query.execute()
            rows = resp.data or []
            rows_out.extend(rows)
            if len(rows) < batch_size:
                break
            offset += batch_size

        if not rows_out:
            return [], f"No se encontraron frases con «{palabra}»."

        data = [
            [r.get("libro"), r.get("capitulo"), r.get("verso"), r.get("es", ""), r.get("es", "")]
            for r in rows_out
        ]
        return data, (
            f"✅ {len(data)} frase(s) encontradas con «{palabra}». "
            "Edita el texto directamente en la columna «Después», o pulsa "
            "'🤖 Sugerir con IA' para que proponga un cambio, y luego "
            "'Guardar cambios' cuando estés conforme."
        )
    except Exception as e:
        logging.error("Error buscando palabra: %s", e)
        return [], f"❌ Error al buscar: {e}"

def guardar_cambios_busqueda(tabla):
    """
    Recibe el contenido actual del gr.Dataframe de resultados (columnas
    Libro, Capítulo, Verso, Texto) y actualiza en Supabase, tabla
    'traducciones' modo='encuadrado', la columna 'es' de cada fila,
    identificando el versículo exacto por libro+capitulo+verso.
    """
    if tabla is None:
        return "⚠️ No hay datos para guardar."

    if hasattr(tabla, "values"):
        filas = tabla.values.tolist()
    else:
        filas = tabla

    if not filas:
        return "⚠️ No hay filas para guardar."

    actualizadas = 0
    errores = []
    for fila in filas:
        try:
            libro, capitulo, verso, es = fila[0], fila[1], fila[2], fila[4]
            if libro is None or capitulo is None or verso is None:
                continue
            (
                supabase.table("traducciones")
                .update({"es": es})
                .eq("libro", libro)
                .eq("capitulo", int(capitulo))
                .eq("verso", int(verso))
                .eq("modo", "encuadrado")
                .execute()
            )
            actualizadas += 1
        except Exception as e:
            errores.append(str(e))

    msg = f"✅ Guardadas {actualizadas} fila(s) en Supabase."
    if errores:
        msg += f"\n⚠️ {len(errores)} error(es): " + "; ".join(errores[:3])
    return msg

# ----------------------------------------------------------------------
# Reemplazo masivo de palabra ("de un plumazo"): busca una palabra en
# TODAS las frases ya guardadas (modo='encuadrado') y la cambia por otra,
# solo coincidencias de palabra completa (no dentro de otras palabras,
# p. ej. "tierra" no toca "tierras"), sin distinguir mayúsculas/minúsculas.
# Cuenta cuántas frases y cuántas veces se reemplazó.
# ----------------------------------------------------------------------
def _reemplazar_palabra_completa(texto: str, palabra_buscar: str, palabra_nueva: str):
    """Reemplaza SOLO coincidencias de palabra completa (case-insensitive).
    Devuelve (texto_nuevo, veces_reemplazada)."""
    patron = re.compile(r"\b" + re.escape(palabra_buscar) + r"\b", re.IGNORECASE)
    return patron.subn(palabra_nueva, texto)

def reemplazo_masivo(palabra_buscar: str, palabra_nueva: str, aplicar: bool = False, max_examples: int = 20):
    """
    Busca 'palabra_buscar' (palabra completa, sin distinguir mayúsculas)
    en todas las filas de 'traducciones' modo='encuadrado' y la cambia por
    'palabra_nueva'. Si aplicar=True, guarda los cambios en Supabase.
    Devuelve un resumen con el conteo de frases y de reemplazos hechos.
    """
    if not palabra_buscar or not palabra_buscar.strip():
        return "⚠️ Escribe la palabra que quieres cambiar."
    palabra_buscar = palabra_buscar.strip()
    palabra_nueva = (palabra_nueva or "").strip()
    if not palabra_nueva:
        return "⚠️ Escribe la palabra nueva que la va a remplazar."

    try:
        rows_out = []
        batch_size = 1000
        offset = 0
        while True:
            resp = (
                supabase.table("traducciones")
                .select("libro, capitulo, verso, es")
                .eq("modo", "encuadrado")
                .ilike("es", f"%{palabra_buscar}%")
                .order("libro")
                .order("capitulo")
                .order("verso")
                .range(offset, offset + batch_size - 1)
                .execute()
            )
            rows = resp.data or []
            rows_out.extend(rows)
            if len(rows) < batch_size:
                break
            offset += batch_size

        if not rows_out:
            return f"No se encontró la palabra «{palabra_buscar}» en ninguna frase guardada."

        filas_cambiadas = 0
        veces_total = 0
        ejemplos = []
        for row in rows_out:
            original = row.get("es") or ""
            nuevo, veces = _reemplazar_palabra_completa(original, palabra_buscar, palabra_nueva)
            if veces == 0:
                continue
            filas_cambiadas += 1
            veces_total += veces
            if len(ejemplos) < max_examples:
                ejemplos.append(
                    f"{row['libro']} {row['capitulo']}:{row['verso']}\n"
                    f"  ANTES:   {original}\n"
                    f"  DESPUES: {nuevo}"
                )
            if aplicar:
                (
                    supabase.table("traducciones")
                    .update({"es": nuevo})
                    .eq("libro", row["libro"])
                    .eq("capitulo", row["capitulo"])
                    .eq("verso", row["verso"])
                    .eq("modo", "encuadrado")
                    .execute()
                )

        lines = [
            f"Palabra buscada: «{palabra_buscar}»  →  Palabra nueva: «{palabra_nueva}»",
            f"Frases con la palabra: {filas_cambiadas}",
            f"Veces reemplazada en total: {veces_total}",
            "APLICADO: los cambios ya están guardados en Supabase." if aplicar
            else "VISTA PREVIA: no se guardó nada todavía.",
            "",
        ]
        lines.extend(ejemplos)
        if filas_cambiadas > max_examples:
            lines.append(f"... y {filas_cambiadas - max_examples} frase(s) más (no mostradas).")
        return "\n".join(lines)
    except Exception as e:
        logging.error("Error en reemplazo masivo: %s", e)
        return f"❌ Error al reemplazar: {e}"

def reemplazo_masivo_preview(palabra_buscar, palabra_nueva):
    return reemplazo_masivo(palabra_buscar, palabra_nueva, aplicar=False)

def reemplazo_masivo_aplicar(palabra_buscar, palabra_nueva):
    return reemplazo_masivo(palabra_buscar, palabra_nueva, aplicar=True)

# ----------------------------------------------------------------------
# CAMBIOS POR STRONG DESDE DOCUMENTO
# Sube un .json / .txt / .pdf con lineas "Strong  palabra_nueva" (p.ej.
# "H520 codo") y aplica SOLO esos cambios. Por seguridad, para cada Strong
# resuelve su palabra ACTUAL en el diccionario y solo la cambia si esa
# palabra es UNICA de ese Strong (no la comparte con otro). Si la comparte
# (colision, p.ej. "madre" = madre + codo), la SALTA y te avisa, porque un
# cambio a ciegas corromperia las que estaban bien.
# ----------------------------------------------------------------------
_LINEA_STRONG = re.compile(r"^\s*[Hh]?0*(\d+)[\s:=,>\-]+(.+?)\s*$")

def _parsear_doc_strong(ruta: str):
    """Devuelve (lista[(clave_strong, palabra_nueva)], aviso_parseo)."""
    ext = os.path.splitext(ruta or "")[1].lower()
    pares, avisos = [], []
    try:
        if ext == ".json":
            data = json.load(open(ruta, encoding="utf-8"))
            items = []
            if isinstance(data, dict):
                items = list(data.items())
            elif isinstance(data, list):
                for d in data:
                    if isinstance(d, dict):
                        k = d.get("strong") or d.get("Strong") or d.get("s")
                        v = d.get("palabra") or d.get("nueva") or d.get("es") or d.get("word")
                        if k is not None:
                            items.append((k, v))
            for k, v in items:
                m = re.match(r"[Hh]?0*(\d+)", str(k))
                if not m:
                    continue
                if isinstance(v, dict):
                    v = v.get("palabra") or v.get("nueva") or v.get("es") or ""
                v = (str(v) if v is not None else "").strip()
                if v:
                    pares.append((f"H{int(m.group(1))}", v))
        else:
            if ext == ".pdf":
                texto = pdf_extract_text(ruta)
            else:
                texto = open(ruta, encoding="utf-8", errors="ignore").read()
            for ln in texto.splitlines():
                if not ln.strip():
                    continue
                m = _LINEA_STRONG.match(ln)
                if m:
                    pares.append((f"H{int(m.group(1))}", m.group(2).strip()))
                else:
                    avisos.append(ln.strip()[:60])
    except Exception as e:
        return [], f"No pude leer el documento: {e}"
    aviso = ""
    if avisos:
        aviso = f"\n({len(avisos)} linea(s) no entendidas, ej: " + " | ".join(avisos[:3]) + ")"
    return pares, aviso

def _indice_inverso_es():
    """palabra_es (minuscula) -> set de Strong que la usan, segun el diccionario."""
    idx = {}
    for k, e in STATIC_DICT.items():
        if isinstance(e, dict):
            es = (e.get("translation_es") or "").strip().lower()
            if es:
                idx.setdefault(es, set()).add(k)
    return idx

def cambios_por_strong(uploaded_file, aplicar: bool = False, max_examples: int = 4):
    """Lee el documento (Strong->palabra) y aplica SOLO los cambios seguros."""
    if uploaded_file is None:
        return "⚠️ Sube un documento .json, .txt o .pdf con lineas tipo «H520 codo»."
    ruta = uploaded_file.name if hasattr(uploaded_file, "name") else str(uploaded_file)
    pares, aviso = _parsear_doc_strong(ruta)
    if not pares:
        return "No encontre ninguna linea «Strong  palabra» en el documento." + aviso

    inv = _indice_inverso_es()
    seguros, colisiones, sin_dic = [], [], []
    for strong, nueva in pares:
        ent = STATIC_DICT.get(strong)
        old = (ent.get("translation_es") if isinstance(ent, dict) else "") or ""
        old = old.strip()
        if not old:
            sin_dic.append((strong, nueva))
            continue
        comparten = inv.get(old.lower(), set())
        if len(comparten) > 1:
            colisiones.append((strong, old, nueva, sorted(comparten)))
        else:
            seguros.append((strong, old, nueva))

    out = []
    out.append("=" * 60)
    out.append("CAMBIOS POR STRONG DESDE DOCUMENTO")
    out.append(f"Lineas leidas: {len(pares)}  |  seguros: {len(seguros)}  |  "
               f"colisiones (saltadas): {len(colisiones)}  |  sin diccionario: {len(sin_dic)}")
    out.append("APLICADO EN SUPABASE" if aplicar else "VISTA PREVIA (no se guardo nada)")
    out.append("=" * 60)

    if seguros:
        out.append("\n########## CAMBIOS SEGUROS ##########")
        for strong, old, nueva in seguros:
            res = reemplazo_masivo(old, nueva, aplicar=aplicar, max_examples=max_examples)
            # actualiza el diccionario en memoria (no permanente en el Space)
            if aplicar and isinstance(STATIC_DICT.get(strong), dict):
                STATIC_DICT[strong]["translation_es"] = nueva
            out.append(f"\n── {strong}: «{old}» → «{nueva}»")
            out.append(res)

    if colisiones:
        out.append("\n\n########## SALTADOS: COLISIONES (NO se tocaron) ##########")
        out.append("Estas palabras las comparten varios Strong; cambiarlas a ciegas")
        out.append("corromperia las que estan bien. Curalas por Strong en el diccionario")
        out.append("(curar.py en Termux) y vuelve a ensamblar/subir.")
        for strong, old, nueva, comparten in colisiones:
            out.append(f"  {strong}: «{old}» → «{nueva}»   (la palabra «{old}» la usan "
                       f"{len(comparten)} Strong: {', '.join(comparten[:6])}{'...' if len(comparten)>6 else ''})")

    if sin_dic:
        out.append("\n\n########## SALTADOS: SIN ENTRADA EN EL DICCIONARIO ##########")
        for strong, nueva in sin_dic:
            out.append(f"  {strong} → «{nueva}»  (ese Strong no tiene translation_es en el diccionario)")

    if aplicar and seguros:
        out.append("\n\nNOTA: el cambio quedo guardado en Supabase (modo 'encuadrado'). "
                    "Para que sea permanente tambien al re-ensamblar, cura esos Strong en tu "
                    "diccionario de Termux con curar.py.")
    return "\n".join(out)

def cambios_por_strong_preview(uploaded_file):
    return cambios_por_strong(uploaded_file, aplicar=False)

def cambios_por_strong_aplicar(uploaded_file):
    return cambios_por_strong(uploaded_file, aplicar=True)


# ----------------------------------------------------------------------
# ANALIZAR ANALIZADO: sube un ZIP con la carpeta analizado/ (los 39 libros
# .json con Strong por palabra). El app lo descomprime, cuenta cada Strong,
# le pone al lado su palabra ACTUAL del diccionario (translation_es) y el
# ingles (definition_en), detecta colisiones (misma palabra espanola en
# varios Strong) y genera un documento listo para revisar y editar. Ese
# documento, ya corregido, se sube luego en "Cambios por Strong".
# ----------------------------------------------------------------------
def _localizar_jsons_analizado(uploaded_zip):
    """Devuelve (lista_de_rutas_json, carpeta_temp o None, aviso)."""
    import zipfile, glob, tempfile
    if uploaded_zip is not None:
        ruta = uploaded_zip.name if hasattr(uploaded_zip, "name") else str(uploaded_zip)
        if not str(ruta).lower().endswith(".zip"):
            return [], None, "El archivo no es un .zip."
        tmp = tempfile.mkdtemp()
        try:
            with zipfile.ZipFile(ruta) as z:
                z.extractall(tmp)
        except Exception as e:
            return [], None, f"No pude descomprimir el zip: {e}"
        jsons = glob.glob(os.path.join(tmp, "**", "*.json"), recursive=True)
        return sorted(jsons), tmp, ""
    # sin zip: intenta la carpeta analizado/ del propio Space
    carpeta = os.path.join(str(BASE_DIR), "analizado")
    jsons = glob.glob(os.path.join(carpeta, "*.json"))
    return sorted(jsons), None, ""

def analizar_analizado(uploaded_zip, solo_colisiones=True):
    """Escanea analizado/, junta con el diccionario y genera el documento
    de Strong->palabra para revisar. Devuelve (ruta_fichero, resumen)."""
    from collections import defaultdict
    jsons, tmp, aviso = _localizar_jsons_analizado(uploaded_zip)
    if aviso:
        return None, aviso
    if not jsons:
        return None, ("No encontre ningun .json. Sube el zip de analizado/ "
                      "o pon la carpeta analizado/ en el Space.")

    info = {}  # H#### -> {n, ej, heb}
    for ruta in jsons:
        libro = os.path.splitext(os.path.basename(ruta))[0]
        try:
            data = json.load(open(ruta, encoding="utf-8"))
        except Exception:
            continue
        for cap, versos in (data.get("capitulos", {}) or {}).items():
            for v in versos:
                for pal in v.get("palabras", []):
                    heb = pal.get("t", "")
                    for s in (pal.get("s") or []):
                        clave = f"H{s}"
                        d = info.setdefault(clave, {"n": 0, "ej": None, "heb": heb})
                        d["n"] += 1
                        if d["ej"] is None:
                            d["ej"] = f"{libro} {cap}:{v.get('n')}"

    if not info:
        return None, "Los .json no tenian la forma esperada (capitulos->versos->palabras->s)."

    # juntar con el diccionario y armar indice inverso para colisiones
    reg, inv = {}, {}
    for clave in info:
        ent = STATIC_DICT.get(clave)
        es = ((ent.get("translation_es") if isinstance(ent, dict) else "") or "").strip()
        en = ((ent.get("definition_en") if isinstance(ent, dict) else "") or "").strip()
        reg[clave] = {"es": es, "en": en, "n": info[clave]["n"], "ej": info[clave]["ej"]}
        if es:
            inv.setdefault(es.lower(), set()).add(clave)

    filas = []
    for clave, r in reg.items():
        comparten = inv.get(r["es"].lower(), set())
        r["colision"] = sorted(comparten) if len(comparten) > 1 else []
        filas.append((clave, r))
    # colisiones con mas Strong primero, luego por frecuencia
    filas.sort(key=lambda kv: (-len(kv[1]["colision"]), -kv[1]["n"]))

    lineas = [
        "# DOCUMENTO DE CAMBIOS POR STRONG — generado del analizado",
        "# Cada Strong con su palabra ACTUAL. Edita la palabra de la linea 'H#### ...'",
        "# para corregirla; las lineas que empiezan por # se ignoran al subir.",
        "# Luego sube este mismo fichero en 'Cambios por Strong'.",
        "",
    ]
    n_col = 0
    for clave, r in filas:
        if r["colision"]:
            n_col += 1
        if solo_colisiones and not r["colision"]:
            continue
        if r["colision"]:
            otros = ", ".join(c for c in r["colision"] if c != clave)
            guia = f"# COLISION: «{r['es']}» la comparten {len(r['colision'])} Strong ({otros}) | EN: {r['en'][:45]} | {r['n']}x [{r['ej']}]"
        else:
            guia = f"# unica | EN: {r['en'][:45]} | {r['n']}x [{r['ej']}]"
        lineas.append(guia)
        lineas.append(f"{clave} {r['es'] or '???'}")
        lineas.append("")

    import tempfile
    out_dir = tempfile.mkdtemp()
    ruta_out = os.path.join(out_dir, "cambios_por_strong_generado.txt")
    with open(ruta_out, "w", encoding="utf-8") as f:
        f.write("\n".join(lineas))

    resumen = [
        f"Libros leidos: {len(jsons)}",
        f"Strong distintos en el texto: {len(reg)}",
        f"Con COLISION (misma palabra en 2+ Strong): {n_col}",
        f"Documento generado: {'solo colisiones' if solo_colisiones else 'TODOS los Strong'}.",
        "Descarga el .txt de abajo, corrige las palabras y subelo en 'Cambios por Strong'.",
        "",
        "TOP colisiones (palabra <- cuantos Strong):",
    ]
    vistos = set()
    for clave, r in filas:
        if not r["colision"]:
            break
        if r["es"].lower() in vistos:
            continue
        vistos.add(r["es"].lower())
        resumen.append(f"  {r['es'] or '???':16s} <- {len(r['colision'])} Strong  ({r['n']}x)")
        if len(vistos) >= 25:
            break
    return ruta_out, "\n".join(resumen)

def analizar_analizado_todos(uploaded_zip):
    return analizar_analizado(uploaded_zip, solo_colisiones=False)

def analizar_analizado_colisiones(uploaded_zip):
    return analizar_analizado(uploaded_zip, solo_colisiones=True)


# ----------------------------------------------------------------------
# Reconstrucción gramatical con IA (Cerebras) — añade artículos/preposiciones
# que el hebreo no lleva escritos (estado constructo), SIN parafrasear ni
# tocar los nombres sagrados. Es un paso opcional: si no hay CEREBRAS_API_KEY
# configurada, el texto literal (ya con nombres sagrados y sin artículos
# duplicados) se deja tal cual, sin este último repaso.
# ----------------------------------------------------------------------
CEREBRAS_URL = "https://api.cerebras.ai/v1/chat/completions"
CEREBRAS_KEYS = [os.environ.get("CEREBRAS_API_KEY")] if os.environ.get("CEREBRAS_API_KEY") else []
_n = 2
while True:
    _clave_n = os.environ.get(f"CEREBRAS_API_KEY_{_n}")
    if not _clave_n:
        break
    CEREBRAS_KEYS.append(_clave_n)
    _n += 1
del _n

MODELO_GRAMATICA = "gpt-oss-120b"
TAMANO_LOTE_GRAMATICA = 30

# Cerebras (plan gratuito) admite ~5 peticiones/minuto POR clave. En vez de
# turnarse UNA petición a la vez entre las claves (lo que en la práctica deja
# el proceso entero limitado a la velocidad de una sola clave), cada clave
# lleva su PROPIO reloj y sus propios lotes se lanzan en hilos separados, así
# que con N claves configuradas puedes tener hasta N peticiones en vuelo al
# mismo tiempo — el trabajo total se divide entre N en vez de sumarse.
_ultima_llamada_por_clave = {}
_lock_ultima_llamada = threading.Lock()

def _esperar_turno_clave(clave: str):
    """Bloquea lo necesario para no superar ~5 peticiones/minuto para ESTA clave."""
    intervalo_minimo = (60.0 / 5) * 1.15  # +15% de margen (por clave, no global)
    with _lock_ultima_llamada:
        ahora = time.time()
        ultima = _ultima_llamada_por_clave.get(clave, 0.0)
        espera = ultima + intervalo_minimo - ahora
        if espera > 0:
            time.sleep(espera)
        _ultima_llamada_por_clave[clave] = time.time()

_SISTEMA_GRAMATICA = (
    "Eres un experto en gramática española y en traducción literal del hebreo bíblico. "
    "Recibes versículos YA traducidos palabra por palabra del hebreo al español, "
    "conservando el orden hebreo. Tu tarea es corregir la gramática española: "
    "añadir artículos que falten (el, la, los, las, al, del) y preposiciones o "
    "concordancias de género/número necesarias, para que la frase se lea de forma "
    "natural en español. "
    "ADEMÁS, rellena el sujeto cuando el hebreo lo deja implícito en la conjugación "
    "del verbo (esto es muy frecuente: el hebreo bíblico casi nunca escribe el "
    "pronombre si ya se entiende por la forma verbal). Cuando falte, insértalo usando "
    "el pronombre correcto en español castellano — él, ella, ellos, ellas, nosotros, "
    "vosotros/ustedes, yo, tú — según la persona y el número que marque el verbo ya "
    "traducido. Si el verbo es de tercera persona y el género no es evidente por sí "
    "solo, decide el género (él/ella, ellos/ellas) usando el contexto inmediato: el "
    "último nombre propio o sustantivo mencionado como sujeto de la acción en esa "
    "misma frase o en la frase anterior. Si el sujeto de la frase es también un "
    "objeto directo o indirecto que el hebreo omite ('lo', 'la', 'los', 'las', 'le', "
    "'les'), añádelo igual, con el mismo criterio de género/número por contexto. "
    "Añade el pronombre SOLO cuando haga falta para que la frase se entienda con "
    "claridad (no lo dupliques si el sujeto ya aparece explícito, sea nombre propio o "
    "pronombre). Si tras revisar el contexto disponible el género sigue siendo "
    "ambiguo de verdad, dejas el verbo sin pronombre en vez de adivinar al azar. "
    "NO parafrasees, NO cambies el orden de las palabras, NO quites ninguna palabra "
    "ni añadas palabras de significado nuevo más allá del pronombre implícito que "
    "acabas de rellenar — solo pequeños ajustes gramaticales (artículos, "
    "preposiciones, concordancia, pronombres implícitos). "
    "Reglas de salida ESTRICTAS: devuelve SOLO las líneas corregidas, una por línea, "
    "cada línea empezando por el número entre corchetes tal cual '[N] texto'. "
    "Conserva el mismo número de líneas que recibiste, en el mismo orden. "
    "No incluyas comentarios, títulos ni notas."
)

def _segundos_de_espera_cerebras(motivo_error: str):
    """Si el error es un 429 con 'Please try again in X s', devuelve X (+1s de margen).
    Si no viene ese detalle (como suele pasar con Cerebras), se usa un margen
    más amplio por defecto (25s) para dar tiempo a que se libere la cuota."""
    m = re.search(r"try again in ([\d.]+)s", motivo_error)
    if m:
        try:
            return float(m.group(1)) + 1.0
        except ValueError:
            pass
    return None

def _reconstruir_lote_cerebras(lineas, clave_actual):
    """
    lineas: lista de (numero, texto) — el texto ya trae nombres sagrados
    aplicados y artículos duplicados corregidos.
    clave_actual: la clave de Cerebras concreta que va a usar este lote
    (cada hilo/lote trae la suya, para poder correr en paralelo).
    Devuelve (dict {numero: texto_corregido}, estado).
    """
    fallback = {n: t for (n, t) in lineas}
    if not lineas:
        return fallback, "sin_lineas"
    if not clave_actual:
        return fallback, "sin_key"

    _esperar_turno_clave(clave_actual)
    entrada = "\n".join(f"[{n}] {t}" for (n, t) in lineas)
    cuerpo = {
        "model": MODELO_GRAMATICA,
        "temperature": 0.1,
        "max_tokens": min(8000, max(1500, len(lineas) * 200)),
        "reasoning_effort": "low",
        "messages": [
            {"role": "system", "content": _SISTEMA_GRAMATICA},
            {"role": "user", "content": f"Corrige la gramática de cada línea:\n\n{entrada}"},
        ],
    }
    try:
        data = json.dumps(cuerpo).encode("utf-8")
        req = urllib.request.Request(CEREBRAS_URL, data=data, method="POST")
        req.add_header("Content-Type", "application/json")
        req.add_header("Authorization", f"Bearer {clave_actual}")
        req.add_header(
            "User-Agent",
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        )
        req.add_header("Accept", "application/json")
        with urllib.request.urlopen(req, timeout=120) as r:
            d = json.load(r)
        salida = (d["choices"][0]["message"]["content"] or "").strip()
    except urllib.error.HTTPError as e:
        cuerpo_error = ""
        try:
            cuerpo_error = e.read().decode("utf-8", errors="replace")[:300]
        except Exception:
            pass
        motivo = f"error HTTP {e.code}: {cuerpo_error or e.reason}"
        logging.error("Error de gramática con Cerebras: %s", motivo)
        return fallback, motivo
    except Exception as e:
        motivo = f"error: {type(e).__name__}: {e}"
        logging.error("Error de gramática con Cerebras: %s", motivo)
        return fallback, motivo

    if not salida:
        return fallback, "respuesta vacía de Cerebras"

    res = {}
    for linea in salida.splitlines():
        m = re.match(r"\s*\[?(\d+)\]?[\.\)\|:\-]?\s*(.+)$", linea.strip())
        if m:
            res[int(m.group(1))] = m.group(2).strip()

    if not res:
        return fallback, "no se pudo interpretar la respuesta de Cerebras"

    final = {n: res.get(n, fallback[n]) for (n, t) in lineas}
    faltantes = sum(1 for (n, t) in lineas if n not in res)
    estado = "ok" if faltantes == 0 else f"ok (Cerebras omitió {faltantes} línea(s), se completó con literal)"
    return final, estado

def _procesar_lotes_en_paralelo(pares):
    """
    pares: lista de (indice, texto). Se parte en lotes de TAMANO_LOTE_GRAMATICA
    y cada lote se procesa PRIMERO con el modelo local (sin API, sin
    límite diario); Cerebras solo entra como reserva si el modelo local
    no está disponible. Si hay varias claves de Cerebras, los lotes que
    necesiten esa reserva se reparten entre ellas.

    Devuelve (dict {indice: texto_corregido}, lista_de_motivos_de_fallo, numero_de_lotes).
    """
    if not pares:
        return {}, [], 0

    lotes = [pares[i:i + TAMANO_LOTE_GRAMATICA] for i in range(0, len(pares), TAMANO_LOTE_GRAMATICA)]

    def _procesar_un_lote(indice_lote, lote):
        # El modelo local va PRIMERO (sin API, sin límite diario). Cerebras
        # queda solo como reserva, por si el modelo local no llegó a
        # cargarse (por ejemplo, si aún se está descargando o falló).
        parcial, estado_lote = _reconstruir_lote_local(lote)

        if estado_lote == "ok_local" or estado_lote.startswith("ok_local ("):
            return parcial, estado_lote

        # El modelo local no está disponible: se intenta con Cerebras
        # como reserva (si hay claves configuradas).
        clave = CEREBRAS_KEYS[indice_lote % len(CEREBRAS_KEYS)] if CEREBRAS_KEYS else None
        if not clave:
            return parcial, estado_lote  # sin Cerebras tampoco: se queda con el resultado local (o el texto literal)

        parcial_cerebras, estado_cerebras = _reconstruir_lote_cerebras(lote, clave)
        intentos = 1
        while "error HTTP 429" in estado_cerebras and intentos < 5:
            if "Tokens per day limit exceeded" in estado_cerebras or "too_many_tokens_error" in estado_cerebras:
                break  # cuota diaria agotada: no insistir, nos quedamos con el resultado local
            espera = _segundos_de_espera_cerebras(estado_cerebras) or 25.0
            time.sleep(espera)
            parcial_cerebras, estado_cerebras = _reconstruir_lote_cerebras(lote, clave)
            intentos += 1

        if estado_cerebras == "ok" or estado_cerebras.startswith("ok ("):
            return parcial_cerebras, estado_cerebras
        return parcial, estado_lote  # ni local ni Cerebras: se queda con el mejor resultado disponible

    resultado = {}
    motivos_fallo = []
    with ThreadPoolExecutor(max_workers=len(CEREBRAS_KEYS) or 1) as executor:
        futuros = [executor.submit(_procesar_un_lote, idx, lote) for idx, lote in enumerate(lotes)]
        for futuro in as_completed(futuros):
            parcial, estado_lote = futuro.result()
            resultado.update(parcial)
            if (
                estado_lote not in ("ok",)
                and not estado_lote.startswith("ok (")
                and not estado_lote.startswith("ok_local")
            ):
                motivos_fallo.append(estado_lote)

    return resultado, motivos_fallo, len(lotes)

def reconstruir_gramatica(texto: str):
    """
    Recibe el texto ya traducido (con nombres sagrados aplicados y
    artículos duplicados corregidos) y le pasa una reconstrucción
    gramatical con IA, línea por línea, usando primero el modelo local
    (sin API, sin límite diario) y Cerebras solo como reserva.

    Devuelve (texto_corregido, estado_general).
    """
    lineas_originales = texto.split("\n")
    pares = [(i, linea) for i, linea in enumerate(lineas_originales)]
    if not pares:
        return texto, "sin_texto"

    resultado, motivos_fallo, lotes_total = _procesar_lotes_en_paralelo(pares)

    lineas_finales = [resultado.get(i, lineas_originales[i]) for i in range(len(lineas_originales))]
    texto_final = "\n".join(lineas_finales)

    if motivos_fallo:
        estado = f"parcial: {lotes_total} lote(s), fallos: {'; '.join(set(motivos_fallo))}"
    else:
        estado = f"ok: {lotes_total} lote(s) corregidos (modelo local; Cerebras de reserva si hacía falta)"
    return texto_final, estado

# ----------------------------------------------------------------------
# Modelo local de respaldo (Llama pequeño, GGUF) — sin API, sin clave y
# sin límite diario. Corre dentro del propio contenedor del Space, en
# CPU. Se usa SOLO como respaldo automático cuando Cerebras devuelve
# "Tokens per day limit exceeded" (cuota diaria agotada), para que el
# proceso de construir la Escritura de la Restauración no se detenga:
# ese lote en concreto se corrige con el modelo local en vez de esperar
# a que Cerebras resetee al día siguiente.
# ----------------------------------------------------------------------
LOCAL_LLM_REPO = os.environ.get("LOCAL_LLM_REPO", "bartowski/Llama-3.2-3B-Instruct-GGUF")
LOCAL_LLM_FILE = os.environ.get("LOCAL_LLM_FILE", "Llama-3.2-3B-Instruct-Q4_K_M.gguf")

_modelo_local = None
_lock_modelo_local = threading.Lock()

def _obtener_modelo_local():
    """
    Carga el modelo Llama local (una sola vez, se queda en memoria el
    resto de la sesión del Space). Se descarga automáticamente la
    primera vez que hace falta, desde Hugging Face (repo público, sin
    clave). Si falla la carga (falta la librería, no hay espacio,
    etc.), devuelve False y se anota en el log, sin romper el proceso.
    """
    global _modelo_local
    if _modelo_local is not None:
        return _modelo_local
    with _lock_modelo_local:
        if _modelo_local is not None:
            return _modelo_local
        try:
            from llama_cpp import Llama
            from huggingface_hub import hf_hub_download
            logging.info("Descargando/cargando modelo local %s/%s ...", LOCAL_LLM_REPO, LOCAL_LLM_FILE)
            ruta_modelo = hf_hub_download(repo_id=LOCAL_LLM_REPO, filename=LOCAL_LLM_FILE)
            _modelo_local = Llama(
                model_path=ruta_modelo,
                n_ctx=4096,
                n_threads=max(2, os.cpu_count() or 2),
                verbose=False,
            )
            logging.info("Modelo local %s/%s cargado correctamente.", LOCAL_LLM_REPO, LOCAL_LLM_FILE)
        except Exception as e:
            logging.error("No se pudo cargar el modelo local de respaldo: %s", e)
            _modelo_local = False
    return _modelo_local

def _reconstruir_lote_local(lineas):
    """
    Igual que _reconstruir_lote_cerebras, pero usando el modelo local
    (sin API, sin límite diario). Se llama automáticamente cuando
    Cerebras agota su cuota de tokens del día para ese lote.
    """
    fallback = {n: t for (n, t) in lineas}
    if not lineas:
        return fallback, "sin_lineas"

    modelo = _obtener_modelo_local()
    if not modelo:
        return fallback, "sin_modelo_local (no se pudo cargar el modelo local de respaldo)"

    entrada = "\n".join(f"[{n}] {t}" for (n, t) in lineas)
    try:
        with _lock_modelo_local:  # una sola inferencia local a la vez (CPU compartida)
            respuesta = modelo.create_chat_completion(
                messages=[
                    {"role": "system", "content": _SISTEMA_GRAMATICA},
                    {"role": "user", "content": f"Corrige la gramática de cada línea:\n\n{entrada}"},
                ],
                temperature=0.1,
                max_tokens=min(4000, max(800, len(lineas) * 150)),
            )
        salida = (respuesta["choices"][0]["message"]["content"] or "").strip()
    except Exception as e:
        motivo = f"error modelo local: {type(e).__name__}: {e}"
        logging.error(motivo)
        return fallback, motivo

    if not salida:
        return fallback, "respuesta vacía del modelo local"

    res = {}
    for linea in salida.splitlines():
        m = re.match(r"\s*\[?(\d+)\]?[\.\)\|:\-]?\s*(.+)$", linea.strip())
        if m:
            res[int(m.group(1))] = m.group(2).strip()

    if not res:
        return fallback, "no se pudo interpretar la respuesta del modelo local"

    final = {n: res.get(n, fallback[n]) for (n, t) in lineas}
    faltantes = sum(1 for (n, t) in lineas if n not in res)
    estado = "ok_local" if faltantes == 0 else f"ok_local (omitió {faltantes} línea(s), se completó con literal)"
    return final, estado

# ----------------------------------------------------------------------
# Sugerencia de palabra con IA para el buscador de frases: dada la palabra
# buscada y cada frase donde aparece, la IA propone UNA palabra que encajaría
# mejor en ese contexto (puede ser la misma si ya es la mejor opción). El
# resultado se aplica sobre una copia de la frase (columna "Después") sin
# tocar la columna "Antes"; el usuario decide si guarda cada fila o la
# vuelve a editar a mano antes de pulsar "Guardar cambios".
# ----------------------------------------------------------------------
_SISTEMA_SUGERIR_PALABRA = (
    "Eres un experto en traducción bíblica hebreo-español. Recibes una palabra "
    "concreta y varios versículos en español donde esa palabra aparece. Para "
    "cada versículo, propone UNA sola palabra en español que encajaría mejor "
    "en el contexto de esa frase para reemplazar a la palabra indicada (puede "
    "ser un sinónimo, una forma más precisa, o la MISMA palabra si ya es la "
    "mejor opción para ese contexto — no fuerces un cambio si no hace falta). "
    "NO devuelvas la frase completa ni expliques nada, SOLO la palabra "
    "sugerida (una única palabra, sin comillas ni puntuación, en minúsculas "
    "salvo que sea un nombre propio). "
    "Reglas de salida ESTRICTAS: devuelve una línea por versículo, cada línea "
    "empezando por el número entre corchetes tal cual '[N] palabra'. Conserva "
    "el mismo número de líneas que recibiste, en el mismo orden. No incluyas "
    "comentarios ni notas."
)

def _sugerir_lote_cerebras(lineas, palabra_buscada, clave_actual):
    """
    lineas: lista de (numero, frase_completa) donde aparece 'palabra_buscada'.
    Devuelve (dict {numero: palabra_sugerida}, estado).
    """
    fallback = {n: palabra_buscada for (n, t) in lineas}
    if not lineas:
        return fallback, "sin_lineas"
    if not clave_actual:
        return fallback, "sin_key"

    _esperar_turno_clave(clave_actual)
    entrada = "\n".join(f"[{n}] {t}" for (n, t) in lineas)
    cuerpo = {
        "model": MODELO_GRAMATICA,
        "temperature": 0.2,
        "max_tokens": min(2000, max(300, len(lineas) * 20)),
        "reasoning_effort": "low",
        "messages": [
            {"role": "system", "content": _SISTEMA_SUGERIR_PALABRA},
            {
                "role": "user",
                "content": (
                    f"Palabra a reemplazar: «{palabra_buscada}»\n\n"
                    f"Versículos:\n{entrada}"
                ),
            },
        ],
    }
    try:
        data = json.dumps(cuerpo).encode("utf-8")
        req = urllib.request.Request(CEREBRAS_URL, data=data, method="POST")
        req.add_header("Content-Type", "application/json")
        req.add_header("Authorization", f"Bearer {clave_actual}")
        req.add_header(
            "User-Agent",
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        )
        req.add_header("Accept", "application/json")
        with urllib.request.urlopen(req, timeout=120) as r:
            d = json.load(r)
        salida = (d["choices"][0]["message"]["content"] or "").strip()
    except urllib.error.HTTPError as e:
        cuerpo_error = ""
        try:
            cuerpo_error = e.read().decode("utf-8", errors="replace")[:300]
        except Exception:
            pass
        motivo = f"error HTTP {e.code}: {cuerpo_error or e.reason}"
        logging.error("Error sugiriendo palabra con Cerebras: %s", motivo)
        return fallback, motivo
    except Exception as e:
        motivo = f"error: {type(e).__name__}: {e}"
        logging.error("Error sugiriendo palabra con Cerebras: %s", motivo)
        return fallback, motivo

    if not salida:
        return fallback, "respuesta vacía de Cerebras"

    res = {}
    for linea in salida.splitlines():
        m = re.match(r"\s*\[?(\d+)\]?[\.\)\|:\-]?\s*(.+)$", linea.strip())
        if m:
            palabra = m.group(2).strip().strip('«»"\'.,;:')
            # Nos quedamos solo con la primera palabra por si la IA se
            # explaya de más pese a la instrucción.
            palabra = palabra.split()[0] if palabra.split() else palabra
            res[int(m.group(1))] = palabra

    if not res:
        return fallback, "no se pudo interpretar la respuesta de Cerebras"

    final = {n: res.get(n, fallback[n]) for (n, t) in lineas}
    faltantes = sum(1 for (n, t) in lineas if n not in res)
    estado = "ok" if faltantes == 0 else f"ok (Cerebras omitió {faltantes} línea(s), se completó con la palabra original)"
    return final, estado

def _procesar_sugerencias_en_paralelo(pares, palabra_buscada):
    """
    pares: lista de (indice, frase). Reparte en lotes entre las claves de
    Cerebras disponibles, en paralelo, igual que _procesar_lotes_en_paralelo
    pero pidiendo una palabra sugerida por frase en vez de reescribir la frase.
    Devuelve (dict {indice: palabra_sugerida}, lista_de_motivos_de_fallo).
    """
    if not pares:
        return {}, []
    if not CEREBRAS_KEYS:
        return {i: palabra_buscada for i, t in pares}, []

    lotes = [pares[i:i + TAMANO_LOTE_GRAMATICA] for i in range(0, len(pares), TAMANO_LOTE_GRAMATICA)]

    def _procesar_un_lote(indice_lote, lote):
        clave = CEREBRAS_KEYS[indice_lote % len(CEREBRAS_KEYS)]
        parcial, estado_lote = _sugerir_lote_cerebras(lote, palabra_buscada, clave)
        intentos = 1
        while "error HTTP 429" in estado_lote and intentos < 5:
            espera = _segundos_de_espera_cerebras(estado_lote) or 25.0
            time.sleep(espera)
            parcial, estado_lote = _sugerir_lote_cerebras(lote, palabra_buscada, clave)
            intentos += 1
        return parcial, estado_lote

    resultado = {}
    motivos_fallo = []
    with ThreadPoolExecutor(max_workers=len(CEREBRAS_KEYS)) as executor:
        futuros = [executor.submit(_procesar_un_lote, idx, lote) for idx, lote in enumerate(lotes)]
        for futuro in as_completed(futuros):
            parcial, estado_lote = futuro.result()
            resultado.update(parcial)
            if estado_lote not in ("ok",) and not estado_lote.startswith("ok ("):
                motivos_fallo.append(estado_lote)

    return resultado, motivos_fallo

def sugerir_ia_busqueda(tabla, palabra_buscar):
    """
    Recibe la tabla de resultados de search_phrases (columnas Libro, Capítulo,
    Verso, Antes, Después) y la palabra que se buscó. Para cada fila, pide a
    la IA una palabra que encajaría mejor en el contexto y la sustituye
    (solo esa palabra, coincidencia de palabra completa) dentro de la
    columna "Después", dejando "Antes" intacto como referencia. No guarda
    nada en Supabase todavía: el usuario revisa el resultado y decide si
    pulsa "Guardar cambios".
    """
    if tabla is None:
        return None, "⚠️ No hay resultados para sugerir. Busca una palabra primero."
    filas = tabla.values.tolist() if hasattr(tabla, "values") else tabla
    if not filas:
        return tabla, "⚠️ No hay filas para sugerir."
    if not palabra_buscar or not palabra_buscar.strip():
        return tabla, "⚠️ No se sabe qué palabra reemplazar (vuelve a buscar)."
    palabra_buscar = palabra_buscar.strip()

    if not CEREBRAS_KEYS:
        return tabla, "⚠️ Falta el Secret CEREBRAS_API_KEY: no se pueden pedir sugerencias de IA."

    pares = [(i, fila[3]) for i, fila in enumerate(filas)]
    sugerencias, motivos_fallo = _procesar_sugerencias_en_paralelo(pares, palabra_buscar)

    filas_nuevas = []
    cambios = 0
    for i, fila in enumerate(filas):
        libro, capitulo, verso, antes = fila[0], fila[1], fila[2], fila[3]
        palabra_sugerida = sugerencias.get(i, palabra_buscar)
        despues, veces = _reemplazar_palabra_completa(antes, palabra_buscar, palabra_sugerida)
        if veces > 0 and palabra_sugerida.lower() != palabra_buscar.lower():
            cambios += 1
        else:
            despues = antes
        filas_nuevas.append([libro, capitulo, verso, antes, despues])

    msg = f"🤖 Sugerencias listas: {cambios} de {len(filas)} frase(s) con un cambio propuesto en «Después»."
    if motivos_fallo:
        msg += f"\n⚠️ Algunos lotes fallaron: {'; '.join(set(motivos_fallo))}"
    msg += "\nRevisa/edita la columna «Después» y pulsa «Guardar cambios» solo cuando estés conforme."
    return filas_nuevas, msg

def generate_output_file(translated: str, output_format: str, missing: list):
    """
    Genera el archivo de descarga en el formato pedido (JSON, TXT o PDF)
    a partir del texto ya traducido (con nombres sagrados aplicados,
    artículos duplicados corregidos y, si se activó, el repaso
    gramatical con IA). Devuelve la ruta del archivo temporal generado.
    """
    tmp_dir = tempfile.mkdtemp()
    formato = (output_format or "TXT").strip().upper()

    if formato == "JSON":
        file_path = os.path.join(tmp_dir, "translation.json")
        payload = {
            "translation": translated,
            "missing_words": missing or [],
        }
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        return file_path

    if formato == "PDF":
        file_path = os.path.join(tmp_dir, "translation.pdf")
        cuerpo_html = html.escape(translated).replace("\n", "<br>")
        html_content = (
            "<html><head><meta charset='utf-8'>"
            "<style>"
            "@page{margin:0;}"
            "body{font-family:Georgia,'Times New Roman',serif; margin:0; background:#00FFFF;}"
            ".marco-exterior{background:#00FFFF; padding:22px;}"
            ".marco-interior{background:linear-gradient(180deg,#00e0e0 0%,#00FFFF 100%);"
            "border:3px solid #7A6789; border-radius:16px; padding:26px;}"
            ".hoja{background:#FFFDF5; border:2px solid #9A7125; border-radius:10px; padding:2em;"
            "white-space:pre-wrap; font-size:14px; line-height:1.7; color:#3a2f45;}"
            "</style>"
            "</head><body>"
            "<div class='marco-exterior'><div class='marco-interior'>"
            f"<div class='hoja'>{cuerpo_html}</div>"
            "</div></div>"
            "</body></html>"
        )
        WeasyHTML(string=html_content).write_pdf(file_path)
        return file_path

    # Por defecto: TXT
    file_path = os.path.join(tmp_dir, "translation.txt")
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(translated)
    return file_path

def process_translation(hebrew_text, uploaded_file, output_format, is_db_literal, usar_ia_gramatica=False):
    """
    Full pipeline:
    1. Get source text (direct input, uploaded file, or DB "encuadrado" load)
    2. Translate word‑by‑word using static dictionary (skipped when the
       source is already a finished translation: literal JSON or the
       "encuadrado" text loaded from the database)
    3. Apply faithful logic (e.g., replace elohim -> Dios)
    4. Generate requested output file
    5. Log to Supabase
    Returns: html_translation, warning_message, download_path, state, json_btn_visibility
    """
    # --------------------------------------------------------------
    # Determine source
    # --------------------------------------------------------------
    source_type = "text"
    is_literal = False
    if uploaded_file is not None:
        try:
            extracted = extract_text_from_file(uploaded_file)
            if isinstance(extracted, dict) and "__literal_json__" in extracted:
                # El JSON ya trae una traducción hecha: se usa tal cual,
                # sin pasarla de nuevo por el diccionario palabra por palabra.
                source_content = extracted["__literal_json__"].get("translation", "")
                is_literal = True
            else:
                source_content = extracted
            source_type = "file"
        except Exception as e:
            return "", f"<p style='color:red'>Error: {e}</p>", gr.update(visible=False), None, gr.update(visible=False), ""
    else:
        source_content = hebrew_text.strip()
        # Si el texto viene del "encuadrado" cargado desde la base de datos,
        # ya es la traducción final del usuario: no se debe re-traducir
        # palabra por palabra, solo aplicar la forma fiel a la palabra de Elohim.
        is_literal = bool(is_db_literal)

    if not source_content:
        return "", "<p style='color:red'>Error: No input text provided.</p>", gr.update(visible=False), None, gr.update(visible=False), ""

    # --------------------------------------------------------------
    # Literal translation
    # --------------------------------------------------------------
    if is_literal:
        literal_translated, missing = source_content, []
    else:
        literal_translated, missing = translate_text_literal(source_content)

    # --------------------------------------------------------------
    # Faithful post‑processing
    # --------------------------------------------------------------
    faithful_translated = apply_faithful_logic(literal_translated)
    faithful_translated = fix_double_articles(faithful_translated)

    estado_ia = None
    if usar_ia_gramatica:
        faithful_translated, estado_ia = reconstruir_gramatica(faithful_translated)

    # Highlight missing words in the displayed HTML
    if missing:
        highlighted = faithful_translated
        for w in missing:
            highlighted = highlighted.replace(w, f"<span style='color:red'>{w}</span>")
        html_translation = f"<pre style='white-space:pre-wrap;'>{highlighted}</pre>"
        warning_msg = f"<p style='color:red'>Palabras sin traducción: {', '.join(missing)}</p>"
    else:
        html_translation = f"<pre style='white-space:pre-wrap;'>{faithful_translated}</pre>"
        warning_msg = ""

    if estado_ia:
        color = "green" if estado_ia.startswith("ok") else "orange"
        warning_msg += f"<p style='color:{color}'>Repaso gramatical (IA): {estado_ia}</p>"

    # --------------------------------------------------------------
    # Output file generation
    # --------------------------------------------------------------
    try:
        out_path = generate_output_file(faithful_translated, output_format, missing)
    except Exception as e:
        logging.error("File generation failed: %s", e)
        return html_translation, f"<p style='color:red'>Error generating file: {e}</p>", gr.update(visible=False), None, gr.update(visible=False), faithful_translated

    # --------------------------------------------------------------
    # Log to Supabase
    # --------------------------------------------------------------
    log_history(source_type, len(source_content), output_format)

    # Store the translation in a state object for later JSON download
    state = {
        "translation": faithful_translated,
        "missing": missing,
        "format": output_format
    }

    return (
        html_translation,
        warning_msg,
        gr.update(value=out_path, visible=True),
        state,
        gr.update(visible=True),
        faithful_translated,
    )

def generate_json_download(state):
    """
    Create a temporary JSON file from the stored translation state.
    Returns the file path.
    """
    if not state:
        raise ValueError("No translation data available")
    payload = {
        "translation": state.get("translation", ""),
        "missing_words": state.get("missing", []),
        "output_format": state.get("format", "")
    }
    tmp_dir = tempfile.mkdtemp()
    file_path = os.path.join(tmp_dir, "translation.json")
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return file_path

def _migrate_rows(modo_filter: str, apply_changes: bool, usar_ia: bool = False, max_examples: int = 15):
    """
    Recorre la tabla 'traducciones' (opcionalmente filtrando por modo),
    aplica apply_faithful_logic() + fix_double_articles() a la columna
    'es' y, si usar_ia es True, además pasa el resultado por el repaso
    gramatical con Cerebras (en lotes, para no chocar con el límite de
    tokens por minuto). Si apply_changes es True, graba los cambios en
    Supabase. Devuelve un resumen en texto con ejemplos de antes/después
    y los totales.
    """
    batch_size = 500
    offset = 0
    total_rows = 0
    total_changed = 0
    examples = []

    while True:
        query = supabase.table("traducciones").select("libro, capitulo, verso, modo, es")
        if modo_filter:
            query = query.eq("modo", modo_filter)
        query = query.order("libro").order("capitulo").order("verso").range(offset, offset + batch_size - 1)
        resp = query.execute()
        rows = resp.data or []
        if not rows:
            break

        def _clave(row):
            return (row["libro"], row["capitulo"], row["verso"], row["modo"])

        # Paso 1: nombres sagrados + artículos duplicados (rápido, sin red)
        pre_updated = {}
        for row in rows:
            original = row.get("es") or ""
            updated = apply_faithful_logic(original)
            updated = fix_double_articles(updated)
            pre_updated[_clave(row)] = updated

        # Paso 2 (opcional): repaso gramatical con IA, en lotes repartidos EN
        # PARALELO entre las claves de Cerebras disponibles.
        if usar_ia:
            claves_en_orden = [_clave(row) for row in rows]
            # _procesar_lotes_en_paralelo espera índices NUMÉRICOS (usa "[N]" al
            # hablar con Cerebras), así que se usa un índice local del bloque de
            # 500 filas y se traduce de vuelta a la clave compuesta (libro/cap/verso/modo).
            pares_indexados = [(idx, pre_updated[k]) for idx, k in enumerate(claves_en_orden)]
            parcial, _motivos_fallo, _lotes = _procesar_lotes_en_paralelo(pares_indexados)
            for idx, clave in enumerate(claves_en_orden):
                if idx in parcial:
                    pre_updated[clave] = parcial[idx]

        # Paso 3: comparar contra el original y, si toca, guardar
        for row in rows:
            total_rows += 1
            clave = _clave(row)
            original = row.get("es") or ""
            updated = pre_updated[clave]
            if updated != original:
                total_changed += 1
                if len(examples) < max_examples:
                    examples.append(
                        f"{row['libro']} {row['capitulo']}:{row['verso']} [{row['modo']}]\n"
                        f"  ANTES:   {original}\n"
                        f"  DESPUES: {updated}"
                    )
                if apply_changes:
                    (
                        supabase.table("traducciones")
                        .update({"es": updated})
                        .eq("libro", row["libro"])
                        .eq("capitulo", row["capitulo"])
                        .eq("verso", row["verso"])
                        .eq("modo", row["modo"])
                        .execute()
                    )

        offset += batch_size

    lines = []
    lines.append(f"Filas revisadas: {total_rows}")
    lines.append(f"Filas con cambios: {total_changed}")
    # (el repaso con IA usa el modelo local primero; ya no depende de CEREBRAS_API_KEY)
    lines.append("APLICADO: los cambios ya están guardados en Supabase." if apply_changes
                  else "VISTA PREVIA: no se guardó nada todavía.")
    lines.append("")
    lines.extend(examples)
    return "\n".join(lines)

# ----------------------------------------------------------------------
# 📜 Construir la Escritura de la Restauración
#
# Toma el modo 'sin_ia' (la traducción literal palabra por palabra, ya
# con los números de Strong resueltos por tu diccionario) como FUENTE, le
# aplica la misma lógica fiel (nombres sagrados + artículos duplicados) y,
# si se pide, el repaso gramatical con IA (sujeto/pronombres implícitos,
# artículos y preposiciones que faltan) — y GUARDA el resultado en el modo
# 'encuadrado' (creando la fila si no existe, actualizándola si ya está),
# SIN tocar nunca la fila 'sin_ia' de origen. Es la versión automática y
# "en lote de todos los libros" de lo que save_encuadrado hace a mano
# libro por libro.
# ----------------------------------------------------------------------
def _construir_escritura_restauracion(usar_ia: bool, apply_changes: bool = True, max_examples: int = 15, libro_filtro: str = None, on_progress=None, saltar_existentes: bool = True):
    """
    Recorre la tabla 'traducciones' en modo='sin_ia' —TODA si libro_filtro
    es None/vacío, o SOLO el libro indicado si se pasa uno— calcula la
    versión fiel (+ opcionalmente reconstruida con IA) de cada versículo,
    y hace upsert de ese resultado en modo='encuadrado' para el mismo
    libro/capitulo/verso. Si apply_changes es False, calcula y muestra
    los ejemplos pero NO escribe nada en Supabase (vista previa).

    Si saltar_existentes es True (por defecto), los versículos que YA
    tienen una fila en modo='encuadrado' se saltan por completo (no se
    recalculan ni se llama a la IA para ellos) — esto permite parar el
    proceso a medias y relanzarlo más tarde sin repetir trabajo ya hecho,
    continuando justo donde se quedó según lo que ya hay en la base.
    Si es False, se recalculan y sobrescriben también los que ya existen
    (útil para rehacer un libro entero desde cero).

    Devuelve un resumen en texto.
    """
    batch_size = 500
    offset = 0
    total_rows = 0
    total_creadas = 0
    total_actualizadas = 0
    total_saltados = 0
    examples = []
    libro_filtro = (libro_filtro or "").strip()

    while True:
        query = (
            supabase.table("traducciones")
            .select("libro, capitulo, verso, es")
            .eq("modo", "sin_ia")
            .order("libro").order("capitulo").order("verso")
            .range(offset, offset + batch_size - 1)
        )
        if libro_filtro:
            query = query.eq("libro", libro_filtro)
        resp = query.execute()
        rows_todas = resp.data or []
        if not rows_todas:
            break

        # Paso 0: traer qué (libro, capitulo, verso) YA existen en modo
        # 'encuadrado' para los libros de este lote, y —si toca reanudar—
        # descartar de entrada los versículos ya construidos.
        libros_del_lote = {row["libro"] for row in rows_todas}
        existentes = set()
        for libro in libros_del_lote:
            off2 = 0
            while True:
                resp2 = (
                    supabase.table("traducciones")
                    .select("capitulo, verso")
                    .eq("libro", libro)
                    .eq("modo", "encuadrado")
                    .range(off2, off2 + batch_size - 1)
                    .execute()
                )
                rows2 = resp2.data or []
                for r in rows2:
                    existentes.add((libro, r["capitulo"], r["verso"]))
                if len(rows2) < batch_size:
                    break
                off2 += batch_size

        if saltar_existentes:
            rows = []
            for row in rows_todas:
                clave = (row["libro"], row["capitulo"], row["verso"])
                if clave in existentes:
                    total_saltados += 1
                else:
                    rows.append(row)
        else:
            rows = rows_todas

        if not rows:
            offset += batch_size
            continue

        # Paso 1: nombres sagrados + artículos duplicados (rápido, sin red)
        pre_updated = {}
        for row in rows:
            clave = (row["libro"], row["capitulo"], row["verso"])
            original = row.get("es") or ""
            updated = apply_faithful_logic(original)
            updated = fix_double_articles(updated)
            pre_updated[clave] = updated

        # Paso 2 (opcional): repaso gramatical con IA, en lotes en paralelo
        if usar_ia:
            claves_en_orden = list(pre_updated.keys())
            pares_indexados = [(idx, pre_updated[k]) for idx, k in enumerate(claves_en_orden)]
            parcial, _motivos_fallo, _lotes = _procesar_lotes_en_paralelo(pares_indexados)
            for idx, clave in enumerate(claves_en_orden):
                if idx in parcial:
                    pre_updated[clave] = parcial[idx]

        # Paso 3: upsert en 'encuadrado' (o solo contar/mostrar si es vista previa)
        for row in rows:
            total_rows += 1
            clave = (row["libro"], row["capitulo"], row["verso"])
            updated = pre_updated[clave]
            ya_existe = clave in existentes
            if len(examples) < max_examples:
                examples.append(
                    f"{row['libro']} {row['capitulo']}:{row['verso']}\n"
                    f"  sin_ia:     {row.get('es') or ''}\n"
                    f"  encuadrado: {updated}"
                )
            if ya_existe:
                total_actualizadas += 1
                if apply_changes:
                    (
                        supabase.table("traducciones")
                        .update({"es": updated})
                        .eq("libro", row["libro"])
                        .eq("capitulo", row["capitulo"])
                        .eq("verso", row["verso"])
                        .eq("modo", "encuadrado")
                        .execute()
                    )
            else:
                total_creadas += 1
                if apply_changes:
                    supabase.table("traducciones").insert({
                        "libro": row["libro"],
                        "capitulo": row["capitulo"],
                        "verso": row["verso"],
                        "modo": "encuadrado",
                        "es": updated,
                    }).execute()

            if on_progress:
                try:
                    on_progress(row["libro"], row["capitulo"], row["verso"], updated)
                except Exception as e:
                    logging.error("Error en callback on_progress: %s", e)

        offset += batch_size

    lines = []
    lines.append(f"Versículos procesados (fuente sin_ia): {total_rows}")
    lines.append(f"Ya existían y se saltaron (reanudar): {total_saltados}")
    lines.append(f"Encuadrado a crear: {total_creadas}")
    lines.append(f"Encuadrado a actualizar: {total_actualizadas}")
    # (el repaso con IA usa el modelo local primero; ya no depende de CEREBRAS_API_KEY)
    lines.append("APLICADO: los cambios ya están guardados en Supabase." if apply_changes
                  else "VISTA PREVIA: no se guardó nada todavía.")
    lines.append("")
    lines.extend(examples)
    return "\n".join(lines)

_LOCK_RESTAURACION = threading.Lock()
_ESTADO_RESTAURACION = {
    "en_curso": False,
    "usar_ia": None,
    "aplicar": None,
    "libro": None,
    "inicio": None,
    "inicio_ts": None,
    "fin": None,
    "resultado": "Todavía no se ha lanzado la construcción de la Escritura de la Restauración.",
    "error": None,
    "ultimo_verso": None,
    "total": None,
    "procesados": 0,
}

def _contar_pendientes_restauracion(libro_filtro: str = None, saltar_existentes: bool = True) -> int:
    """
    Cuenta cuántos versículos hay por delante (para el reloj de cuenta
    atrás): total en modo 'sin_ia' (filtrado por libro si se indica) menos
    los que ya existen en 'encuadrado' si se va a reanudar saltándolos.
    Es una estimación rápida (usa count=exact de Supabase), no recorre
    fila a fila.
    """
    libro_filtro = (libro_filtro or "").strip()
    try:
        query = supabase.table("traducciones").select("verso", count="exact").eq("modo", "sin_ia")
        if libro_filtro:
            query = query.eq("libro", libro_filtro)
        total_sin_ia = query.execute().count or 0

        if not saltar_existentes:
            return total_sin_ia

        query2 = supabase.table("traducciones").select("verso", count="exact").eq("modo", "encuadrado")
        if libro_filtro:
            query2 = query2.eq("libro", libro_filtro)
        total_encuadrado = query2.execute().count or 0

        return max(total_sin_ia - total_encuadrado, 0)
    except Exception as e:
        logging.error("Error contando pendientes para el reloj de la Restauración: %s", e)
        return 0

def _ejecutar_restauracion_en_segundo_plano(usar_ia, apply_changes, libro_filtro=None, saltar_existentes=True):
    def _on_progress(libro, capitulo, verso, texto):
        with _LOCK_RESTAURACION:
            _ESTADO_RESTAURACION["ultimo_verso"] = {
                "libro": libro,
                "capitulo": capitulo,
                "verso": verso,
                "texto": texto,
                "hora": datetime.now().strftime("%H:%M:%S"),
            }
            _ESTADO_RESTAURACION["procesados"] += 1

    try:
        resultado = _construir_escritura_restauracion(
            usar_ia, apply_changes=apply_changes, libro_filtro=libro_filtro,
            on_progress=_on_progress, saltar_existentes=saltar_existentes,
        )
        with _LOCK_RESTAURACION:
            _ESTADO_RESTAURACION["resultado"] = resultado
            _ESTADO_RESTAURACION["error"] = None
    except Exception as e:
        logging.error("Error construyendo la Escritura de la Restauración: %s", e)
        with _LOCK_RESTAURACION:
            _ESTADO_RESTAURACION["error"] = str(e)
            _ESTADO_RESTAURACION["resultado"] = f"❌ Error: {e}"
    finally:
        with _LOCK_RESTAURACION:
            _ESTADO_RESTAURACION["en_curso"] = False
            _ESTADO_RESTAURACION["fin"] = datetime.now().strftime("%H:%M:%S")

def _construir_restauracion_lanzar(usar_ia, apply_changes, libro_filtro=None, saltar_existentes=True):
    libro_filtro = (libro_filtro or "").strip()
    with _LOCK_RESTAURACION:
        if _ESTADO_RESTAURACION["en_curso"]:
            return (
                "⚠️ Ya hay una construcción en curso "
                f"(lanzada a las {_ESTADO_RESTAURACION['inicio']}). "
                "Pulsa 'Consultar estado' para ver el progreso."
            )
        _ESTADO_RESTAURACION.update({
            "en_curso": True,
            "usar_ia": usar_ia,
            "aplicar": apply_changes,
            "libro": libro_filtro or "TODOS",
            "inicio": datetime.now().strftime("%H:%M:%S"),
            "inicio_ts": time.time(),
            "fin": None,
            "resultado": "🟡 Construyendo la Escritura de la Restauración...",
            "error": None,
            "ultimo_verso": None,
            "total": None,
            "procesados": 0,
        })
    # Cuenta los pendientes fuera del lock (puede tardar un poco en ir a
    # Supabase) y luego los guarda; si tarda, el reloj simplemente
    # muestra "calculando..." hasta que este valor esté listo.
    total_pendientes = _contar_pendientes_restauracion(libro_filtro, saltar_existentes)
    with _LOCK_RESTAURACION:
        _ESTADO_RESTAURACION["total"] = total_pendientes
    hilo = threading.Thread(
        target=_ejecutar_restauracion_en_segundo_plano,
        args=(usar_ia, apply_changes, libro_filtro, saltar_existentes),
        daemon=True,
    )
    hilo.start()
    accion = "APLICANDO cambios" if apply_changes else "vista previa"
    libro_txt = f"libro: {libro_filtro}" if libro_filtro else "TODOS los libros"
    modo_txt = "reanudando (salta lo ya hecho)" if saltar_existentes else "rehaciendo todo desde cero"
    return (
        f"🟢 Lanzado en segundo plano ({accion}, IA: {'sí' if usar_ia else 'no'}, {libro_txt}, {modo_txt}), "
        f"iniciado a las {_ESTADO_RESTAURACION['inicio']}.\n\n"
        "Puedes cerrar esta pestaña: el trabajo sigue corriendo en el servidor. "
        "Vuelve y pulsa 'Consultar estado' para ver el progreso."
    )

def construir_restauracion_preview(usar_ia, libro_filtro="", saltar_existentes=True):
    return _construir_restauracion_lanzar(usar_ia, apply_changes=False, libro_filtro=libro_filtro, saltar_existentes=saltar_existentes)

def construir_restauracion_apply(usar_ia, libro_filtro="", saltar_existentes=True):
    return _construir_restauracion_lanzar(usar_ia, apply_changes=True, libro_filtro=libro_filtro, saltar_existentes=saltar_existentes)

def _consultar_estado_restauracion():
    with _LOCK_RESTAURACION:
        if _ESTADO_RESTAURACION["inicio"] is None:
            return _ESTADO_RESTAURACION["resultado"]
        if _ESTADO_RESTAURACION["en_curso"]:
            estado_txt = "🟡 en curso"
        elif _ESTADO_RESTAURACION["error"]:
            estado_txt = "❌ terminado con error"
        else:
            estado_txt = "✅ terminado"
        cabecera = (
            f"{'Aplicando cambios' if _ESTADO_RESTAURACION['aplicar'] else 'Vista previa'} | "
            f"IA: {'sí' if _ESTADO_RESTAURACION['usar_ia'] else 'no'} | "
            f"Libro: {_ESTADO_RESTAURACION.get('libro') or 'TODOS'}\n"
            f"Iniciado: {_ESTADO_RESTAURACION['inicio']} | Estado: {estado_txt}"
            + (f" | Fin: {_ESTADO_RESTAURACION['fin']}" if _ESTADO_RESTAURACION["fin"] else "")
            + "\n"
        )
        uv = _ESTADO_RESTAURACION.get("ultimo_verso")
        if uv:
            cabecera += (
                f"Último versículo guardado: {uv['libro']} {uv['capitulo']}:{uv['verso']} "
                f"(a las {uv['hora']})\n"
                f"  → {uv['texto']}\n"
            )
        cabecera += "\n"
        return cabecera + _ESTADO_RESTAURACION["resultado"]

def _reloj_restauracion_html():
    """
    Devuelve el HTML del reloj de cuenta atrás de 'Construir la Escritura
    de la Restauración': mientras está en curso, estima el tiempo restante
    a partir de la velocidad real (versículos ya hechos / tiempo
    transcurrido) y lo muestra en grande, en dorado. Al terminar, muestra
    un mensaje final. Si no se ha lanzado nada todavía, no muestra reloj.
    """
    ORO = "#D4AF37"
    with _LOCK_RESTAURACION:
        inicio_ts = _ESTADO_RESTAURACION.get("inicio_ts")
        en_curso = _ESTADO_RESTAURACION["en_curso"]
        total = _ESTADO_RESTAURACION.get("total")
        procesados = _ESTADO_RESTAURACION.get("procesados") or 0
        error = _ESTADO_RESTAURACION.get("error")

    if inicio_ts is None:
        return ""

    if not en_curso:
        if error:
            return (
                f"<div style='text-align:center;padding:10px;'>"
                f"<div style='font-size:1.4em;font-weight:bold;color:{ORO};'>❌ Terminado con error</div>"
                f"</div>"
            )
        return (
            f"<div style='text-align:center;padding:10px;'>"
            f"<div style='font-size:1.4em;font-weight:bold;color:{ORO};'>✅ Restauración completa</div>"
            f"</div>"
        )

    transcurrido = max(time.time() - inicio_ts, 0.0)

    if not total or procesados == 0:
        return (
            f"<div style='text-align:center;padding:10px;'>"
            f"<div style='font-size:0.9em;color:#888;'>Tiempo restante estimado</div>"
            f"<div style='font-size:2em;font-weight:bold;color:{ORO};font-family:monospace;'>calculando…</div>"
            f"</div>"
        )

    ritmo = transcurrido / procesados  # segundos por versículo
    restantes = max(total - procesados, 0)
    segundos_restantes = int(round(ritmo * restantes))

    horas, resto = divmod(segundos_restantes, 3600)
    minutos, segundos = divmod(resto, 60)
    cuenta_atras = f"{horas:02d}:{minutos:02d}:{segundos:02d}"

    porcentaje = min(100.0, (procesados / total) * 100) if total else 0.0

    return (
        f"<div style='text-align:center;padding:10px;'>"
        f"<div style='font-size:0.9em;color:#888;'>Tiempo restante estimado</div>"
        f"<div style='font-size:2.4em;font-weight:bold;color:{ORO};font-family:monospace;letter-spacing:2px;'>{cuenta_atras}</div>"
        f"<div style='font-size:0.85em;color:#888;'>{procesados} / {total} versículos ({porcentaje:.1f}%)</div>"
        f"</div>"
    )

# ----------------------------------------------------------------------
# Migración de la base de datos EN SEGUNDO PLANO.
#
# Antes, el botón llamaba directamente a _migrate_rows() y la petición
# se quedaba "colgada" hasta terminar; si cerrabas la pestaña o navegabas
# a otra parte, Gradio cancelaba esa tarea y el trabajo se paraba a medias.
#
# Ahora el botón solo LANZA un hilo (threading.Thread) que sigue corriendo
# en el servidor pase lo que pase con tu navegador, y guarda el resultado
# en una variable global. Un botón aparte ("Consultar estado") lee esa
# variable cuando quieras ver cómo va, sin depender de que la conexión
# original siga abierta.
# ----------------------------------------------------------------------
_LOCK_MIGRACION = threading.Lock()
_ESTADO_MIGRACION = {
    "en_curso": False,
    "modo": None,
    "aplicar": None,
    "usar_ia": None,
    "inicio": None,
    "fin": None,
    "resultado": "Todavía no se ha lanzado ningún trabajo de migración.",
    "error": None,
}

def _ejecutar_migracion_en_segundo_plano(modo, apply_changes, usar_ia):
    try:
        resultado = _migrate_rows(modo, apply_changes=apply_changes, usar_ia=usar_ia)
        with _LOCK_MIGRACION:
            _ESTADO_MIGRACION["resultado"] = resultado
            _ESTADO_MIGRACION["error"] = None
    except Exception as e:
        logging.error("Error en migración en segundo plano: %s", e)
        with _LOCK_MIGRACION:
            _ESTADO_MIGRACION["error"] = str(e)
            _ESTADO_MIGRACION["resultado"] = f"❌ Error: {e}"
    finally:
        with _LOCK_MIGRACION:
            _ESTADO_MIGRACION["en_curso"] = False
            _ESTADO_MIGRACION["fin"] = datetime.now().strftime("%H:%M:%S")

def _lanzar_migracion(modo_filter, usar_ia, apply_changes):
    modo = (modo_filter or "").strip() or None
    with _LOCK_MIGRACION:
        if _ESTADO_MIGRACION["en_curso"]:
            return (
                "⚠️ Ya hay un trabajo de migración en curso "
                f"(lanzado a las {_ESTADO_MIGRACION['inicio']}). "
                "Espera a que termine o pulsa 'Consultar estado' para ver el progreso."
            )
        _ESTADO_MIGRACION.update({
            "en_curso": True,
            "modo": modo or "(todos)",
            "aplicar": apply_changes,
            "usar_ia": usar_ia,
            "inicio": datetime.now().strftime("%H:%M:%S"),
            "fin": None,
            "resultado": "🟡 Trabajo en curso...",
            "error": None,
        })
    hilo = threading.Thread(
        target=_ejecutar_migracion_en_segundo_plano,
        args=(modo, apply_changes, usar_ia),
        daemon=True,
    )
    hilo.start()
    accion = "APLICANDO cambios" if apply_changes else "vista previa"
    return (
        f"🟢 Trabajo lanzado en segundo plano ({accion}, modo: {modo or '(todos)'}, "
        f"IA: {'sí' if usar_ia else 'no'}), iniciado a las {_ESTADO_MIGRACION['inicio']}.\n\n"
        "Puedes cerrar esta pestaña o navegar a otra parte de la app: el trabajo sigue "
        "corriendo en el servidor. Vuelve aquí y pulsa 'Consultar estado' para ver el progreso."
    )

def _consultar_estado_migracion():
    with _LOCK_MIGRACION:
        if _ESTADO_MIGRACION["inicio"] is None:
            return _ESTADO_MIGRACION["resultado"]
        if _ESTADO_MIGRACION["en_curso"]:
            estado_txt = "🟡 en curso"
        elif _ESTADO_MIGRACION["error"]:
            estado_txt = "❌ terminado con error"
        else:
            estado_txt = "✅ terminado"
        cabecera = (
            f"Modo: {_ESTADO_MIGRACION['modo']} | "
            f"{'Aplicando cambios' if _ESTADO_MIGRACION['aplicar'] else 'Vista previa'} | "
            f"IA: {'sí' if _ESTADO_MIGRACION['usar_ia'] else 'no'}\n"
            f"Iniciado: {_ESTADO_MIGRACION['inicio']} | Estado: {estado_txt}"
            + (f" | Fin: {_ESTADO_MIGRACION['fin']}" if _ESTADO_MIGRACION["fin"] else "")
            + "\n\n"
        )
        return cabecera + _ESTADO_MIGRACION["resultado"]

def migrate_preview(modo_filter, usar_ia):
    return _lanzar_migracion(modo_filter, usar_ia, apply_changes=False)

def migrate_apply(modo_filter, usar_ia):
    return _lanzar_migracion(modo_filter, usar_ia, apply_changes=True)

def save_encuadrado(libro_raw: str, texto: str):
    """
    Toma el texto del cuadro "Traducción (editable)" (formato de líneas
    "capitulo:verso texto...", el que genera process_translation y
    también load_text_by_id) y lo guarda en Supabase, tabla
    'traducciones', modo='encuadrado', para el libro seleccionado en el
    desplegable (usa el valor RAW tal cual está en Supabase, no el
    nombre en español). Actualiza los versículos que ya existían y crea
    (insert) los que faltaban.
    """
    if not libro_raw:
        return "⚠️ Selecciona primero un libro del desplegable."
    if not texto or not texto.strip():
        return "⚠️ No hay texto para guardar."

    pattern = re.compile(r"^(\d+):(\d+)\s+(.*)$")
    parsed = []
    for line in texto.splitlines():
        line = line.strip()
        if not line:
            continue
        m = pattern.match(line)
        if not m:
            return (
                "⚠️ No pude interpretar esta línea (se esperaba "
                f"'capitulo:verso texto'):\n{line}"
            )
        capitulo, verso, es = int(m.group(1)), int(m.group(2)), m.group(3)
        parsed.append((capitulo, verso, es))

    if not parsed:
        return "⚠️ No se encontraron versículos con el formato 'capitulo:verso texto'."

    try:
        # Traer los pares (capitulo, verso) que YA existen para modo='encuadrado'
        existentes = set()
        batch_size = 1000
        offset = 0
        while True:
            resp = (
                supabase.table("traducciones")
                .select("capitulo, verso")
                .eq("libro", libro_raw)
                .eq("modo", "encuadrado")
                .range(offset, offset + batch_size - 1)
                .execute()
            )
            rows = resp.data or []
            for r in rows:
                existentes.add((r["capitulo"], r["verso"]))
            if len(rows) < batch_size:
                break
            offset += batch_size

        actualizadas = 0
        insertadas = 0
        for capitulo, verso, es in parsed:
            if (capitulo, verso) in existentes:
                (
                    supabase.table("traducciones")
                    .update({"es": es})
                    .eq("libro", libro_raw)
                    .eq("capitulo", capitulo)
                    .eq("verso", verso)
                    .eq("modo", "encuadrado")
                    .execute()
                )
                actualizadas += 1
            else:
                supabase.table("traducciones").insert({
                    "libro": libro_raw,
                    "capitulo": capitulo,
                    "verso": verso,
                    "modo": "encuadrado",
                    "es": es,
                }).execute()
                insertadas += 1

        return (
            f"✅ Guardado en Supabase para '{libro_raw}' (modo=encuadrado)\n"
            f"Versículos actualizados: {actualizadas}\n"
            f"Versículos nuevos insertados: {insertadas}"
        )
    except Exception as e:
        logging.error("Error guardando encuadrado: %s", e)
        return f"❌ Error al guardar: {e}"

# ----------------------------------------------------------------------
# Gradio Interface
# ----------------------------------------------------------------------
import subprocess as _subprocess

_CARPETA_SCRIPTS = Path(__file__).parent


def _ejecutar_script(nombre_archivo: str, args=None, timeout: int = 240) -> str:
    """Corre uno de los scripts sueltos del proyecto (los del zip 'Escritura
    de la Restauración') como subproceso, y devuelve su salida para
    mostrarla en el textbox del paso correspondiente.

    No importa el script como módulo (varios tienen código de nivel
    superior con efectos secundarios): lo ejecuta tal cual se ejecutaría
    a mano en la terminal, heredando las variables de entorno (Secrets)
    ya configuradas en el Space.
    """
    ruta = _CARPETA_SCRIPTS / nombre_archivo
    if not ruta.exists():
        return f"⚠️ No encuentro {nombre_archivo} junto a app.py. Súbelo a la raíz del repo."
    cmd = [sys.executable, str(ruta)] + [str(a) for a in (args or []) if a not in (None, "")]
    try:
        r = _subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout, cwd=str(_CARPETA_SCRIPTS)
        )
        salida = (r.stdout or "").strip()
        if r.returncode != 0:
            salida += "\n\n--- ERROR (código %s) ---\n%s" % (r.returncode, (r.stderr or "").strip()[-2000:])
        return salida[-6000:] if salida else "(el script terminó sin mostrar nada)"
    except _subprocess.TimeoutExpired:
        return (
            f"⏱️ {nombre_archivo} llevaba más de {timeout}s corriendo. Si es un paso "
            "largo (traducir todo el diccionario, todos los libros...) es normal: "
            "estos scripts son reanudables, vuelve a pulsar el botón más tarde y "
            "seguirá desde donde se quedó."
        )
    except Exception as e:
        return f"⚠️ Error ejecutando {nombre_archivo}: {e}"


DECLARACION_CIRCULO = (
    "Selló el Círculo Sagrado sobre la Escritura de la Restauración: "
    "trabajo de traducción revisado y cerrado con intención de verdad."
)
HEBREO_CIRCULO = "לְבַטֵּל אֶת הָרַע אֲשֶׁר נַעֲשָׂה בִּימֵי קֶדֶם, אָמֵן"
TRANSLIT_CIRCULO = "L'vatel et ha-ra asher na'asah bi-mei kedem, amén"


def sellar_circulo_sagrado(nota: str = ""):
    """Registra en Supabase (tabla 'circulo_sagrado') el cierre simbólico de
    una sesión de trabajo sobre la traducción: fecha, y una nota opcional.

    No borra ni modifica ninguna traducción ya guardada en modo
    'encuadrado': es solo un sello/registro de que la sesión fue revisada
    y cerrada. Requiere que exista en Supabase una tabla:

        create table circulo_sagrado (
            id bigint generated always as identity primary key,
            declaracion text,
            nota text,
            creado_en timestamptz default now()
        );
    """
    try:
        supabase.table("circulo_sagrado").insert({
            "declaracion": DECLARACION_CIRCULO,
            "nota": (nota or "").strip(),
        }).execute()
        return (
            "🔵 Círculo sellado. Quedó registrado en Supabase "
            f"({datetime.now().strftime('%Y-%m-%d %H:%M')})."
        )
    except Exception as e:
        logging.error("Error al sellar circulo_sagrado: %s", e)
        return (
            "⚠️ No se pudo registrar en Supabase (revisa que exista la "
            "tabla 'circulo_sagrado'). Detalle: " + str(e)
        )


# ======================================================================
# 🔵 CÍRCULO SAGRADO AUTOMÁTICO
# ----------------------------------------------------------------------
# Un solo botón que RECORRE todas las capas: lanza cada script en un
# HILO de fondo (invisible para el ojo), en orden, abriendo la puerta de
# arriba que le toca a cada paso (con su sello: partículas, nombre y
# mensaje del pacto). Un historial se refresca solo cada 4 s. No sella
# en oro ni recita la oración: eso lo pulsas TÚ al final.
#
# PIPELINE_CIRCULO: la secuencia. Cada fila es
#     (puerta 0-11, título, script, argumentos, timeout_segundos)
# Edítala a tu gusto — añade, quita o reordena filas. Se dejaron fuera a
# propósito: curar.py (necesita una palabra concreta cada vez), el
# aprendiz (predicaba en vez de traducir), y la generación del PDF (esa
# la haces tú a mano, como te gusta). El sello dorado y la restauración
# también son tuyos.
# ======================================================================
PIPELINE_CIRCULO = [
    # --- Puerta 0 · Ruben (fuentes) ---------------------------------
    (0,  "Descargar el Tanaj hebreo (Sefaria)",     "libro.py",                        None,               900),
    (0,  "Descargar el Tanaj analizado con Strong", "tanaj.py",                        None,               900),
    (0,  "Paso 0.5 - Preparar el diccionario base", "preparar_diccionario_base.py",    None,               300),
    # --- Puerta 1 · Simeon (diccionario, sin subida manual) ---------
    (1,  "Convertir el diccionario",                "convertir_diccionario.py",        [str(BASE_DIR / "hebrew_dictionary_complete.json")], 300),
    (1,  "Completar el diccionario",                "00_completar_diccionario.py",     None,               300),
    (1,  "Diagnostico de Strong faltantes",         "diag_strong_faltantes.py",        None,               300),
    # --- Puerta 2 · Levi (traducir con IA) ---------------------------
    (2,  "Traducir el diccionario con IA",          "01_traducir_diccionario.py",      None,               280),
    (2,  "Exportar palabras mal traducidas",        "exportar_properly.py",            None,               300),
    (2,  "Arreglar «properly» con IA",              "04_arreglar_properly.py",         None,               280),
    # --- Puerta 3 · Juda (pulir y ensamblar) -------------------------
    (3,  "Pulido final del diccionario",            "05_pulir_todo.py",                None,               300),
    (3,  "Puente analizado -> libros",               "02_puente_analizado_a_libros.py", None,               900),
    (3,  "Ensamblar el puzzle",                     "ensamblar.py",                    None,               900),
    # --- Puerta 4 · Dan (capa 11 + curado automatico capa 13) -------
    (4,  "Nombres/palabras sin traducir",           "nombres_frecuentes.py",           None,               300),
    (4,  "Capa 13 - Curar automatico con el Experto", "curar_automatico_paso.py",      None,               300),
    (4,  "Colisiones de Strong",                    "lista2_strong.py",                None,               300),
    # --- Puerta 5 · Neftali (circulo continuo: repite 7,8,9,11 solo para CONFIRMAR) --
    (5,  "Confirmar - Pulido del diccionario",      "05_pulir_todo.py",                None,               300),
    (5,  "Confirmar - Ensamblar de nuevo",          "ensamblar.py",                    None,               900),
    (5,  "Confirmar - Strong sin traducir (capa 11)", "nombres_frecuentes.py",         None,               300),
    # --- Puerta 6 · Gad (confirma capa 13 y sigue el flujo natural) -
    (6,  "Confirmar - Curado con el Experto (capa 12/13)", "curar_automatico_paso.py", None,               300),
    (6,  "Traduccion masiva con el motor",          "batch_translate_tanaj.py",        None,               280),
    (6,  "Subir el Tanaj ensamblado a Supabase",    "subir_ensamblado.py",             ["subir", "leyes"], 900),
    # --- Puerta 7 · Aser ----------------------------------------------
    (7,  "Encaje en cascada multi-proveedor",       "pretraducir_cascada.py",          None,               280),
    # Puertas 8, 9 y 10 (Isacar, Zabulon, Jose) quedan libres esta vuelta:
    # con los pasos reales de hoy no alcanza para llenarlas de a 3; se abriran
    # solas en cuanto sumes mas scripts al Circulo.
    # --- Puerta 11 · Benjamin, UNICA con 1 solo paso: el final -------
    (11, "Grabar la Escritura en PDF y armar el ZIP", "generar_pdfs_paso.py",          None,               900),
]

_LOCK_CIRCULO = threading.Lock()
_ESTADO_CIRCULO = {
    "en_curso": False,
    "estado_puertas": [False] * len(_TRIBUS_CAPAS),
    "paso": 0,
    "total": len(PIPELINE_CIRCULO),
    "log": [],           # líneas de historial (ya formateadas)
    "inicio": None,
    "fin": None,
    "terminado": False,
    "fase": "",          # texto corto de estado (corriendo / esperando token / reiniciando…)
    "reinicios": 0,      # nº de veces que se reinició desde el paso 0
    "cancelar": False,   # lo pone el botón Detener
    "exito": False,      # True solo si recorrió las 12 sin ningún fallo
}

# --- Reglas de reintento (el objetivo es la RESTAURACIÓN, no el vídeo) --
# - Fallo de TOKEN/clave de API  → espera en el paso y reintenta cada 10
#   min (tú pones el Secret; no gasta créditos mientras espera).
# - TIMEOUT (paso largo y reanudable, sigue habiendo trabajo) → reintenta
#   el MISMO paso enseguida (no tira el progreso ya hecho).
# - Cualquier OTRO fallo → vuelve a empezar desde el paso 0 (los pasos son
#   reanudables, así que al re-recorrer llega otra vez al que falló).
CIRCULO_ESPERA_TOKEN_SEG = 600        # 10 minutos entre reintentos por token
CIRCULO_MAX_ESPERAS_TOKEN = 144       # tope de esperas por token (~24 h) y para
CIRCULO_MAX_REINICIOS = 6             # tope de reinicios desde 0 por fallos no-token
CIRCULO_PAUSA_REINICIO_SEG = 12       # respiro antes de reiniciar desde 0
# Una capa dura de media hora a hora y media, y cada intento son ~280 s,
# así que hay que darle MUCHAS veces (≈20 trozos). Tope generoso por capa:
CIRCULO_MAX_REPETICIONES_CAPA = float("inf")  # SIN TOPE: repite la capa las veces que haga falta
CIRCULO_ESTANCADO_MAX = 3             # nº de intentos sin avanzar antes de reiniciar
CIRCULO_PAUSA_ENTRE_INTENTOS_SEG = 3  # respiro entre trozo y trozo de una misma capa


def _circulo_log(icono, texto):
    """Añade una línea al historial. El caller ya tiene _LOCK_CIRCULO."""
    ts = datetime.now().strftime("%H:%M:%S")
    _ESTADO_CIRCULO["log"].append(f"{icono} [{ts}] {texto}")
    if len(_ESTADO_CIRCULO["log"]) > 200:
        _ESTADO_CIRCULO["log"] = _ESTADO_CIRCULO["log"][-200:]


# Pistas de que el fallo es de TOKEN/clave de API (o Secret sin poner).
# En estos casos NO se reinicia: se espera a que pongas la clave.
_PISTAS_TOKEN = (
    "api key", "api_key", "apikey", "api-key", "token", "unauthorized",
    "authentication", "authenticate", "authorization", "credential",
    "forbidden", "permission denied", "invalid key", "invalid api",
    "no api key", "key not found", "must be set", "not set",
    "missing key", "no autoriz", "sin clave", "falta la clave",
    " 401", " 403", "http 401", "http 403", "status 401", "status 403",
    "cerebras_api_key", "cerebras_keys", "nvidia_key", "nvidia_keys",
    "groq_api_key", "openai_api_key", "supabase_key", "supabase_url",
    "hf_token", "huggingface", "quota", "rate limit", "429",
)


def _clasificar_salida(salida: str) -> str:
    """Devuelve 'ok' | 'token' | 'timeout' | 'error' a partir del texto que
    devuelve _ejecutar_script.

    Clave: primero se mira si hubo fallo. Si el script salió BIEN (sin
    marca de error ni timeout), es 'ok' aunque imprima cosas como
    'tokens usados: 1200' — esas palabras solo cuentan si hubo fallo."""
    s = (salida or "").lower()
    hay_timeout = salida.lstrip().startswith("⏱️") or "timeoutexpired" in s
    hay_error = ("--- error" in s) or salida.lstrip().startswith("⚠️")
    if not hay_timeout and not hay_error:
        return "ok"
    # Hubo fallo. ¿Es por falta/invalidez de clave o token?
    if any(p in s for p in _PISTAS_TOKEN):
        return "token"
    if hay_timeout:
        return "timeout"
    return "error"


# Palabras que, en la salida de un script, significan "AÚN QUEDA TRABAJO"
# (hay que volver a darle a esa capa). El objetivo es leer la pantalla para
# saber si la capa terminó o si le falta. Edita/añade las tuyas si tus
# scripts usan otras palabras.
_PENDIENTE_MARCADORES = (
    "pendiente", "pendientes", "quedan", "queda ", "faltan", "falta ",
    "restante", "restantes", "por procesar", "por traducir", "por hacer",
    "sin procesar", "continuar", "continúa", "reanud", "resume", "resuming",
    "remaining", "to do", "todavía", "vuelve a pulsar",
    "seguirá desde", "más tarde", "no terminó", "incompleto", "parcial",
    "en curso", "procesando",
)

# Palabras que significan "YA ESTÁ, la capa terminó". Se miran ANTES que las
# de pendiente para que "sin pendientes" / "nada pendiente" no confundan.
_HECHO_MARCADORES = (
    "sin pendientes", "nada pendiente", "0 pendientes", "cero pendientes",
    "no hay pendientes", "no quedan", "nada que hacer", "nada por procesar",
    "todo listo", "ya está todo", "completado", "completada", "completo",
    "finalizado", "finalizada", "terminado sin", "todos los libros",
    "nothing to do", "no pending", "already done", "all done", "complete",
    "finished", "100%",
)


def _progreso_de(salida: str):
    """Busca un progreso tipo 'N/M' en la salida. Devuelve (hechos, total)
    o None. Sirve para leer '3397/8674' o '500/23206'."""
    m = re.search(r"(\d[\d.,]*)\s*/\s*(\d[\d.,]*)", salida or "")
    if not m:
        return None
    try:
        a = int(re.sub(r"[.,]", "", m.group(1)))
        b = int(re.sub(r"[.,]", "", m.group(2)))
    except ValueError:
        return None
    return (a, b) if b > 0 else None


def _hay_mas_trabajo(salida: str) -> bool:
    """Lee la pantalla y decide si a la capa AÚN le falta (hay que darle
    otra vez) o si ya terminó. El progreso numérico 'N/M' manda por encima
    de las palabras."""
    s = (salida or "").lower()
    # 1) Progreso numérico: es lo más fiable. Falta solo si N < M.
    pr = _progreso_de(salida)
    if pr:
        return pr[0] < pr[1]
    # 2) Porcentaje.
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*%", salida or "")
    if m:
        try:
            return float(m.group(1).replace(",", ".")) < 99.9
        except ValueError:
            pass
    # 3) Palabras de "hecho" antes que las de "pendiente".
    if any(h in s for h in _HECHO_MARCADORES):
        return False
    if any(p in s for p in _PENDIENTE_MARCADORES):
        return True
    # 4) Sin señales: si salió bien y no dijo que faltaba, se da por hecha.
    return False


def _dormir_cancelable(segundos: int) -> bool:
    """Duerme en trozos cortos vigilando el botón Detener. Devuelve True si
    lo cancelaron durante la espera."""
    pasos = max(1, int(segundos // 3))
    for _ in range(pasos):
        with _LOCK_CIRCULO:
            if _ESTADO_CIRCULO["cancelar"]:
                return True
        time.sleep(3)
    return False


def _correr_un_paso(indice):
    """Ejecuta el paso `indice` DÁNDOLE LAS VECES QUE HAGA FALTA hasta que la
    capa termina de verdad. Cada intento son ~280 s (un trozo); una capa
    entera puede tardar de media hora a hora y media, o sea ≈20 trozos. Tras
    cada intento LEE LA PANTALLA para saber si aún queda trabajo o si ya está.
    Devuelve: 'ok' | 'reiniciar' | 'parar' | 'cancelado'."""
    puerta, titulo, script, args, timeout = PIPELINE_CIRCULO[indice]
    with _LOCK_CIRCULO:
        _ESTADO_CIRCULO["paso"] = indice + 1
        _ESTADO_CIRCULO["fase"] = f"corriendo: {titulo}"
        _circulo_log("▶️", f"Puerta {puerta} · {titulo} — empiezo (le daré las veces que haga falta)…")

    esperas_token = 0
    repeticiones = 0
    prev_prog = None
    estancado = 0
    while True:
        with _LOCK_CIRCULO:
            if _ESTADO_CIRCULO["cancelar"]:
                return "cancelado"

        salida = _ejecutar_script(script, args, timeout=timeout)   # fuera del lock
        tipo = _clasificar_salida(salida)
        cola = " ".join((salida or "").split())[:200]

        # --- Falta la clave/token: esperar y reintentar sin contar trozo ---
        if tipo == "token":
            esperas_token += 1
            if esperas_token > CIRCULO_MAX_ESPERAS_TOKEN:
                with _LOCK_CIRCULO:
                    _circulo_log("⛔", f"{titulo}: sigo sin clave tras muchas esperas. Paro. Pon el Secret en el Space y vuelve a activar el Círculo.")
                return "parar"
            with _LOCK_CIRCULO:
                _ESTADO_CIRCULO["fase"] = f"esperando token: {titulo}"
                _circulo_log("⏸️", f"{titulo}: falta la clave/token de la API. Pon el Secret; reintento en 10 min ({esperas_token}/{CIRCULO_MAX_ESPERAS_TOKEN}). — {cola}")
            if _dormir_cancelable(CIRCULO_ESPERA_TOKEN_SEG):
                return "cancelado"
            continue

        # --- Error de verdad (no token): reiniciar desde el paso 0 ---------
        if tipo == "error":
            with _LOCK_CIRCULO:
                _circulo_log("🔁", f"{titulo}: falló (no es de token). Reinicio el Círculo desde el paso 0. — {cola}")
            return "reiniciar"

        # --- 'ok' o 'timeout': fue un TROZO. Leo la pantalla para ver si
        #     la capa ya terminó o si aún le queda. -------------------------
        repeticiones += 1
        mas = (tipo == "timeout") or _hay_mas_trabajo(salida)

        # ¿Está avanzando? Si el progreso 'N/M' no sube en varios intentos,
        # es que se atascó (no es token) -> reiniciar desde 0.
        prog = _progreso_de(salida)
        if prog and prev_prog and prog[0] <= prev_prog[0] and tipo != "timeout":
            estancado += 1
        else:
            estancado = 0
        if prog:
            prev_prog = prog

        if not mas:
            # La pantalla dice que ya no queda nada: capa COMPLETA.
            with _LOCK_CIRCULO:
                _ESTADO_CIRCULO["estado_puertas"][puerta] = True
                _ESTADO_CIRCULO["fase"] = ""
                extra = f" ({prog[0]}/{prog[1]})" if prog else ""
                _circulo_log("✅", f"{titulo}: COMPLETA tras {repeticiones} intento(s){extra}. {cola}")
            return "ok"

        if estancado >= CIRCULO_ESTANCADO_MAX:
            with _LOCK_CIRCULO:
                _circulo_log("🔁", f"{titulo}: lleva {estancado} intentos sin avanzar (atascada). Reinicio desde el paso 0. — {cola}")
            return "reiniciar"

        if repeticiones > CIRCULO_MAX_REPETICIONES_CAPA:
            with _LOCK_CIRCULO:
                _circulo_log("⛔", f"{titulo}: {repeticiones} intentos y sigue sin darse por terminada. Paro para que la revises (mira el historial). ")
            return "parar"

        # Aún queda: se lo doy otra vez a la MISMA capa.
        with _LOCK_CIRCULO:
            va = f" · va {prog[0]}/{prog[1]}" if prog else ""
            _ESTADO_CIRCULO["fase"] = f"repitiendo: {titulo} (intento {repeticiones}){va}"
            _circulo_log("↻", f"{titulo}: aún queda, le doy otra vez (intento {repeticiones}{va}). — {cola}")
        if _dormir_cancelable(CIRCULO_PAUSA_ENTRE_INTENTOS_SEG):
            return "cancelado"
        continue


def _correr_circulo():
    """Hilo de fondo. El objetivo es RESTAURAR el Tanaj, no lucir bonito.
    Recorre PIPELINE_CIRCULO de principio a fin. Si un paso falla y NO es de
    token, vuelve a empezar desde el paso 0 (los pasos son reanudables, así
    que re-recorre rápido lo ya hecho y vuelve a intentar el que falló). Si
    es de token, espera y reintenta cada 10 min. No termina hasta restaurar
    del todo, o hasta que lo detengas o tope los límites de seguridad."""
    exito = False
    try:
        while True:
            with _LOCK_CIRCULO:
                if _ESTADO_CIRCULO["cancelar"]:
                    break
                # Cada pasada re-recorre las 12 puertas desde cero.
                _ESTADO_CIRCULO["estado_puertas"] = [False] * len(_TRIBUS_CAPAS)

            reiniciar = False
            parar = False
            for idx in range(len(PIPELINE_CIRCULO)):
                res = _correr_un_paso(idx)
                if res == "ok":
                    continue
                if res == "cancelado":
                    with _LOCK_CIRCULO:
                        _circulo_log("⏹️", "Detenido por ti.")
                    parar = True
                    break
                if res == "parar":
                    parar = True
                    break
                if res == "reiniciar":
                    reiniciar = True
                    break
            else:
                exito = True          # el for acabó sin break: las 12 OK
                break

            if parar:
                break
            if not reiniciar:
                break

            with _LOCK_CIRCULO:
                _ESTADO_CIRCULO["reinicios"] += 1
                n = _ESTADO_CIRCULO["reinicios"]
            if n > CIRCULO_MAX_REINICIOS:
                with _LOCK_CIRCULO:
                    _circulo_log("⛔", f"Llegué al tope de {CIRCULO_MAX_REINICIOS} reinicios: hay un paso que falla siempre por algo que NO es el token. Míralo a mano (el historial dice cuál); no sigo para no gastar créditos en balde.")
                break
            with _LOCK_CIRCULO:
                _ESTADO_CIRCULO["fase"] = "reiniciando desde el paso 0…"
                _circulo_log("🔁", f"Vuelvo a empezar desde el paso 0 (reinicio {n}/{CIRCULO_MAX_REINICIOS}).")
            if _dormir_cancelable(CIRCULO_PAUSA_REINICIO_SEG):
                with _LOCK_CIRCULO:
                    _circulo_log("⏹️", "Detenido por ti.")
                break
    except Exception as e:  # pragma: no cover
        with _LOCK_CIRCULO:
            _circulo_log("❌", f"El Círculo se cortó por un error inesperado: {e}")
    finally:
        with _LOCK_CIRCULO:
            if exito:
                _ESTADO_CIRCULO["estado_puertas"] = [True] * len(_TRIBUS_CAPAS)
                _circulo_log("🌟", "RESTAURACIÓN COMPLETA: las 12 puertas recorridas sin un solo fallo. Ahora sella tú el Círculo Sagrado.")
            _ESTADO_CIRCULO["exito"] = exito
            _ESTADO_CIRCULO["en_curso"] = False
            _ESTADO_CIRCULO["terminado"] = True
            _ESTADO_CIRCULO["fase"] = ""
            _ESTADO_CIRCULO["cancelar"] = False
            _ESTADO_CIRCULO["fin"] = datetime.now().strftime("%H:%M:%S")


def _circulo_historial_html():
    """HTML del historial (estilo pergamino, con estilos en línea para no
    depender del tema). Lee el estado bajo lock."""
    with _LOCK_CIRCULO:
        lineas = list(_ESTADO_CIRCULO["log"])[-40:]
        paso = _ESTADO_CIRCULO["paso"]
        total = _ESTADO_CIRCULO["total"]
        en_curso = _ESTADO_CIRCULO["en_curso"]
        inicio = _ESTADO_CIRCULO["inicio"]
        fin = _ESTADO_CIRCULO["fin"]
        fase = _ESTADO_CIRCULO["fase"]
        reinicios = _ESTADO_CIRCULO["reinicios"]
        exito = _ESTADO_CIRCULO["exito"]
    if en_curso:
        estado_txt = f"⏳ {fase}" if fase else "⏳ en curso"
    elif fin:
        estado_txt = "🌟 restaurado" if exito else "⏹️ parado"
    else:
        estado_txt = "en espera"
    cab = f"Paso {paso}/{total} · {estado_txt}"
    if reinicios:
        cab += f" · reinicios: {reinicios}"
    if inicio:
        cab += f" · inicio {inicio}"
    if fin:
        cab += f" · fin {fin}"
    cuerpo = "<br>".join(html.escape(l) for l in lineas) if lineas else "…"
    return (
        "<div style='background:#1a130b;border:1px solid #8A5A1E;border-radius:10px;"
        "padding:12px 14px;margin:8px 0;'>"
        "<div style='color:#E6B860;font-weight:bold;margin-bottom:8px;"
        "font-family:Georgia,serif;'>🔵 " + html.escape(cab) + "</div>"
        "<div style='max-height:260px;overflow-y:auto;line-height:1.55;"
        "font-family:monospace;font-size:13px;color:#F2E8D5;white-space:pre-wrap;'>"
        + cuerpo +
        "</div></div>"
    )


def _circulo_snapshot():
    with _LOCK_CIRCULO:
        return list(_ESTADO_CIRCULO["estado_puertas"]), _ESTADO_CIRCULO["en_curso"]


def _lanzar_circulo():
    """Arranca el hilo (si no corre ya) y enciende el Timer.
    Devuelve: reino_html, reino_state, historial, timer."""
    with _LOCK_CIRCULO:
        ya = _ESTADO_CIRCULO["en_curso"]
        if not ya:
            _ESTADO_CIRCULO.update({
                "en_curso": True,
                "terminado": False,
                "estado_puertas": [False] * len(_TRIBUS_CAPAS),
                "paso": 0,
                "log": [],
                "fin": None,
                "inicio": datetime.now().strftime("%H:%M:%S"),
                "fase": "arrancando…",
                "reinicios": 0,
                "cancelar": False,
                "exito": False,
            })
            _circulo_log("🔵", "Círculo activado. Objetivo: restaurar el Tanaj recorriendo las 12 puertas.")
    if not ya:
        threading.Thread(target=_correr_circulo, daemon=True).start()
    estado, _ = _circulo_snapshot()
    return _reino_render(estado), estado, _circulo_historial_html(), gr.Timer(active=True)


def _detener_circulo():
    """Pide al hilo que pare en cuanto pueda (entre pasos o en una espera)."""
    with _LOCK_CIRCULO:
        if _ESTADO_CIRCULO["en_curso"]:
            _ESTADO_CIRCULO["cancelar"] = True
            _circulo_log("⏹️", "Pediste detener el Círculo; parando en cuanto termine el paso actual…")
    return _circulo_historial_html()


def _tick_circulo():
    """Cada 4 s: repinta las puertas de arriba + el historial. El Timer se
    apaga solo cuando el Círculo deja de estar en curso."""
    estado, en_curso = _circulo_snapshot()
    return _reino_render(estado), estado, _circulo_historial_html(), gr.Timer(active=en_curso)


with gr.Blocks(css=FENIX_CSS, theme=apply_fenix_theme(), title="Tanakh Translator") as demo:
    fenix_header("Tanakh Translator", "Traducción palabra‑por‑palabra del Tanaj al español")

    # ------------------------------------------------------------------
    # Text selection from database
    # ------------------------------------------------------------------
    with gr.Row():
        db_dropdown = gr.Dropdown(
            choices=[],
            label="Seleccionar texto guardado en la base",
            type="value",
            interactive=True
        )
        load_db_btn = gr.Button("Cargar texto", variant="secondary")
        save_db_btn = gr.Button("Guardar como encuadrado", variant="primary")
    save_status = gr.Markdown()
    # State to keep the last translation result (used for JSON download)
    translation_state = gr.State()
    # State: True when hebrew_input currently holds the "encuadrado" text
    # loaded from the database (already translated, faithful pass only)
    is_db_literal_state = gr.State(value=False)

    # ------------------------------------------------------------------
    # Manual input / file upload
    # ------------------------------------------------------------------
    with gr.Row():
        with gr.Column(scale=1):
            hebrew_input = gr.Textbox(
                label="Entrada de texto hebreo / edición del texto cargado (edita aquí y usa 'Guardar como encuadrado')",
                placeholder="Pegue aquí el texto hebreo...",
                lines=10,
                max_lines=20
            )
            file_input = gr.File(
                label="Cargar archivo (.txt, .pdf, .json)",
                file_count="single",
                type="filepath"
            )
            output_format = gr.Radio(
                choices=["JSON", "TXT", "PDF"],
                label="Formato de salida",
                value="TXT",
                type="value"
            )
            usar_ia_gramatica = gr.Checkbox(
                label="Reconstruir gramática con IA (Cerebras) — añade artículos/preposiciones "
                      "faltantes (ej. 'sobre faz' → 'sobre la faz') y rellena el sujeto/pronombre "
                      "implícito del hebreo (él, ella, ellos, ellas, lo, la, los, las); "
                      "más lento, requiere CEREBRAS_API_KEY",
                value=False
            )
            translate_btn = gr.Button(
                "Traducir",
                variant="primary",
                size="lg"
            )
        with gr.Column(scale=1):
            translation_display = gr.HTML(label="Texto traducido")
            warning_display = gr.HTML()
            translated_editable = gr.Textbox(
                label="Traducción (editable) — corrige si hace falta y luego usa 'Guardar como encuadrado'",
                lines=10,
                max_lines=30
            )
            download_file = gr.File(
                label="Descargar archivo",
                visible=False,
                type="filepath"
            )
            download_json_btn = gr.Button(
                "Descargar JSON",
                variant="secondary",
                visible=False
            )

    # ------------------------------------------------------------------
    # Populate dropdown on launch
    # ------------------------------------------------------------------
    def populate_dropdown():
        return gr.update(choices=fetch_texts_from_db())
    demo.load(fn=populate_dropdown, inputs=None, outputs=db_dropdown)

    # ------------------------------------------------------------------
    # Load selected text from DB into textarea
    # ------------------------------------------------------------------
    def load_selected_text(selected_id):
        if not selected_id:
            return "", False
        try:
            return load_text_by_id(selected_id), True
        except Exception as e:
            return f"Error al cargar texto: {e}", False
    load_db_btn.click(
        fn=load_selected_text,
        inputs=[db_dropdown],
        outputs=[hebrew_input, is_db_literal_state]
    )

    # ------------------------------------------------------------------
    # Guardar el texto editado como 'encuadrado' en Supabase
    # ------------------------------------------------------------------
    save_db_btn.click(
        fn=save_encuadrado,
        inputs=[db_dropdown, hebrew_input],
        outputs=[save_status]
    ).then(
        fn=populate_dropdown,
        inputs=None,
        outputs=db_dropdown
    )

    # Si el usuario edita el texto a mano, deja de ser el "encuadrado"
    # literal de la base y vuelve a tratarse como texto hebreo a traducir.
    hebrew_input.input(fn=lambda: False, inputs=None, outputs=is_db_literal_state)

    # ------------------------------------------------------------------
    # Main translation flow
    # ------------------------------------------------------------------
    translate_btn.click(
        fn=process_translation,
        inputs=[hebrew_input, file_input, output_format, is_db_literal_state, usar_ia_gramatica],
        outputs=[translation_display, warning_display, download_file, translation_state, download_json_btn, translated_editable]
    )

    # ------------------------------------------------------------------
    # JSON download button (independent of selected output format)
    # ------------------------------------------------------------------
    def handle_json_download(state):
        try:
            path = generate_json_download(state)
            return path, gr.update(visible=True)
        except Exception as e:
            return None, gr.update(visible=False)
    download_json_btn.click(
        fn=handle_json_download,
        inputs=[translation_state],
        outputs=[download_file, download_json_btn]
    )

    # ------------------------------------------------------------------
    # Administración: migrar nombres sagrados ya guardados en Supabase
    # ------------------------------------------------------------------
    with gr.Accordion("⚠️ Administración: aplicar nombres sagrados y gramática a la base de datos", open=False):
        gr.Markdown(
            "Corrige artículos duplicados como "
            "'el la tierra'→'la tierra', sobre las filas **ya guardadas** en la "
            "tabla `traducciones`. Si activas el repaso con IA, además añade "
            "artículos/preposiciones que falten (ej. 'sobre faz'→'sobre la faz') y "
            "rellena el sujeto/pronombre que el hebreo deja implícito en el verbo "
            "(él, ella, ellos, ellas, lo, la, los, las), decidiendo el género/número "
            "por el contexto de la frase; más lento y requiere el Secret "
            "`CEREBRAS_API_KEY`. Haz primero la vista "
            "previa; solo aplica de verdad cuando estés conforme con los ejemplos.\n\n"
            "**El trabajo corre en segundo plano en el servidor**: al pulsar el botón "
            "se lanza y puedes cerrar la pestaña o seguir usando el resto de la app sin "
            "que se pare. Pulsa 'Consultar estado' cuando quieras para ver cómo va o si "
            "ya terminó."
        )
        admin_modo = gr.Textbox(
            label="Limitar a un modo (opcional: encuadrado, ensamblado, ia, sin_ia)",
            placeholder="Déjalo vacío para todos los modos"
        )
        admin_usar_ia = gr.Checkbox(
            label="Incluir repaso gramatical con IA (Cerebras) — más lento",
            value=False
        )
        with gr.Row():
            preview_btn = gr.Button("Vista previa (no cambia nada)", variant="secondary")
            apply_btn = gr.Button("Aplicar cambios definitivos", variant="stop")
            estado_btn = gr.Button("🔄 Consultar estado")
        admin_output = gr.Textbox(label="Resultado", lines=15)

        preview_btn.click(fn=migrate_preview, inputs=[admin_modo, admin_usar_ia], outputs=[admin_output])
        apply_btn.click(fn=migrate_apply, inputs=[admin_modo, admin_usar_ia], outputs=[admin_output])
        estado_btn.click(fn=_consultar_estado_migracion, inputs=[], outputs=[admin_output])

    # ------------------------------------------------------------------
    # 📜 Construir la Escritura de la Restauración
    # ------------------------------------------------------------------
    with gr.Accordion("📜 Construir la Escritura de la Restauración", open=False):
        gr.Markdown(
            "Toma **todo** lo que ya está en modo `sin_ia` (la traducción literal "
            "palabra por palabra, resuelta con tu diccionario Strong) y construye "
            "automáticamente el modo `encuadrado`: corrige artículos duplicados y, si "
            "activas el repaso con IA, además redacta cada versículo en el castellano "
            "fluido de hoy — mismo significado exacto, rellenando sujetos/pronombres "
            "y artículos que el hebreo deja implícitos, sin parafrasear ni añadir "
            "teología. **No toca `sin_ia`**: crea o actualiza solo `encuadrado`.\n\n"
            "Corre en segundo plano en el servidor: puedes cerrar la pestaña y volver "
            "luego con 'Consultar estado'. Haz primero la vista previa."
        )
        restauracion_usar_ia = gr.Checkbox(
            label="Incluir repaso con IA (modelo local, sin límite; Cerebras de reserva) — mismo significado, castellano fluido de hoy",
            value=False
        )
        restauracion_libro = gr.Textbox(
            label="Libro a construir (déjalo vacío para TODOS los 39 libros)",
            placeholder="ej. Abdías, Rut, Amós..."
        )
        restauracion_saltar_existentes = gr.Checkbox(
            label="Reanudar: saltar los versículos que ya tienen 'encuadrado' guardado (recomendado si pararaste a medias)",
            value=True
        )
        with gr.Row():
            restauracion_preview_btn = gr.Button("Vista previa (no cambia nada)", variant="secondary")
            restauracion_apply_btn = gr.Button("✨ Construir la Escritura de la Restauración", variant="stop")
            restauracion_estado_btn = gr.Button("🔄 Consultar estado")
        restauracion_reloj = gr.HTML(value="")
        restauracion_timer = gr.Timer(2, active=False)
        restauracion_output = gr.Textbox(label="Resultado", lines=15)

        def _lanzar_preview_y_activar_reloj(usar_ia, libro, saltar_existentes):
            texto = construir_restauracion_preview(usar_ia, libro, saltar_existentes)
            return texto, _reloj_restauracion_html(), gr.Timer(active=True)

        def _lanzar_apply_y_activar_reloj(usar_ia, libro, saltar_existentes):
            texto = construir_restauracion_apply(usar_ia, libro, saltar_existentes)
            return texto, _reloj_restauracion_html(), gr.Timer(active=True)

        def _tick_reloj_restauracion():
            with _LOCK_RESTAURACION:
                sigue_en_curso = _ESTADO_RESTAURACION["en_curso"]
            # Se deja un último tick tras terminar para fijar el mensaje
            # final; después el propio Timer se desactiva solo.
            return _reloj_restauracion_html(), gr.Timer(active=sigue_en_curso)

        restauracion_preview_btn.click(
            fn=_lanzar_preview_y_activar_reloj,
            inputs=[restauracion_usar_ia, restauracion_libro, restauracion_saltar_existentes],
            outputs=[restauracion_output, restauracion_reloj, restauracion_timer],
        )
        restauracion_apply_btn.click(
            fn=_lanzar_apply_y_activar_reloj,
            inputs=[restauracion_usar_ia, restauracion_libro, restauracion_saltar_existentes],
            outputs=[restauracion_output, restauracion_reloj, restauracion_timer],
        )
        restauracion_estado_btn.click(
            fn=_consultar_estado_restauracion,
            inputs=[],
            outputs=[restauracion_output],
        )
        restauracion_timer.tick(
            fn=_tick_reloj_restauracion,
            inputs=[],
            outputs=[restauracion_reloj, restauracion_timer],
        )

    # ------------------------------------------------------------------
    # ⚙️ Encaje IA en cascada (NVIDIA NIM Llama 3.3 70B + Cerebras de
    # respaldo) — motor aparte de ia_encuadrado.py, con su propia rotación
    # multi-proveedor. Lee la fuente ('sin_ia') y escribe el resultado
    # ('encuadrado') directo en Supabase, igual que el resto del app.
    # No sustituye a "Construir la Escritura de la Restauración": es un
    # motor alternativo, pensado para cuando quieras usar NVIDIA/Cerebras
    # en vez del modelo local.
    # ------------------------------------------------------------------
    with gr.Accordion("⚙️ Encaje IA en cascada (NVIDIA + Cerebras)", open=False):
        if not _IA_ENCUADRADO_OK:
            gr.Markdown(
                "⚠️ No se pudo cargar `ia_encuadrado.py`: "
                f"`{_IA_ENCUADRADO_ERROR}`. Revisa que el archivo esté junto a "
                "`app.py` y que `pretraducir.py` / `pretraducir_cascada.py` "
                "estén disponibles."
            )
        else:
            gr.Markdown(
                "Motor alternativo de encaje gramatical: usa **NVIDIA NIM "
                "(Llama 3.3 70B)** como proveedor principal y **Cerebras** "
                "como respaldo, rotando entre varias claves si las tienes. "
                "Lee los versículos de la tabla `traducciones` en modo "
                "`sin_ia` y guarda el resultado en modo `encuadrado`, sin "
                "tocar nunca `sin_ia`. Es resumible: si lo detienes o se "
                "reinicia el Space, retoma justo donde se quedó.\n\n"
                "Requiere en los Secrets del Space: `SUPABASE_URL`, "
                "`SUPABASE_KEY`, y al menos una de `NVIDIA_KEYS` "
                "(o `NVIDIA_API_KEY`) / `CEREBRAS_KEYS` (o `CEREBRAS_API_KEY`)."
            )
            encaje_ia_libros = gr.Textbox(
                label="Libros a procesar (opcional, separados por coma; vacío = TODOS los 39)",
                placeholder="ej. Génesis, Abdías, Rut"
            )
            with gr.Row():
                encaje_ia_iniciar_btn = gr.Button("▶️ Iniciar encaje IA", variant="stop")
                encaje_ia_detener_btn = gr.Button("⏹ Detener", variant="secondary")
                encaje_ia_estado_btn = gr.Button("🔄 Consultar estado", variant="secondary")
            encaje_ia_mensaje = gr.Markdown()
            encaje_ia_estado_html = gr.HTML()

            def _encaje_ia_iniciar(libros_txt):
                libros_filtro = [x.strip() for x in (libros_txt or "").split(",") if x.strip()]
                msg = ia_encuadrado.iniciar(libros_filtro or None)
                return msg, ia_encuadrado.estado_html()

            def _encaje_ia_detener():
                msg = ia_encuadrado.detener()
                return msg, ia_encuadrado.estado_html()

            def _encaje_ia_estado():
                return ia_encuadrado.estado_html()

            encaje_ia_iniciar_btn.click(
                fn=_encaje_ia_iniciar,
                inputs=[encaje_ia_libros],
                outputs=[encaje_ia_mensaje, encaje_ia_estado_html],
            )
            encaje_ia_detener_btn.click(
                fn=_encaje_ia_detener,
                inputs=[],
                outputs=[encaje_ia_mensaje, encaje_ia_estado_html],
            )
            encaje_ia_estado_btn.click(
                fn=_encaje_ia_estado,
                inputs=[],
                outputs=[encaje_ia_estado_html],
            )

    # ------------------------------------------------------------------
    # Buscador y editor de frases (por palabra)
    # ------------------------------------------------------------------
    with gr.Accordion("🔎 Buscar palabra y editar frases", open=False):
        gr.Markdown(
            "Escribe una palabra (o parte de ella) y pulsa 'Buscar'. "
            "Aparecerán todas las frases ya guardadas (modo 'encuadrado') "
            "que la contienen, cada una en su propia fila, con dos columnas: "
            "**Antes** (el texto tal cual está guardado, de solo lectura como "
            "referencia) y **Después** (editable). Puedes escribir tú mismo "
            "el cambio en «Después», o pulsar '🤖 Sugerir con IA' para que "
            "proponga, frase por frase, la palabra que mejor encajaría en el "
            "contexto (requiere el Secret CEREBRAS_API_KEY). En ambos casos "
            "el cambio queda solo en pantalla — nada se guarda hasta que "
            "pulses 'Guardar cambios'."
        )
        with gr.Row():
            buscar_palabra_input = gr.Textbox(
                label="Palabra a buscar",
                placeholder="ej. tierra"
            )
            buscar_libro_filtro = gr.Textbox(
                label="Filtrar por libro (opcional, vacío = buscar en todos)",
                placeholder="ej. Génesis"
            )
            buscar_btn = gr.Button("🔍 Buscar", variant="secondary")
        resultados_tabla = gr.Dataframe(
            headers=["Libro", "Capítulo", "Verso", "Antes", "Después"],
            datatype=["str", "number", "number", "str", "str"],
            row_count=(0, "dynamic"),
            col_count=(5, "fixed"),
            interactive=True,
            wrap=True
        )
        buscar_status = gr.Markdown()
        with gr.Row():
            sugerir_ia_btn = gr.Button("🤖 Sugerir con IA", variant="secondary")
            guardar_busqueda_btn = gr.Button("💾 Guardar cambios", variant="primary")

        buscar_btn.click(
            fn=search_phrases,
            inputs=[buscar_palabra_input, buscar_libro_filtro],
            outputs=[resultados_tabla, buscar_status]
        )
        sugerir_ia_btn.click(
            fn=sugerir_ia_busqueda,
            inputs=[resultados_tabla, buscar_palabra_input],
            outputs=[resultados_tabla, buscar_status]
        )
        guardar_busqueda_btn.click(
            fn=guardar_cambios_busqueda,
            inputs=[resultados_tabla],
            outputs=[buscar_status]
        )

    # ------------------------------------------------------------------
    # Reemplazo masivo de palabra ("de un plumazo")
    # ------------------------------------------------------------------
    with gr.Accordion("🔁 Reemplazo masivo de palabra (de un plumazo)", open=False):
        gr.Markdown(
            "Escribe la palabra que quieres cambiar y la palabra que la va a "
            "remplazar. Busca en **todas** las frases ya guardadas (modo "
            "'encuadrado') y las cambia de una sola vez. Solo se reemplazan "
            "coincidencias de la palabra completa (por ejemplo 'tierra' no "
            "toca 'tierras'), sin distinguir mayúsculas/minúsculas.\n\n"
            "Haz primero 'Vista previa' para ver cuántas veces aparece y en "
            "qué frases, y solo pulsa 'Aplicar cambios definitivos' cuando "
            "estés conforme."
        )
        with gr.Row():
            reemplazo_palabra_vieja = gr.Textbox(
                label="Palabra a cambiar",
                placeholder="ej. tierra"
            )
            reemplazo_palabra_nueva = gr.Textbox(
                label="Palabra nueva (remplazo)",
                placeholder="ej. Tierra"
            )
        with gr.Row():
            reemplazo_preview_btn = gr.Button("Vista previa (no cambia nada)", variant="secondary")
            reemplazo_aplicar_btn = gr.Button("Aplicar cambios definitivos", variant="stop")
        reemplazo_output = gr.Textbox(label="Resultado", lines=15)

        reemplazo_preview_btn.click(
            fn=reemplazo_masivo_preview,
            inputs=[reemplazo_palabra_vieja, reemplazo_palabra_nueva],
            outputs=[reemplazo_output]
        )
        reemplazo_aplicar_btn.click(
            fn=reemplazo_masivo_aplicar,
            inputs=[reemplazo_palabra_vieja, reemplazo_palabra_nueva],
            outputs=[reemplazo_output]
        )

    # ------------------------------------------------------------------
    # Cambios por Strong desde documento (subir json/txt/pdf)
    # ------------------------------------------------------------------
    with gr.Accordion("📄 Cambios por Strong (subir documento)", open=False):
        gr.Markdown(
            "Sube un documento (**.json**, **.txt** o **.pdf**) con los cambios, "
            "una linea por cada uno, en formato **Strong  palabra_nueva**:\n\n"
            "```\nH520 codo\nH2719 espada\nH727 arca\n```\n\n"
            "También vale JSON: `{ \"H520\": \"codo\", \"H2719\": \"espada\" }`.\n\n"
            "Solo cambia las palabras de los Strong que pongas. Por seguridad, si "
            "la palabra actual de un Strong la comparten varios (colision, tipo "
            "«madre»=madre+codo), **la salta y te avisa** en vez de corromper las buenas.\n\n"
            "Haz primero **Vista previa**; aplica solo cuando estes conforme."
        )
        cambios_doc_file = gr.File(
            label="Documento de cambios (.json, .txt, .pdf)",
            file_types=[".json", ".txt", ".pdf"],
            type="filepath",
        )
        with gr.Row():
            cambios_doc_preview_btn = gr.Button("Vista previa (no cambia nada)", variant="secondary")
            cambios_doc_aplicar_btn = gr.Button("Aplicar cambios definitivos", variant="stop")
        cambios_doc_output = gr.Textbox(label="Resultado", lines=20)

        cambios_doc_preview_btn.click(
            fn=cambios_por_strong_preview,
            inputs=[cambios_doc_file],
            outputs=[cambios_doc_output],
        )
        cambios_doc_aplicar_btn.click(
            fn=cambios_por_strong_aplicar,
            inputs=[cambios_doc_file],
            outputs=[cambios_doc_output],
        )

    # ------------------------------------------------------------------
    # Analizar analizado/ (subir ZIP) -> genera el documento Strong->palabra
    # ------------------------------------------------------------------
    with gr.Accordion("🔎 Analizar analizado (subir ZIP y sacar cada Strong con su palabra)", open=False):
        gr.Markdown(
            "Sube un **.zip** con tu carpeta **analizado/** (los 39 libros .json "
            "con el Strong de cada palabra). El app lo descomprime, cuenta cada "
            "Strong, le pone al lado su **palabra actual** del diccionario y el "
            "**inglés**, y detecta las **colisiones** (misma palabra en varios "
            "Strong, como «bien» o «madre»).\n\n"
            "Genera un **documento descargable** con cada Strong y su palabra. "
            "Lo corriges (cambias solo las que estén mal) y lo vuelves a subir en "
            "**«Cambios por Strong»** para aplicarlo.\n\n"
            "Marca *Solo colisiones* para ver solo las sospechosas; desmárcalo "
            "para sacar TODOS los Strong."
        )
        analizado_zip = gr.File(
            label="analizado.zip",
            file_types=[".zip"],
            type="filepath",
        )
        analizado_solo_col = gr.Checkbox(value=True, label="Solo colisiones (recomendado)")
        analizado_btn = gr.Button("🔎 Analizar y generar documento", variant="primary")
        analizado_resumen = gr.Textbox(label="Resumen", lines=18)
        analizado_file_out = gr.File(label="Documento generado (descárgalo)")

        def _analizar(zip_file, solo_col):
            ruta, resumen = analizar_analizado(zip_file, solo_colisiones=bool(solo_col))
            return resumen, ruta

        analizado_btn.click(
            fn=_analizar,
            inputs=[analizado_zip, analizado_solo_col],
            outputs=[analizado_resumen, analizado_file_out],
        )


    # ------------------------------------------------------------------
    # 📕 Generar PDFs de los libros (fondo #8A5125, letra dorada #9A7125,
    # número de versículo #7A6789, fuente antigua EB Garamond)
    # ------------------------------------------------------------------
    with gr.Accordion("📕 Generar PDFs de los libros", open=False):
        gr.Markdown(
            "Genera un PDF por cada libro a partir de la traducción ya "
            "guardada en modo **'encuadrado'**. Deja el campo vacío para "
            "generar los 39 libros de golpe, o escribe un nombre para "
            "generar solo ese libro."
        )
        libro_pdf_input = gr.Textbox(
            label="Libro a exportar (vacío = TODOS los 39 libros)",
            placeholder="ej. Abdías, Rut, Amós..."
        )
        with gr.Row():
            btn_generar_pdfs = gr.Button("✨ Generar PDF(s)", variant="stop")
            btn_estado_pdfs = gr.Button("🔄 Consultar estado", variant="secondary")
        log_pdfs = gr.Textbox(label="Resultado", lines=12)
        archivo_zip = gr.File(label="Descargar ZIP con los PDFs")

        btn_generar_pdfs.click(
            fn=lambda libro: iniciar_generacion_pdfs(supabase, libro),
            inputs=[libro_pdf_input],
            outputs=[log_pdfs],
        )
        btn_estado_pdfs.click(
            fn=lambda: (consultar_estado_pdf(), obtener_zip_disponible()),
            outputs=[log_pdfs, archivo_zip],
        )

    # ------------------------------------------------------------------
    # 🧅 Ley de la Cebolla — Panel completo por capas
    # Cada capa es uno de los scripts del zip "Escritura de la Restauración".
    # Se activan en orden: cada una se apoya en el resultado de la anterior.
    # ------------------------------------------------------------------
    gr.Markdown(
    """## 🧅 Ley de la Cebolla — Panel completo por capas

    Cada capa de abajo es uno de los scripts que mandaste, en el orden real
    en que se construyen unas sobre otras: desde la fuente hebrea en bruto
    hacia arriba.

   **Ha construido HO יהוה, TODO PODEROSO Y AMOR.**

   La Ley de la Cebolla es la esencia del universo. El ser humano es como
   una cebolla: cada capa parece distinta, pero es la misma esencia y el
   mismo material —

   la misma cebolla 🧅 hoy y siempre ♾️.
   """
    )
        
    

    # ------------------------------------------------------------------
    # 🏛️ Reino de las 12 Puertas — capa visual sobre la Ley de la Cebolla.
    # Cada puerta es una tribu de Israel; se abre sola cuando termina el
    # paso que le corresponde. No cambia ningún script: solo dibuja el
    # avance y lo guarda en Supabase (tabla reino_progreso, best-effort).
    # ------------------------------------------------------------------
    reino_state = gr.State(_reino_estado_inicial())
    reino_html = gr.HTML(_reino_render(_reino_estado_inicial()))
    oracion_audio = gr.Audio(
        label="🕯️ Oración de la Restauración",
        type="filepath", autoplay=True, visible=True, interactive=False,
    )
    sello_capa_audio = gr.Audio(
        label="🔔 Sonido del sello",
        type="filepath", autoplay=True, visible=False, interactive=False,
    )

    def _reino_abrir(idx):
        def _fn(estado):
            return _reino_abrir_puerta(estado, idx, supabase=supabase)
        return _fn

    def _reino_sellar(estado):
        return _reino_iluminar_dorado(estado, supabase=supabase)

    def _reino_sonido_sello():
        # Coloca aquí el archivo "fondo1.mp3" (misma carpeta que app.py).
        ruta_sonido = BASE_DIR / "fondo1.mp3"
        if ruta_sonido.exists():
            return gr.update(value=str(ruta_sonido), autoplay=True)
        logging.warning("fondo1.mp3 no encontrado en %s; no sonará el sello.", ruta_sonido)
        return gr.update()

    def _reino_oracion():
        ruta = _reino_generar_audio()
        return gr.update(value=ruta, autoplay=True) if ruta else gr.update()

    # Partículas doradas del sello: las mismas 6 que usa el Círculo en
    # reino_puertas.py (cada una parte de un punto distinto vía --dx/--dy),
    # para que la puerta de capa selle exactamente igual que el final.
    _SELLO_PARTICULAS = (
        '<div class="puerta-sello-particulas">'
        '<span style="--dx:-34px;--dy:-18px"></span>'
        '<span style="--dx:30px;--dy:-22px"></span>'
        '<span style="--dx:-22px;--dy:26px"></span>'
        '<span style="--dx:26px;--dy:20px"></span>'
        '<span style="--dx:0px;--dy:-34px"></span>'
        '<span style="--dx:0px;--dy:32px"></span>'
        '</div>'
    )

    # --- Puerta REAL por capa: la tribu que le toca, con tu estilo -----
    def _puerta_capa(idx, estado="cerrada"):
        idx = max(0, min(len(_TRIBUS_CAPAS) - 1, int(idx)))
        t = _TRIBUS_CAPAS[idx]
        clase = {
            "cerrada":    "puerta puerta-cerrada",
            "trabajando": "puerta puerta-cerrada puerta-trabajando",
            "abierta":    "puerta puerta-abierta",
        }[estado]
        txt = {"cerrada": "Cerrada", "trabajando": "Abriendo…", "abierta": "Abierta"}[estado]

        # Al abrirse la puerta de la capa, dispara el MISMO sello que el
        # Círculo: fogonazo dorado, llama, partículas que convergen al
        # centro y forman el nombre de la tribu, y debajo el mensaje del
        # pacto cumplido. (El CSS .puerta-sello-* ya vive en el tema.)
        if estado == "abierta":
            nombre = t["nombre"]
            cuerpo = (
                f"<span class='puerta-simbolo'>{t['simbolo']}</span>"
                "<div class='puerta-sello-capa'>"
                "<div class='puerta-sello-flash'></div>"
                "<span class='puerta-sello-llama'>🔥</span>"
                f"{_SELLO_PARTICULAS}"
                f"<span class='puerta-nombre-casa'>{nombre}</span>"
                f"<span class='puerta-pacto-mensaje'>El pacto para la casa {nombre} está cumplido</span>"
                "</div>"
                f"<span class='puerta-estado'>{txt}</span>"
            )
        else:
            cuerpo = (
                f"<span class='puerta-simbolo'>{t['simbolo']}</span>"
                f"<span class='puerta-nombre'>{t['nombre']}</span>"
                f"<span class='puerta-estado'>{txt}</span>"
            )

        return (
            "<div class='puerta-capa-solo'>"
            f"<div class='{clase}'>"
            f"{cuerpo}"
            "</div></div>"
        )

    # (El CSS de .puerta-capa-solo / .puerta-trabajando / @keyframes pc-pulso
    # vive ahora en FENIX_CSS, dentro de gradio_theme_fenix.py -- ya se
    # inyecta con el resto del tema, así que no hace falta repetirlo aquí.)

    # --- Capa 0: fuentes ---------------------------------------------
    with gr.Accordion("0️⃣ Descargar el Tanaj hebreo (libro.py)", open=False):
        gr.Markdown(
            "Baja los 39 libros en **hebreo con niqud** desde Sefaria a la "
            "carpeta `libros/`. Ya lo tienes hecho (los JSON vienen en tu "
            "repo); vuelve a correrlo solo si quieres refrescar la fuente. "
            "Reanudable: si un libro ya está completo, lo salta."
        )
        c0_libro = gr.Textbox(label="Libro (vacío = los 39)", placeholder="ej. Genesis")
        c0_btn = gr.Button("▶️ Ejecutar")
        c0_out = gr.Textbox(label="Resultado", lines=8)
        c0_puerta = gr.HTML(_puerta_capa(0, "cerrada"))
        c0_btn.click(lambda: _puerta_capa(0, "trabajando"), outputs=[c0_puerta]).then(lambda libro: _ejecutar_script("libro.py", [libro] if libro else None),
                     inputs=[c0_libro], outputs=[c0_out]) \
              .then(_reino_abrir(0), inputs=[reino_state], outputs=[reino_state, reino_html]).then(lambda: _puerta_capa(0, "abierta"), outputs=[c0_puerta])

    with gr.Accordion("0️⃣ Descargar el Tanaj analizado con Strong (tanaj.py)", open=False):
        gr.Markdown(
            "Baja el Tanaj hebreo **analizado morfológicamente** (cada palabra "
            "con su número Strong) desde Open Scriptures a la carpeta "
            "`analizado/`. Es lo que permite casar cada palabra con tu "
            "diccionario aunque esté conjugada. Ya lo tienes; repite solo si "
            "hace falta."
        )
        c0b_libro = gr.Textbox(label="Libro en OSIS (vacío = los 39)", placeholder="ej. Gen")
        c0b_btn = gr.Button("▶️ Ejecutar")
        c0b_out = gr.Textbox(label="Resultado", lines=8)
        c0b_puerta = gr.HTML(_puerta_capa(0, "cerrada"))
        c0b_btn.click(lambda: _puerta_capa(0, "trabajando"), outputs=[c0b_puerta]).then(lambda libro: _ejecutar_script("tanaj.py", [libro] if libro else None),
                      inputs=[c0b_libro], outputs=[c0b_out]) \
               .then(_reino_abrir(0), inputs=[reino_state], outputs=[reino_state, reino_html]).then(lambda: _puerta_capa(0, "abierta"), outputs=[c0b_puerta])

    # --- Paso 0.5: preparar el diccionario base, SIN subida manual ------
    with gr.Accordion("0️⃣.5️⃣ Preparar el diccionario base (preparar_diccionario_base.py)", open=False):
        gr.Markdown(
            "Arma `hebrew_dictionary_complete.json` **solo**, a partir del "
            "léxico del experto (`lexico_hebreo.json`) que ya tienes. Ya no "
            "hace falta conseguirlo en otro lado ni subirlo a mano: este "
            "paso lo deja listo y la Capa 1 lo lee directo."
        )
        c05_btn = gr.Button("▶️ Ejecutar")
        c05_out = gr.Textbox(label="Resultado", lines=8)
        c05_puerta = gr.HTML(_puerta_capa(0, "cerrada"))
        c05_btn.click(lambda: _puerta_capa(0, "trabajando"), outputs=[c05_puerta]) \
               .then(lambda: _ejecutar_script("preparar_diccionario_base.py"), outputs=[c05_out]) \
               .then(_reino_abrir(0), inputs=[reino_state], outputs=[reino_state, reino_html]) \
               .then(lambda: _puerta_capa(0, "abierta"), outputs=[c05_puerta])

    # --- Capa 1: diccionario -------------------------------------------
    with gr.Accordion("1️⃣ Convertir diccionario (convertir_diccionario.py)", open=False):
        gr.Markdown(
            "Convierte `hebrew_dictionary_complete.json` (indexado por palabra "
            "hebrea) al formato `dictionary_hebrew_spanish.json` indexado por "
            "Strong (H###), que es el que usan todos los demás pasos. Ya **no "
            "pide subir nada**: lee el archivo que dejó listo el Paso 0.5 "
            "(`0️⃣.5️⃣` de arriba)."
        )
        c1_btn = gr.Button("▶️ Ejecutar")
        c1_out = gr.Textbox(label="Resultado", lines=8)

        def _c1_run():
            destino = BASE_DIR / "hebrew_dictionary_complete.json"
            if not destino.exists():
                return (
                    "--- ERROR --- No encuentro hebrew_dictionary_complete.json. "
                    "Corré primero el Paso 0.5 (arriba, «Preparar el diccionario "
                    "base»): ese paso lo genera solo."
                )
            return _ejecutar_script("convertir_diccionario.py", [str(destino)])

        c1_puerta = gr.HTML(_puerta_capa(1, "cerrada"))
        c1_btn.click(lambda: _puerta_capa(1, "trabajando"), outputs=[c1_puerta]).then(_c1_run, outputs=[c1_out]) \
              .then(_reino_abrir(1), inputs=[reino_state], outputs=[reino_state, reino_html]).then(lambda: _puerta_capa(1, "abierta"), outputs=[c1_puerta])

    with gr.Accordion("2️⃣ Completar diccionario (00_completar_diccionario.py)", open=False):
        gr.Markdown(
            "Descarga el léxico Strong completo (dominio público) y agrega al "
            "diccionario las entradas que falten. **No pisa** ninguna que ya "
            "tengas traducida."
        )
        c2_btn = gr.Button("▶️ Ejecutar")
        c2_out = gr.Textbox(label="Resultado", lines=10)
        c2_puerta = gr.HTML(_puerta_capa(1, "cerrada"))
        c2_btn.click(lambda: _puerta_capa(1, "trabajando"), outputs=[c2_puerta]).then(lambda: _ejecutar_script("00_completar_diccionario.py"), outputs=[c2_out]) \
              .then(_reino_abrir(2), inputs=[reino_state], outputs=[reino_state, reino_html]).then(lambda: _puerta_capa(1, "abierta"), outputs=[c2_puerta])

    with gr.Accordion("3️⃣ Diagnóstico de Strong faltantes (diag_strong_faltantes.py)", open=False):
        gr.Markdown(
            "Solo lectura, no cambia nada. Compara lo que usan tus libros "
            "analizados contra tu diccionario y te dice exactamente qué "
            "Strong siguen sin traducción y cuántas veces aparecen."
        )
        c3_btn = gr.Button("🔎 Ejecutar diagnóstico")
        c3_out = gr.Textbox(label="Resultado", lines=12)
        c3_puerta = gr.HTML(_puerta_capa(2, "cerrada"))
        c3_btn.click(lambda: _puerta_capa(2, "trabajando"), outputs=[c3_puerta]).then(lambda: _ejecutar_script("diag_strong_faltantes.py"), outputs=[c3_out]) \
              .then(_reino_abrir(2), inputs=[reino_state], outputs=[reino_state, reino_html]).then(lambda: _puerta_capa(2, "abierta"), outputs=[c3_puerta])

    with gr.Accordion("4️⃣ Traducir diccionario con IA (01_traducir_diccionario.py)", open=False):
        gr.Markdown(
            "Traduce la glosa en inglés de cada Strong al español (campo "
            "`translation_es`), sin tocar el inglés original. Reanudable. "
            "Necesita el Secret `CEREBRAS_API_KEY` configurado en el Space."
        )
        c4_btn = gr.Button("▶️ Ejecutar")
        c4_out = gr.Textbox(label="Resultado", lines=10)
        c4_puerta = gr.HTML(_puerta_capa(2, "cerrada"))
        c4_btn.click(lambda: _puerta_capa(2, "trabajando"), outputs=[c4_puerta]).then(lambda: _ejecutar_script("01_traducir_diccionario.py", timeout=280), outputs=[c4_out]) \
              .then(_reino_abrir(3), inputs=[reino_state], outputs=[reino_state, reino_html]).then(lambda: _puerta_capa(2, "abierta"), outputs=[c4_puerta])

    with gr.Accordion("5️⃣ Exportar palabras mal traducidas (exportar_properly.py)", open=False):
        gr.Markdown(
            "Solo lectura. Saca a `properly.json` todas las entradas que "
            "quedaron como «correctamente» (glosas en inglés que empezaban "
            "por «properly, ...»), para revisarlas."
        )
        c5_btn = gr.Button("▶️ Ejecutar")
        c5_out = gr.Textbox(label="Resultado", lines=8)
        c5_puerta = gr.HTML(_puerta_capa(3, "cerrada"))
        c5_btn.click(lambda: _puerta_capa(3, "trabajando"), outputs=[c5_puerta]).then(lambda: _ejecutar_script("exportar_properly.py"), outputs=[c5_out]) \
              .then(_reino_abrir(4), inputs=[reino_state], outputs=[reino_state, reino_html]).then(lambda: _puerta_capa(3, "abierta"), outputs=[c5_puerta])

    with gr.Accordion("6️⃣ Arreglar «properly» con IA (04_arreglar_properly.py)", open=False):
        gr.Markdown(
            "Re-traduce SOLO las entradas detectadas en el paso anterior, "
            "usando la definición inglesa completa. Reanudable. Necesita "
            "`CEREBRAS_API_KEY`."
        )
        c6_btn = gr.Button("▶️ Ejecutar")
        c6_out = gr.Textbox(label="Resultado", lines=10)
        c6_puerta = gr.HTML(_puerta_capa(3, "cerrada"))
        c6_btn.click(lambda: _puerta_capa(3, "trabajando"), outputs=[c6_puerta]).then(lambda: _ejecutar_script("04_arreglar_properly.py", timeout=280), outputs=[c6_out]) \
              .then(_reino_abrir(4), inputs=[reino_state], outputs=[reino_state, reino_html]).then(lambda: _puerta_capa(3, "abierta"), outputs=[c6_puerta])

    with gr.Accordion("7️⃣ Pulido final del diccionario (05_pulir_todo.py)", open=False):
        gr.Markdown(
            "Sin IA, instantáneo. Aplica las correcciones manuales de "
            "`properly_es.json`, arregla casos especiales (את → vacío, "
            "אלהים → «Dios») y regenera los 39 libros llamando al paso 8."
        )
        c7_btn = gr.Button("▶️ Ejecutar")
        c7_out = gr.Textbox(label="Resultado", lines=10)
        c7_puerta = gr.HTML(_puerta_capa(4, "cerrada"))
        c7_btn.click(lambda: _puerta_capa(4, "trabajando"), outputs=[c7_puerta]).then(lambda: _ejecutar_script("05_pulir_todo.py"), outputs=[c7_out]) \
              .then(_reino_abrir(5), inputs=[reino_state], outputs=[reino_state, reino_html]).then(lambda: _puerta_capa(4, "abierta"), outputs=[c7_puerta])

    # --- Capa 2: traducción interlineal ---------------------------------
    with gr.Accordion("8️⃣ Puente analizado → libros (02_puente_analizado_a_libros.py)", open=False):
        gr.Markdown(
            "Rellena el campo `es` de cada libro con la traducción literal "
            "palabra por palabra, armada desde `analizado/` + tu diccionario."
        )
        c8_force = gr.Checkbox(label="--force (sobreescribir todo, no solo lo vacío)", value=False)
        c8_solo = gr.Textbox(label="--solo (opcional, libros separados por espacio)", placeholder="Genesis Exodus")
        c8_btn = gr.Button("▶️ Ejecutar")
        c8_out = gr.Textbox(label="Resultado", lines=10)

        def _c8(force, solo):
            args = []
            if force:
                args.append("--force")
            if solo:
                args += ["--solo"] + solo.split()
            return _ejecutar_script("02_puente_analizado_a_libros.py", args, timeout=280)

        c8_puerta = gr.HTML(_puerta_capa(4, "cerrada"))
        c8_btn.click(lambda: _puerta_capa(4, "trabajando"), outputs=[c8_puerta]).then(_c8, inputs=[c8_force, c8_solo], outputs=[c8_out]) \
              .then(_reino_abrir(6), inputs=[reino_state], outputs=[reino_state, reino_html]).then(lambda: _puerta_capa(4, "abierta"), outputs=[c8_puerta])

    with gr.Accordion("9️⃣ Ensamblar / puzzle (ensamblar.py)", open=False):
        gr.Markdown(
            "Monta cada versículo desde cero con tu diccionario, **sin "
            "escribir en ninguna base**: solo te enseña el resultado y la "
            "lista de HUECOS (palabras que aún te falta curar)."
        )
        c9_arg = gr.Textbox(
            label="Argumento", value="huecos",
            placeholder="huecos | Genesis 1 | Exodus 3 | Genesis todo"
        )
        c9_btn = gr.Button("▶️ Ejecutar")
        c9_out = gr.Textbox(label="Resultado", lines=14)
        c9_puerta = gr.HTML(_puerta_capa(5, "cerrada"))
        c9_btn.click(lambda: _puerta_capa(5, "trabajando"), outputs=[c9_puerta]).then(lambda arg: _ejecutar_script("ensamblar.py", arg.split() if arg else None),
                     inputs=[c9_arg], outputs=[c9_out]) \
              .then(_reino_abrir(6), inputs=[reino_state], outputs=[reino_state, reino_html]).then(lambda: _puerta_capa(5, "abierta"), outputs=[c9_puerta])

    with gr.Accordion("🔟 Motor de fluidez (encuadrar.py + leyes_extra.py)", open=False):
        gr.Markdown(
            "Este no tiene botón: son las reglas que usan los demás pasos "
            "para que la lectura fluya en español sin cambiar el "
            "significado (p. ej. «en el primero» → «en el principio»). Ya "
            "está integrado dentro de los pasos anteriores."
        )

    # --- Capa 3: curado --------------------------------------------------
    with gr.Accordion("1️⃣1️⃣ Nombres/palabras más frecuentes sin traducir (nombres_frecuentes.py)", open=False):
        gr.Markdown(
            "Solo lectura. Lista los nombres (comunes y propios) ordenados "
            "por cuántas veces aparecen sin traducción — cura primero los de "
            "arriba, cunde más."
        )
        c11_n = gr.Number(label="Cuántos mostrar (N)", value=150, precision=0)
        c11_btn = gr.Button("▶️ Ejecutar")
        c11_out = gr.Textbox(label="Resultado", lines=14)

        def _c11(n):
            import os as _os
            env_extra = {"N": str(int(n))}
            ruta = _CARPETA_SCRIPTS / "nombres_frecuentes.py"
            r = _subprocess.run(
                [sys.executable, str(ruta)], capture_output=True, text=True,
                timeout=120, cwd=str(_CARPETA_SCRIPTS),
                env={**_os.environ, **env_extra},
            )
            return (r.stdout or r.stderr or "(sin salida)")[-6000:]

        c11_puerta = gr.HTML(_puerta_capa(5, "cerrada"))
        c11_btn.click(lambda: _puerta_capa(5, "trabajando"), outputs=[c11_puerta]).then(_c11, inputs=[c11_n], outputs=[c11_out]) \
               .then(_reino_abrir(7), inputs=[reino_state], outputs=[reino_state, reino_html]).then(lambda: _puerta_capa(5, "abierta"), outputs=[c11_puerta])

    with gr.Accordion("1️⃣2️⃣ Curar una palabra (curar.py)", open=False):
        gr.Markdown(
            "Pone la traducción de UN Strong en el diccionario, a mano, con "
            "copia de seguridad automática antes de tocar nada."
        )
        with gr.Row():
            c12_strong = gr.Textbox(label="Strong", placeholder="H3068")
            c12_valor = gr.Textbox(label="Palabra en español (vacío = sin palabra)", placeholder="Jehová")
        c12_btn = gr.Button("▶️ Curar")
        c12_out = gr.Textbox(label="Resultado", lines=6)
        c12_puerta = gr.HTML(_puerta_capa(6, "cerrada"))
        c12_btn.click(lambda: _puerta_capa(6, "trabajando"), outputs=[c12_puerta]).then(lambda s, v: _ejecutar_script("curar.py", [s, v]),
                      inputs=[c12_strong, c12_valor], outputs=[c12_out]) \
               .then(_reino_abrir(7), inputs=[reino_state], outputs=[reino_state, reino_html]).then(lambda: _puerta_capa(6, "abierta"), outputs=[c12_puerta])

    with gr.Accordion("1️⃣3️⃣ Colisiones (lista2_strong.py)", open=False):
        gr.Markdown(
            "Solo lectura. Detecta palabras españolas que están «tapando» "
            "varios Strong sin relación entre sí (p. ej. «bien» usada para "
            "decenas de palabras hebreas distintas), ordenadas de peor a "
            "mejor."
        )
        c13_btn = gr.Button("▶️ Ejecutar")
        c13_out = gr.Textbox(label="Resultado", lines=14)
        c13_puerta = gr.HTML(_puerta_capa(6, "cerrada"))
        c13_btn.click(lambda: _puerta_capa(6, "trabajando"), outputs=[c13_puerta]).then(lambda: _ejecutar_script("lista2_strong.py"), outputs=[c13_out]) \
               .then(_reino_abrir(7), inputs=[reino_state], outputs=[reino_state, reino_html]).then(lambda: _puerta_capa(6, "abierta"), outputs=[c13_puerta])

        gr.Markdown("---")
        gr.Markdown(
            "### 🩹 Curado automático de la Capa 13\n"
            "Toma la lista de Strong sin traducir que dio la **Capa 11**, la "
            "pasa por el **Experto en hebreo** (`lexico_hebreo.json`, "
            "determinista, **sin IA**) y guarda directo lo que el experto ya "
            "tiene — así el diccionario queda completo sin pasar a mano por "
            "la Capa 12 ni por el aprendiz de la Capa 15 (esas siguen ahí "
            "como respaldo manual, por si el experto no tiene ficha para "
            "alguno)."
        )
        c13auto_btn = gr.Button("🩹 Curar automático con el Experto", variant="stop")
        c13auto_out = gr.Markdown()
        c13auto_btn.click(lambda: _puerta_capa(6, "trabajando"), outputs=[c13_puerta]) \
                   .then(lambda: _ejecutar_script("curar_automatico_paso.py"), outputs=[c13auto_out]) \
                   .then(_reino_abrir(7), inputs=[reino_state], outputs=[reino_state, reino_html]) \
                   .then(lambda: _puerta_capa(6, "abierta"), outputs=[c13_puerta])


    with gr.Accordion("1️⃣5️⃣ Preguntar al aprendiz (consultar_aprendi_http.py)", open=False):
        gr.Markdown(
            "Le pregunta a tu Space `fenix-aprendiz` por las palabras-hueco "
            "en lote y propone leyes nuevas para `encuadrar.py`. Con "
            "«aplicar» además encuadra y sube a Supabase.\n\n"
            "⚠️ Aviso honesto: este script importa `PALABRAS_HUECO`, "
            "`encuadrar` y `CARPETA` desde `encuadrar.py`, pero la versión "
            "de `encuadrar.py` que mandaste en el zip ya no tiene esas tres "
            "cosas (solo las reglas de fluidez). Antes de usarlo, dime y "
            "revisamos si hay que restaurarlas o si el script quedó "
            "desactualizado."
        )
        c15_aplicar = gr.Checkbox(label="aplicar (además sube a Supabase)", value=False)
        c15_btn = gr.Button("▶️ Ejecutar de todos modos")
        c15_out = gr.Textbox(label="Resultado", lines=10)
        c15_puerta = gr.HTML(_puerta_capa(7, "cerrada"))
        c15_btn.click(lambda: _puerta_capa(7, "trabajando"), outputs=[c15_puerta]).then(
            lambda aplicar: _ejecutar_script("consultar_aprendi_http.py", ["aplicar"] if aplicar else None, timeout=280),
            inputs=[c15_aplicar], outputs=[c15_out],
        ).then(_reino_abrir(8), inputs=[reino_state], outputs=[reino_state, reino_html]).then(lambda: _puerta_capa(7, "abierta"), outputs=[c15_puerta])

    # --- Capa 4: ensamblado final y subida -------------------------------
    with gr.Accordion("1️⃣6️⃣ Traducción masiva con el motor (batch_translate_tanaj.py)", open=False):
        gr.Markdown(
            "Corre el mismo motor que usa la pestaña principal "
            "(`tanaj_core.py`) sobre TODOS los libros de `analizado/` de una "
            "vez, y exporta el resultado a archivos en `traducidos/`."
        )
        c16_formato = gr.Textbox(label="Formato (txt o json)", value="txt")
        c16_btn = gr.Button("▶️ Ejecutar")
        c16_out = gr.Textbox(label="Resultado", lines=10)
        c16_puerta = gr.HTML(_puerta_capa(7, "cerrada"))
        c16_btn.click(lambda: _puerta_capa(7, "trabajando"), outputs=[c16_puerta]).then(
            lambda fmt: _ejecutar_script(
                "batch_translate_tanaj.py",
                ["--input", "analizado", "--output", "traducidos", "--format", fmt or "txt"],
                timeout=280,
            ),
            inputs=[c16_formato], outputs=[c16_out],
        ).then(_reino_abrir(9), inputs=[reino_state], outputs=[reino_state, reino_html]).then(lambda: _puerta_capa(7, "abierta"), outputs=[c16_puerta])

    with gr.Accordion("1️⃣7️⃣ Subir el Tanaj ensamblado a Supabase (subir_ensamblado.py)", open=False):
        gr.Markdown(
            "Por defecto **solo revisa** (no escribe): recorre los 39 libros "
            "montados y te dice si quedó limpio, sin huecos ⟨...⟩. Marca "
            "«escribir de verdad» para subirlo a la tabla `traducciones` en "
            "un modo nuevo, `ensamblado` — no toca `sin_ia` ni `encuadrado`. "
            "Como dice el propio script: esto se graba una vez y sobre algo "
            "limpio."
        )
        c17_escribir = gr.Checkbox(label="Escribir de verdad en Supabase (si no, solo revisa)", value=False)
        c17_leyes = gr.Checkbox(label="Aplicar leyes de fluidez antes de subir", value=False)
        c17_btn = gr.Button("▶️ Ejecutar")
        c17_out = gr.Textbox(label="Resultado", lines=12)

        def _c17(escribir, leyes):
            args = []
            if escribir:
                args.append("subir")
                if leyes:
                    args.append("leyes")
            return _ejecutar_script("subir_ensamblado.py", args, timeout=280)

        c17_puerta = gr.HTML(_puerta_capa(8, "cerrada"))
        c17_btn.click(lambda: _puerta_capa(8, "trabajando"), outputs=[c17_puerta]).then(_c17, inputs=[c17_escribir, c17_leyes], outputs=[c17_out]) \
               .then(_reino_abrir(10), inputs=[reino_state], outputs=[reino_state, reino_html]).then(lambda: _puerta_capa(8, "abierta"), outputs=[c17_puerta])

    with gr.Accordion("1️⃣8️⃣ Encaje IA (ya integrado más arriba en esta app)", open=False):
        gr.Markdown(
            "Este paso ya tiene su propio botón activo en la sección "
            "**«▶️ Iniciar encaje IA»** de más arriba (usa `ia_encuadrado.py`, "
            "con la corrección de nombres de libro y el `FORZAR` de "
            "`arreglar_capa.py` ya aplicados dentro). No hace falta "
            "duplicarlo aquí."
        )

    with gr.Accordion("1️⃣9️⃣ Pretraducción directa a Supabase (pretraducir.py)", open=False):
        gr.Markdown(
            "Traduce todos los libros de `libros/` una sola vez y los guarda "
            "en Supabase (modo `sin_ia`, o `ia` si lo marcas), para que el "
            "Space no tenga que retraducir cada vez. Reanudable."
        )
        c19_ia = gr.Checkbox(label="Modo ia (encaje con Cerebras)", value=False)
        c19_libro = gr.Textbox(label="Libro (opcional, vacío = todos)", placeholder="Daniel")
        c19_btn = gr.Button("▶️ Ejecutar")
        c19_out = gr.Textbox(label="Resultado", lines=10)

        def _c19(ia, libro):
            args = []
            if ia:
                args.append("ia")
            if libro:
                args.append(libro)
            return _ejecutar_script("pretraducir.py", args, timeout=280)

        c19_puerta = gr.HTML(_puerta_capa(8, "cerrada"))
        c19_btn.click(lambda: _puerta_capa(8, "trabajando"), outputs=[c19_puerta]).then(_c19, inputs=[c19_ia, c19_libro], outputs=[c19_out]) \
               .then(_reino_abrir(10), inputs=[reino_state], outputs=[reino_state, reino_html]).then(lambda: _puerta_capa(8, "abierta"), outputs=[c19_puerta])

    with gr.Accordion("2️⃣0️⃣ Encaje en cascada multi-proveedor (pretraducir_cascada.py)", open=False):
        gr.Markdown(
            "Igual que el encaje IA, pero rotando entre varios proveedores "
            "(NVIDIA, Cerebras, Groq, o un modelo local) según los Secrets "
            "que tengas puestos. Guarda en modo `ia`. Reanudable, nunca "
            "guarda el literal como si fuera IA si un lote falla."
        )
        c20_libro = gr.Textbox(label="Libro (opcional, vacío = todos)", placeholder="Genesis")
        c20_btn = gr.Button("▶️ Ejecutar")
        c20_out = gr.Textbox(label="Resultado", lines=10)
        c20_puerta = gr.HTML(_puerta_capa(9, "cerrada"))
        c20_btn.click(lambda: _puerta_capa(9, "trabajando"), outputs=[c20_puerta]).then(_reino_oracion, outputs=[oracion_audio]) \
            .then(
                lambda libro: _ejecutar_script("pretraducir_cascada.py", [libro] if libro else None, timeout=280),
                inputs=[c20_libro], outputs=[c20_out],
            ) \
            .then(_reino_abrir(11), inputs=[reino_state], outputs=[reino_state, reino_html]).then(lambda: _puerta_capa(9, "abierta"), outputs=[c20_puerta])

    # ------------------------------------------------------------------
    # 2️⃣1️⃣ Paso final del círculo: grabar la Escritura en PDF.
    # Reutiliza el generador ya importado arriba (mismo que el botón
    # suelto "📕 Generar PDFs"), pero colocado aquí para que el círculo
    # se lea entero: 0️⃣ descargar → ... → 2️⃣1️⃣ PDF → sellar.
    # ------------------------------------------------------------------
    with gr.Accordion("2️⃣1️⃣ Grabar la Escritura en PDF (generar_pdfs_tanaj.py)", open=False):
        gr.Markdown(
            "El cierre del círculo: toma la traducción ya guardada en modo "
            "**'encuadrado'** y la imprime en PDF con estilo pergamino "
            "(EB Garamond). Deja el campo vacío para "
            "sacar los 39 libros de golpe, escribe `tanaj` para el Tanaj "
            "completo en un solo PDF, o un nombre de libro para solo ese. "
            "Corre en segundo plano: pulsa **Generar**, y luego **Consultar "
            "estado** para ver el avance y descargar el ZIP cuando termine."
        )
        c21_libro = gr.Textbox(
            label="Libro a exportar (vacío = los 39 · 'tanaj' = todo junto)",
            placeholder="ej. Génesis, tanaj, Amós..."
        )
        with gr.Row():
            c21_btn = gr.Button("📕 Generar PDF(s)", variant="stop")
            c21_estado = gr.Button("🔄 Consultar estado / descargar", variant="secondary")
        c21_out = gr.Textbox(label="Resultado", lines=12)
        c21_zip = gr.File(label="Descargar ZIP con los PDFs")
        c21_puerta = gr.HTML(_puerta_capa(9, "cerrada"))
        c21_btn.click(lambda: _puerta_capa(9, "trabajando"), outputs=[c21_puerta]) \
            .then(_reino_oracion, outputs=[oracion_audio]) \
            .then(
                lambda libro: iniciar_generacion_pdfs(supabase, libro),
                inputs=[c21_libro], outputs=[c21_out],
            ) \
            .then(lambda: _puerta_capa(9, "abierta"), outputs=[c21_puerta])
        c21_estado.click(
            fn=lambda: (consultar_estado_pdf(), obtener_zip_disponible()),
            outputs=[c21_out, c21_zip],
        )

    # ------------------------------------------------------------------
    # --- Curar huecos con el EXPERTO (léxico estático) — vista previa + aprobar
    with gr.Accordion("🩹 Curar huecos con el experto en hebreo (vista previa → aprobar)", open=False):
        gr.Markdown(
            "Rellena los huecos de tu diccionario con la palabra que el **experto "
            "en hebreo** (`lexico_hebreo.json`) ya tiene. **No usa el aprendiz ni "
            "ninguna IA**: es una copia del léxico, determinista. Primero **Vista "
            "previa**; revisas y editas la lista; y solo al pulsar **Guardar** se "
            "escribe (con copia `.bak`, sin pisar lo que ya curaste)."
        )
        cexp_puerta = gr.HTML(_puerta_capa(10, "cerrada"))
        cexp_preview_btn = gr.Button("👁️ Vista previa (no toca nada)", variant="secondary")
        cexp_resumen = gr.Markdown()
        cexp_lista = gr.Textbox(
            label="Propuestas del experto (edita o borra líneas; formato: H#### = palabra)",
            lines=14,
        )
        cexp_guardar_btn = gr.Button("💾 Guardar los aprobados", variant="stop")
        cexp_out = gr.Markdown()

        cexp_preview_btn.click(lambda: _puerta_capa(10, "trabajando"), outputs=[cexp_puerta]) \
            .then(_curar_exp.proponer, outputs=[cexp_lista, cexp_resumen]) \
            .then(lambda: _puerta_capa(10, "cerrada"), outputs=[cexp_puerta])
        cexp_guardar_btn.click(lambda: _puerta_capa(10, "trabajando"), outputs=[cexp_puerta]) \
            .then(_curar_exp.guardar, inputs=[cexp_lista], outputs=[cexp_out]) \
            .then(lambda: _puerta_capa(10, "abierta"), outputs=[cexp_puerta])

    # 🔵 Círculo Sagrado — cierre simbólico de la sesión de trabajo
    # ------------------------------------------------------------------
    with gr.Group(elem_classes=["circulo-sagrado-caja"]):
        gr.Markdown("### 🔵 Círculo Sagrado")
        gr.Markdown(
            "Un cierre simbólico para la sesión de trabajo sobre la "
            "Escritura de la Restauración. No modifica ninguna traducción "
            "ya guardada — solo deja un registro en Supabase de que esta "
            "sesión fue revisada con cuidado."
        )
        gr.Markdown(
            f"<div class='circulo-sagrado-hebreo'>{HEBREO_CIRCULO}</div>"
            f"<div class='circulo-sagrado-translit'>{TRANSLIT_CIRCULO}</div>"
        )
        circulo_nota = gr.Textbox(
            label="Texto del sello (esto es lo que sonará)",
            placeholder="Escribe aquí tu texto...",
            lines=6,
        )
        with gr.Row():
            aj_grave = gr.Slider(0, 10, value=7.6, step=0.1, label="Grave")
            aj_suave = gr.Slider(0, 10, value=3.1, step=0.1, label="Suave")
        with gr.Row():
            aj_bass  = gr.Slider(0, 10, value=8.9, step=0.1, label="Bass")
            aj_fondo = gr.Slider(0, 10, value=4.8, step=0.1, label="Fondo")
            aj_voz   = gr.Slider(80, 120, value=101, step=1, label="Voz (vol %)")
        # ── Botón maestro: RECORRE TODO EL CÍRCULO ────────────────────
        # Lanza un HILO de fondo que ejecuta los scripts de cada capa en
        # orden (puerta 0 → 11). Cada paso que termina abre su puerta de
        # arriba con el sello (partículas, nombre y mensaje). El historial
        # de abajo se refresca SOLO cada 4 s (gr.Timer). No para hasta que
        # recorre las 12 puertas. El sello dorado y la restauración los
        # pulsas TÚ (botones de abajo).
        with gr.Row():
            activar_circulo_btn = gr.Button(
                "🔵 ACTIVAR EL CÍRCULO SAGRADO — recorrer y restaurar",
                elem_classes=["circulo-sagrado-btn"],
            )
            detener_circulo_btn = gr.Button("⏹️ Detener", variant="secondary")
        circulo_historial = gr.HTML(value=_circulo_historial_html())
        circulo_timer = gr.Timer(4, active=False)

        with gr.Row():
            restaura_escritura_btn = gr.Button(
                "RESTAURA LA ESCRITURA SAGRADA",
                elem_classes=["restaura-escritura-btn"],
            )
            circulo_btn = gr.Button(
                "Sellar el Círculo",
                elem_classes=["circulo-sagrado-btn"],
            )
        circulo_status = gr.Markdown()
        ORACION_RESTAURACION_TEXTO = (
            "DEPOSITADA A HABRAHAM JACOB A SU MUJER YASHIS En  EL Monte de  "
            "SINAÍS Se Le Entregó La Ley La palabra y las profecial del "
            "MAÑANA  El TIEMPO  y El EGO Dejaron Su HUELLA YO CRISTOBAL JOSE "
            "ORTIZ GUERRERO EN LA PRESENCIA DE TODO PODEROSO ELOHIM ADONAI "
            "RECTAURO EL MAL Y EDIFICO EL VERBO LA INTECIONES ORIGINALES DEL "
            "TEXTO SAGRADO Y QUE TODA OSCURIDAD VUELVA AL ABISMO Y LA LUZ "
            "REINE JUNTO A YISRAEL Y YAHSHUÁ Y TOLAS LAS ALMA PASEN POR LA "
            "PUERTA DEL RETORNO ALA FUENTE DIVINA DE TODA CREACION Y "
            "ENCUENTREN SU VERDADERA PAZ  Y SEAN TODO AMOR Y SEAN UNO CON EL "
            "CREADOR QUE EL CAMINO DE LA TESHUVÁ TE  GUIE ASIA EL RETORNO\n\n"
            "AMÉN PADRE CELECTIAL TODO PODEROSO יהוה EN EL NOMBRE DE y "
            "YAHSHUA   EL CRISTO TU HIJO Y MI REY AMADO YO CRISTÓBAL JOSÉ "
            "ORTIZ GUERRERO NACIDO EL DIA DE LOS SANTOS  DIA 01.11.1991 ABRO "
            "LA PUERTA DEL AMOR Y DE LA GRATITUD EN MI CORAZON Y EN EL "
            "UNIVERSO DOY MI ASENTAMIENTO EN EL PACTO HABRAiCO Y DESDE EL DIA "
            "QUE ME ELEGISTE ESTOY A TUS PIES  PADRE MIO QUE TODO SALGA COMO "
            "PLANEASTE EN TU PLAN BENDITO TE AMO EN TODO MI SER QUE EL PACTO "
            "SEA UNA REALIDAD EN CADA CAPA DEL TODA LA CREACIÓN AMÉN  CON "
            "ESTAS PALABRAS DESAGO TODO EL MAL Y RECTAURO LA TANAKH EN SU "
            "VERDADERA LUZ Y MELODIA DEL UNIVERSO AMÉN \n"
            "SHALOM Para Todo Mis HERMANOS y HERMANAS"
        )
        gr.Markdown(
            ORACION_RESTAURACION_TEXTO,
            elem_classes=["declaracion-dorada"],
        )

        def _circulo_audio(texto, grave, suave, voz, bass, fondo):
            ruta = generar_audio_circulo(
                texto, grave=grave, suave=suave, voz=voz, bass=bass, fondo=fondo
            )
            return gr.update(value=ruta, autoplay=True) if ruta else gr.update()

        def _restaura_escritura_audio(grave, suave, voz, bass, fondo):
            return _circulo_audio(ORACION_RESTAURACION_TEXTO, grave, suave, voz, bass, fondo)

        # El botón lanza el hilo y ENCIENDE el Timer; el Timer (cada 4 s)
        # refresca las 12 puertas de arriba + el historial, y se apaga
        # solo cuando el Círculo termina de recorrerse.
        activar_circulo_btn.click(
            fn=_lanzar_circulo,
            inputs=None,
            outputs=[reino_html, reino_state, circulo_historial, circulo_timer],
        )
        circulo_timer.tick(
            fn=_tick_circulo,
            inputs=None,
            outputs=[reino_html, reino_state, circulo_historial, circulo_timer],
        )
        detener_circulo_btn.click(
            fn=_detener_circulo,
            inputs=None,
            outputs=[circulo_historial],
        )

        circulo_btn.click(
            fn=sellar_circulo_sagrado,
            inputs=[circulo_nota],
            outputs=[circulo_status],
        ).then(
            _reino_sellar, inputs=[reino_state], outputs=[reino_state, reino_html],
        ).then(
            _reino_sonido_sello, outputs=[sello_capa_audio],
        ).then(
            _circulo_audio,
            inputs=[circulo_nota, aj_grave, aj_suave, aj_voz, aj_bass, aj_fondo],
            outputs=[oracion_audio],
        )

        # "RESTAURA LA ESCRITURA SAGRADA" va ANTES de "Sellar el Círculo":
        # solo recita en voz esta oración fija (con tus ajustes de Grave/
        # Suave/Bass/Fondo/Voz); no toca Supabase ni el Reino de las 12
        # Puertas -- eso sigue siendo cosa exclusiva de "Sellar el Círculo".
        restaura_escritura_btn.click(
            fn=_restaura_escritura_audio,
            inputs=[aj_grave, aj_suave, aj_voz, aj_bass, aj_fondo],
            outputs=[oracion_audio],
        )

    fenix_footer()

demo.launch()