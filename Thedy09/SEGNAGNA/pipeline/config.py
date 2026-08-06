"""Registre des sources du corpus MVP et chemins du projet."""

import os
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
# SEGNAGNA_DATA_DIR permet de déplacer les données (Docker : /data)
DATA_DIR = Path(os.environ.get("SEGNAGNA_DATA_DIR", PROJECT_ROOT / "data"))
RAW_DIR = DATA_DIR / "raw"
COMPLEMENTS_DIR = RAW_DIR / "complements"
ANCY_DIR = RAW_DIR / "Codes_Togo_Consolides" / "ancy"
PROCESSED_DIR = DATA_DIR / "processed"
FINAL_DIR = DATA_DIR / "final_dataset"
OCR_ANCY_DIR = DATA_DIR / "ocr_texts" / "Codes_Togo_Consolides" / "ancy"


@dataclass(frozen=True)
class Source:
    """Un texte de loi source (PDF) du corpus MVP."""

    slug: str                 # identifiant fichier, ex. "code_penal"
    title: str                # nom courant, ex. "Code pénal"
    law_ref: str              # référence officielle
    path: Path                # PDF source
    layout: str = "single"    # "single" (1 colonne) | "jo" (Journal officiel, 2 colonnes)
    amendments: tuple[str, ...] = field(default=())  # slugs des textes modificatifs
    # Plage de pages (1-based, incluse) quand le PDF contient plusieurs codes
    # à numérotation d'articles indépendante (ex. CGI + LPF dans un seul PDF).
    first_page: int | None = None
    last_page: int | None = None
    # Coupe tout ce qui précède la première occurrence de ce marqueur dans le
    # texte extrait (ex. fin d'un autre texte sur la première page d'un JO).
    start_marker: str | None = None


SOURCES: list[Source] = [
    Source(
        slug="constitution",
        title="Constitution de la République togolaise",
        law_ref="Loi n° 2024-005 du 6 mai 2024 portant Constitution de la République togolaise",
        path=COMPLEMENTS_DIR / "loi_2024-005_constitution_2024.pdf",
        layout="jo",
    ),
    Source(
        slug="code_penal",
        title="Code pénal",
        law_ref="Loi n° 2015-010 du 24 novembre 2015 portant nouveau code pénal",
        path=COMPLEMENTS_DIR / "loi_2015-010_code_penal_2015.pdf",
        amendments=("modifs_2022_penal_travail",),
    ),
    Source(
        slug="code_travail",
        title="Code du travail",
        law_ref="Loi n° 2021-012 du 18 juin 2021 portant code du travail",
        path=COMPLEMENTS_DIR / "loi_2021-012_code_du_travail_2021.pdf",
        amendments=("modifs_2022_penal_travail",),
    ),
    Source(
        slug="code_famille",
        title="Code des personnes et de la famille",
        law_ref="Loi n° 2012-014 du 6 juillet 2012 portant code des personnes et de la famille",
        path=ANCY_DIR / "portant code des personnes et de famille.pdf",
        layout="jo",
        amendments=("modif_2022_famille",),
    ),
    Source(
        slug="code_foncier",
        title="Code foncier et domanial",
        law_ref="Loi n° 2018-005 du 14 juin 2018 portant code foncier et domanial",
        path=COMPLEMENTS_DIR / "loi_2018-005_code_foncier_domanial_2018.pdf",
    ),
    Source(
        slug="code_enfant",
        title="Code de l'enfant",
        law_ref="Loi n° 2007-017 du 6 juillet 2007 portant code de l'enfant",
        path=COMPLEMENTS_DIR / "loi_2007-017_code_enfant_2007_texte.pdf",
    ),
    Source(
        slug="code_sante",
        title="Code de la santé publique",
        law_ref="Loi n° 2009-007 du 15 mai 2009 portant code de la santé de la République togolaise",
        path=COMPLEMENTS_DIR / "loi_2009-007_code_sante_publique_2009.pdf",
        layout="jo",
    ),
    Source(
        slug="code_securite_sociale",
        title="Code de sécurité sociale",
        law_ref="Loi n° 2011-006 du 21 février 2011 portant code de sécurité sociale au Togo",
        path=ANCY_DIR / "portant code de sécurité sociale au Togo.pdf",
        layout="jo",
    ),
    Source(
        slug="code_procedure_civile",
        title="Code de procédure civile",
        law_ref="Loi n° 2021-007 du 21 avril 2021 portant code de procédure civile",
        path=COMPLEMENTS_DIR / "loi_2021-007_code_procedure_civile_2021.pdf",
    ),
    # Le PDF OTR 2025 contient deux codes à numérotation indépendante :
    # CGI (p. 1-210) puis Livre des procédures fiscales (p. 211-361).
    Source(
        slug="code_impots",
        title="Code général des impôts",
        law_ref="Loi n° 2018-024 du 20 novembre 2018 portant code général des "
        "impôts (mise à jour OTR 2025)",
        path=ANCY_DIR
        / "600_code_general_des_impots_livre_des_procedures_fiscales_mis_a_jour_2025.pdf",
        last_page=210,
    ),
    Source(
        slug="procedures_fiscales",
        title="Livre des procédures fiscales",
        law_ref="Loi n° 2018-025 du 20 novembre 2018 portant livre des "
        "procédures fiscales (mise à jour OTR 2025)",
        path=ANCY_DIR
        / "600_code_general_des_impots_livre_des_procedures_fiscales_mis_a_jour_2025.pdf",
        first_page=211,
    ),
    # Sources .txt : sorties OCR Tesseract (pipeline.ocr) — bruit OCR résiduel
    # possible, voir data/ocr_texts/_audit.csv.
    Source(
        slug="code_douanes",
        title="Code des douanes",
        law_ref="Loi n° 2018-007 portant code des douanes national",
        path=OCR_ANCY_DIR / "118_loi_n_2018_007_portant_code_des_douanes_national_1.txt",
    ),
    Source(
        slug="code_nationalite",
        title="Code de la nationalité togolaise",
        law_ref="Ordonnance n° 78-34 du 7 septembre 1978 portant code de la "
        "nationalité togolaise",
        path=OCR_ANCY_DIR / "Portant code de la nationalité togolaise.txt",
        layout="jo",
    ),
    Source(
        slug="code_marches_publics",
        title="Code des marchés publics",
        law_ref="Décret n° 2022-080/PR du 6 juillet 2022 portant code des marchés publics",
        path=OCR_ANCY_DIR / "Dcret-n-2022-080-portant-code-des-marchs-publics.txt",
    ),
    # JO spécial n° 122 bis du 03/12/2024 : le code électoral occupe les
    # p. 17-53, précédé des ordonnances sénateurs/députés et suivi de décrets.
    Source(
        slug="code_electoral",
        title="Code électoral",
        law_ref="Ordonnance n° 2024-003/PR du 5 novembre 2024 portant code électoral",
        path=COMPLEMENTS_DIR / "code_electoral_2024_ordonnance_2024-003.pdf",
        layout="jo",
        first_page=17,
        last_page=53,
        start_marker="portant code électoral",
    ),
]

# Textes modificatifs (consolidation appliquée par pipeline.consolidate)
AMENDMENT_SOURCES: list[Source] = [
    Source(
        slug="modifs_2022_penal_travail",
        title="Lois modificatives du 15 novembre 2022 (pénal et travail)",
        law_ref="Lois n° 2022-018 et 2022-019 du 15 novembre 2022",
        path=COMPLEMENTS_DIR / "jo_lois_2022-018_et_2022-019_modifs_penal_travail.pdf",
        layout="jo",
    ),
    Source(
        slug="modif_2022_famille",
        title="Loi modificative du 15 novembre 2022 (personnes et famille)",
        law_ref="Loi n° 2022-017 du 15 novembre 2022",
        path=COMPLEMENTS_DIR / "jo_loi_2022-017_modif_code_personnes_famille.pdf",
        layout="jo",
    ),
]
