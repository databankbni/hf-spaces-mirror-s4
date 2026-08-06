"""Build a Tanzania-first local medicinal-plants dataset.

Sources:
  1. Jozani Forest (Zanzibar) book - 47 plants with Kiswahili names, botanical
     names, the illnesses they treat, part used, preparation and where found.
  2. Common River / Sidama handbook PDF - East-African plants with embedded
     photos (used to supply images).
Images are attached by matching botanical names against:
  - Common River embedded photos, then
  - the existing herbalreality dataset (Neem, Castor, ... already have photos).

Outputs (into data/processed/):
  - local_herbs.jsonl        (herbs_clean-compatible records, source=local)
  - local_image_payloads.jsonl  (data_uri images for those plants)

Run:  python -m src.build_local_plants
"""

import base64
import json
import logging
import os
import re
from pathlib import Path

os.environ.setdefault("USE_TF", "0")

logger = logging.getLogger("build_local_plants")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROCESSED = PROJECT_ROOT / "data" / "processed"
JOZANI_FEED = PROJECT_ROOT / "data" / "jozani_feed.json"
COMMON_RIVER = PROJECT_ROOT / "data" / "Common_River_Medicinal_Plant_Handbook_FINAL4.pdf"
KIMBOZA = PROJECT_ROOT / "data" / "1746-4269-8-1.pdf"

KIMBOZA_AVAILABILITY_SW = (
    "Unapatikana katika misitu na maeneo ya Morogoro na pwani ya mashariki mwa "
    "Tanzania (utafiti wa Msitu wa Kimboza); waulize waganga wa tiba asili au "
    "vibarua vya mitishamba sokoni kama Kariakoo."
)


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60]


def norm_botanical(name: str) -> str:
    name = re.sub(r"\s+", " ", (name or "").lower()).strip()
    name = name.replace("ri cinus", "ricinus")  # OCR fix
    # keep only genus + species (first two words)
    parts = re.findall(r"[a-z]+", name)
    return " ".join(parts[:2])


# ---------------------------------------------------------------------------
# 1. Jozani parsing
# ---------------------------------------------------------------------------

# Where each plant is found in Tanzania (Jozani is Zanzibar coastal forest).
JOZANI_AVAILABILITY_SW = (
    "Unapatikana katika misitu ya pwani na maeneo ya Zanzibar (Msitu wa Jozani) "
    "na sehemu za pwani ya Tanzania; waulize waganga wa tiba asili au vibarua vya "
    "mitishamba katika masoko kama Kariakoo."
)


def parse_jozani() -> list[dict]:
    if not JOZANI_FEED.exists():
        logger.warning("Jozani feed not found at %s", JOZANI_FEED)
        return []
    from bs4 import BeautifulSoup

    data = json.loads(JOZANI_FEED.read_text(encoding="utf-8"))
    content = data["feed"]["entry"][0]["content"]["$t"]
    text = BeautifulSoup(content, "html.parser").get_text("\n")
    flat = re.sub(r"\s+", " ", text)

    parts = re.split(r"(?<!\d)(\d{1,2})\)\s", flat)
    entries: dict[int, str] = {}
    for i in range(1, len(parts) - 1, 2):
        num = int(parts[i])
        body = parts[i + 1].strip()
        if num not in entries or len(body) > len(entries[num]):
            entries[num] = body[:600]

    plants = []
    for num, body in sorted(entries.items()):
        m = re.match(r"([^()]+?)\s*\(([^)]+)\)(.*)", body, re.S)
        if not m:
            continue
        sw_names_raw, botanical, rest = m.groups()
        botanical_norm = norm_botanical(botanical)
        if not botanical_norm or "unidentified" in botanical.lower():
            botanical_norm = ""
        sw_names = [n.strip() for n in re.split(r"[,/]", sw_names_raw) if n.strip() and len(n.strip()) > 1]
        if not sw_names:
            continue
        # a real plant heading is a short name, not a paragraph of prose
        if len(sw_names_raw.split()) > 6 or len(sw_names[0]) > 32:
            continue
        # skip intro sections (Ulipo, Historia, Utangulizi): no botanical + no medical marker
        if not botanical_norm and not re.search(r"maradhi|sehemu inayotumika|matumizi|hutibu|hutumiwa", rest, re.I):
            continue

        part_used = ""
        pm = re.search(r"Sehemu inayotumika[^:]*:\s*(.+?)(?:o |Maradhi|Matayarisho|Matumizi|$)", rest, re.I)
        if pm:
            part_used = pm.group(1).strip(" .o")

        diseases = ""
        dm = re.search(r"Maradhi[^:]*:\s*(.+?)(?:o Sehemu|Matayarisho|Matumizi|$)", rest, re.I)
        if dm:
            diseases = re.sub(r"\s+", " ", dm.group(1)).strip(" .o")

        prep = ""
        prep_parts = []
        for label in ("Matayarisho ya dawa", "Matayarisho", "Matumizi"):
            pm2 = re.search(rf"{label}[^:]*:\s*(.+?)(?:o [A-Z]|Maradhi|$)", rest, re.I)
            if pm2:
                prep_parts.append(f"{pm2.group(1).strip(' .o')}")
        prep = " ".join(dict.fromkeys(prep_parts))

        if not diseases and not prep:
            # some entries put the use in free prose
            free = re.sub(r"\s+", " ", rest).strip(" .o")
            if len(free) > 25:
                diseases = free[:300]
            else:
                continue

        primary = sw_names[0]
        plants.append(
            {
                "kiswahili_names": sw_names,
                "primary_name": primary,
                "botanical_name": botanical.strip() if botanical_norm else "",
                "botanical_norm": botanical_norm,
                "part_used_sw": part_used,
                "diseases_sw": diseases,
                "preparation_sw": prep,
                "source_name": "Jozani Forest medicinal plants (Zanzibar) - Yussuf H. Kombo",
                "availability_sw": JOZANI_AVAILABILITY_SW,
            }
        )
    return plants


# ---------------------------------------------------------------------------
# 1b. Kimboza forest (Morogoro) ethnobotanical table
#     Peer-reviewed: Amri & Kisangau (2012), J. Ethnobiology & Ethnomedicine.
#     Columns: Botanical | Local name | Wild/Cultivated | Parts | Health problems
#     | Preparation | Route | Voucher(EA###)
# ---------------------------------------------------------------------------

_PART_WORDS = {
    "leaves", "leaf", "root", "roots", "bark", "seed", "seeds", "fruit", "fruits",
    "flower", "flowers", "whole", "plant", "stem", "stems", "tuber", "bulb",
    "rhizome", "aerial", "parts", "wood", "latex", "sap", "pods", "shoot", "shoots",
}
_PREP_SUB = ("decoct", "infus", "crush", "pound", "powder", "juice", "boil", "chew",
             "macerat", "squeez", "soak", "ground")
_PREP_WORDS = {"decoction", "infusion", "crushed", "pounded", "powder", "juice",
               "boiled", "chewed", "maceration", "ground", "squeezed", "soaked", "and"}
_ROUTE_WORDS = {"oral", "topical", "nasal", "dermal", "ear", "nose", "eye",
                "rectal", "vaginal", "anal", "bath"}


def _is_part_line(line: str) -> bool:
    words = re.findall(r"[a-z]+", line.lower())
    return bool(words) and sum(w in _PART_WORDS for w in words) >= max(1, len(words) - 1)


def _is_family(line: str) -> bool:
    return bool(re.fullmatch(r"[A-Z][a-z]+aceae", line.strip()))


def parse_kimboza() -> list[dict]:
    if not KIMBOZA.exists():
        return []
    import fitz

    doc = fitz.open(KIMBOZA)
    full = "\n".join(doc[p].get_text() for p in range(2, min(7, doc.page_count)))
    segments = re.split(r"\bEA\d{2,3}\b", full)

    plants = []
    for seg in segments:
        lines = [x.strip() for x in seg.splitlines() if x.strip()]
        while lines and _is_family(lines[0]):
            lines = lines[1:]
        while lines and _is_family(lines[-1]):
            lines = lines[:-1]
        if len(lines) < 4:
            continue
        gi = next((i for i, l in enumerate(lines) if l.rstrip(",") in ("Wild", "Cultivated")), None)
        if gi is None or gi < 1:
            continue
        local = lines[gi - 1]
        botanical_raw = " ".join(lines[:gi - 1])
        bm = re.match(r"([A-Z][a-z]+ [a-z]{3,})", botanical_raw)
        if not bm or "Table" in botanical_raw or local.lower().startswith("wild"):
            continue
        botanical = bm.group(1)

        rest = lines[gi + 1:]
        if rest and rest[-1].lower().rstrip(",") in _ROUTE_WORDS:
            rest.pop()
        prep_lines = []
        while rest and (rest[-1].lower() in _PREP_WORDS or any(s in rest[-1].lower() for s in _PREP_SUB)):
            prep_lines.insert(0, rest.pop())
        parts = []
        while rest and _is_part_line(rest[0]):
            parts.append(rest.pop(0))
        conditions = re.sub(r"\s+", " ", " ".join(rest)).strip(" .,")
        if not conditions or len(conditions) < 3:
            continue

        prep_sw = " ".join(prep_lines)
        part_sw = " ".join(parts)
        plants.append(
            {
                "kiswahili_names": [local],
                "primary_name": local,
                "botanical_name": botanical,
                "botanical_norm": norm_botanical(botanical),
                "part_used_sw": part_sw,
                "diseases_sw": conditions,
                "preparation_sw": prep_sw,
                "source_name": "Kimboza Forest ethnobotany, Morogoro - Amri & Kisangau (2012)",
                "availability_sw": KIMBOZA_AVAILABILITY_SW,
            }
        )
    return plants


# ---------------------------------------------------------------------------
# 2. Common River images (by page proximity to a Latin name)
# ---------------------------------------------------------------------------

def extract_common_river_images() -> dict[str, bytes]:
    """Map normalized botanical name -> best JPEG bytes from the handbook."""
    images: dict[str, bytes] = {}
    if not COMMON_RIVER.exists():
        return images
    import fitz

    doc = fitz.open(COMMON_RIVER)
    latin_re = re.compile(r"\b([A-Z][a-z]+ [a-z]{3,})\b")
    for pno in range(doc.page_count):
        page = doc[pno]
        text = page.get_text()
        # collect candidate Latin binomials on this page
        latins = {norm_botanical(m) for m in latin_re.findall(text)}
        if not latins:
            continue
        page_imgs = page.get_images(full=True)
        if not page_imgs:
            continue
        # take the largest image on the page
        best = None
        for img in page_imgs:
            xref = img[0]
            try:
                pix = fitz.Pixmap(doc, xref)
            except Exception:
                continue
            if pix.width < 80 or pix.height < 80:
                continue
            if pix.alpha or pix.n >= 5:  # alpha/CMYK -> RGB without alpha
                pix = fitz.Pixmap(fitz.csRGB, pix)
            try:
                data = pix.tobytes("jpeg")
            except Exception:
                continue
            if best is None or len(data) > len(best[1]):
                best = (pix.width * pix.height, data)
        if best is None:
            continue
        for latin in latins:
            images.setdefault(latin, best[1])
    logger.info("Common River images indexed by botanical: %s", len(images))
    return images


# ---------------------------------------------------------------------------
# 3. herbalreality image fallback (already inline data_uri)
# ---------------------------------------------------------------------------

def herbalreality_images_by_botanical() -> tuple[dict[str, dict], dict[str, dict]]:
    """Returns (by_binomial, by_genus) herbalreality image payloads."""
    by_binomial: dict[str, dict] = {}
    by_genus: dict[str, dict] = {}
    herbs_path = PROCESSED / "herbs_clean.jsonl"
    img_path = PROCESSED / "image_payloads.jsonl"
    if not herbs_path.exists() or not img_path.exists():
        return by_binomial, by_genus
    slug_to_botanical = {}
    for line in herbs_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        bot = norm_botanical(row.get("botanical_name", ""))
        if bot:
            slug_to_botanical[row["slug"]] = bot
    for line in img_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        payload = json.loads(line)
        bot = slug_to_botanical.get(payload.get("slug"))
        if bot and payload.get("data_uri"):
            by_binomial.setdefault(bot, payload)
            by_genus.setdefault(bot.split(" ")[0], payload)
    return by_binomial, by_genus


def genus(botanical_norm: str) -> str:
    return botanical_norm.split(" ")[0] if botanical_norm else ""


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    PROCESSED.mkdir(parents=True, exist_ok=True)

    jozani = parse_jozani()
    kimboza = parse_kimboza()
    logger.info("Jozani plants: %s | Kimboza plants: %s", len(jozani), len(kimboza))

    # merge, de-duplicating by botanical name (or primary name when no botanical)
    plants = []
    seen_keys = set()
    for plant in jozani + kimboza:
        key = plant["botanical_norm"] or plant["primary_name"].lower()
        if key in seen_keys:
            continue
        seen_keys.add(key)
        plants.append(plant)
    logger.info("Merged unique local plants: %s", len(plants))

    cr_images = extract_common_river_images()
    hr_binomial, hr_genus = herbalreality_images_by_botanical()
    cr_genus = {genus(b): v for b, v in cr_images.items() if b}

    herbs_out = []
    images_out = []
    with_image = 0
    for plant in plants:
        slug = "local-" + slugify(plant["primary_name"])
        bot = plant["botanical_norm"]
        title = plant["primary_name"].title()

        g = genus(bot)
        image_payload = None
        # priority: exact botanical (herbalreality) > genus (herbalreality) >
        # exact botanical (Common River photo) > genus (Common River photo)
        hr_hit = (bot and hr_binomial.get(bot)) or (g and hr_genus.get(g))
        cr_bytes = (bot and cr_images.get(bot)) or (g and cr_genus.get(g))
        if hr_hit:
            image_payload = {
                "page_id": f"herb:{slug}",
                "page_type": "herb",
                "slug": slug,
                "title": title,
                "image_index": 1,
                "alt": f"{title} ({plant['botanical_name']})",
                "mime_type": hr_hit.get("mime_type", "image/jpeg"),
                "source_url": hr_hit.get("source_url", ""),
                "data_uri": hr_hit["data_uri"],
            }
        elif cr_bytes:
            data_uri = "data:image/jpeg;base64," + base64.b64encode(cr_bytes).decode("ascii")
            image_payload = {
                "page_id": f"herb:{slug}",
                "page_type": "herb",
                "slug": slug,
                "title": title,
                "image_index": 1,
                "alt": f"{title} ({plant['botanical_name']})",
                "mime_type": "image/jpeg",
                "source_url": "Common River / Sidama handbook",
                "data_uri": data_uri,
            }

        if image_payload:
            images_out.append(image_payload)
            with_image += 1

        sw_names = ", ".join(plant["kiswahili_names"])
        summary = f"{title} ({plant['botanical_name']}) ni mti wa dawa unaotumika Tanzania/Zanzibar." if plant["botanical_name"] else f"{title} ni mti wa dawa unaotumika Tanzania/Zanzibar."
        prep = plant["preparation_sw"] or (
            f"Sehemu inayotumika: {plant['part_used_sw']}." if plant["part_used_sw"] else
            "Kwa kawaida sehemu ya mti (mizizi, majani au magome) huchemshwa na maji; muulize mganga wa tiba asili kwa kipimo sahihi."
        )
        herbs_out.append(
            {
                "id": f"herb:{slug}",
                "page_type": "herb",
                "title": title,
                "slug": slug,
                "url": "",
                "source": "local",
                "region": "Tanzania",
                "summary": summary,
                "botanical_name": plant["botanical_name"],
                "family": "",
                "kiswahili_names": plant["kiswahili_names"],
                "indications": plant["diseases_sw"],
                "actions": "",
                "preparation": prep,
                "dosage": "",
                "safety": (
                    "Tumia kwa uangalifu na chini ya ushauri wa mganga wa tiba asili mwenye uzoefu. "
                    "Epuka kwa wajawazito, wanaonyonyesha na watoto wadogo isipokuwa kwa ushauri wa mtaalamu."
                ),
                "contraindications": "",
                "habitat": plant["availability_sw"],
                "availability_sw": plant["availability_sw"],
                "sections": [],
                "related_herbs": [],
                "related_conditions": [],
                "images": [],
                "primary_image": None,
                "source_name": plant["source_name"],
            }
        )

    (PROCESSED / "local_herbs.jsonl").write_text(
        "\n".join(json.dumps(h, ensure_ascii=False) for h in herbs_out) + "\n", encoding="utf-8"
    )
    (PROCESSED / "local_image_payloads.jsonl").write_text(
        "\n".join(json.dumps(p, ensure_ascii=False) for p in images_out) + "\n", encoding="utf-8"
    )
    logger.info("Wrote %s local herbs (%s with images) to data/processed/", len(herbs_out), with_image)


if __name__ == "__main__":
    main()
