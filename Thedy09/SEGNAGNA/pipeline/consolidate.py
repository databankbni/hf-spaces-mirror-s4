"""Consolidation : applique les lois modificatives du 15 novembre 2022 aux codes.

Le JO du 15/11/2022 contient quatre lois modificatives :
- loi 2022-016 : art. 40 du code de sécurité sociale
- loi 2022-017 : arts. 16, 100, 153 du code des personnes et de la famille
                 (+ abrogation des arts. 52, 145, 146)
- loi 2022-018 : arts. 232, 237, 237 bis, 237 ter, 312 du code pénal
- loi 2022-019 : art. 190 du code du travail

Les nouveaux textes ont été extraits par parse_articles sous les slugs des
sources modificatives ; ce module remplace les articles d'origine et marque
les articles abrogés.

Sortie : data/final_dataset/articles_consolidated.jsonl
"""

from __future__ import annotations

import json
import sys

from .config import FINAL_DIR

# (slug du code cible, n° article) -> (slug source modificative, n° dans la source, référence loi)
# Le fichier `modif_2022_famille` (mieux océrisé) est préféré quand l'article y figure.
AMENDMENTS: dict[tuple[str, str], tuple[str, str, str]] = {
    ("code_securite_sociale", "40"): (
        "modif_2022_famille", "40", "Loi n° 2022-016 du 15 novembre 2022"),
    ("code_famille", "16"): (
        "modif_2022_famille", "16", "Loi n° 2022-017 du 15 novembre 2022"),
    ("code_famille", "100"): (
        "modif_2022_famille", "100", "Loi n° 2022-017 du 15 novembre 2022"),
    ("code_famille", "153"): (
        "modif_2022_famille", "153", "Loi n° 2022-017 du 15 novembre 2022"),
    ("code_penal", "232"): (
        "modifs_2022_penal_travail", "232", "Loi n° 2022-018 du 15 novembre 2022"),
    ("code_penal", "237"): (
        "modifs_2022_penal_travail", "237", "Loi n° 2022-018 du 15 novembre 2022"),
    ("code_penal", "237 bis"): (
        "modifs_2022_penal_travail", "237 bis", "Loi n° 2022-018 du 15 novembre 2022"),
    ("code_penal", "237 ter"): (
        "modifs_2022_penal_travail", "237 ter", "Loi n° 2022-018 du 15 novembre 2022"),
    ("code_penal", "312"): (
        "modifs_2022_penal_travail", "312", "Loi n° 2022-018 du 15 novembre 2022"),
    ("code_travail", "190"): (
        "modifs_2022_penal_travail", "190", "Loi n° 2022-019 du 15 novembre 2022"),
}

# Articles abrogés par la loi 2022-017
REPEALED: dict[tuple[str, str], str] = {
    ("code_famille", "52"): "Loi n° 2022-017 du 15 novembre 2022",
    ("code_famille", "145"): "Loi n° 2022-017 du 15 novembre 2022",
    ("code_famille", "146"): "Loi n° 2022-017 du 15 novembre 2022",
}

AMENDMENT_SLUGS = {"modifs_2022_penal_travail", "modif_2022_famille"}


def run() -> None:
    src = FINAL_DIR / "articles.jsonl"
    out = FINAL_DIR / "articles_consolidated.jsonl"
    articles = [json.loads(line) for line in src.open(encoding="utf-8")]

    # Index des textes "nouveaux" portés par les lois modificatives
    new_texts: dict[tuple[str, str], str] = {
        (a["code"], a["article"]): a["text"]
        for a in articles
        if a["code"] in AMENDMENT_SLUGS
    }

    # Métadonnées des codes cibles, pour insérer les articles créés ex nihilo
    code_meta: dict[str, dict] = {}
    for a in articles:
        if a["code"] not in AMENDMENT_SLUGS:
            code_meta.setdefault(a["code"], {
                "code_title": a["code_title"], "law_ref": a["law_ref"]})

    n_amended = n_repealed = n_created = 0
    applied: set[tuple[str, str]] = set()
    missing: list[str] = []
    with out.open("w", encoding="utf-8") as f:
        for a in articles:
            if a["code"] in AMENDMENT_SLUGS:
                continue  # les lois modificatives ne sont pas indexées telles quelles
            key = (a["code"], a["article"])
            if key in AMENDMENTS:
                mod_slug, mod_num, law = AMENDMENTS[key]
                new_text = new_texts.get((mod_slug, mod_num))
                if new_text is None:
                    missing.append(f"{key} <- {mod_slug}:{mod_num}")
                else:
                    a["text"] = new_text
                    a["amended_by"] = law
                    applied.add(key)
                    n_amended += 1
            elif key in REPEALED:
                a["status"] = "abroge"
                a["repealed_by"] = REPEALED[key]
                a["text"] = (
                    f"[ARTICLE ABROGÉ par la {REPEALED[key]}] "
                    f"Cet article n'est plus en vigueur."
                )
                n_repealed += 1
            a.setdefault("status", "en_vigueur")
            f.write(json.dumps(a, ensure_ascii=False) + "\n")

        # Articles créés ou non retrouvés dans le code d'origine : insertion
        for key, (mod_slug, mod_num, law) in AMENDMENTS.items():
            if key in applied:
                continue
            new_text = new_texts.get((mod_slug, mod_num))
            if new_text is None:
                missing.append(f"{key} <- {mod_slug}:{mod_num}")
                continue
            code, num = key
            meta = code_meta[code]
            record = {
                "id": f"{code}:art_{num.replace(' ', '_')}",
                "code": code,
                "code_title": meta["code_title"],
                "law_ref": meta["law_ref"],
                "article": num,
                "hierarchy": {},
                "text": new_text,
                "citation": f"Article {num}, {meta['code_title']}",
                "amended_by": law,
                "status": "en_vigueur",
            }
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
            n_created += 1

    print(
        f"{n_amended} articles consolidés, {n_created} insérés, "
        f"{n_repealed} marqués abrogés -> {out}"
    )
    if missing:
        print("Textes modificatifs introuvables :", missing, file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    run()
