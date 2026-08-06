"""
FILE 1 - Load + chunk FDA drug labels (openFDA, free, no API key).
Saves drug_chunks.json for FILE 2 (embed + FAISS). Runs on Colab as-is.

NOTE: This is a research artifact for measuring hallucination -- NOT a medical-advice product.
"""
import json
import time
import requests

# Every drug shown in the Gradio UI (CATEGORY_DRUGS) plus 4 common extras.
# Expanding from 15 -> 64 ensures all UI click-throughs return real indexed data.
DRUGS = [
    # Heart (10)
    "atorvastatin", "metoprolol", "lisinopril", "amlodipine", "losartan",
    "carvedilol", "warfarin", "digoxin", "furosemide", "spironolactone",
    # Brain (10)
    "sertraline", "gabapentin", "levetiracetam", "haloperidol", "donepezil",
    "memantine", "alprazolam", "diazepam", "zolpidem", "lithium",
    # Lungs (10)
    "albuterol", "fluticasone", "montelukast", "ipratropium", "salmeterol",
    "budesonide", "tiotropium", "prednisone", "dextromethorphan", "acetylcysteine",
    # Diabetes (10)
    "metformin", "glipizide", "sitagliptin", "empagliflozin", "liraglutide",
    "pioglitazone", "glimepiride", "canagliflozin", "acarbose", "insulin glargine",
    # Infections (10)
    "amoxicillin", "azithromycin", "ciprofloxacin", "doxycycline", "metronidazole",
    "trimethoprim", "cephalexin", "levofloxacin", "clindamycin", "vancomycin",
    # Pain (10)
    "ibuprofen", "acetaminophen", "naproxen", "celecoxib", "tramadol",
    "oxycodone", "hydrocodone", "morphine", "diclofenac", "cyclobenzaprine",
    # Extras not in a UI category but useful for free-text search (4)
    "omeprazole", "levothyroxine", "hydrochlorothiazide", "simvastatin",
]
SECTION_FIELDS = {
    "indications_and_usage": "indications",
    "dosage_and_administration": "dosage",
    "contraindications": "contraindications",
    "drug_interactions": "interactions",
    "adverse_reactions": "adverse_reactions",
    "boxed_warning": "warnings",
    "warnings_and_cautions": "warnings",
    "warnings": "warnings",
    # openFDA labels carry these as separate structured fields; merged into
    # one "mechanism_of_action" section since clinical_pharmacology often
    # restates/extends the mechanism_of_action text with pharmacodynamics.
    # Without this, questions like "what is the mechanism of action of X"
    # retrieve topically-similar but factually unrelated chunks (warnings,
    # interactions, etc.) that clear the similarity gate but don't actually
    # answer the question -- the pipelines then correctly say "not in the
    # provided information" since they're instructed not to answer beyond
    # retrieved context, which looks like a bug but was really a KB gap.
    "mechanism_of_action":   "mechanism_of_action",
    "clinical_pharmacology": "mechanism_of_action",
}
MAX_WORDS = 250
OVERLAP_WORDS = 30
OUT_FILE = "drug_chunks.json"
API = "https://api.fda.gov/drug/label.json"

# -- Category -> drug mapping (used by the Gradio UI for Browse-by-Category mode) --
CATEGORY_DRUGS = {
    "Heart":      ["atorvastatin", "metoprolol", "lisinopril", "amlodipine", "losartan",
                      "carvedilol", "warfarin", "digoxin", "furosemide", "spironolactone"],
    "Brain":      ["sertraline", "gabapentin", "levetiracetam", "haloperidol", "donepezil",
                      "memantine", "alprazolam", "diazepam", "zolpidem", "lithium"],
    "Lungs":      ["albuterol", "fluticasone", "montelukast", "ipratropium", "salmeterol",
                      "budesonide", "tiotropium", "prednisone", "dextromethorphan", "acetylcysteine"],
    "Diabetes":   ["metformin", "glipizide", "sitagliptin", "empagliflozin", "liraglutide",
                      "pioglitazone", "glimepiride", "canagliflozin", "acarbose", "insulin glargine"],
    "Infections": ["amoxicillin", "azithromycin", "ciprofloxacin", "doxycycline", "metronidazole",
                      "trimethoprim", "cephalexin", "levofloxacin", "clindamycin", "vancomycin"],
    "Pain":       ["ibuprofen", "acetaminophen", "naproxen", "celecoxib", "tramadol",
                      "oxycodone", "hydrocodone", "morphine", "diclofenac", "cyclobenzaprine"],
}


# Routes that indicate a non-systemic formulation (eye drops, ear drops, skin
# creams, etc.) -- these are almost never what a clinical question means when it
# asks about a drug by its generic name alone. openFDA's default result order
# is NOT guaranteed to put the oral/systemic product first, so without this
# filter a query for e.g. "ciprofloxacin" can silently return the OPHTHALMIC
# SOLUTION label instead of the oral tablet -- which then has no renal-dosing,
# systemic-interaction, or systemic-adverse-reaction data at all.
NON_SYSTEMIC_ROUTES = {
    "OPHTHALMIC", "OTIC", "TOPICAL", "VAGINAL", "RECTAL", "DENTAL", "CUTANEOUS",
    "NASAL",
}


def _label_quality_score(res: dict, drug: str) -> tuple:
    """
    Rank candidate FDA labels so the real single-ingredient systemic drug
    wins over lookalikes. Lower score sorts first.

    Two failure modes seen in practice:
      1. Wrong route  -- e.g. "ciprofloxacin" resolving to the OPHTHALMIC
         SOLUTION label instead of the oral tablet.
      2. Wrong product entirely -- openFDA also indexes OTC homeopathic
         "combination" products that list the real drug as one of 15-20
         unrelated ingredients (e.g. searching "oxytocin" can return a
         multi-ingredient homeopathic remedy). These are recognizable
         because openfda.substance_name has many entries instead of ~1.
    """
    of = res.get("openfda", {})
    routes = {rt.upper() for rt in of.get("route", [])}
    bad_route = bool(routes & NON_SYSTEMIC_ROUTES)

    substances = of.get("substance_name", [])
    is_pure = len(substances) <= 2 and any(
        drug.lower() in s.lower() for s in substances
    )

    return (bad_route, not is_pure, len(substances))


def fetch_label(drug, max_retries=3):
    """Fetch FDA drug label with exponential-backoff retry on 429 / server errors.

    Requests up to 10 candidate labels per field and ranks them with
    _label_quality_score so a systemic, single-ingredient, non-homeopathic
    formulation is preferred over eye drops, topical gels, or unrelated
    multi-ingredient "combination" products that happen to list this drug
    as one of many ingredients.
    """
    for field in ("generic_name", "brand_name"):
        params = {"search": f'openfda.{field}:"{drug}"', "limit": 10}
        for attempt in range(max_retries):
            try:
                r = requests.get(API, params=params, timeout=30)
                if r.status_code == 200:
                    results = r.json().get("results", [])
                    if results:
                        results.sort(key=lambda res: _label_quality_score(res, drug))
                        return results[0]
                    break  # 200 but no match for this field -- try next field
                elif r.status_code == 429:
                    wait = 2 ** (attempt + 1)
                    print(f"  [FDA 429] rate-limited on {field} -- retrying in {wait}s ...")
                    time.sleep(wait)
                elif r.status_code in (500, 503):
                    time.sleep(2)
                else:
                    break  # 404 or other non-retriable status
            except requests.RequestException as exc:
                print(f"  [FDA error] {exc} (attempt {attempt + 1}/{max_retries})")
                time.sleep(2)
    return None


def split_words(text, max_words=MAX_WORDS, overlap=OVERLAP_WORDS):
    words = text.split()
    if len(words) <= max_words:
        return [text]
    pieces, start = [], 0
    while start < len(words):
        end = start + max_words
        pieces.append(" ".join(words[start:end]))
        if end >= len(words):
            break
        start = end - overlap
    return pieces


def fetch_single_drug(drug_name: str) -> list:
    """
    Fetch the FDA label for one drug and return a list of chunk dicts
    (same format as the chunks saved to drug_chunks.json).

    Returns an empty list if the drug is not found on openFDA.
    No file I/O -- all in-memory for on-demand single-drug mode.

    Each chunk dict:
        {chunk_id, drug, section, text, source}
    """
    drug_key = drug_name.strip().lower()
    label = fetch_label(drug_key)
    if not label:
        return []

    # Merge FDA field values that share the same logical section name
    sections: dict = {}
    for fda_field, section in SECTION_FIELDS.items():
        value = label.get(fda_field)
        if not value:
            continue
        text = " ".join(value) if isinstance(value, list) else str(value)
        text = text.strip()
        if not text:
            continue
        sections[section] = (sections.get(section, "") + " " + text).strip()

    chunks = []
    for section, text in sections.items():
        for i, piece in enumerate(split_words(text)):
            chunks.append({
                "chunk_id": f"{drug_key}__{section}__{i}",
                "drug":     drug_key,
                "section":  section,
                "text":     piece,
                "source":   "fda",
            })
    return chunks


def main():
    chunks, found = [], 0
    for drug in DRUGS:
        label = fetch_label(drug)
        if not label:
            print(f"  [skip] no label found for {drug}")
            continue
        found += 1
        sections = {}
        for fda_field, section in SECTION_FIELDS.items():
            value = label.get(fda_field)
            if not value:
                continue
            text = " ".join(value) if isinstance(value, list) else str(value)
            text = text.strip()
            if not text:
                continue
            sections[section] = (sections.get(section, "") + " " + text).strip()
        for section, text in sections.items():
            for i, piece in enumerate(split_words(text)):
                chunks.append({
                    "chunk_id": f"{drug}__{section}__{i}",
                    "drug": drug,
                    "section": section,
                    "text": piece,
                    "source": "fda",
                })
        time.sleep(0.3)
    with open(OUT_FILE, "w") as f:
        json.dump(chunks, f, indent=2)
    by_section = {}
    for c in chunks:
        by_section[c["section"]] = by_section.get(c["section"], 0) + 1
    print(f"\nDrugs found : {found}/{len(DRUGS)}")
    print(f"Total chunks: {len(chunks)}")
    print("By section  :", by_section)
    print(f"Saved to    : {OUT_FILE}")
    if chunks:
        print("\nSample chunk:")
        print(json.dumps(chunks[0], indent=2)[:500])


if __name__ == "__main__":
    main()
