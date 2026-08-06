# -*- coding: utf-8 -*-
"""
ia_encuadrado.py — Motor de encaje gramatical con IA EN PARALELO: NVIDIA,
Cerebras, Groq y un modelo local trabajan al mismo tiempo, cada uno con su
propio hilo y su propio ritmo (RPM), tomando lotes de una cola compartida.
Pensado para lanzarse DESDE la Centralita (app.py) con un botón.

Reusa tal cual tu caché de Supabase de pretraducir.py y los proveedores de
pretraducir_cascada.py. Graba en modo="encuadrado" (no toca 'ia' ni 'sin_ia').

CÓMO TRABAJAN JUNTOS: un hilo "productor" recorre los 39 libros y va troceando
cada capítulo en lotes de TAMANO_LOTE versículos, metiéndolos en una cola. Por
cada proveedor vivo (nvidia/cerebras/groq/local) hay un hilo "consumidor" que
saca lotes de esa cola y los procesa a SU propio ritmo — no se esperan entre
sí. Si un lote falla con un proveedor (rate limit, error, etc.) y aún quedan
proveedores vivos, el lote vuelve a la cola para que lo recoja otro. Así los
4 avanzan en paralelo en vez de turnarse uno a uno.

FUENTE DE LOS VERSÍCULOS: lee la propia tabla 'traducciones' de Supabase,
modo='sin_ia' (igual que hace la "Escritura de la Restauración" del app.py).

Resumible: si lo detienes o se corta el Space, al reiniciar salta lo que ya
está guardado en modo="encuadrado". La propia app hace polling de
estado_html() para pintar el progreso.

Requiere en los Secrets del Space (los mismos que ya usas para el resto del
pipeline), con al menos UNO de los proveedores configurado — cuantos más
tengas, más rápido va porque trabajan en paralelo:
    SUPABASE_URL, SUPABASE_KEY
    NVIDIA_KEYS (o NVIDIA_API_KEY)
    CEREBRAS_KEYS (o CEREBRAS_API_KEY)
    GROQ_KEYS (o GROQ_API_KEY)
    LOCAL_ON=1  (usa el modelo GGUF local, en proceso — mismo modelo que ya
                 usa app.py para el repaso gramatical; se descarga solo)
"""

import os
import re
import json
import time
import queue
import threading
import urllib.error
import urllib.parse
import urllib.request

from pretraducir import (
    cache_leer_capitulo, cache_guardar,
    SUPABASE_URL, SUPABASE_KEY, SUPABASE_TABLA,
)
from pretraducir_cascada import Cascada, _cargar_proveedores, _intentar_un_proveedor, _intentar_local_cpu

MODO = "encuadrado"
MODO_FUENTE = "ensamblado"
TAMANO_LOTE = int(os.environ.get("TAMANO_LOTE_ENCUADRADO", "12"))
TAMANO_PAGINA = 1000
TAMANO_COLA = int(os.environ.get("TAMANO_COLA_ENCUADRADO", "300"))
MAX_REINTENTOS_LOTE = 6  # veces que un mismo lote puede rebotar entre proveedores antes de rendirse

# (Sin blindaje de nombres: el texto fluye tal como sale, sin forzar ningún Nombre.)


# Los 39 libros del Tanaj en orden canónico (duplicado a propósito, igual que
# en pretraducir.py/app.py, para no depender de un import cruzado).
TANAKH_39_BOOKS = [
    "Genesis", "Exodus", "Leviticus", "Numbers", "Deuteronomy",
    "Joshua", "Judges", "Ruth", "I_Samuel", "II_Samuel",
    "I_Kings", "II_Kings", "I_Chronicles", "II_Chronicles",
    "Ezra", "Nehemiah", "Esther", "Job", "Psalms",
    "Proverbs", "Ecclesiastes", "Song_of_Songs", "Isaiah",
    "Jeremiah", "Lamentations", "Ezekiel", "Daniel",
    "Hosea", "Joel", "Amos", "Obadiah", "Jonah", "Micah",
    "Nahum", "Habakkuk", "Zephaniah", "Haggai", "Zechariah", "Malachi",
]

_lock = threading.Lock()
_hilo = None

PROGRESO = {
    "corriendo": False,
    "detener": False,
    "libro_actual": "",
    "capitulo_actual": "",
    "libros_hechos": 0,
    "libros_total": 0,
    "versos_nuevos": 0,
    "versos_vistos": 0,
    "por_proveedor": {},   # {"nvidia": 12, "cerebras": 4, ...} — versos encajados por cada uno
    "inicio": None,
    "fin": None,
    "error": "",
    "log": [],
}


def _log(msg):
    with _lock:
        PROGRESO["log"].append(msg)
        PROGRESO["log"] = PROGRESO["log"][-40:]  # solo las últimas 40 líneas


def _libros_disponibles():
    """Los 39 libros canónicos; el motor salta solo los que no tengan filas
    en modo='sin_ia' en Supabase."""
    return list(TANAKH_39_BOOKS)


def _leer_capitulos_sin_ia(libro):
    """Trae de Supabase, paginando, TODAS las filas modo='sin_ia' de un libro
    y las agrupa como {capitulo: [(verso, es), ...]}, ordenadas."""
    capitulos = {}
    if not (SUPABASE_URL and SUPABASE_KEY):
        return capitulos

    offset = 0
    while True:
        url = (
            f"{SUPABASE_URL}/rest/v1/{SUPABASE_TABLA}"
            f"?libro=eq.{urllib.parse.quote(str(libro))}"
            f"&modo=eq.{MODO_FUENTE}"
            f"&select=capitulo,verso,es"
            f"&order=capitulo.asc,verso.asc"
            f"&limit={TAMANO_PAGINA}&offset={offset}"
        )
        try:
            req = urllib.request.Request(url, method="GET")
            req.add_header("apikey", SUPABASE_KEY)
            req.add_header("Authorization", f"Bearer {SUPABASE_KEY}")
            with urllib.request.urlopen(req, timeout=30) as r:
                filas = json.load(r)
        except Exception as e:
            _log(f"   ⚠️ Supabase leer '{MODO_FUENTE}' falló para {libro}: {e}")
            break

        if not filas:
            break

        for f in filas:
            try:
                cap = int(f["capitulo"])
                verso = int(f["verso"])
            except (TypeError, ValueError):
                continue
            capitulos.setdefault(cap, []).append((verso, (f.get("es") or "").strip()))

        if len(filas) < TAMANO_PAGINA:
            break
        offset += TAMANO_PAGINA

    return capitulos


def _debe_parar():
    with _lock:
        return PROGRESO["detener"]


# ── Conteo REAL en Supabase (independiente de la sesión) ─────────────────
# El contador PROGRESO["versos_vistos"] se resetea cada vez que se lanza el
# motor (_motor lo pone a 0 al empezar), así que sirve para ver el avance
# de ESTA pasada, pero NO para saber cuánto hay guardado de verdad en total
# entre todas las sesiones que se han echado. Para eso hay que preguntarle
# a Supabase directamente cuántas filas existen ya en modo='encuadrado'.
_CACHE_TOTAL_REAL = {"valor": None, "cuando": 0.0}
_CACHE_TTL_SEG = 20  # no reconsultar Supabase más de una vez cada 20s


def _contar_filas_supabase(modo):
    """Cuenta, vía el header Content-Range de PostgREST (Prefer: count=exact),
    cuántas filas hay en la tabla con ese modo, en TODO Supabase, sin
    importar en qué sesión o libro se guardaron. Devuelve None si falla
    (y deja constancia del motivo real en el log, en vez de tragárselo)."""
    if not (SUPABASE_URL and SUPABASE_KEY):
        return None
    # 'capitulo' es una columna que sabemos que existe siempre (la usa
    # _leer_capitulos_sin_ia más arriba); pedir 'id' fallaba si esa columna
    # no existe en tu tabla, y el error quedaba oculto.
    url = (
        f"{SUPABASE_URL}/rest/v1/{SUPABASE_TABLA}"
        f"?modo=eq.{urllib.parse.quote(str(modo))}&select=capitulo"
    )
    try:
        req = urllib.request.Request(url, method="GET")
        req.add_header("apikey", SUPABASE_KEY)
        req.add_header("Authorization", f"Bearer {SUPABASE_KEY}")
        req.add_header("Range-Unit", "items")
        req.add_header("Range", "0-0")
        req.add_header("Prefer", "count=exact")
        with urllib.request.urlopen(req, timeout=20) as r:
            r.read()
            content_range = r.headers.get("Content-Range", "")
    except urllib.error.HTTPError as e:
        cuerpo = ""
        try:
            cuerpo = e.read().decode("utf-8", errors="replace")
        except Exception:
            pass
        _log(f"⚠️ conteo real ('{modo}') falló: HTTP {e.code}: {cuerpo[:150]}")
        return None
    except Exception as e:
        _log(f"⚠️ conteo real ('{modo}') falló: {e}")
        return None
    m = re.search(r"/(\d+)\s*$", content_range)
    if not m:
        _log(f"⚠️ conteo real ('{modo}'): Content-Range inesperado: '{content_range}'")
        return None
    return int(m.group(1))


def _total_real_encuadrado():
    """Total REAL guardado en 'encuadrado' entre TODAS las sesiones, con
    caché de _CACHE_TTL_SEG segundos para no saturar Supabase en cada
    refresco del panel (el usuario puede pulsar 'Consultar estado' seguido)."""
    ahora = time.time()
    if _CACHE_TOTAL_REAL["valor"] is not None and (ahora - _CACHE_TOTAL_REAL["cuando"]) < _CACHE_TTL_SEG:
        return _CACHE_TOTAL_REAL["valor"]
    total = _contar_filas_supabase(MODO)
    if total is not None:
        _CACHE_TOTAL_REAL["valor"] = total
        _CACHE_TOTAL_REAL["cuando"] = ahora
    return _CACHE_TOTAL_REAL["valor"]


# ── Hilo consumidor: uno por proveedor ───────────────────────────────────
def _consumidor(prov, idx, casc, cola, productor_listo):
    """Saca lotes de la cola y los procesa a SU propio ritmo, sin esperar a
    los demás proveedores. Si el lote no se completa y el proveedor sigue
    vivo, lo reintenta él mismo un poco más tarde reencolándolo."""
    while True:
        if _debe_parar():
            return
        if idx in casc.muertos:
            return

        # Respeta el ritmo (RPM) propio de este proveedor antes de pedir más trabajo.
        ahora = time.time()
        espera = casc.libre_en[idx] - ahora
        if espera > 0:
            time.sleep(min(espera, 1.0))
            continue

        try:
            lid, cap, lote, intentos = cola.get(timeout=1)
        except queue.Empty:
            if productor_listo.is_set() and cola.empty():
                return
            continue

        if _debe_parar():
            cola.task_done()
            return

        nuevos = (_intentar_local_cpu(lote, casc, idx) if prov.get("tipo") == "local_cpu"
                  else _intentar_un_proveedor(prov, lote, casc, idx))
        if nuevos:
            cache_guardar(lid, cap, MODO, nuevos)
            with _lock:
                PROGRESO["versos_nuevos"] += len(nuevos)
                PROGRESO["por_proveedor"][prov["nombre"]] = (
                    PROGRESO["por_proveedor"].get(prov["nombre"], 0) + len(nuevos)
                )
            faltan = len(lote) - len(nuevos)
            extra = f" ({faltan} pendientes)" if faltan else ""
            _log(f"  [{prov['nombre']}] {lid} cap {cap}: +{len(nuevos)}{extra}")
            if faltan:
                # Solo lo que faltó vuelve a la cola, para que lo recoja
                # cualquier proveedor vivo (incluido este mismo).
                restantes = {n for n, _he, _es in lote} - set(nuevos.keys())
                lote_restante = [p for p in lote if p[0] in restantes]
                if intentos + 1 <= MAX_REINTENTOS_LOTE and casc.vivos():
                    cola.put((lid, cap, lote_restante, intentos + 1))
                else:
                    _log(f"   ⚠️ {lid} cap {cap}: {len(lote_restante)} versos se rinden tras {intentos + 1} intentos.")
        else:
            # No se encajó nada: reencola si aún quedan proveedores vivos y
            # no se ha abusado ya demasiado de este lote.
            if intentos + 1 <= MAX_REINTENTOS_LOTE and casc.vivos():
                cola.put((lid, cap, lote, intentos + 1))
            else:
                _log(f"   ⚠️ {lid} cap {cap}: lote de {len(lote)} versos se rinde tras {intentos + 1} intentos.")

        cola.task_done()


def _motor(libros_filtro):
    with _lock:
        PROGRESO.update({
            "corriendo": True, "detener": False, "error": "",
            "libros_hechos": 0, "versos_nuevos": 0, "versos_vistos": 0,
            "por_proveedor": {}, "inicio": time.time(), "fin": None, "log": [],
        })

    if not (SUPABASE_URL and SUPABASE_KEY):
        _log("❌ Faltan SUPABASE_URL / SUPABASE_KEY en los Secrets del Space.")
        with _lock:
            PROGRESO["corriendo"] = False
            PROGRESO["error"] = "Faltan credenciales de Supabase."
        return

    provs = _cargar_proveedores()
    if not provs:
        _log("❌ No hay proveedores IA. Añade NVIDIA_KEYS, CEREBRAS_KEYS, GROQ_KEYS y/o LOCAL_ON=1 en los Secrets.")
        with _lock:
            PROGRESO["corriendo"] = False
            PROGRESO["error"] = "Faltan claves de proveedores."
        return

    casc = Cascada(provs, log_fn=_log)
    _log(f"Proveedores activos EN PARALELO ({len(provs)}): "
         + ", ".join(f"{p['nombre']}:{p['model']} ({p['rpm']} rpm)" for p in provs))

    # Cola compartida + un hilo consumidor por proveedor.
    cola = queue.Queue(maxsize=TAMANO_COLA)
    productor_listo = threading.Event()
    consumidores = []
    for idx, prov in enumerate(provs):
        t = threading.Thread(target=_consumidor, args=(prov, idx, casc, cola, productor_listo), daemon=True)
        t.start()
        consumidores.append(t)

    libros = _libros_disponibles()
    if libros_filtro:
        filtro_set = set(libros_filtro)
        libros = [lid for lid in libros if lid in filtro_set]

    with _lock:
        PROGRESO["libros_total"] = len(libros)

    # ── Hilo productor (el propio hilo de _motor): trocea y encola ───────
    for lid in libros:
        if _debe_parar():
            break

        with _lock:
            PROGRESO["libro_actual"] = lid
        _log(f"=== {lid} (encuadrado, fuente: Supabase '{MODO_FUENTE}') ===")

        capitulos = _leer_capitulos_sin_ia(lid)
        if not capitulos:
            _log(f"  (sin filas '{MODO_FUENTE}' en Supabase para {lid}; se salta)")
            with _lock:
                PROGRESO["libros_hechos"] += 1
            continue

        for cap, versos in sorted(capitulos.items()):
            if _debe_parar():
                break

            with _lock:
                PROGRESO["capitulo_actual"] = str(cap)

            # FORZAR=1 -> reprocesa aunque ya esté guardado en 'encuadrado'.
            ya = {} if os.environ.get("FORZAR") == "1" else cache_leer_capitulo(lid, cap, MODO)

            pendientes = []
            for n, es in versos:
                with _lock:
                    PROGRESO["versos_vistos"] += 1
                if n in ya:
                    continue
                # El texto en modo 'sin_ia' ya viene naturalizado y pulido
                # (lo hizo pretraducir.py al guardarlo); aquí no se reprocesa.
                he = ""
                if es:
                    pendientes.append((n, he, es))

            if not pendientes:
                continue

            for i in range(0, len(pendientes), TAMANO_LOTE):
                if _debe_parar():
                    break
                lote = pendientes[i:i + TAMANO_LOTE]
                # Antes: cola.put(...) bloqueaba PARA SIEMPRE si la cola se
                # llenaba y ya no quedaba ningún proveedor vivo para vaciarla
                # (los hilos consumidores se cierran solos si casc.vivos()
                # queda vacío). Eso es lo que hacía que el motor pareciera
                # "congelado" en un capítulo sin ningún error visible.
                # Ahora se reintenta con timeout y se corta con un error
                # claro si de verdad ya no queda nadie trabajando.
                metido = False
                while not metido and not _debe_parar():
                    if not casc.vivos():
                        _log("🔴 Ningún proveedor sigue vivo. Deteniendo el motor para no colgarse.")
                        with _lock:
                            PROGRESO["detener"] = True
                            PROGRESO["error"] = "Todos los proveedores IA murieron (revisa las API keys)."
                        break
                    try:
                        cola.put((lid, cap, lote, 0), timeout=2)
                        metido = True
                    except queue.Full:
                        continue

        with _lock:
            PROGRESO["libros_hechos"] += 1
        if _debe_parar():
            break

    productor_listo.set()

    # Espera a que la cola se vacíe (o a que pidan detener).
    while not cola.empty() and not _debe_parar():
        time.sleep(0.5)
    for t in consumidores:
        t.join(timeout=5)

    detenido = _debe_parar()
    with _lock:
        PROGRESO["corriendo"] = False
        PROGRESO["fin"] = time.time()
    _log("⏹ Detenido por el usuario." if detenido else "✅ Terminado.")


def iniciar(libros_filtro=None):
    """Arranca el motor en un hilo de fondo. libros_filtro: lista de nombres
    de libro (tal cual están en la columna 'libro' de Supabase, ej.
    'Génesis', 'Abdías'...), o None/[] para procesar los 39 libros."""
    global _hilo
    with _lock:
        if PROGRESO["corriendo"]:
            return "Ya hay un encaje corriendo. Espera a que termine o detenlo primero."
    _hilo = threading.Thread(target=_motor, args=(libros_filtro or None,), daemon=True)
    _hilo.start()
    return "Encaje IA iniciado (en paralelo entre todos los proveedores configurados)."


def detener():
    with _lock:
        if not PROGRESO["corriendo"]:
            return "No hay ningún encaje corriendo."
        PROGRESO["detener"] = True
    return "Deteniendo… (los hilos en curso terminan su lote actual y paran)."


def _total_real_fuente():
    """Total REAL de versículos de origen (modo='ensamblado') en TODO
    Supabase. Antes usábamos un número fijo (23206) para 'el total del
    Tanaj', pero el recuento real de tu propia base puede ser distinto
    (versionado de capítulos, etc.) — mejor preguntarle siempre a la fuente
    de verdad que arrastrar un número que se puede quedar desactualizado.
    Misma caché de _CACHE_TTL_SEG que _total_real_encuadrado."""
    ahora = time.time()
    if _CACHE_TOTAL_FUENTE["valor"] is not None and (ahora - _CACHE_TOTAL_FUENTE["cuando"]) < _CACHE_TTL_SEG:
        return _CACHE_TOTAL_FUENTE["valor"]
    total = _contar_filas_supabase(MODO_FUENTE)
    if total is not None:
        _CACHE_TOTAL_FUENTE["valor"] = total
        _CACHE_TOTAL_FUENTE["cuando"] = ahora
    return _CACHE_TOTAL_FUENTE["valor"]


_CACHE_TOTAL_FUENTE = {"valor": None, "cuando": 0.0}


def estado_html():
    with _lock:
        p = dict(PROGRESO)
        log = list(p["log"])
        por_prov = dict(p["por_proveedor"])

    if p["corriendo"]:
        estado = "🟢 Corriendo"
    elif p["error"]:
        estado = "🔴 Error"
    elif p["fin"]:
        estado = "✅ Terminado"
    else:
        estado = "⚪ Sin iniciar"

    transcurrido = ""
    if p["inicio"]:
        fin = p["fin"] or time.time()
        s = int(fin - p["inicio"])
        transcurrido = f"{s // 60}m {s % 60}s"

    reparto = " · ".join(f"{nombre}: {n}" for nombre, n in sorted(por_prov.items())) or "—"

    # Antes: TOTAL_TANAJ = 23206 (fijo). Se sustituye por el total REAL de la
    # fuente (modo='ensamblado') consultado a Supabase, para que nunca más
    # se desincronice el porcentaje si el recuento real de capítulos/versos
    # de tu base no coincide con un número fijo puesto a mano.
    TOTAL_TANAJ = _total_real_fuente() or 23206
    vistos = p['versos_vistos']
    pct_sesion = f"{(vistos * 100 // TOTAL_TANAJ)}%" if TOTAL_TANAJ else "—"

    # Total REAL en Supabase, sumando TODAS las sesiones anteriores (no solo
    # esta pasada). Puede tardar un poco la primera vez tras cada caché de
    # _CACHE_TTL_SEG segundos; el resto de refrescos usan el valor guardado.
    total_real = _total_real_encuadrado()
    if total_real is not None:
        pct_real = f"{(total_real * 100 // TOTAL_TANAJ)}%" if TOTAL_TANAJ else "—"
        linea_real = f"<b>Progreso REAL acumulado (todas las sesiones):</b> {total_real} / {TOTAL_TANAJ} versículos ({pct_real})"
    else:
        linea_real = "<b>Progreso REAL acumulado:</b> (no se pudo consultar Supabase — mira el motivo en el log de abajo)"

    filas = [
        f"<b>Estado:</b> {estado}",
        f"<b>Libro actual:</b> {p['libro_actual'] or '—'} (cap. {p['capitulo_actual'] or '—'})",
        f"<b>Libros:</b> {p['libros_hechos']} / {p['libros_total'] or '?'}",
        linea_real,
        f"<b>Progreso de esta sesión:</b> {vistos} / {TOTAL_TANAJ} versículos vistos ({pct_sesion})",
        f"<b>Nuevos guardados en 'encuadrado' esta sesión:</b> {p['versos_nuevos']}",
        f"<b>Reparto por proveedor (esta sesión):</b> {reparto}",
        f"<b>Tiempo:</b> {transcurrido or '—'}",
    ]
    if p["error"]:
        filas.append(f"<b>Error:</b> {p['error']}")

    log_html = "<br>".join(html_escape(l) for l in log[-15:]) or "(sin actividad aún)"
    return (
        "<div style='font-family:monospace;font-size:0.9em;line-height:1.5'>"
        + "<br>".join(filas)
        + "<hr>" + log_html + "</div>"
    )


def html_escape(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
