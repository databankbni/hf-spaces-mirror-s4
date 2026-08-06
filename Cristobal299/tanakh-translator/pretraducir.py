# -*- coding: utf-8 -*-
"""
pretraducir.py — Traduce TODOS los libros de libros/ una sola vez y guarda
cada versículo en Supabase, para que el Space no tenga que traducir otra vez.

Es RESUMIBLE: si lo cortas y lo relanzas, salta lo que ya está en Supabase.

Uso (en Termux):
    export SUPABASE_URL="https://xxxx.supabase.co"
    export SUPABASE_KEY="tu-service-role-key"
    export CEREBRAS_API_KEY="tu-key"        # solo si usas modo ia
    python pretraducir.py                    # modo sin_ia (rápido, sin tokens)
    python pretraducir.py ia                 # modo ia (encaje con Cerebras)
    python pretraducir.py ia Daniel          # solo un libro

NOTA: las tablas REEMPLAZOS_ES / REPARACIONES están duplicadas aquí a propósito
para no depender de Gradio. Si las editas en app.py, cópialas también aquí
(o pídeme que saque un núcleo compartido y ya no hay que duplicar).
"""
import os, sys, re, glob, json, time
import urllib.request, urllib.parse

CARPETA = os.environ.get("CARPETA", "libros")
SUPABASE_URL = (os.environ.get("SUPABASE_URL") or "").rstrip("/")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")
SUPABASE_TABLA = "traducciones"
CEREBRAS_URL = "https://api.cerebras.ai/v1/chat/completions"
CEREBRAS_KEY = os.environ.get("CEREBRAS_API_KEY")
MODELO = "gpt-oss-120b"

TAMANO_LOTE = 6          # versículos por llamada a Cerebras
PAUSA_ENTRE_LOTES = 13   # segundos; free tier ~5 req/min -> ~1 cada 12-13s

# ---- CAPA 1 y 2 (deben coincidir con app.py) --------------------------------
REEMPLAZOS_ES = {
    "ir o venir": "vino", "y decir": "y dijo", "y dar": "y dio",
    "y llamar": "y llamó", "y bendecir": "y bendijo",
    "para regla": "del reinado", "en año": "en el año",
}
REPARACIONES = {"kasdita": "caldea", "kasditas": "caldeos"}
COLAPSAR_GLOSAS_OR = True
COLAPSAR_DUPLICADOS = True
_CONTRACCIONES = [(r"\bde\s+el\b", "del"), (r"\bDe\s+el\b", "Del"),
                  (r"\ba\s+el\b", "al"), (r"\bA\s+el\b", "Al")]


def _cap_inicial(s):
    for i, ch in enumerate(s):
        if ch.isalpha():
            return s[:i] + ch.upper() + s[i + 1:]
    return s


def naturalizar_es(texto):
    if not texto:
        return ""
    t = texto.strip()
    for lit in sorted(REEMPLAZOS_ES, key=len, reverse=True):
        t = re.sub(r"\b" + re.escape(lit) + r"\b", REEMPLAZOS_ES[lit], t, flags=re.IGNORECASE)
    if COLAPSAR_GLOSAS_OR:
        t = re.sub(r"\b([a-záéíóúñ]+)\s+o\s+([a-záéíóúñ]+)\b", lambda m: m.group(1), t)
    for patron, rep in _CONTRACCIONES:
        t = re.sub(patron, rep, t)
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"\s+([,.;:])", r"\1", t)
    if t and t[-1] not in ".!?":
        t += "."
    return _cap_inicial(t)


def pulir_cojas(texto):
    if not texto:
        return ""
    t = texto
    for coja in sorted(REPARACIONES, key=len, reverse=True):
        bueno = REPARACIONES[coja]

        def _mismo_caso(m, _b=bueno):
            h = m.group(0)
            if h.isupper():
                return _b.upper()
            if h[:1].isupper():
                return _b[:1].upper() + _b[1:]
            return _b
        t = re.sub(r"\b" + re.escape(coja) + r"\b", _mismo_caso, t, flags=re.IGNORECASE)
    if COLAPSAR_DUPLICADOS:
        ant = None
        while ant != t:
            ant = t
            t = re.sub(r"\b(\w+)(\s+\1\b)+", r"\1", t, flags=re.IGNORECASE)
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"\s+([,.;:])", r"\1", t)
    return t


# ---- CEREBRAS (encaje gramatical, sin interpretar) --------------------------
def encajar_lote_cerebras(pares):
    """pares: [(n, he, es_pulido)]. Devuelve {n: es_encajado}."""
    fallback = {n: (es or he) for (n, he, es) in pares}
    if not pares or not CEREBRAS_KEY:
        return fallback
    lineas = [f"[{n}] {es}   (hebreo de referencia: {he})" for (n, he, es) in pares]
    sistema = (
        "Eres un ENCAJADOR gramatical de castellano, NO un traductor ni intérprete. "
        "Recibes las palabras literales de un versículo, en bruto. Tu ÚNICA tarea: darles "
        "el contexto gramatical mínimo (orden, conjugar los verbos que ya están, añadir solo "
        "artículos, preposiciones y concordancias que la gramática exige). PROHIBIDO interpretar, "
        "parafrasear, añadir o quitar ideas, meter sinónimos o teología. Si una palabra no está, "
        "no la inventas. Ante la duda, cambia MENOS. Salida: solo las frases, una por línea, "
        "empezando por '[N] frase'. Mismo número de versículos."
    )
    cuerpo = {
        "model": MODELO, "temperature": 0.1,
        "max_tokens": min(2000, max(400, len(pares) * 90)),
        "messages": [
            {"role": "system", "content": sistema},
            {"role": "user", "content": "Encaja gramaticalmente, sin interpretar:\n\n" + "\n".join(lineas)},
        ],
    }
    try:
        data = json.dumps(cuerpo).encode("utf-8")
        req = urllib.request.Request(CEREBRAS_URL, data=data, method="POST")
        req.add_header("Content-Type", "application/json")
        req.add_header("Authorization", f"Bearer {CEREBRAS_KEY}")
        req.add_header("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36")
        with urllib.request.urlopen(req, timeout=120) as r:
            d = json.load(r)
        salida = (d["choices"][0]["message"]["content"] or "").strip()
    except Exception as e:
        print(f"   Cerebras falló ({e}); se guarda el literal pulido.")
        return fallback
    res = {}
    for linea in salida.splitlines():
        m = re.match(r"\s*\[?(\d+)\]?[\.\)\|:\-]?\s*(.+)$", linea.strip())
        if m:
            res[int(m.group(1))] = m.group(2).strip()
    return {n: res.get(n, fallback[n]) for (n, he, es) in pares}


# ---- SUPABASE ---------------------------------------------------------------
def cache_leer_capitulo(libro, cap, modo):
    if not (SUPABASE_URL and SUPABASE_KEY):
        return {}
    url = (f"{SUPABASE_URL}/rest/v1/{SUPABASE_TABLA}"
           f"?libro=eq.{urllib.parse.quote(str(libro))}&capitulo=eq.{int(cap)}"
           f"&modo=eq.{urllib.parse.quote(modo)}&select=verso,es")
    try:
        req = urllib.request.Request(url, method="GET")
        req.add_header("apikey", SUPABASE_KEY)
        req.add_header("Authorization", f"Bearer {SUPABASE_KEY}")
        with urllib.request.urlopen(req, timeout=20) as r:
            return {int(f["verso"]): f["es"] for f in json.load(r) if f.get("es")}
    except Exception as e:
        print(f"   Supabase leer falló: {e}")
        return {}


def cache_guardar(libro, cap, modo, mapa):
    if not (SUPABASE_URL and SUPABASE_KEY) or not mapa:
        return
    filas = [{"libro": str(libro), "capitulo": int(cap), "verso": int(n),
              "modo": modo, "es": es} for n, es in mapa.items() if es]
    url = f"{SUPABASE_URL}/rest/v1/{SUPABASE_TABLA}?on_conflict=libro,capitulo,verso,modo"
    try:
        req = urllib.request.Request(url, data=json.dumps(filas).encode("utf-8"), method="POST")
        req.add_header("apikey", SUPABASE_KEY)
        req.add_header("Authorization", f"Bearer {SUPABASE_KEY}")
        req.add_header("Content-Type", "application/json")
        req.add_header("Prefer", "resolution=merge-duplicates")
        urllib.request.urlopen(req, timeout=30).read()
    except Exception as e:
        print(f"   Supabase guardar falló: {e}")


# ---- BUCLE PRINCIPAL --------------------------------------------------------
def main():
    modo = sys.argv[1] if len(sys.argv) > 1 else "sin_ia"
    filtro = sys.argv[2] if len(sys.argv) > 2 else None
    if modo not in ("sin_ia", "ia"):
        print("Modo debe ser 'sin_ia' o 'ia'.")
        return
    if not (SUPABASE_URL and SUPABASE_KEY):
        print("Faltan SUPABASE_URL / SUPABASE_KEY. Exporta los Secrets primero.")
        return

    rutas = sorted(glob.glob(os.path.join(CARPETA, "*.json")))
    total_v = total_nuevos = 0
    t0 = time.time()

    for ruta in rutas:
        with open(ruta, encoding="utf-8") as f:
            libro = json.load(f)
        lid = libro.get("id") or os.path.splitext(os.path.basename(ruta))[0]
        if filtro and filtro.lower() not in lid.lower():
            continue
        print(f"\n=== {lid} ({modo}) ===")

        for cap, versos in libro.get("capitulos", {}).items():
            cacheados = cache_leer_capitulo(lid, cap, modo)
            pendientes = []
            for i, v in enumerate(versos):
                n = v.get("n", i + 1)
                total_v += 1
                if n in cacheados:
                    continue
                he = (v.get("he") or "").strip()
                es = (v.get("es") or "").strip()
                pendientes.append((n, he, es))

            if not pendientes:
                print(f"  cap {cap}: ya estaba completo.")
                continue

            nuevos = {}
            if modo == "sin_ia":
                nuevos = {n: pulir_cojas(naturalizar_es(es)) for (n, he, es) in pendientes}
            else:
                for i in range(0, len(pendientes), TAMANO_LOTE):
                    lote = [(n, he, pulir_cojas(naturalizar_es(es)))
                            for (n, he, es) in pendientes[i:i + TAMANO_LOTE]]
                    nuevos.update(encajar_lote_cerebras(lote))
                    time.sleep(PAUSA_ENTRE_LOTES)  # respeta el rate limit

            cache_guardar(lid, cap, modo, nuevos)
            total_nuevos += len(nuevos)
            print(f"  cap {cap}: +{len(nuevos)} versículos guardados.")

    dt = int(time.time() - t0)
    print(f"\nListo. Versículos vistos: {total_v} · nuevos guardados: {total_nuevos} · {dt//60}m {dt%60}s")


if __name__ == "__main__":
    main()

