#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
traducir_notas.py
------------------
Traduce el campo "note" (inglés) de dictionary_hebrew_spanish.json a
"note_es" (español), usando Cerebras, con el mismo formato de llamada
y reparto en paralelo que ya usa app_corregido.py para la gramática.

USO:
    export CEREBRAS_API_KEY="tu_clave"
    # opcional, más claves para ir más rápido en paralelo:
    export CEREBRAS_API_KEY_2="otra_clave"
    export CEREBRAS_API_KEY_3="otra_clave"

    python3 traducir_notas.py dictionary_hebrew_spanish.json

Esto reescribe el mismo archivo (haciendo antes una copia .bak) añadiendo
"note_es" a cada entrada que tenga "note" no vacío.

REINTENTOS:
    Si lo cortas o falla la red a mitad, solo vuelve a ejecutar el mismo
    comando: las entradas que YA tienen "note_es" real se saltan, y solo
    se reintentan las pendientes o las que fallaron.
"""

import json
import logging
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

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

MODELO = "gpt-oss-120b"
TAMANO_LOTE = 25

_ultima_llamada_por_clave = {}
_lock_ultima_llamada = threading.Lock()
_lock_guardado = threading.Lock()


def _esperar_turno_clave(clave: str):
    intervalo_minimo = (60.0 / 5) * 1.15
    with _lock_ultima_llamada:
        ahora = time.time()
        ultima = _ultima_llamada_por_clave.get(clave, 0.0)
        espera = ultima + intervalo_minimo - ahora
        if espera > 0:
            time.sleep(espera)
        _ultima_llamada_por_clave[clave] = time.time()


_SISTEMA_NOTAS = (
    "Eres un experto en gramática hebrea bíblica, etimología y traducción "
    "técnica inglés-español. Recibes notas gramaticales/etimológicas breves "
    "de un diccionario de Strong (hebreo-inglés-español), tal como aparecen "
    "en el original en inglés (ejemplos: 'a primitive root', 'denominative "
    "from', 'patronymic from', nombres propios bíblicos, referencias a otros "
    "números de Strong, etc.). Tradúcelas al español de forma técnica y "
    "natural, conservando el sentido lingüístico exacto. "
    "Reglas: "
    "- Los nombres propios (personas, lugares) se dejan en su forma "
    "  castellana habitual si es conocida (p.ej. 'Moses' -> 'Moisés', "
    "  'Jerusalem' -> 'Jerusalén'); si no es un nombre reconocible, se deja "
    "  igual. "
    "- Términos técnicos como 'primitive root', 'denominative', 'patronymic', "
    "  'passive participle', etc. se traducen a su equivalente técnico en "
    "  español ('raíz primitiva', 'denominativo', 'patronímico', 'participio "
    "  pasivo'). "
    "- Las referencias a números de Strong (p.ej. 'see H123') se conservan "
    "  tal cual, solo traduciendo 'see' a 'véase'. "
    "- NO añadas explicaciones extra ni comentarios propios, solo traduce. "
    "- Si la nota original está vacía o es solo un guion, devuélvela igual. "
    "Reglas de salida ESTRICTAS: devuelve SOLO las líneas traducidas, una "
    "por línea, cada línea empezando por el número entre corchetes tal cual "
    "'[N] texto'. Conserva el mismo número de líneas que recibiste, en el "
    "mismo orden. No incluyas comentarios, títulos ni notas adicionales."
)


def _segundos_de_espera(motivo_error: str):
    m = re.search(r"try again in ([\d.]+)s", motivo_error)
    if m:
        try:
            return float(m.group(1)) + 1.0
        except ValueError:
            pass
    return None


def _traducir_lote(lineas, clave_actual):
    """
    lineas: lista de (clave_strong, texto_en_ingles)
    Devuelve (dict {clave_strong: texto_es} SOLO con las que de verdad se
    tradujeron, estado). Nunca mete texto en inglés como si fuera español:
    si algo falla, simplemente no aparece en el dict de vuelta.
    """
    if not lineas:
        return {}, "sin_lineas"
    if not clave_actual:
        return {}, "sin_key"

    _esperar_turno_clave(clave_actual)
    entrada = "\n".join(f"[{i}] {t}" for i, (_, t) in enumerate(lineas))
    cuerpo = {
        "model": MODELO,
        "temperature": 0.1,
        "max_tokens": min(8000, max(1500, len(lineas) * 120)),
        "reasoning_effort": "low",
        "messages": [
            {"role": "system", "content": _SISTEMA_NOTAS},
            {"role": "user", "content": f"Traduce cada línea al español:\n\n{entrada}"},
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
            "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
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
        logging.error("Error traduciendo lote: %s", motivo)
        return {}, motivo
    except Exception as e:
        motivo = f"error: {type(e).__name__}: {e}"
        logging.error("Error traduciendo lote: %s", motivo)
        return {}, motivo

    if not salida:
        return {}, "respuesta vacía de Cerebras"

    res_por_indice = {}
    for linea in salida.splitlines():
        m = re.match(r"\s*\[?(\d+)\]?[\.\)\|:\-]?\s*(.+)$", linea.strip())
        if m:
            res_por_indice[int(m.group(1))] = m.group(2).strip()

    if not res_por_indice:
        return {}, "no se pudo interpretar la respuesta de Cerebras"

    # Solo devolvemos las que realmente llegaron traducidas. Las que
    # Cerebras omitió en su respuesta se quedan fuera y se reintentarán
    # en la siguiente pasada (NUNCA se rellenan con el texto en inglés).
    resultado = {}
    for i, (clave_strong, _texto_en) in enumerate(lineas):
        if i in res_por_indice and res_por_indice[i]:
            resultado[clave_strong] = res_por_indice[i]

    faltantes = len(lineas) - len(resultado)
    estado = "ok" if faltantes == 0 else f"ok (Cerebras omitió {faltantes} línea(s), quedan pendientes)"
    return resultado, estado


def _procesar_lotes_en_paralelo(pares, dic, ruta_archivo):
    """
    pares: lista de (clave_strong, texto_en_ingles)
    Va guardando el archivo incrementalmente después de cada lote resuelto,
    para no perder trabajo si el proceso se corta a mitad.
    """
    if not pares:
        return 0, 0
    if not CEREBRAS_KEYS:
        logging.error("No hay ninguna CEREBRAS_API_KEY configurada. Define la variable de entorno y vuelve a ejecutar.")
        return 0, len(pares)

    lotes = [pares[i:i + TAMANO_LOTE] for i in range(0, len(pares), TAMANO_LOTE)]
    total_ok = 0
    total_pendientes = 0

    def _procesar_un_lote(indice_lote, lote):
        clave = CEREBRAS_KEYS[indice_lote % len(CEREBRAS_KEYS)]
        parcial, estado_lote = _traducir_lote(lote, clave)
        intentos = 1
        while "error HTTP 429" in estado_lote and intentos < 5:
            espera = _segundos_de_espera(estado_lote) or 25.0
            time.sleep(espera)
            parcial, estado_lote = _traducir_lote(lote, clave)
            intentos += 1
        return lote, parcial, estado_lote

    with ThreadPoolExecutor(max_workers=len(CEREBRAS_KEYS)) as executor:
        futuros = [executor.submit(_procesar_un_lote, idx, lote) for idx, lote in enumerate(lotes)]
        completados = 0
        for futuro in as_completed(futuros):
            lote, parcial, estado_lote = futuro.result()
            completados += 1

            with _lock_guardado:
                for clave_strong, texto_es in parcial.items():
                    dic[clave_strong]["note_es"] = texto_es
                total_ok += len(parcial)
                total_pendientes += len(lote) - len(parcial)
                # Guardado incremental: si se corta a mitad, no se pierde
                # lo ya traducido.
                with open(ruta_archivo, "w", encoding="utf-8") as f:
                    json.dump(dic, f, ensure_ascii=False, indent=2)

            logging.info(
                "Lote %d/%d: %s (%d/%d traducidas hasta ahora)",
                completados, len(lotes), estado_lote, total_ok, len(pares),
            )

    return total_ok, total_pendientes


def main():
    if len(sys.argv) < 2:
        print("Uso: python3 traducir_notas.py dictionary_hebrew_spanish.json")
        sys.exit(1)

    ruta = sys.argv[1]
    if not os.path.exists(ruta):
        print(f"No existe el archivo: {ruta}")
        sys.exit(1)

    if not CEREBRAS_KEYS:
        print("Falta configurar CEREBRAS_API_KEY (y opcionalmente CEREBRAS_API_KEY_2, _3...).")
        sys.exit(1)

    with open(ruta, "r", encoding="utf-8") as f:
        dic = json.load(f)

    # Copia de seguridad, solo la primera vez que se corre sobre este archivo.
    ruta_bak = ruta + ".bak"
    if not os.path.exists(ruta_bak):
        with open(ruta_bak, "w", encoding="utf-8") as f:
            json.dump(dic, f, ensure_ascii=False, indent=2)
        logging.info("Copia de seguridad creada en %s", ruta_bak)

    pendientes = [
        (clave, entry["note"])
        for clave, entry in dic.items()
        if entry.get("note", "").strip() and not entry.get("note_es", "").strip()
    ]

    ya_traducidas = sum(1 for e in dic.values() if e.get("note_es", "").strip())
    logging.info(
        "%d notas ya traducidas, %d pendientes, %d claves de Cerebras disponibles (paralelismo).",
        ya_traducidas, len(pendientes), len(CEREBRAS_KEYS),
    )

    if not pendientes:
        logging.info("No hay nada pendiente. Todo listo.")
        return

    total_ok, total_pendientes = _procesar_lotes_en_paralelo(pendientes, dic, ruta)

    logging.info("Terminado. %d traducidas en esta pasada, %d siguen pendientes.", total_ok, total_pendientes)
    if total_pendientes > 0:
        logging.info("Vuelve a ejecutar el mismo comando para reintentar las pendientes.")


if __name__ == "__main__":
    main()
