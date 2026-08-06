# -*- coding: utf-8 -*-
"""
01_traducir_diccionario.py
Traduce el diccionario Strong (glosa en ingles) al espanol, agregando el
campo "translation_es" SIN tocar "translation" (ingles original).

Requisitos:
    pip install requests
    export CEREBRAS_API_KEY="tu_clave_de_cloud.cerebras.ai"
    (opcional, para ir mas rapido: CEREBRAS_API_KEY_2, CEREBRAS_API_KEY_3...
     hasta las claves que tengas -- se reparten el trabajo EN PARALELO,
     cada una a su propio ritmo, igual que hace el resto de app.py)

Uso:
    python 01_traducir_diccionario.py

Coloca este script en la misma carpeta que dictionary_hebrew_spanish.json
(la carpeta pdf-reader/ de tu proyecto). Es reanudable: si se corta a
mitad de camino, la siguiente corrida solo traduce lo que falte.

Nota: usa requests contra la API REST de Cerebras (mismo modelo que ya
usa el resto de la app, gpt-oss-120b), en vez del SDK oficial.
"""
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

BASE_DIR = Path(__file__).parent
DICT_PATH = BASE_DIR / "dictionary_hebrew_spanish.json"

MODEL = "gpt-oss-120b"          # mismo modelo que usa el resto de la app con Cerebras
LOTE = 40                       # entradas por llamada
PAUSA = 6.0                     # segundos entre llamadas DE LA MISMA clave (ajusta si te da 429)
GUARDAR_CADA = 5                # guarda a disco cada N lotes (por clave)

API_URL = "https://api.cerebras.ai/v1/chat/completions"


def _cargar_claves():
    """Junta CEREBRAS_API_KEY + CEREBRAS_API_KEY_2, _3, _4... (las que
    tengas puestas como Secret). Si solo hay una, funciona igual que
    antes; si hay varias, se reparten el trabajo en paralelo."""
    claves = []
    principal = os.environ.get("CEREBRAS_API_KEY")
    if principal:
        claves.append(principal)
    n = 2
    while True:
        extra = os.environ.get(f"CEREBRAS_API_KEY_{n}")
        if not extra:
            break
        claves.append(extra)
        n += 1
    return claves


API_KEYS = _cargar_claves()
if not API_KEYS:
    raise SystemExit(
        "Falta CEREBRAS_API_KEY (o CEREBRAS_API_KEY_2, _3...) en el entorno."
    )


def llamar_cerebras(prompt, clave, temperature=0.2):
    resp = requests.post(
        API_URL,
        headers={
            "Authorization": f"Bearer {clave}",
            "Content-Type": "application/json",
        },
        json={
            "model": MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature,
        },
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"].strip()


def cargar():
    with open(DICT_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


_LOCK_GUARDADO = threading.Lock()


def guardar(data):
    with _LOCK_GUARDADO:
        tmp = DICT_PATH.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        tmp.replace(DICT_PATH)


def pendientes(data):
    return [k for k, v in data.items() if not v.get("translation_es")]


def pedir_lote(entradas, clave):
    """entradas: lista de (clave, entry). Devuelve {clave: traduccion_es}."""
    lineas = []
    for clave_strong, e in entradas:
        # La DEFINICION va primero: "translation" suele traer la ETIMOLOGIA
        # ("drought" para espada, "properly..." para noche, "he will rule as
        # God" para Yisrael) y de ahi salieron los errores del diccionario
        # viejo. La definicion dice lo que la palabra SIGNIFICA.
        definicion = (e.get("definition_en") or "").strip()
        glosa = (e.get("translation") or "").strip()
        base = definicion or glosa or e.get("lemma", "")
        extra = f' glosa_corta="{glosa}"' if (glosa and glosa != base) else ""
        lineas.append(
            f'{clave_strong}: lemma="{e.get("lemma","")}" definicion="{base[:200]}"{extra}'
        )

    prompt = (
        "Eres un lexicografo de hebreo biblico. Te doy entradas del lexico de "
        "Strong (clave, palabra hebrea, definicion en ingles). Da la palabra "
        "ESPANOLA que corresponde a cada una, corta (1 a 3 palabras), como se "
        "usaria en una traduccion interlineal del Tanaj.\n\n"
        "REGLAS IMPORTANTES:\n"
        "1. Da el SIGNIFICADO, nunca la etimologia ni la raiz. Ejemplos de lo "
        "que NO hay que hacer: H2719 (definicion 'drought...') es ESPADA, no "
        "'sequia'; H3915 ('properly a twist away of the light') es NOCHE, no "
        "'bien'; H1755 ('revolution') es GENERACION, no 'revolucion'; H520 "
        "('a mother') es CODO (medida), no 'madre'.\n"
        "2. Si es un NOMBRE PROPIO (persona, pueblo o lugar) devuelve el NOMBRE "
        "transliterado, nunca su significado. H3478 es Israel (no 'el que "
        "reinara'); H6439 es Peniel (no 'rostro de Dios').\n"
        "3. Una palabra suelta, en minuscula (los nombres propios en mayuscula "
        "inicial). Sin comillas, sin puntos, sin explicaciones, sin notas.\n"
        "4. Si la definicion empieza por 'properly', 'figuratively', 'by "
        "implication' o similar, IGNORA esa parte y da el sentido real.\n\n"
        "Devuelve SOLO un JSON valido, sin texto adicional ni backticks, con este formato:\n"
        '{"H1": "padre", "H3478": "Israel"}\n\n'
        "Entradas:\n" + "\n".join(lineas)
    )

    texto = llamar_cerebras(prompt, clave, temperature=0.2)
    texto = texto.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    return json.loads(texto)


def _procesar_lotes_de_una_clave(lotes_asignados, clave, data, indice_clave):
    """Procesa (secuencialmente, con su propia pausa) los lotes asignados
    a ESTA clave. Corre en su propio hilo, en paralelo con las demas
    claves. Devuelve cuantos lotes completo con exito."""
    lotes_hechos = 0
    for numero_lote, claves_lote in lotes_asignados:
        entradas = [(k, data[k]) for k in claves_lote]
        try:
            traducciones = pedir_lote(entradas, clave)
        except Exception as e:
            print(f"  ! [clave {indice_clave}] Error en lote {numero_lote}: {e}. Reintentando en 10s...")
            time.sleep(10)
            try:
                traducciones = pedir_lote(entradas, clave)
            except Exception as e2:
                print(f"  !! [clave {indice_clave}] Fallo de nuevo, se salta este lote: {e2}")
                time.sleep(PAUSA)
                continue

        for k in claves_lote:
            if k in traducciones:
                palabra = str(traducciones[k]).strip().strip(' "\'.;:')
                # filtro: nada de frases, ni etimologia colada, ni vacios
                if (not palabra
                        or len(palabra) > 34
                        or len(palabra.split()) > 4
                        or palabra.lower().startswith(("properly", "figurativ",
                                                       "by implication", "a primitive"))):
                    continue          # se deja el hueco: mejor vacio que mal
                data[k]["translation_es"] = palabra

        lotes_hechos += 1
        print(f"  [clave {indice_clave}] Lote {numero_lote} OK ({lotes_hechos} lote(s) de esta clave)")

        if lotes_hechos % GUARDAR_CADA == 0:
            guardar(data)
            print(f"  [clave {indice_clave}] -> guardado parcial")

        time.sleep(PAUSA)

    return lotes_hechos


def main():
    data = cargar()
    faltan = pendientes(data)
    n_claves = len(API_KEYS)
    print(f"Entradas totales: {len(data)} | Pendientes de traducir: {len(faltan)} | Claves disponibles: {n_claves}")

    if not faltan:
        guardar(data)
        print("Nada pendiente. Diccionario ya completo con 'translation_es'.")
        return

    # Arma TODOS los lotes de 40, numerados, y los reparte en round-robin
    # entre las claves disponibles: si tienes 6 claves, cada una recibe
    # 1 de cada 6 lotes, y las 6 corren en paralelo -> hasta 6x mas rapido
    # que con una sola clave.
    todos_los_lotes = []
    for i in range(0, len(faltan), LOTE):
        todos_los_lotes.append((i // LOTE, faltan[i:i + LOTE]))

    lotes_por_clave = [[] for _ in range(n_claves)]
    for idx, lote in enumerate(todos_los_lotes):
        lotes_por_clave[idx % n_claves].append(lote)

    total_hechos = 0
    with ThreadPoolExecutor(max_workers=n_claves) as executor:
        futuros = {
            executor.submit(_procesar_lotes_de_una_clave, lotes_por_clave[i], API_KEYS[i], data, i + 1): i
            for i in range(n_claves) if lotes_por_clave[i]
        }
        for futuro in as_completed(futuros):
            total_hechos += futuro.result()

    guardar(data)
    print(f"Listo. {total_hechos} lote(s) procesados en esta corrida. Diccionario actualizado con 'translation_es'.")


if __name__ == "__main__":
    main()
