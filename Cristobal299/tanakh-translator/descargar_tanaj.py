import os
import json
import requests
import time

libros = [
    "Genesis","Exodus","Leviticus","Numbers","Deuteronomy",
    "Joshua","Judges","I Samuel","II Samuel","I Kings","II Kings",
    "Isaiah","Jeremiah","Ezekiel",
    "Hosea","Joel","Amos","Obadiah","Jonah","Micah","Nahum",
    "Habakkuk","Zephaniah","Haggai","Zechariah","Malachi",
    "Psalms","Proverbs","Job",
    "Song of Songs","Ruth","Lamentations","Ecclesiastes","Esther",
    "Daniel","Ezra","Nehemiah","I Chronicles","II Chronicles"
]

os.makedirs("libros", exist_ok=True)

for libro in libros:
    url = f"https://www.sefaria.org/api/texts/{libro}?lang=bi"
    print(f"Descargando {libro}...")
    r = requests.get(url, headers={"User-Agent": "Teshua"})
    if r.status_code == 200:
        nombre = libro.replace(" ", "_") + ".json"
        with open(os.path.join("libros", nombre), "w", encoding="utf-8") as f:
            json.dump(r.json(), f, ensure_ascii=False, indent=2)
        print(f"✓ {nombre}")
    else:
        print(f"✗ Error {r.status_code} en {libro}")
    time.sleep(1)

print("Descarga finalizada.")
