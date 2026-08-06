# -*- coding: utf-8 -*-
"""
generar_tanaj.py — baja el TANAJ COMPLETO (39 libros) en HEBREO con niqud
desde Sefaria (texto masorético, dominio público). Todos los capítulos.
La traducción al español se hace después, en otro paso.

NO instala nada (solo stdlib). En Termux:
    cd ~/pdf-reader
    python generar_tanaj.py            # los 39 libros
    python generar_tanaj.py Genesis    # uno solo (para probar)
    python generar_tanaj.py Torah      # solo los 5 de la Torá

Reanudable: si un libro ya está completo en libros/, lo salta.
Reemplaza los JSON incompletos (los que solo tenían el capítulo 1).
"""
import os, re, sys, json, time
import urllib.request

CARPETA = "libros"

# (id Sefaria, nombre español, nº de capítulos)
TANAJ = [
    ("Genesis", "Génesis", 50), ("Exodus", "Éxodo", 40), ("Leviticus", "Levítico", 27),
    ("Numbers", "Números", 36), ("Deuteronomy", "Deuteronomio", 34),
    ("Joshua", "Josué", 24), ("Judges", "Jueces", 21),
    ("I_Samuel", "1 Samuel", 31), ("II_Samuel", "2 Samuel", 24),
    ("I_Kings", "1 Reyes", 22), ("II_Kings", "2 Reyes", 25),
    ("Isaiah", "Isaías", 66), ("Jeremiah", "Jeremías", 52), ("Ezekiel", "Ezequiel", 48),
    ("Hosea", "Oseas", 14), ("Joel", "Joel", 4), ("Amos", "Amós", 9),
    ("Obadiah", "Abdías", 1), ("Jonah", "Jonás", 4), ("Micah", "Miqueas", 7),
    ("Nahum", "Nahúm", 3), ("Habakkuk", "Habacuc", 3), ("Zephaniah", "Sofonías", 3),
    ("Haggai", "Ageo", 2), ("Zechariah", "Zacarías", 14), ("Malachi", "Malaquías", 3),
    ("Psalms", "Salmos", 150), ("Proverbs", "Proverbios", 31), ("Job", "Job", 42),
    ("Song_of_Songs", "Cantares", 8), ("Ruth", "Rut", 4), ("Lamentations", "Lamentaciones", 5),
    ("Ecclesiastes", "Eclesiastés", 12), ("Esther", "Ester", 10), ("Daniel", "Daniel", 12),
    ("Ezra", "Esdras", 10), ("Nehemiah", "Nehemías", 13),
    ("I_Chronicles", "1 Crónicas", 29), ("II_Chronicles", "2 Crónicas", 36),
]

TORAH = {"Genesis", "Exodus", "Leviticus", "Numbers", "Deuteronomy"}


def limpiar(s):
    if not isinstance(s, str):
        return ""
    return re.sub(r"<[^>]*>", "", s).strip()


def bajar_cap(libro_id, cap):
    """Devuelve (lista_versiculos_hebreo, titulo_hebreo_del_libro)."""
    url = f"https://www.sefaria.org/api/texts/{libro_id}.{cap}?context=0&commentary=0&lang=he"
    with urllib.request.urlopen(url, timeout=40) as r:
        d = json.load(r)
    he = [limpiar(v) for v in (d.get("he") or [])]
    titulo_heb = d.get("heTitle") or d.get("heRef", "").split(" ")[0] or ""
    return he, titulo_heb


def libro_completo(destino, caps):
    if not os.path.exists(destino):
        return False
    try:
        d = json.load(open(destino, encoding="utf-8"))
        return len(d.get("capitulos", {})) >= caps
    except Exception:
        return False


def generar(libro_id, nombre_es, caps):
    destino = os.path.join(CARPETA, libro_id + ".json")
    if libro_completo(destino, caps):
        print(f"= {nombre_es}: ya completo, lo salto")
        return
    capitulos = {}
    titulo_heb = ""
    for cap in range(1, caps + 1):
        try:
            he, th = bajar_cap(libro_id, cap)
            titulo_heb = titulo_heb or th
        except Exception as e:
            print(f"  ! {nombre_es} {cap}: fallo ({e}); reintento en 5s")
            time.sleep(5)
            try:
                he, th = bajar_cap(libro_id, cap)
            except Exception as e2:
                print(f"  !! {nombre_es} {cap}: se salta ({e2})")
                continue
        capitulos[str(cap)] = [{"n": i + 1, "he": he[i], "es": ""} for i in range(len(he))]
        print(f"  {nombre_es} {cap}/{caps}")
        time.sleep(0.3)
    os.makedirs(CARPETA, exist_ok=True)
    with open(destino, "w", encoding="utf-8") as f:
        json.dump({"id": libro_id, "es": nombre_es, "heb": titulo_heb,
                   "capitulos": capitulos}, f, ensure_ascii=False, indent=1)
    print(f"-> {destino}")


if __name__ == "__main__":
    pedidos = sys.argv[1:]
    for libro_id, nombre_es, caps in TANAJ:
        if pedidos and "Torah" in pedidos and libro_id in TORAH:
            pass
        elif pedidos and libro_id not in pedidos and "Torah" not in pedidos:
            continue
        elif pedidos and "Torah" in pedidos and libro_id not in TORAH:
            continue
        generar(libro_id, nombre_es, caps)
    print("Listo. Sube la carpeta libros/ y luego hacemos la traducción.")

