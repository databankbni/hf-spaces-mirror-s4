# -*- coding: utf-8 -*-
"""
consultar_aprendi_http.py — Pieza 10: Motor de fluidez por Strong.

ANTES: preguntaba al aprendiz por PALABRAS SUELTAS (encuadrar.PALABRAS_HUECO),
sin ningún dato real detrás — el aprendiz podía inventar.

AHORA: trabaja por número STRONG. La cadena es:
  1) Pieza 9 (ensamblar.py) recorre TODO el Tanaj y saca los Strongs-hueco
     REALES (los que no tienen translation_es en tu diccionario). Cuenta por
     Strong, no por aparición — un Strong se cura una vez y arregla todos
     los versículos donde sale.
  2) Para cada Strong-hueco, se saca su ficha del experto en hebreo
     (hebreo.py + lexico_hebreo.json): hebreo, transliteración, raíz,
     definición en inglés. Esto es lo único que el aprendiz puede usar.
  3) Se manda en lotes (con espera entre lote y lote) al aprendiz (tu Space
     Fénix Aprendiz, por HTTP puro, igual que antes) con instrucción
     explícita de que NO invente y que use SOLO esa ficha.
  4) El aprendiz devuelve, por cada Strong, su palabra en español. Se
     guarda todo en un fichero de revisión (strongs_propuestos.json) y,
     si pides 'aplicar', se escribe directo en translation_es de tu
     diccionario — sin tocar nunca un Strong que ya tuviera traducción.

USO
---
    python consultar_aprendi_http.py            # solo propone, no toca nada
    python consultar_aprendi_http.py aplicar    # además escribe en el diccionario

Requiere en la misma carpeta: ensamblar.py, hebreo.py, lexico_hebreo.json,
y el diccionario que use ensamblar.py (ENS.DICCIONARIO / env DICCIONARIO).
"""
import os, sys, re, json, time

import ensamblar as ENS
import hebreo as HEB

SUB = os.environ.get("APRENDIZ_SUB", "cristobal299-fenix-aprendiz")  # subdominio .hf.space
BASE = f"https://{SUB}.hf.space/gradio_api"
API = os.environ.get("APRENDIZ_API", "fenix_chat_movil")   # endpoint móvil ya existente
VOZ = "Anciano Sabio (Hombre Místico)"
POR_LOTE = int(os.environ.get("STRONGS_POR_LOTE", "25"))
TIMEOUT = int(os.environ.get("APRENDIZ_TIMEOUT", "400"))   # ~200s/respuesta, con margen
ESPERA_ENTRE_LOTES = int(os.environ.get("ESPERA_ENTRE_LOTES", "3"))  # segundos de cortesía
SUFIJO_MAESTRO = "_(maestro:"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

REVISION_PATH = "strongs_propuestos.json"


def _headers():
    h = {"Content-Type": "application/json", "User-Agent": UA}
    tok = os.environ.get("HF_TOKEN")
    if tok:
        h["Authorization"] = f"Bearer {tok}"
    return h


def preguntar_http(prompt):
    """Protocolo Gradio: POST /call/<api> -> event_id; GET /call/<api>/<id> -> stream."""
    import urllib.request
    body = json.dumps({"data": [prompt, [], VOZ, "", ""]}).encode("utf-8")
    req = urllib.request.Request(f"{BASE}/call/{API}", data=body, method="POST")
    for k, v in _headers().items():
        req.add_header(k, v)
    with urllib.request.urlopen(req, timeout=60) as r:
        ev = json.load(r)
    event_id = ev.get("event_id") or ev.get("hash") or ev
    if isinstance(event_id, dict):
        event_id = event_id.get("event_id")

    req2 = urllib.request.Request(f"{BASE}/call/{API}/{event_id}", method="GET")
    for k, v in _headers().items():
        req2.add_header(k, v)
    datos_final = None
    with urllib.request.urlopen(req2, timeout=TIMEOUT) as r:
        for linea_b in r:
            linea = linea_b.decode("utf-8", errors="replace").strip()
            if linea.startswith("data:"):
                crudo = linea[5:].strip()
                if crudo and crudo != "null":
                    try:
                        datos_final = json.loads(crudo)
                    except Exception:
                        pass
    return datos_final


def texto_de(salida):
    """fenix_chat_movil devuelve [historial, texto, audio, historial_view], pero
    tu _ciclo_con_voz manda SIEMPRE "" en la posición 1 — la respuesta real
    vive en historial[-1]['content']. Por eso aquí solo se usa la posición 1
    si de verdad trae texto; si no, se cae al historial."""
    txt = ""
    try:
        if isinstance(salida, (list, tuple)) and len(salida) >= 2 and isinstance(salida[1], str) and salida[1].strip():
            txt = salida[1]
        elif isinstance(salida, (list, tuple)) and salida:
            chat = salida[0]
            ultimo = chat[-1]
            txt = ultimo[1] if isinstance(ultimo, (list, tuple)) else ultimo.get("content", "")
        else:
            txt = str(salida)
    except Exception:
        txt = str(salida)
    return (txt or "").split(SUFIJO_MAESTRO)[0]


# --------------------------------------------------------------------------
# Paso 1: Strongs-hueco REALES de todo el Tanaj (reusa la pieza 9 tal cual)
# --------------------------------------------------------------------------
def strongs_hueco_reales():
    """Recorre analizado/ con la lógica exacta de ensamblar.py (pieza 9) y
    devuelve [(strong, hebreo_muestra, veces_que_aparece), ...] ordenado por
    frecuencia. Un Strong = una sola entrada, aunque salga cientos de veces."""
    import glob
    from collections import Counter
    contador = Counter()
    muestra = {}
    for ruta in sorted(glob.glob(os.path.join(ENS.CARPETA, "*.json"))):
        with open(ruta, encoding="utf-8") as f:
            libro = json.load(f)
        for cap, versos in libro.get("capitulos", {}).items():
            for verso in versos:
                _, huecos = ENS.montar_verso(verso)
                for heb, s in huecos:
                    contador[s] += 1
                    muestra.setdefault(s, heb)
    return [(s, muestra[s], veces) for s, veces in contador.most_common()]


# --------------------------------------------------------------------------
# Paso 2: ficha del experto en hebreo para cebar al aprendiz (no inventa)
# --------------------------------------------------------------------------
def datos_expertos(strong):
    """Devuelve dict con lo que YA sabe hebreo.py de este Strong (lema,
    transliteración, raíz, definición inglesa), o None si el experto tampoco
    lo tiene fichado (hueco de verdad, el aprendiz debe decir 'no consta')."""
    HEB._cargar_lexico()
    entrada = (HEB._IDX_STRONG or {}).get(f"H{strong}")
    if not entrada:
        return None
    return {
        "hebreo":   HEB._campo(entrada, "hebreo"),
        "translit": HEB._campo(entrada, "translit"),
        "raiz":     HEB._campo(entrada, "raiz"),
        "gloss_en": HEB._campo(entrada, "gloss_en"),
    }


def _linea_ficha(strong, heb_muestra):
    d = datos_expertos(strong)
    if not d:
        return f"H{strong} | hebreo: {heb_muestra or '(sin dato)'} | (sin ficha del experto)"
    partes = [f"H{strong}", f"hebreo: {d['hebreo'] or heb_muestra}"]
    if d["translit"]:
        partes.append(f"translit: {d['translit']}")
    if d["raiz"]:
        partes.append(f"raíz: {d['raiz']}")
    if d["gloss_en"]:
        partes.append(f"inglés: {d['gloss_en']}")
    return " | ".join(partes)


# --------------------------------------------------------------------------
# Paso 3: preguntar al aprendiz, en lotes, con espera entre lotes
# --------------------------------------------------------------------------
def parsear(texto, strongs_lote):
    """'H430 => Dios' -> {'430': 'Dios'}. Solo acepta Strongs que iban en el lote."""
    res = {}
    validos = {str(s) for s in strongs_lote}
    for linea in texto.splitlines():
        m = re.match(r"\s*[Hh]?0*(\d{1,5})\s*(?:=>|=|:|-)\s*(.+)$", linea.strip())
        if m:
            s = m.group(1)
            equi = m.group(2).strip().strip(".")
            if s in validos and equi and equi.lower() != "no consta":
                res[s] = equi
    return res


def main():
    aplicar = "aplicar" in sys.argv[1:]
    huecos = strongs_hueco_reales()
    if not huecos:
        print("¡El diccionario ya cubre TODO el Tanaj! No hay Strongs-hueco que preguntar.")
        return

    print(f"{len(huecos)} Strongs-hueco reales en todo el Tanaj. "
          f"Lotes de {POR_LOTE}, espera de {ESPERA_ENTRE_LOTES}s entre lotes.")
    print(f"Aprendiz: {BASE}/call/{API}")

    propuestas = {}       # strong -> traduccion_es propuesta
    fichas = {}            # strong -> ficha completa (para el fichero de revisión)
    lista_strongs = [s for s, _, _ in huecos]

    for i in range(0, len(lista_strongs), POR_LOTE):
        lote = lista_strongs[i:i + POR_LOTE]
        fichas_lote = []
        for s in lote:
            heb_muestra = next(h for ss, h, _ in huecos if ss == s)
            fichas[s] = datos_expertos(s) or {"hebreo": heb_muestra}
            fichas_lote.append(_linea_ficha(s, heb_muestra))

        prompt = (
            "Actúa como lexicógrafo del hebreo bíblico del Tanaj. Te doy fichas YA "
            "VERIFICADAS de un diccionario Strong (número, hebreo, transliteración, "
            "raíz, definición en inglés cuando exista). Tu ÚNICA tarea es dar el mejor "
            "equivalente castellano de cada una, fiel al sentido del Tanaj (una palabra "
            "o expresión muy corta). PROHIBIDO inventar significados que no estén "
            "respaldados por la ficha. Si una ficha dice 'sin ficha del experto', "
            "responde exactamente 'no consta' para ese número. Formato EXACTO, una "
            "línea por Strong:\nH#### => equivalente\n\nFichas:\n" + "\n".join(fichas_lote)
        )
        print(f"  Preguntando {i + 1}-{i + len(lote)} de {len(lista_strongs)}…", flush=True)
        t0 = time.time()
        try:
            salida = preguntar_http(prompt)
            propuestas.update(parsear(texto_de(salida), lote))
        except Exception as e:
            print(f"   Falló este lote ({e}); se salta.")
            continue
        print(f"   respondido en {int(time.time() - t0)}s. Acumuladas: {len(propuestas)}")

        if i + POR_LOTE < len(lista_strongs):
            time.sleep(ESPERA_ENTRE_LOTES)

    if not propuestas:
        print("Sin equivalentes utilizables. ¿Está el endpoint fenix_chat_movil bien puesto?")
        return

    # Fichero de revisión: SIEMPRE se escribe, aplique o no, para que puedas
    # verificar antes o después lo que propuso el aprendiz.
    revision = {
        s: {**fichas.get(s, {}), "propuesta": propuestas[s]}
        for s in propuestas
    }
    with open(REVISION_PATH, "w", encoding="utf-8") as f:
        json.dump(revision, f, ensure_ascii=False, indent=2)
    print(f"\n{len(propuestas)} Strongs propuestos guardados en {REVISION_PATH} — REVÍSALOS.")

    if aplicar:
        print(f"\nAplicando al diccionario ({ENS.DICCIONARIO})…")
        with open(ENS.DICCIONARIO, encoding="utf-8") as f:
            dic = json.load(f)
        escritos = 0
        for s, equi in propuestas.items():
            clave = f"H{s}"
            entrada = dic.get(clave)
            if entrada is None:
                dic[clave] = {"translation_es": equi}
                escritos += 1
            elif not (entrada.get("translation_es") or "").strip():
                # blindaje: solo se escribe si seguía siendo un hueco de verdad;
                # nunca se pisa una traducción ya curada por ti.
                entrada["translation_es"] = equi
                escritos += 1
        with open(ENS.DICCIONARIO, "w", encoding="utf-8") as f:
            json.dump(dic, f, ensure_ascii=False, indent=1)
        print(f"{escritos} Strongs escritos en {ENS.DICCIONARIO}.")
        print("Vuelve a correr 'python ensamblar.py huecos' para confirmar que bajaron.")
    else:
        print(f"(Revisa {REVISION_PATH}; relanza con 'aplicar' para escribirlo en "
              f"{ENS.DICCIONARIO}, o edítalo a mano primero si algo no te convence.)")


if __name__ == "__main__":
    main()
