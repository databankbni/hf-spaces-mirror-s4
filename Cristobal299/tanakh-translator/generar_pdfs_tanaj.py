# -*- coding: utf-8 -*-
"""
generar_pdfs_tanaj.py
======================
Genera un PDF por cada libro del Tanaj guardado en Supabase (tabla `traducciones`,
modo `encuadrado`), con estilo "manuscrito antiguo":

  - Fondo (papel):        #8A5125
  - Letra del texto:      #9A7125  (dorado)
  - Número de versículo:  #7A6789

Pensado para integrarse en tu app.py del Tanakh Translator (mismo patrón que el
botón "Construir la Escritura de la Restauración": función que corre en
background, con log de estado consultable).

Requisitos (Termux / servidor):
    pip install reportlab supabase

Fuente:
    Se usa EB Garamond (licencia OFL, look antiguo/manuscrito). Este script
    intenta descargarla una vez desde el repo oficial de Google Fonts en GitHub
    y la deja cacheada en ./fonts/. Si no hay red, usa Times-Roman como
    respaldo (no es "antigua" de verdad, pero no rompe la generación).
"""

import os
import io
import glob
import zipfile
import textwrap
import threading
import unicodedata
import urllib.request
from datetime import datetime

from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# ──────────────────────────────────────────────────────────────────────────
# CONFIG — colores y tipografía
# ──────────────────────────────────────────────────────────────────────────
COLOR_PAPEL  = "#F2E8D5"   # pergamino
COLOR_LETRA  = "#221B14"   # tinta
COLOR_NUMERO = "#8A5A1E"   # oro viejo

FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
FONT_PATH = os.path.join(FONT_DIR, "EBGaramond-Regular.ttf")
FONT_URL = ("https://raw.githubusercontent.com/google/fonts/main/ofl/"
            "ebgaramond/EBGaramond%5Bwght%5D.ttf")
FONT_NAME = "EBGaramond"  # nombre interno registrado en reportlab

PAGE_SIZE = letter  # más ancho que A5, necesario para letras grandes
MARGEN = 2.2 * 28.35  # 2.2 cm en puntos
TAM_TEXTO = 19
TAM_NUMERO = 12
TAM_TITULO_LIBRO = 34
TAM_TITULO_CAPITULO = 22
TAM_CABECERA = 11  # nombre del libro repetido arriba de cada página
INTERLINEA = TAM_TEXTO * 1.4

SALIDA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pdfs_tanaj")

# Orden canónico de los 39 libros. AJUSTA los nombres para que coincidan
# EXACTAMENTE con los valores que tienes guardados en la columna `libro`
# de Supabase (mayúsculas/tildes incluidas). Si un nombre no aparece en la
# base de datos simplemente se salta ese libro.
ORDEN_CANONICO = [
    "Génesis", "Éxodo", "Levítico", "Números", "Deuteronomio",
    "Josué", "Jueces", "Rut", "1 Samuel", "2 Samuel",
    "1 Reyes", "2 Reyes", "1 Crónicas", "2 Crónicas", "Esdras",
    "Nehemías", "Ester", "Job", "Salmos", "Proverbios",
    "Eclesiastés", "Cantares", "Isaías", "Jeremías", "Lamentaciones",
    "Ezequiel", "Daniel", "Oseas", "Joel", "Amós",
    "Abdías", "Jonás", "Miqueas", "Nahúm", "Habacuc",
    "Sofonías", "Hageo", "Zacarías", "Malaquías",
]

# Atajos de grupo: escribiendo el nombre del grupo en el campo "Libro a
# exportar" genera TODOS sus libros juntos EN UN SOLO PDF (un solo archivo,
# como un Sefer/rollo único), no uno por libro. Comparación sin
# tildes/mayúsculas vía _normalizar().
TORA = ORDEN_CANONICO[:5]
GRUPOS_UNIFICADOS = {
    "tora": {"titulo": "Torá", "libros": TORA},
    "torah": {"titulo": "Torá", "libros": TORA},
}

# Alias por si en Supabase el libro quedó guardado con otro nombre (en
# inglés, sin tilde, etc.) en vez del nombre español canónico. Se usa para
# ENCONTRAR el libro real en la base de datos; el nombre canónico de arriba
# se usa solo para mostrarlo bonito en la portada/cabecera del PDF.
ALIAS_LIBRO = {
    "Génesis": ["genesis"],
    "Éxodo": ["exodo", "exodus"],
    "Levítico": ["levitico", "leviticus"],
    "Números": ["numeros", "numbers"],
    "Deuteronomio": ["deuteronomio", "deuteronomy"],
}


def _resolver_libros_grupo(libros_disponibles, nombres_canonicos):
    """Empareja cada nombre canónico (ej. 'Deuteronomio') con el nombre REAL
    tal cual está guardado en Supabase (ej. 'Deuteronomy'), usando ALIAS_LIBRO
    y comparación sin tildes. Devuelve lista de (nombre_real, nombre_mostrar)
    en el orden de nombres_canonicos; si un libro no se encuentra, se omite."""
    disponibles_norm = {_normalizar(l): l for l in libros_disponibles}
    resultado = []
    for canonico in nombres_canonicos:
        candidatos = [canonico] + ALIAS_LIBRO.get(canonico, [])
        encontrado = None
        for cand in candidatos:
            real = disponibles_norm.get(_normalizar(cand))
            if real:
                encontrado = real
                break
        if encontrado:
            resultado.append((encontrado, canonico))
    return resultado



# ──────────────────────────────────────────────────────────────────────────
# FUENTE
# ──────────────────────────────────────────────────────────────────────────
def asegurar_fuente():
    """Descarga EB Garamond si hace falta y la registra en reportlab.
    Devuelve el nombre de fuente a usar (EBGaramond o Times-Roman de respaldo)."""
    os.makedirs(FONT_DIR, exist_ok=True)
    if not os.path.exists(FONT_PATH):
        try:
            urllib.request.urlretrieve(FONT_URL, FONT_PATH)
        except Exception as e:
            print(f"[fuente] No se pudo descargar EB Garamond ({e}); uso Times-Roman.")
            return "Times-Roman"
    try:
        pdfmetrics.registerFont(TTFont(FONT_NAME, FONT_PATH))
        return FONT_NAME
    except Exception as e:
        print(f"[fuente] No se pudo registrar EB Garamond ({e}); uso Times-Roman.")
        return "Times-Roman"


# ──────────────────────────────────────────────────────────────────────────
# ACCESO A DATOS
# ──────────────────────────────────────────────────────────────────────────
PAGE_SIZE_SUPABASE = 1000  # límite real de filas por página que devuelve Supabase


def _select_paginado(supabase, columnas, filtros, orden=None):
    """Trae TODAS las filas de una consulta, paginando de 1000 en 1000
    (Supabase corta en 1000 filas por defecto; sin esto, libros grandes o
    listados de "libros distintos" quedan incompletos)."""
    filas = []
    inicio = 0
    while True:
        q = supabase.table("traducciones").select(columnas)
        for col, val in filtros.items():
            q = q.eq(col, val)
        if orden:
            for col in orden:
                q = q.order(col)
        q = q.range(inicio, inicio + PAGE_SIZE_SUPABASE - 1)
        resp = q.execute()
        lote = resp.data or []
        filas.extend(lote)
        if len(lote) < PAGE_SIZE_SUPABASE:
            break
        inicio += PAGE_SIZE_SUPABASE
    return filas


def obtener_libros_disponibles(supabase):
    """Lee los libros distintos que existen en modo 'encuadrado' y los devuelve
    en el orden canónico (los que no estén en ORDEN_CANONICO van al final)."""
    filas = _select_paginado(supabase, "libro", {"modo": "encuadrado"})
    presentes = sorted(set(r["libro"] for r in filas))
    ordenados = [l for l in ORDEN_CANONICO if l in presentes]
    extras = [l for l in presentes if l not in ORDEN_CANONICO]
    return ordenados + extras


def obtener_versiculos(supabase, libro):
    """Devuelve los versículos de un libro (modo encuadrado) agrupados por capítulo:
    { capitulo: [ (verso, texto), ... ] } en orden."""
    filas = _select_paginado(
        supabase, "capitulo,verso,es",
        {"libro": libro, "modo": "encuadrado"},
        orden=["capitulo", "verso"],
    )
    capitulos = {}
    for fila in filas:
        capitulos.setdefault(fila["capitulo"], []).append((fila["verso"], fila["es"] or ""))
    return dict(sorted(capitulos.items()))


# ──────────────────────────────────────────────────────────────────────────
# RENDER PDF
# ──────────────────────────────────────────────────────────────────────────
def _nueva_pagina(c, font_name, ancho, alto, nombre_libro=""):
    c.setFillColor(HexColor(COLOR_PAPEL))
    c.rect(0, 0, ancho, alto, fill=1, stroke=0)
    if nombre_libro:
        c.setFont(font_name, TAM_CABECERA)
        c.setFillColor(HexColor(COLOR_NUMERO))
        c.drawCentredString(ancho / 2, alto - MARGEN + 22, nombre_libro.upper())
        c.setLineWidth(0.6)
        c.setStrokeColor(HexColor(COLOR_NUMERO))
        c.line(MARGEN, alto - MARGEN + 10, ancho - MARGEN, alto - MARGEN + 10)
    c.setFont(font_name, TAM_TEXTO)
    c.setFillColor(HexColor(COLOR_LETRA))


def _portada_libro(c, font_name, ancho, alto, nombre_libro):
    c.setFillColor(HexColor(COLOR_PAPEL))
    c.rect(0, 0, ancho, alto, fill=1, stroke=0)
    c.setFillColor(HexColor(COLOR_LETRA))
    c.setFont(font_name, TAM_TITULO_LIBRO)
    c.drawCentredString(ancho / 2, alto / 2 + 20, nombre_libro)
    c.setLineWidth(1)
    c.setStrokeColor(HexColor(COLOR_NUMERO))
    c.line(ancho / 2 - 60, alto / 2 - 5, ancho / 2 + 60, alto / 2 - 5)
    c.showPage()


def _dibujar_capitulo(c, font_name, ancho, alto, y, num_capitulo, nombre_libro):
    if y < MARGEN + TAM_TITULO_CAPITULO + INTERLINEA:
        c.showPage()
        _nueva_pagina(c, font_name, ancho, alto, nombre_libro)
        y = alto - MARGEN
    c.setFont(font_name, TAM_TITULO_CAPITULO)
    c.setFillColor(HexColor(COLOR_LETRA))
    c.drawCentredString(ancho / 2, y - TAM_TITULO_CAPITULO, f"Capítulo {num_capitulo}")
    c.setFont(font_name, TAM_TEXTO)
    return y - TAM_TITULO_CAPITULO - INTERLINEA * 1.3


def _dibujar_versiculos(c, font_name, ancho, alto, y, versiculos, nombre_libro):
    """Dibuja versículos en flujo continuo (como una Biblia impresa): número
    pequeño en color propio pegado al inicio del texto del versículo."""
    ancho_util = ancho - 2 * MARGEN
    x = MARGEN

    for num_verso, texto in versiculos:
        palabras = [f"[{num_verso}]"] + texto.split()
        for i, palabra in enumerate(palabras):
            es_numero = (i == 0)
            fuente_tam = TAM_NUMERO if es_numero else TAM_TEXTO
            c.setFont(font_name, fuente_tam)
            ancho_palabra = c.stringWidth(palabra + " ", font_name, fuente_tam)

            if x + ancho_palabra > MARGEN + ancho_util:
                x = MARGEN
                y -= INTERLINEA
                if y < MARGEN:
                    c.showPage()
                    _nueva_pagina(c, font_name, ancho, alto, nombre_libro)
                    y = alto - MARGEN

            c.setFillColor(HexColor(COLOR_NUMERO if es_numero else COLOR_LETRA))
            baseline = y + (INTERLINEA - TAM_TEXTO) if es_numero else y
            c.drawString(x, baseline, palabra)
            x += ancho_palabra

        # pequeño espacio extra entre versículos
        x += c.stringWidth("  ", font_name, TAM_TEXTO)

    return y


def generar_pdf_libro(supabase, libro, font_name, carpeta_salida=SALIDA_DIR):
    os.makedirs(carpeta_salida, exist_ok=True)
    ruta = os.path.join(carpeta_salida, f"{libro.replace(' ', '_')}.pdf")

    capitulos = obtener_versiculos(supabase, libro)
    if not capitulos:
        return None, 0

    ancho, alto = PAGE_SIZE
    c = canvas.Canvas(ruta, pagesize=PAGE_SIZE)
    c.setTitle(libro)

    _portada_libro(c, font_name, ancho, alto, libro)
    _nueva_pagina(c, font_name, ancho, alto, libro)
    y = alto - MARGEN

    total_versiculos = 0
    for num_cap, versiculos in capitulos.items():
        y = _dibujar_capitulo(c, font_name, ancho, alto, y, num_cap, libro)
        y = _dibujar_versiculos(c, font_name, ancho, alto, y, versiculos, libro)
        total_versiculos += len(versiculos)
        y -= INTERLINEA * 0.6  # respiro entre capítulos

    c.showPage()
    c.save()
    return ruta, total_versiculos


def generar_pdf_unificado(supabase, titulo_grupo, libros_grupo, font_name, carpeta_salida=SALIDA_DIR):
    """Genera UN SOLO PDF que contiene varios libros seguidos (ej. la Torá:
    Génesis..Deuteronomio en un único archivo, como un rollo/Sefer), tal cual
    está guardado en Supabase (modo 'encuadrado'), con el mismo estilo:
    fondo pergamino, letra dorada, número de versículo en gris-violeta.

    libros_grupo: lista de nombres canónicos (ej. TORA) O lista de tuplas
    (nombre_real_en_bd, nombre_mostrar) ya resueltas con _resolver_libros_grupo.

    Devuelve (ruta, total_versiculos, libros_incluidos_para_mostrar)."""
    os.makedirs(carpeta_salida, exist_ok=True)
    ruta = os.path.join(carpeta_salida, f"{titulo_grupo.replace(' ', '_')}.pdf")

    # Normalizamos la entrada: aceptamos tanto strings simples como tuplas
    # (nombre_real, nombre_mostrar)
    pares = [(l, l) if isinstance(l, str) else l for l in libros_grupo]

    ancho, alto = PAGE_SIZE
    c = canvas.Canvas(ruta, pagesize=PAGE_SIZE)
    c.setTitle(titulo_grupo)

    # Portada general del grupo (ej. "Torá")
    _portada_libro(c, font_name, ancho, alto, titulo_grupo)

    total_versiculos = 0
    libros_incluidos = []
    for nombre_real, nombre_mostrar in pares:
        capitulos = obtener_versiculos(supabase, nombre_real)
        if not capitulos:
            continue

        if libros_incluidos:
            # ya dibujamos al menos un libro antes: hay que cerrar esa
            # última página de contenido antes de empezar la portadilla
            # del siguiente libro (si no, se superponen en la misma hoja)
            c.showPage()

        libros_incluidos.append(nombre_mostrar)

        # Portadilla de sección para cada libro dentro del mismo PDF
        _portada_libro(c, font_name, ancho, alto, nombre_mostrar)
        _nueva_pagina(c, font_name, ancho, alto, nombre_mostrar)
        y = alto - MARGEN

        for num_cap, versiculos in capitulos.items():
            y = _dibujar_capitulo(c, font_name, ancho, alto, y, num_cap, nombre_mostrar)
            y = _dibujar_versiculos(c, font_name, ancho, alto, y, versiculos, nombre_mostrar)
            total_versiculos += len(versiculos)
            y -= INTERLINEA * 0.6

    if not libros_incluidos:
        c.save()  # deja el archivo aunque vacío, pero avisamos con total=0
        return None, 0, []

    c.showPage()
    c.save()
    return ruta, total_versiculos, libros_incluidos


# ──────────────────────────────────────────────────────────────────────────
# GENERACIÓN MASIVA + ESTADO EN SEGUNDO PLANO (mismo patrón que el botón
# "Construir la Escritura de la Restauración")
# ──────────────────────────────────────────────────────────────────────────
_estado_pdf = {
    "corriendo": False,
    "inicio": None,
    "fin": None,
    "log": [],
    "zip_path": None,
}
_lock_pdf = threading.Lock()


def _log(msg):
    with _lock_pdf:
        _estado_pdf["log"].append(f"{datetime.now().strftime('%H:%M:%S')} | {msg}")


def consultar_estado_pdf():
    with _lock_pdf:
        return "\n".join(_estado_pdf["log"]) or "Sin actividad todavía."


def _normalizar(texto):
    """Quita tildes/mayúsculas para comparar nombres de libro sin depender de
    que el usuario escriba el acento exacto (ej. 'Genesis' -> coincide con
    'Génesis')."""
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    return sin_tildes.strip().lower()


def _generar_todos_worker(supabase, libro_filtro):
    with _lock_pdf:
        _estado_pdf["corriendo"] = True
        _estado_pdf["inicio"] = datetime.now().strftime("%H:%M:%S")
        _estado_pdf["log"] = []
        _estado_pdf["zip_path"] = None

    font_name = asegurar_fuente()
    _log(f"Fuente usada: {font_name}")

    libros_disponibles = obtener_libros_disponibles(supabase)
    clave_grupo = _normalizar(libro_filtro) if libro_filtro else ""

    generados = []

    if clave_grupo in GRUPOS_UNIFICADOS:
        # Caso especial: un solo PDF con varios libros dentro (ej. "Torá")
        grupo = GRUPOS_UNIFICADOS[clave_grupo]
        titulo_grupo = grupo["titulo"]
        libros_pedidos = grupo["libros"]
        pares_resueltos = _resolver_libros_grupo(libros_disponibles, libros_pedidos)
        if pares_resueltos:
            _log("Coincidencias encontradas: " +
                 ", ".join(f"{real}→{mostrar}" if real != mostrar else real
                           for real, mostrar in pares_resueltos))
        _log(f"Generando '{titulo_grupo}' como un solo PDF ({len(pares_resueltos)} de {len(libros_pedidos)} libros encontrados)...")
        try:
            ruta, total, incluidos = generar_pdf_unificado(supabase, titulo_grupo, pares_resueltos, font_name)
            if ruta:
                generados.append(ruta)
                _log(f"✅ {titulo_grupo}: {total} versículos, libros: {', '.join(incluidos)} → {os.path.basename(ruta)}")
                faltantes = [l for l in libros_pedidos if l not in incluidos]
                if faltantes:
                    _log(f"⚠️ No se encontraron en la base de datos (revisa el nombre exacto en Supabase): {', '.join(faltantes)}")
            else:
                _log(f"⚠️ {titulo_grupo}: ninguno de sus libros tiene versículos en modo 'encuadrado'.")
        except Exception as e:
            _log(f"❌ {titulo_grupo}: error → {e}")

    else:
        libros = libros_disponibles
        if libro_filtro:
            # admite varios libros separados por coma, ej. "Rut, Ester, Job"
            deseados = [t.strip() for t in libro_filtro.split(",") if t.strip()]
            deseados_norm = {_normalizar(d) for d in deseados}
            libros = [l for l in libros if _normalizar(l) in deseados_norm]

        if not libros:
            _log("No se encontró ningún libro que coincida. Nada que generar.")
            with _lock_pdf:
                _estado_pdf["corriendo"] = False
                _estado_pdf["fin"] = datetime.now().strftime("%H:%M:%S")
            return

        _log(f"Libros a generar: {len(libros)}")
        for libro in libros:
            try:
                ruta, n = generar_pdf_libro(supabase, libro, font_name)
                if ruta:
                    generados.append(ruta)
                    _log(f"✅ {libro}: {n} versículos → {os.path.basename(ruta)}")
                else:
                    _log(f"⚠️ {libro}: sin versículos en modo 'encuadrado', saltado.")
            except Exception as e:
                _log(f"❌ {libro}: error → {e}")

    zip_path = os.path.join(SALIDA_DIR, "tanaj_pdfs.zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for ruta in generados:
            zf.write(ruta, arcname=os.path.basename(ruta))

    with _lock_pdf:
        _estado_pdf["zip_path"] = zip_path
        _estado_pdf["corriendo"] = False
        _estado_pdf["fin"] = datetime.now().strftime("%H:%M:%S")
    _log(f"TERMINADO. {len(generados)} PDF(s) listos. ZIP: {zip_path}")


def iniciar_generacion_pdfs(supabase, libro_filtro=""):
    """Lánzalo desde el botón de Gradio. No bloquea: corre en un hilo aparte,
    igual que 'Construir la Escritura de la Restauración'."""
    with _lock_pdf:
        if _estado_pdf["corriendo"]:
            return "Ya hay una generación en curso. Consulta el estado."
    hilo = threading.Thread(target=_generar_todos_worker, args=(supabase, libro_filtro), daemon=True)
    hilo.start()
    return "Generación de PDFs iniciada en segundo plano. Usa 'Consultar estado'."


def obtener_zip_disponible():
    with _lock_pdf:
        return _estado_pdf["zip_path"]


# ──────────────────────────────────────────────────────────────────────────
# EJEMPLO DE INTEGRACIÓN EN TU app.py (Gradio) — copia/adapta esto:
# ──────────────────────────────────────────────────────────────────────────
"""
from generar_pdfs_tanaj import iniciar_generacion_pdfs, consultar_estado_pdf, obtener_zip_disponible

with gr.Tab("📕 PDFs del Tanaj"):
    libro_pdf_input = gr.Textbox(label="Libro a exportar (vacío = TODOS los 39 libros)",
                                  placeholder="ej. Abdías, Rut, Amós...")
    btn_generar_pdfs = gr.Button("📚 Generar PDF(s)")
    log_pdfs = gr.Textbox(label="Resultado", lines=12)
    btn_estado_pdfs = gr.Button("🔄 Consultar estado")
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
"""


# ──────────────────────────────────────────────────────────────────────────
# MODO STANDALONE (probar desde Termux sin tocar Gradio)
# ──────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    from supabase import create_client

    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_KEY")
    if not url or not key:
        print("Define SUPABASE_URL y SUPABASE_KEY como variables de entorno.")
        sys.exit(1)

    supabase = create_client(url, key)
    libro_filtro = sys.argv[1] if len(sys.argv) > 1 else ""
    iniciar_generacion_pdfs(supabase, libro_filtro)

    import time
    while True:
        time.sleep(2)
        print(consultar_estado_pdf())
        with _lock_pdf:
            if not _estado_pdf["corriendo"]:
                break
