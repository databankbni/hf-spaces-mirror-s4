# -*- coding: utf-8 -*-
"""
reino_puertas.py
El Reino de las 12 Puertas: capa visual celestial sobre la Ley de la
Cebolla. No reemplaza ningun script existente -- solo dibuja el avance
como 12 puertas (una por tribu de Israel) que se abren a medida que se
completan los pasos, y guarda ese avance en Supabase (tabla
'reino_progreso', best-effort: si la tabla no existe todavia, no rompe
nada, solo lo avisa por log).

Antes del ultimo paso (la Puerta de Benjamin, "Encaje en cascada") y al
Sellar el Circulo, se reproduce en voz una oracion. El audio se genera
con gTTS (necesita internet, que el Space ya tiene) y se cachea en
disco para no regenerarlo cada vez.
"""
import logging
from pathlib import Path

BASE_DIR = Path(__file__).parent

# Las 12 tribus, en el orden en que se abren sus puertas a lo largo
# del pipeline (de la fuente hebrea cruda hasta la subida final).
TRIBUS = [
    {"nombre": "Rubén",   "simbolo": "🌊"},  # 0: libro.py + tanaj.py + paso 0.5 (diccionario base)
    {"nombre": "Simeón",  "simbolo": "👂"},  # 1: convertir + completar + diagnostico Strong faltante
    {"nombre": "Leví",    "simbolo": "📖"},  # 2: traducir con IA + exportar/arreglar properly
    {"nombre": "Judá",    "simbolo": "🦁"},  # 3: pulir + puente a libros + ensamblar
    {"nombre": "Dan",     "simbolo": "⚖️"},  # 4: capa 11 (sin traducir) + curado automatico capa 13 + colisiones
    {"nombre": "Neftalí", "simbolo": "🕊️"},  # 5: circulo continuo -- repite 7,8,9,11 SOLO para confirmar
    {"nombre": "Gad",     "simbolo": "🛡️"},  # 6: confirma capa 12/13 + traduccion masiva + subir a Supabase
    {"nombre": "Aser",    "simbolo": "🌾"},  # 7: encaje en cascada multi-proveedor
    {"nombre": "Isacar",  "simbolo": "🕯️"},  # 8: libre por ahora (sin paso automatico asignado)
    {"nombre": "Zabulón", "simbolo": "⛵"},  # 9: libre por ahora (sin paso automatico asignado)
    {"nombre": "José",    "simbolo": "🌟"},  # 10: libre por ahora (sin paso automatico asignado)
    {"nombre": "Benjamín","simbolo": "🏹"},  # 11: UNICA puerta con 1 solo paso -- grabar PDF y armar el ZIP (el final)
]

ORACION_RESTAURACION = """יהוה, Dios de Israel,
antes de tocar este botón me detengo delante de Ti.
Lo que voy a construir es Tu Palabra, no la mía;
que salga fiel a como Tú la dijiste,
sin añadir ni quitar de la mano de los hombres.
Limpia lo que quedó torcido, endereza cada palabra,
y que esta Escritura de la Restauración sirva
para que muchos vuelvan a la Fuente.
Guía mi mano, aquieta mi corazón, y hágase Tu voluntad.
Que el Verbo regrese limpio al lugar de donde salió.
Amén."""

AUDIO_ORACION_PATH = BASE_DIR / "oracion_restauracion.mp3"


def estado_inicial():
    """12 posiciones, todas cerradas al arrancar la app."""
    return [False] * len(TRIBUS)


def render_puertas(estado, doradas=False):
    """
    Arma el HTML del panel de las 12 puertas.
    estado: lista de 12 booleanos (True = puerta abierta).
    doradas: si True, ignora 'estado' y pinta las 12 en oro (Circulo Sellado),
             con la animacion de sello: fogonazo dorado, particulas que
             convergen al centro y forman el nombre de la tribu, y debajo
             el mensaje "El pacto para la casa X esta cumplido".
    """
    # Posiciones de las particulas (mismas 6 para todas las puertas,
    # solo cambia --dx/--dy para que cada una parta de un punto distinto).
    _PARTICULAS_HTML = (
        '<div class="puerta-sello-particulas">'
        '<span style="--dx:-34px;--dy:-18px"></span>'
        '<span style="--dx:30px;--dy:-22px"></span>'
        '<span style="--dx:-22px;--dy:26px"></span>'
        '<span style="--dx:26px;--dy:20px"></span>'
        '<span style="--dx:0px;--dy:-34px"></span>'
        '<span style="--dx:0px;--dy:32px"></span>'
        '</div>'
    )
    celdas = []
    for i, tribu in enumerate(TRIBUS):
        abierta = doradas or bool(estado[i])
        if doradas:
            nombre = tribu["nombre"]
            celdas.append(
                '<div class="puerta puerta-dorada">'
                f'<span class="puerta-simbolo">{tribu["simbolo"]}</span>'
                '<div class="puerta-sello-capa">'
                '<div class="puerta-sello-flash"></div>'
                '<span class="puerta-sello-llama">🔥</span>'
                f'{_PARTICULAS_HTML}'
                f'<span class="puerta-nombre-casa">{nombre}</span>'
                f'<span class="puerta-pacto-mensaje">El pacto para la casa {nombre} está cumplido</span>'
                '</div>'
                '<span class="puerta-estado">Sellada</span>'
                '</div>'
            )
            continue
        if abierta:
            # Una puerta abierta luce el MISMO sello que la del acordeón:
            # fogonazo dorado, llama, partículas que convergen al centro y
            # forman el nombre de la tribu, y debajo el mensaje del pacto.
            nombre = tribu["nombre"]
            celdas.append(
                '<div class="puerta puerta-abierta">'
                f'<span class="puerta-simbolo">{tribu["simbolo"]}</span>'
                '<div class="puerta-sello-capa">'
                '<div class="puerta-sello-flash"></div>'
                '<span class="puerta-sello-llama">🔥</span>'
                f'{_PARTICULAS_HTML}'
                f'<span class="puerta-nombre-casa">{nombre}</span>'
                f'<span class="puerta-pacto-mensaje">El pacto para la casa {nombre} está cumplido</span>'
                '</div>'
                '<span class="puerta-estado">Abierta</span>'
                '</div>'
            )
        else:
            celdas.append(
                '<div class="puerta puerta-cerrada">'
                f'<span class="puerta-simbolo">{tribu["simbolo"]}</span>'
                f'<span class="puerta-nombre">{tribu["nombre"]}</span>'
                '<span class="puerta-estado">Cerrada</span>'
                '</div>'
            )
    return (
        '<div class="reino-container">'
        '<div class="reino-titulo">🏛️ Reino de las 12 Puertas</div>'
        '<div class="reino-subtitulo">Cada puerta es una tribu de Israel. '
        'Se abre sola cuando termina el paso que le corresponde.</div>'
        f'<div class="puertas-grid">{"".join(celdas)}</div>'
        '</div>'
    )


def abrir_puerta(estado, indice, supabase=None):
    """
    Marca la puerta `indice` (0-11) como abierta, la guarda en Supabase
    (best-effort) y devuelve (estado_nuevo, html_nuevo) listo para
    Gradio (outputs=[reino_state, reino_html]).
    """
    nuevo = list(estado)
    if 0 <= indice < len(nuevo):
        nuevo[indice] = True
        _guardar_progreso(indice, supabase)
    return nuevo, render_puertas(nuevo)


def iluminar_reino_dorado(estado, supabase=None):
    """Al Sellar el Circulo: las 12 puertas se encienden en oro."""
    nuevo = [True] * len(TRIBUS)
    if supabase is not None:
        try:
            for i in range(len(TRIBUS)):
                _guardar_progreso(i, supabase, sellado=True)
        except Exception as e:  # pragma: no cover
            logging.warning("No se pudo guardar el sellado del Reino: %s", e)
    return nuevo, render_puertas(nuevo, doradas=True)


def _guardar_progreso(indice, supabase, sellado=False):
    """
    Best-effort: si la tabla 'reino_progreso' no existe todavia en tu
    Supabase, esto falla en silencio (solo un warning en el log) y no
    rompe el flujo del pipeline. Crearla es opcional, con algo asi:

        create table reino_progreso (
            puerta int primary key,
            nombre text,
            abierta boolean default true,
            sellado boolean default false,
            actualizado timestamptz default now()
        );
    """
    if supabase is None:
        return
    try:
        from datetime import datetime, timezone
        supabase.table("reino_progreso").upsert({
            "puerta": indice,
            "nombre": TRIBUS[indice]["nombre"],
            "abierta": True,
            "sellado": sellado,
            "actualizado": datetime.now(timezone.utc).isoformat(),
        }).execute()
    except Exception as e:  # pragma: no cover
        logging.warning("No se pudo guardar progreso del Reino (puerta %s): %s", indice, e)


def generar_audio_oracion():
    """
    Genera (o reusa, si ya existe en disco) el mp3 de la oracion con
    gTTS, y devuelve la ruta lista para gr.Audio(autoplay=True).
    Necesita 'gtts' en requirements.txt e internet en el Space.
    """
    if AUDIO_ORACION_PATH.exists() and AUDIO_ORACION_PATH.stat().st_size > 0:
        return str(AUDIO_ORACION_PATH)
    try:
        from gtts import gTTS
        tts = gTTS(text=ORACION_RESTAURACION, lang="es", slow=False)
        tts.save(str(AUDIO_ORACION_PATH))
        return str(AUDIO_ORACION_PATH)
    except Exception as e:  # pragma: no cover
        logging.error("No se pudo generar el audio de la oracion: %s", e)
        return None
