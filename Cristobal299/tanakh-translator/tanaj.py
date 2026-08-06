# -*- coding: utf-8 -*-
"""
descargar_tanaj_analizado.py
Baja el Tanaj hebreo ANALIZADO (Open Scriptures Hebrew Bible / morphhb, libre)
y lo guarda en JSON con CADA palabra etiquetada con su número Strong y su
análisis morfológico. Así el traductor casa cada palabra con el diccionario
aunque esté conjugada o lleve prefijos (se acaba el "sin traducción" en rojo).

NO instala nada (solo stdlib). En Termux:
    python descargar_tanaj_analizado.py            # los 39 libros
    python descargar_tanaj_analizado.py Gen        # uno (nombre OSIS)

Guarda en la carpeta  analizado/  (no toca tu carpeta libros/).
"""
import os, re, sys, json
import urllib.request
import xml.etree.ElementTree as ET

BASE = "https://raw.githubusercontent.com/openscriptures/morphhb/master/wlc"
CARPETA = "analizado"
NS = "{http://www.bibletechnologies.net/2003/OSIS/namespace}"

# (archivo OSIS, id, nombre español)
LIBROS = [
    ("Gen","Genesis","Génesis"),("Exod","Exodus","Éxodo"),("Lev","Leviticus","Levítico"),
    ("Num","Numbers","Números"),("Deut","Deuteronomy","Deuteronomio"),
    ("Josh","Joshua","Josué"),("Judg","Judges","Jueces"),
    ("1Sam","I_Samuel","1 Samuel"),("2Sam","II_Samuel","2 Samuel"),
    ("1Kgs","I_Kings","1 Reyes"),("2Kgs","II_Kings","2 Reyes"),
    ("Isa","Isaiah","Isaías"),("Jer","Jeremiah","Jeremías"),("Ezek","Ezekiel","Ezequiel"),
    ("Hos","Hosea","Oseas"),("Joel","Joel","Joel"),("Amos","Amos","Amós"),
    ("Obad","Obadiah","Abdías"),("Jonah","Jonah","Jonás"),("Mic","Micah","Miqueas"),
    ("Nah","Nahum","Nahúm"),("Hab","Habakkuk","Habacuc"),("Zeph","Zephaniah","Sofonías"),
    ("Hag","Haggai","Ageo"),("Zech","Zechariah","Zacarías"),("Mal","Malachi","Malaquías"),
    ("Ps","Psalms","Salmos"),("Prov","Proverbs","Proverbios"),("Job","Job","Job"),
    ("Song","Song_of_Songs","Cantares"),("Ruth","Ruth","Rut"),("Lam","Lamentations","Lamentaciones"),
    ("Eccl","Ecclesiastes","Eclesiastés"),("Esth","Esther","Ester"),("Dan","Daniel","Daniel"),
    ("Ezra","Ezra","Esdras"),("Neh","Nehemiah","Nehemías"),
    ("1Chr","I_Chronicles","1 Crónicas"),("2Chr","II_Chronicles","2 Crónicas"),
]

# prefijos hebreos (partículas) -> glosa, para armar la traducción
PREFIJOS = {"b": "en", "c": "y", "d": "el", "h": "el", "k": "como",
            "l": "a", "m": "de", "s": "que", "i": ""}


def parse_lemma(lemma):
    """'c/d/776' -> (['c','d'], ['776']) ; '1254 a' -> ([], ['1254'])."""
    pref, strongs = [], []
    for parte in lemma.split("/"):
        parte = parte.strip()
        num = re.match(r"(\d+)", parte)
        if num:
            strongs.append(num.group(1))
        elif parte and parte[0].isalpha():
            pref.append(parte[0])
    return pref, strongs


def procesar(archivo, libro_id, nombre_es):
    url = f"{BASE}/{archivo}.xml"
    with urllib.request.urlopen(url, timeout=90) as r:
        raiz = ET.fromstring(r.read())
    capitulos = {}
    for verse in raiz.iter(f"{NS}verse"):
        osis = verse.get("osisID", "")
        m = re.search(r"\.(\d+)\.(\d+)$", osis)
        if not m:
            continue
        cap, ver = m.group(1), int(m.group(2))
        palabras = []
        for w in verse.iter(f"{NS}w"):
            forma = "".join(w.itertext()).replace("/", "").strip()
            pref, strongs = parse_lemma(w.get("lemma", ""))
            palabras.append({"t": forma, "s": strongs, "pre": pref, "m": w.get("morph", "")})
        capitulos.setdefault(cap, []).append({"n": ver, "palabras": palabras})
    os.makedirs(CARPETA, exist_ok=True)
    destino = os.path.join(CARPETA, libro_id + ".json")
    with open(destino, "w", encoding="utf-8") as f:
        json.dump({"id": libro_id, "es": nombre_es, "capitulos": capitulos},
                  f, ensure_ascii=False)
    ncap = len(capitulos)
    print(f"-> {destino}  ({ncap} capítulos)")


if __name__ == "__main__":
    pedidos = sys.argv[1:]
    for archivo, libro_id, nombre_es in LIBROS:
        if pedidos and archivo not in pedidos and libro_id not in pedidos:
            continue
        print(f"Bajando {nombre_es}...")
        try:
            procesar(archivo, libro_id, nombre_es)
        except Exception as e:
            print(f"  ! fallo en {nombre_es}: {e}")
    print("Listo. El texto analizado está en la carpeta analizado/")

