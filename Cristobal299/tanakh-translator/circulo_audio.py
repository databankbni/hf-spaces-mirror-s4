# -*- coding: utf-8 -*-
"""
circulo_audio.py — Voz del Círculo Sagrado.

Genera el audio del sello a partir del TEXTO QUE TÚ ESCRIBES en el momento.
Aquí dentro NO hay ningún texto fijo: lo que suena es lo que tú pongas en la
caja del Círculo. Con voz de mujer y tus ajustes:

    grave  -> gravedad de la voz   (baja el tono;  edge-tts pitch)
    suave  -> suavidad / lentitud  (ritmo más lento; edge-tts rate)
    voz    -> volumen de la voz    (edge-tts volume)
    bass   -> refuerzo de graves   (post-proceso, solo si hay ffmpeg)
    fondo  -> mezcla de fondo.mp3   (solo si existe el fichero y hay ffmpeg)

La parte de VOZ (grave/suave/voz) es nativa de edge-tts y SIEMPRE funciona.
bass y fondo son extra: si el Space no tiene ffmpeg/pydub, se saltan solos y
el audio sale igual, solo que sin esos dos efectos. Nunca revienta por eso.
"""
import os
import hashlib
import logging
import asyncio
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SALIDA_DIR = BASE_DIR / "audios_circulo"
SALIDA_DIR.mkdir(exist_ok=True)

# Voz de mujer en español (España). Cambia a es-MX-DaliaNeural si la prefieres.
VOZ_MUJER = os.environ.get("VOZ_CIRCULO", "es-ES-ElviraNeural")

# --- Tus ajustes por defecto (los mismos que pusiste). Se mueven en la UI. ---
D_GRAVE = 7.6    # 0..10  -> cuanto más alto, más grave
D_SUAVE = 3.1    # 0..10  -> cuanto más alto, más lento / suave
D_VOZ   = 101    # % de volumen (100 = normal)
D_BASS  = 8.9    # 0..10  -> refuerzo de graves (necesita ffmpeg)
D_FONDO = 4.8    # 0..10  -> volumen del fondo.mp3 (necesita ffmpeg y el fichero)

# fondo opcional: el primero de estos que exista junto al app
_FONDOS = ["fondo.mp3", "fondo.wav", "musica_fondo.mp3"]


def _pitch_hz(grave):     # 0..10 -> 0..-40 Hz (más grave = más negativo)
    return int(-4 * max(0.0, min(10.0, grave)))


def _rate_pct(suave):     # 0..10 -> 0..-30 % (más suave = más lento)
    return int(-3 * max(0.0, min(10.0, suave)))


def _vol_pct(voz):        # 101 -> +1%
    return int(round(voz - 100))


async def _sintetizar(texto, destino, grave, suave, voz):
    import edge_tts
    pitch = f"{_pitch_hz(grave):+d}Hz"
    rate  = f"{_rate_pct(suave):+d}%"
    vol   = f"{_vol_pct(voz):+d}%"
    com = edge_tts.Communicate(texto, VOZ_MUJER, rate=rate, pitch=pitch, volume=vol)
    await com.save(str(destino))


def _post_proceso(destino, bass, fondo):
    """bass + fondo con pydub, SOLO si están disponibles. Si no, no hace nada."""
    try:
        from pydub import AudioSegment
    except Exception:
        return  # sin pydub/ffmpeg: la voz ya está bien, nos quedamos con ella
    try:
        voz = AudioSegment.from_file(destino)
        if bass and bass > 0:
            graves = voz.low_pass_filter(180).apply_gain(min(12.0, float(bass)))
            voz = voz.overlay(graves)
        fpath = next((BASE_DIR / f for f in _FONDOS if (BASE_DIR / f).exists()), None)
        if fpath and fondo and fondo > 0:
            bg = AudioSegment.from_file(fpath)
            bg = bg.apply_gain(-(20 - 1.4 * min(10.0, float(fondo))))
            while len(bg) < len(voz):
                bg += bg
            bg = bg[:len(voz)].fade_in(1200).fade_out(1800)
            voz = bg.overlay(voz)
        voz.export(destino, format="mp3")
    except Exception as e:  # pragma: no cover
        logging.error("Post-proceso de audio del Círculo omitido: %s", e)


def generar_audio_circulo(texto, grave=D_GRAVE, suave=D_SUAVE, voz=D_VOZ,
                          bass=D_BASS, fondo=D_FONDO):
    """
    Devuelve la ruta del mp3 generado desde TU texto, o None si el texto está
    vacío o si falla la síntesis. Cachea por texto+ajustes: el mismo sello con
    los mismos ajustes no se regenera dos veces.
    """
    texto = (texto or "").strip()
    if not texto:
        return None
    firma = hashlib.md5(
        f"{texto}|{grave}|{suave}|{voz}|{bass}|{fondo}|{VOZ_MUJER}".encode("utf-8")
    ).hexdigest()[:16]
    destino = SALIDA_DIR / f"circulo_{firma}.mp3"
    if destino.exists() and destino.stat().st_size > 0:
        return str(destino)
    try:
        asyncio.run(_sintetizar(texto, destino, grave, suave, voz))
    except Exception as e:
        logging.error("No se pudo generar la voz del Círculo: %s", e)
        return None
    _post_proceso(destino, bass, fondo)
    return str(destino) if destino.exists() and destino.stat().st_size > 0 else None
