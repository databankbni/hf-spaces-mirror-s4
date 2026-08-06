# -*- coding: utf-8 -*-
"""
pretraducir_cascada.py — Encaje gramatical de TODO el Tanaj, MULTI-PROVEEDOR.

Rota entre varios proveedores (NVIDIA NIM, Cerebras, Groq y/o un servidor
local), cada uno a su ritmo (RPM). Reusa las capas y la caché de
pretraducir.py. Guarda en Supabase como modo="ia". RESUMIBLE: salta lo ya
guardado; si un lote falla, lo deja pendiente (NUNCA guarda el literal como
si fuera 'ia').

Uso (Termux), desde la carpeta que contiene libros/:
    export SUPABASE_URL="https://xxxx.supabase.co"
    export SUPABASE_KEY="tu-service-role-key"
    # pon los que tengas (uno basta, pero con varios trabajan en paralelo
    # desde ia_encuadrado.py):
    export NVIDIA_KEYS="nvapi-xxxx"                 # ~40 RPM, tope de créditos
    export CEREBRAS_KEYS="csk-a,csk-b,csk-c"        # ~5 RPM/cuenta, 1M tok/día
    export GROQ_KEYS="gsk-xxxx"                     # ~28 RPM tier gratis
    export LOCAL_ON=1                               # usa un modelo local (Ollama, etc.)
    python pretraducir_cascada.py            # todos los libros
    python pretraducir_cascada.py Genesis    # solo uno

Variables opcionales:
    NVIDIA_MODEL, GROQ_MODEL, LOCAL_URL, LOCAL_MODEL (ver arriba)
    NVIDIA_RPM, CEREBRAS_RPM, GROQ_RPM, LOCAL_RPM     (ajustar ritmo por proveedor)
    TAMANO_LOTE    (por defecto 12; súbelo para gastar menos peticiones)
"""
import os, sys, re, glob, json, time, threading
import urllib.request
import urllib.error

from pretraducir import (
    naturalizar_es, pulir_cojas,
    cache_leer_capitulo, cache_guardar,
    SUPABASE_URL, SUPABASE_KEY,
)

CARPETA = os.environ.get("CARPETA", "libros")
INCLUIR_HEBREO = False
TAMANO_LOTE = int(os.environ.get("TAMANO_LOTE", "12"))
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

NVIDIA_URL = "https://integrate.api.nvidia.com/v1/chat/completions"
NVIDIA_MODEL = os.environ.get("NVIDIA_MODEL", "meta/llama-3.3-70b-instruct")
CEREBRAS_URL = "https://api.cerebras.ai/v1/chat/completions"
CEREBRAS_MODEL = "gpt-oss-120b"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")

# "Local": el mismo modelo GGUF pequeño que ya usa app.py para el repaso
# gramatical (llama_cpp, corre DENTRO del propio contenedor del Space, sin
# API, sin URL, sin límite diario). No es un servidor externo tipo Ollama:
# se carga en memoria del proceso y se comparte entre lotes.
LOCAL_LLM_REPO = os.environ.get("LOCAL_LLM_REPO", "bartowski/Llama-3.2-3B-Instruct-GGUF")
LOCAL_LLM_FILE = os.environ.get("LOCAL_LLM_FILE", "Llama-3.2-3B-Instruct-Q4_K_M.gguf")

_modelo_local = None
_lock_modelo_local = threading.Lock()


def _obtener_modelo_local():
    """Carga el modelo GGUF local una sola vez (se descarga de HF la primera
    vez que hace falta). Si falla (falta llama_cpp, sin espacio, etc.),
    devuelve False sin romper el resto del proceso."""
    global _modelo_local
    if _modelo_local is not None:
        return _modelo_local
    with _lock_modelo_local:
        if _modelo_local is not None:
            return _modelo_local
        try:
            from llama_cpp import Llama
            from huggingface_hub import hf_hub_download
            ruta_modelo = hf_hub_download(repo_id=LOCAL_LLM_REPO, filename=LOCAL_LLM_FILE)
            _modelo_local = Llama(
                model_path=ruta_modelo,
                n_ctx=4096,
                n_threads=max(2, os.cpu_count() or 2),
                verbose=False,
            )
            print(f"   local: modelo {LOCAL_LLM_REPO}/{LOCAL_LLM_FILE} cargado.")
        except Exception as e:
            print(f"   local: no se pudo cargar el modelo local ({e})")
            _modelo_local = False
    return _modelo_local

SISTEMA = (
    "Eres un ENCAJADOR gramatical de castellano, NO un traductor ni intérprete. "
    "Recibes las palabras literales de un versículo, en bruto. Tu ÚNICA tarea: darles "
    "el contexto gramatical mínimo (orden, conjugar los verbos que ya están, añadir solo "
    "artículos, preposiciones y concordancias que la gramática exige). PROHIBIDO interpretar, "
    "parafrasear, añadir o quitar ideas, meter sinónimos o teología. Si una palabra no está, "
    "no la inventas. Ante la duda, cambia MENOS. Salida: solo las frases, una por línea, "
    "empezando por '[N] frase'. Mismo número de versículos."
)


def _split(v):
    return [x.strip() for x in (v or "").split(",") if x.strip()]


def _claves_numeradas(prefijo, tope=10):
    """Recoge PREFIJO (sin número) + PREFIJO_1, PREFIJO_2... PREFIJO_{tope}.
    Para quien prefiere un Secret por key en el panel de Hugging Face en vez
    de meter varias separadas por comas en un único Secret (ambos estilos
    funcionan y se pueden combinar sin problema)."""
    claves = []
    bare = os.environ.get(prefijo)
    if bare:
        claves.append(bare.strip())
    for n in range(1, tope + 1):
        v = os.environ.get(f"{prefijo}_{n}")
        if v:
            claves.append(v.strip())
    return claves


def _todas_las_claves(*prefijos_comas_o_numerados):
    """Junta claves vengan del estilo que vengan (lista con comas o Secrets
    numerados 1,2,3...) sin duplicar."""
    vistas = []
    for grupo in prefijos_comas_o_numerados:
        for k in grupo:
            if k not in vistas:
                vistas.append(k)
    return vistas


def _cargar_proveedores():
    """Lista de proveedores. Cada uno: nombre, url, model, key, rpm.
    Todos los que tengan credenciales/URL configuradas se cargan y luego
    trabajan EN PARALELO (un hilo dedicado por proveedor), no en cadena."""
    provs = []
    claves_nvidia = _todas_las_claves(
        _split(os.environ.get("NVIDIA_KEYS") or os.environ.get("NVIDIA_API_KEY")),
        _claves_numeradas("NVIDIA_KEY"),
    )
    for k in claves_nvidia:
        provs.append({"nombre": "nvidia", "url": NVIDIA_URL, "model": NVIDIA_MODEL,
                      "key": k, "rpm": int(os.environ.get("NVIDIA_RPM", "39"))})

    claves_cerebras = _todas_las_claves(
        _split(os.environ.get("CEREBRAS_KEYS") or os.environ.get("CEREBRAS_API_KEY")),
        _claves_numeradas("CEREBRAS_API_KEY"),   # mismo estilo que ya usa app.py
        _claves_numeradas("CEREBRAS_KEY"),
    )
    for k in claves_cerebras:
        provs.append({"nombre": "cerebras", "url": CEREBRAS_URL, "model": CEREBRAS_MODEL,
                      "key": k, "rpm": int(os.environ.get("CEREBRAS_RPM", "5"))})

    claves_groq = _todas_las_claves(
        _split(os.environ.get("GROQ_KEYS") or os.environ.get("GROQ_API_KEY")),
        _claves_numeradas("GROQ_KEY"),   # tal cual el "GROQ_KEY_2" que ya creaste
        _claves_numeradas("GROQ_API_KEY"),
    )
    for k in claves_groq:
        provs.append({"nombre": "groq", "url": GROQ_URL, "model": GROQ_MODEL,
                      "key": k, "rpm": int(os.environ.get("GROQ_RPM", "28"))})
    # El proveedor local no es HTTP: corre en proceso con llama_cpp (ver
    # _obtener_modelo_local). Se activa con LOCAL_ON=1. RPM bajo por defecto
    # porque es inferencia por CPU compartida, no una API externa.
    if os.environ.get("LOCAL_ON") == "1":
        provs.append({"nombre": "local", "tipo": "local_cpu", "model": LOCAL_LLM_FILE,
                      "url": "", "key": "", "rpm": int(os.environ.get("LOCAL_RPM", "6"))})
    return provs




class Cascada:
    """Rota entre proveedores respetando el RPM de cada uno. Aparca (429) o
    descarta (401/403) el que haga falta."""
    def __init__(self, provs, log_fn=None):
        self.provs = provs
        self.libre_en = [0.0] * len(provs)
        self.muertos = set()
        self.i = 0
        # log_fn: función opcional para que las muertes/penalizaciones también
        # aparezcan en el panel web (estado_html), no solo en la consola del
        # Space (que casi nadie mira). Si no se pasa, se comporta como antes.
        self.log_fn = log_fn or (lambda m: None)

    def vivos(self):
        return [k for k in range(len(self.provs)) if k not in self.muertos]

    def siguiente(self):
        while True:
            vivos = self.vivos()
            if not vivos:
                return None
            ahora = time.time()
            for off in range(len(self.provs)):
                idx = (self.i + off) % len(self.provs)
                if idx in self.muertos:
                    continue
                if self.libre_en[idx] <= ahora:
                    self.i = (idx + 1) % len(self.provs)
                    return idx
            espera = max(0.5, min(self.libre_en[k] for k in vivos) - ahora)
            if espera > 5:
                print(f"   (esperando {int(espera)}s a que se libere algún proveedor…)")
                self.log_fn(f"⏳ Esperando {int(espera)}s a que se libere algún proveedor.")
            time.sleep(espera)

    def ritmo(self, idx):
        """Marca el respiro normal según el RPM del proveedor (sin avisar)."""
        rpm = max(1, self.provs[idx].get("rpm", 10))
        self.libre_en[idx] = time.time() + 60.0 / rpm

    def penalizar(self, idx, segundos, motivo=""):
        self.libre_en[idx] = time.time() + segundos
        msg = (f"   {self.provs[idx]['nombre']} #{idx + 1} aparcado {int(segundos)}s"
               f"{(' — ' + motivo) if motivo else ''}")
        print(msg)
        if segundos >= 300:  # solo lo "gordo" (tope diario, etc.) para no saturar el panel
            self.log_fn(f"⏸️ {msg.strip()}")

    def matar(self, idx, motivo=""):
        self.muertos.add(idx)
        msg = (f"   {self.provs[idx]['nombre']} #{idx + 1} DESCARTADO"
               f"{(' — ' + motivo) if motivo else ''}")
        print(msg)
        self.log_fn(f"❌ {msg.strip()}")
        if not self.vivos():
            self.log_fn("🔴 TODOS los proveedores murieron. El motor va a colgarse si no se corta a tiempo.")


def _segundos_de_espera(texto):
    m = re.search(r"try again in ([\d.]+)s", texto or "")
    if m:
        try:
            return float(m.group(1)) + 1.0
        except ValueError:
            pass
    return None


def _cuerpo(prov, lineas):
    payload = {
        "model": prov["model"], "temperature": 0.1,
        "max_tokens": min(6000, max(800, len(lineas) * 160)),
        "messages": [
            {"role": "system", "content": SISTEMA},
            {"role": "user", "content": "Encaja gramaticalmente, sin interpretar:\n\n" + "\n".join(lineas)},
        ],
    }
    if "gpt-oss" in prov["model"]:      # solo gpt-oss usa esto
        payload["reasoning_effort"] = "low"
    return json.dumps(payload).encode("utf-8")


def _intentar_local_cpu(pares, casc, idx):
    """Como _intentar_un_proveedor, pero corriendo el modelo GGUF DENTRO del
    propio proceso (llama_cpp), sin HTTP. Las inferencias se serializan entre
    sí (una a la vez, CPU compartida) pero este hilo corre en paralelo con
    las llamadas HTTP de los demás proveedores."""
    if INCLUIR_HEBREO:
        lineas = [f"[{n}] {es}   (hebreo de referencia: {he})" for (n, he, es) in pares]
    else:
        lineas = [f"[{n}] {es}" for (n, he, es) in pares]

    modelo = _obtener_modelo_local()
    if not modelo:
        casc.matar(idx, "no se pudo cargar el modelo local (llama_cpp / huggingface_hub / GGUF)")
        return {}

    try:
        with _lock_modelo_local:  # una sola inferencia local a la vez (CPU compartida)
            respuesta = modelo.create_chat_completion(
                messages=[
                    {"role": "system", "content": SISTEMA},
                    {"role": "user", "content": "Encaja gramaticalmente, sin interpretar:\n\n" + "\n".join(lineas)},
                ],
                temperature=0.1,
                max_tokens=min(3000, max(600, len(lineas) * 140)),
            )
        salida = (respuesta.get("choices") or [{}])[0].get("message", {}).get("content", "").strip()
    except Exception as e:
        print(f"   local: error de inferencia ({e}); lote pendiente.")
        casc.ritmo(idx)
        return {}

    if not salida:
        casc.ritmo(idx)
        return {}
    res = {}
    for linea in salida.splitlines():
        m = re.match(r"\s*\[?(\d+)\]?[\.\)\|:\-]?\s*(.+)$", linea.strip())
        if m:
            res[int(m.group(1))] = m.group(2).strip()
    casc.ritmo(idx)
    pedidos = {n for (n, he, es) in pares}
    return {n: v for n, v in res.items() if n in pedidos}


def _intentar_un_proveedor(prov, pares, casc, idx):
    """Un solo intento contra el proveedor prov (índice idx en casc). Devuelve
    {n: es_encajado} con lo que se pudo encajar (puede ser parcial o vacío).
    Actualiza el estado de casc (ritmo/penalizar/matar) según la respuesta,
    pero NO rota a otro proveedor — eso lo decide quien la llama."""
    if INCLUIR_HEBREO:
        lineas = [f"[{n}] {es}   (hebreo de referencia: {he})" for (n, he, es) in pares]
    else:
        lineas = [f"[{n}] {es}" for (n, he, es) in pares]
    try:
        req = urllib.request.Request(prov["url"], data=_cuerpo(prov, lineas), method="POST")
        req.add_header("Content-Type", "application/json")
        req.add_header("Authorization", f"Bearer {prov['key']}")
        req.add_header("User-Agent", USER_AGENT)
        with urllib.request.urlopen(req, timeout=120) as r:
            d = json.load(r)
        msg = (d.get("choices") or [{}])[0].get("message", {}) or {}
        salida = (msg.get("content") or "").strip()
        if not salida:
            fin = (d.get("choices") or [{}])[0].get("finish_reason")
            print(f"   {prov['nombre']}: respuesta sin texto (finish={fin}); lote pendiente.")
            casc.ritmo(idx)
            return {}
        res = {}
        for linea in salida.splitlines():
            m = re.match(r"\s*\[?(\d+)\]?[\.\)\|:\-]?\s*(.+)$", linea.strip())
            if m:
                res[int(m.group(1))] = m.group(2).strip()
        casc.ritmo(idx)
        pedidos = {n for (n, he, es) in pares}
        return {n: v for n, v in res.items() if n in pedidos}
    except urllib.error.HTTPError as e:
        cuerpo_err = ""
        try:
            cuerpo_err = e.read().decode("utf-8", errors="replace")
        except Exception:
            pass
        low = cuerpo_err.lower()
        if e.code in (401, 403):
            casc.matar(idx, f"HTTP {e.code}: {cuerpo_err[:100]}")
            return {}
        if e.code == 402 or "credit" in low or "quota" in low:
            casc.matar(idx, "sin créditos (HTTP 402)")
            return {}
        if e.code == 429:
            espera = _segundos_de_espera(cuerpo_err)
            if espera is not None:
                casc.penalizar(idx, espera, "límite por minuto")
            elif any(p in low for p in ("day", "daily", "24 hour")):
                casc.penalizar(idx, 1800, "tope diario")
            else:
                casc.penalizar(idx, 60, "429 sin detalle")
            return {}
        print(f"   {prov['nombre']}: HTTP {e.code}: {cuerpo_err[:100]}; lote pendiente.")
        return {}
    except Exception as e:
        print(f"   {prov['nombre']}: error de red ({e}); lote pendiente.")
        return {}


def encajar_lote(pares, casc):
    """Devuelve {n: es_encajado} SOLO de los que se encajaron de verdad.
    Rota entre proveedores EN CADENA (uno detrás de otro) — la usa el script
    de terminal pretraducir_cascada.py. Para trabajo EN PARALELO real, ver
    ia_encuadrado.py, que usa _intentar_un_proveedor directamente con un
    hilo dedicado por proveedor."""
    if not pares:
        return {}
    for _ in range(len(casc.provs) * 2 + 2):
        idx = casc.siguiente()
        if idx is None:
            print("   No quedan proveedores válidos; lote pendiente.")
            return {}
        prov = casc.provs[idx]
        res = (_intentar_local_cpu(pares, casc, idx) if prov.get("tipo") == "local_cpu"
               else _intentar_un_proveedor(prov, pares, casc, idx))
        if res or idx not in casc.vivos():
            return res
        # {} sin morir/penalizar explícito raro; probamos el siguiente por si acaso
    return {}


def _probar(prov):
    if prov.get("tipo") == "local_cpu":
        if not _obtener_modelo_local():
            raise RuntimeError("no se pudo cargar el modelo local")
        return
    prueba = json.dumps({"model": prov["model"],
                         "messages": [{"role": "user", "content": "hola"}],
                         "max_tokens": 5}).encode("utf-8")
    req = urllib.request.Request(prov["url"], data=prueba, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Authorization", f"Bearer {prov['key']}")
    req.add_header("User-Agent", USER_AGENT)
    urllib.request.urlopen(req, timeout=30).read()


def main():
    filtro = sys.argv[1] if len(sys.argv) > 1 else None
    if not (SUPABASE_URL and SUPABASE_KEY):
        print("Faltan SUPABASE_URL / SUPABASE_KEY.")
        return
    provs = _cargar_proveedores()
    if not provs:
        print("No hay proveedores. Exporta NVIDIA_KEYS y/o CEREBRAS_KEYS.")
        return
    casc = Cascada(provs)

    print(f"Proveedores: {len(provs)} · lote={TAMANO_LOTE} · hebreo={INCLUIR_HEBREO}")
    print("Comprobando…")
    for idx, prov in enumerate(provs):
        try:
            _probar(prov)
            print(f"   {prov['nombre']} #{idx + 1} ({prov['model']}): OK — {prov['rpm']} RPM")
        except urllib.error.HTTPError as e:
            cuerpo = ""
            try:
                cuerpo = e.read().decode("utf-8", errors="replace")
            except Exception:
                pass
            if e.code in (401, 403):
                casc.matar(idx, f"HTTP {e.code}: {cuerpo[:100]}")
            else:
                print(f"   {prov['nombre']} #{idx + 1}: HTTP {e.code} (se intentará igual)")
        except Exception as e:
            print(f"   {prov['nombre']} #{idx + 1}: sin respuesta ({e})")
    if not casc.vivos():
        print("Ningún proveedor válido. Revisa las keys.")
        return

    rutas = sorted(glob.glob(os.path.join(CARPETA, "*.json")))
    total_nuevos = 0
    t0 = time.time()
    for ruta in rutas:
        with open(ruta, encoding="utf-8") as f:
            libro = json.load(f)
        lid = libro.get("id") or os.path.splitext(os.path.basename(ruta))[0]
        if filtro and filtro.lower() not in lid.lower():
            continue
        print(f"\n=== {lid} (ia, cascada) ===")
        for cap, versos in libro.get("capitulos", {}).items():
            ya = cache_leer_capitulo(lid, cap, "ia")
            pendientes = []
            for i, v in enumerate(versos):
                n = v.get("n", i + 1)
                if n in ya:
                    continue
                he = (v.get("he") or "").strip()
                es = pulir_cojas(naturalizar_es((v.get("es") or "").strip()))
                pendientes.append((n, he, es))
            if not pendientes:
                print(f"  cap {cap}: ya estaba completo.")
                continue
            nuevos = {}
            for i in range(0, len(pendientes), TAMANO_LOTE):
                nuevos.update(encajar_lote(pendientes[i:i + TAMANO_LOTE], casc))
            cache_guardar(lid, cap, "ia", nuevos)
            total_nuevos += len(nuevos)
            faltan = len(pendientes) - len(nuevos)
            extra = f" ({faltan} pendientes, relanza)" if faltan else ""
            print(f"  cap {cap}: +{len(nuevos)} encajados{extra}.")

    dt = int(time.time() - t0)
    print(f"\nListo. Nuevos encajados: {total_nuevos} · {dt // 60}m {dt % 60}s")


if __name__ == "__main__":
    main()

