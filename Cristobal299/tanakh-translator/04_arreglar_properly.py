# -*- coding: utf-8 -*-
"""
04_arreglar_properly.py  (sin SDK: usa urllib, funciona en Termux)
Corrige las entradas cuyo translation_es quedo como "correctamente", que vienen
de glosas inglesas que empiezan por "properly, ...". Retraduce SOLO esas usando
la definicion inglesa COMPLETA. Reanudable.

Uso:
    export CEREBRAS_API_KEY=csk_tu_clave
    python 04_arreglar_properly.py
"""
import json, os, time
from pathlib import Path
import urllib.request

DICT_PATH = Path(__file__).parent / "dictionary_hebrew_spanish.json"
CEREBRAS_URL = "https://api.cerebras.ai/v1/chat/completions"
CEREBRAS_KEY = os.environ["CEREBRAS_API_KEY"]
MODEL = "gpt-oss-120b"
LOTE = 30
PAUSA = 6.0
MALAS = {"correctamente", "propiamente", "properly"}


def cargar():
    return json.load(open(DICT_PATH, encoding="utf-8"))


def guardar(d):
    tmp = DICT_PATH.with_suffix(".tmp")
    json.dump(d, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    tmp.replace(DICT_PATH)


def pedir(entradas):
    lineas = []
    for k, e in entradas:
        defi = e.get("definition_en") or e.get("translation") or ""
        lineas.append(f'{k}: definicion_ingles="{defi}"')
    prompt = (
        "Eres traductor de hebreo biblico. Cada linea trae una clave Strong y la "
        "DEFINICION completa en ingles de una palabra hebrea. Ignora la palabra "
        "'properly' del inicio y dame el SIGNIFICADO REAL en espanol, corto "
        "(1 a 3 palabras), para una traduccion interlineal del Tanaj. "
        "Devuelve SOLO un JSON valido {clave: traduccion}, sin backticks.\n\n"
        + "\n".join(lineas)
    )
    cuerpo = {"model": MODEL, "temperature": 0.1,
              "max_tokens": 8000, "reasoning_effort": "low",
              "messages": [{"role": "user", "content": prompt}]}
    data = json.dumps(cuerpo).encode("utf-8")
    req = urllib.request.Request(CEREBRAS_URL, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Authorization", f"Bearer {CEREBRAS_KEY}")
    req.add_header(
        "User-Agent",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    )
    req.add_header("Accept", "application/json")
    with urllib.request.urlopen(req, timeout=90) as r:
        t = json.load(r)["choices"][0]["message"]["content"].strip()
    t = t.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    return json.loads(t)


def main():
    d = cargar()
    objetivo = [k for k, v in d.items()
                if (v.get("translation_es") or "").strip().lower() in MALAS]
    print(f"Entradas a corregir: {len(objetivo)}")
    hechos = 0
    for i in range(0, len(objetivo), LOTE):
        claves = objetivo[i:i + LOTE]
        entradas = [(k, d[k]) for k in claves]
        try:
            corr = pedir(entradas)
        except Exception as e:
            print(f"  ! lote {i}: {e}, reintento en 10s"); time.sleep(10)
            try:
                corr = pedir(entradas)
            except Exception as e2:
                print(f"  !! se salta: {e2}"); continue
        for k in claves:
            if k in corr and str(corr[k]).strip():
                d[k]["translation_es"] = str(corr[k]).strip()
        hechos += 1
        if hechos % 3 == 0:
            guardar(d); print(f"  {i+len(claves)}/{len(objetivo)} -> guardado")
        time.sleep(PAUSA)
    guardar(d)
    print("Listo. 'correctamente' corregido.")


if __name__ == "__main__":
    main()
