"""
FILE 6 - WHO Essential Medicines List (WHO EML) Data Loader
============================================================
Fetches FDA drug label data for medicines on the WHO Model Essential
Medicines List (24th edition, 2025) that are commonly used in India.

WHY WHO EML instead of CDSCO?
  - CDSCO website is JavaScript-rendered and has no downloadable API
  - India's National List of Essential Medicines (NLEM 2022) is directly
    based on the WHO Model EML -- same drug coverage
  - WHO EML is internationally recognized (stronger for a research paper)
  - Actual drug label data comes from FDA openFDA API (structured, reliable)

CONTRIBUTION FOR PAPER:
  "We curated the knowledge base to include medicines from the WHO Model
   Essential Medicines List (24th edition), which forms the basis of
   India's NLEM 2022, ensuring relevance to the Indian healthcare context.
   Drug label information was sourced from the openFDA database."

Output: who_eml_chunks.json  (same format as drug_chunks.json from FILE 1)

Packages needed:
  pip install requests

NOTE: This is a research artifact -- NOT a medical-advice product.
"""

import json
import time
import requests

# -- WHO EML -> FDA name mapping --------------------------------------------
# WHO EML uses INN (International Non-proprietary Names).
# FDA sometimes uses different US names -- this dict maps INN -> FDA search term.
# All drugs below appear in WHO EML 24th edition AND India's NLEM 2022.
WHO_EML_TO_FDA = {
    # -- Infectious Diseases (high burden in India) --
    "amoxicillin":          "amoxicillin",
    "ciprofloxacin":        "ciprofloxacin",
    "metronidazole":        "metronidazole",
    "doxycycline":          "doxycycline",
    "trimethoprim":         "trimethoprim",
    "fluconazole":          "fluconazole",
    "co-trimoxazole":       "sulfamethoxazole",   # FDA name (US)

    # -- Tuberculosis (India = highest TB burden globally) --
    "rifampicin":           "rifampin",           # FDA uses "rifampin"
    "isoniazid":            "isoniazid",
    "ethambutol":           "ethambutol",
    "pyrazinamide":         "pyrazinamide",

    # -- Malaria (endemic in several Indian states) --
    "chloroquine":          "chloroquine",
    "primaquine":           "primaquine",

    # -- Diabetes (India = 2nd highest burden globally) --
    "metformin":            "metformin",
    "glibenclamide":        "glyburide",          # FDA name (US)
    "insulin regular":      "insulin",

    # -- Hypertension / Cardiovascular --
    "amlodipine":           "amlodipine",
    "atenolol":             "atenolol",
    "lisinopril":           "lisinopril",
    "losartan":             "losartan",
    "hydrochlorothiazide":  "hydrochlorothiazide",
    "furosemide":           "furosemide",
    "atorvastatin":         "atorvastatin",
    "simvastatin":          "simvastatin",
    "acetylsalicylic acid": "aspirin",            # FDA name (US)

    # -- Respiratory (India: high pollution, asthma/COPD burden) --
    "salbutamol":           "albuterol",          # FDA name (US)
    "prednisolone":         "prednisolone",
    "beclomethasone":       "beclomethasone",

    # -- Gastrointestinal --
    "omeprazole":           "omeprazole",
    "metoclopramide":       "metoclopramide",

    # -- Pain / Fever (most-used drugs in India) --
    "ibuprofen":            "ibuprofen",
    "paracetamol":          "acetaminophen",      # FDA name (US)
    "morphine":             "morphine",

    # -- Mental Health --
    "diazepam":             "diazepam",
    "sertraline":            "sertraline",
    "haloperidol":          "haloperidol",

    # -- Epilepsy (common in India) --
    "phenytoin":            "phenytoin",
    "carbamazepine":        "carbamazepine",

    # -- Maternal Health (India govt priority) --
    "oxytocin":              "oxytocin",
    "magnesium sulfate":    "magnesium sulfate",
    "misoprostol":          "misoprostol",
}

# FDA sections to extract
SECTION_FIELDS = {
    "indications_and_usage":       "indications",
    "dosage_and_administration":   "dosage",
    "contraindications":           "contraindications",
    "drug_interactions":           "interactions",
    "adverse_reactions":           "adverse_reactions",
    "boxed_warning":               "warnings",
    "warnings_and_cautions":       "warnings",
    "warnings":                    "warnings",
    # See load_chunks.py for rationale -- merged into one "mechanism_of_action"
    # section so WHO EML drugs also gain real MoA-answering content instead
    # of relying on topically-similar-but-wrong chunks clearing the gate.
    "mechanism_of_action":         "mechanism_of_action",
    "clinical_pharmacology":       "mechanism_of_action",
}

MAX_WORDS  = 250
OVERLAP    = 30
OUT_FILE   = "who_eml_chunks.json"
FDA_API    = "https://api.fda.gov/drug/label.json"

# -- India context note added to each chunk --
WHO_EML_TAG = "[WHO EML | India NLEM 2022]"


# Routes that indicate a non-systemic formulation (eye drops, ear drops, skin
# creams, etc.) -- see load_chunks.py for the full rationale. Without this
# filter, e.g. "ciprofloxacin" can resolve to its OPHTHALMIC SOLUTION label
# instead of the oral tablet, which has no renal-dosing / systemic data.
NON_SYSTEMIC_ROUTES = {
    "OPHTHALMIC", "OTIC", "TOPICAL", "VAGINAL", "RECTAL", "DENTAL", "CUTANEOUS",
    "NASAL",
}


def _label_quality_score(res: dict, drug: str) -> tuple:
    """Same ranking heuristic as load_chunks.py -- see there for rationale.
    Prefers systemic route + single-ingredient (non-homeopathic-combo) labels."""
    of = res.get("openfda", {})
    routes = {rt.upper() for rt in of.get("route", [])}
    bad_route = bool(routes & NON_SYSTEMIC_ROUTES)

    substances = of.get("substance_name", [])
    is_pure = len(substances) <= 2 and any(
        drug.lower() in s.lower() for s in substances
    )

    return (bad_route, not is_pure, len(substances))


# -- Helper: fetch FDA label --
def fetch_label(fda_drug_name: str) -> dict | None:
    """
    Try to find an FDA drug label using generic name, then brand name.
    Ranks candidates so a systemic, single-ingredient formulation is
    preferred over topical/ophthalmic/otic products or unrelated
    multi-ingredient "combination" products (see _label_quality_score).
    Returns the best-ranked result dict, or None if not found.
    """
    for field in ("generic_name", "brand_name", "substance_name"):
        params = {
            "search": f'openfda.{field}:"{fda_drug_name}"',
            "limit":  10,
        }
        try:
            r = requests.get(FDA_API, params=params, timeout=30)
            if r.status_code == 200:
                results = r.json().get("results", [])
                if results:
                    results.sort(key=lambda res: _label_quality_score(res, fda_drug_name))
                    return results[0]
        except requests.RequestException as exc:
            print(f"    [warn] request error for {fda_drug_name}: {exc}")
            time.sleep(2)
    return None


# -- Helper: chunk long text --
def split_words(text: str) -> list[str]:
    words = text.split()
    if len(words) <= MAX_WORDS:
        return [text]
    pieces, start = [], 0
    while start < len(words):
        end = start + MAX_WORDS
        pieces.append(" ".join(words[start:end]))
        if end >= len(words):
            break
        start = end - OVERLAP
    return pieces


# -- Main --
def main():
    chunks    = []
    found     = 0
    not_found = []

    print("=" * 55)
    print("WHO Essential Medicines List -> FDA Label Loader")
    print(f"Target drugs : {len(WHO_EML_TO_FDA)}")
    print("Source       : openFDA API (https://api.fda.gov)")
    print("=" * 55)

    for inn_name, fda_name in WHO_EML_TO_FDA.items():
        print(f"\n[{found + len(not_found) + 1}/{len(WHO_EML_TO_FDA)}] {inn_name} (FDA: {fda_name})")

        label = fetch_label(fda_name)
        if not label:
            print(f"  X Not found in FDA database")
            not_found.append(inn_name)
            continue

        found += 1

        # -- Merge text sections --
        sections: dict[str, str] = {}
        for fda_field, section_name in SECTION_FIELDS.items():
            raw = label.get(fda_field)
            if not raw:
                continue
            text = " ".join(raw) if isinstance(raw, list) else str(raw)
            text = text.strip()
            if text:
                sections[section_name] = (
                    sections.get(section_name, "") + " " + text
                ).strip()

        # -- Create chunks --
        drug_chunk_count = 0
        for section_name, section_text in sections.items():
            for i, piece in enumerate(split_words(section_text)):
                enriched = f"{WHO_EML_TAG} Drug: {inn_name} | {piece}"
                chunks.append({
                    "chunk_id": f"who_eml__{inn_name}__{section_name}__{i}",
                    "drug":     inn_name,
                    "section":  section_name,
                    "text":     enriched,
                    "source":   "WHO_EML",
                    "fda_name": fda_name,
                })
                drug_chunk_count += 1

        # -- Add India-context chunk --
        india_context = (
            f"{inn_name.capitalize()} is included in the WHO Model Essential "
            f"Medicines List (24th edition, 2025) and India's National List of "
            f"Essential Medicines (NLEM 2022). It is a priority medicine in the "
            f"Indian public healthcare system, recommended for use in government "
            f"hospitals and primary health centres across India."
        )
        chunks.append({
            "chunk_id": f"who_eml__{inn_name}__india_context__0",
            "drug":     inn_name,
            "section":  "india_context",
            "text":     india_context,
            "source":   "WHO_EML",
            "fda_name": fda_name,
        })
        drug_chunk_count += 1

        print(f"  OK {drug_chunk_count} chunks created")
        time.sleep(0.3)   # be polite to FDA API

    # -- Save --
    with open(OUT_FILE, "w") as f:
        json.dump(chunks, f, indent=2)

    # -- Summary --
    by_section: dict[str, int] = {}
    for c in chunks:
        s = c["section"]
        by_section[s] = by_section.get(s, 0) + 1

    print("\n" + "=" * 55)
    print(f"Drugs found in FDA : {found}/{len(WHO_EML_TO_FDA)}")
    print(f"Drugs not found    : {not_found if not_found else 'none'}")
    print(f"Total chunks       : {len(chunks)}")
    print(f"By section         : {by_section}")
    print(f"Saved to           : {OUT_FILE}")
    if chunks:
        print("\nSample chunk (first):")
        print(json.dumps(chunks[0], indent=2)[:600])
    print("\nFILE 6 complete OK")
    print("Next step: run combine_knowledge_base.py (FILE 7)")


if __name__ == "__main__":
    main()
