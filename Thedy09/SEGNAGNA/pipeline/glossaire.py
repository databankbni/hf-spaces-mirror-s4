"""Glossaire citoyen → vocabulaire juridique des codes togolais.

Les citoyens posent leurs questions avec des mots du quotidien ; les codes
emploient un vocabulaire technique. Ce pont lexical enrichit la requête côté
BM25 (le moteur sémantique gère déjà une partie de l'écart). Mesuré le
12/06/2026 : recall@8 80% → 82% sur eval/testset.jsonl.

Entretien : ajouter des entrées LARGES (tout terme courant → équivalent légal),
pas des correctifs ciblés sur des questions d'éval — sinon la mesure ment.
"""

GLOSSAIRE = {
    "excision": "mutilations génitales féminines ablation",
    "drogue": "stupéfiants substances psychotropes",
    "pot-de-vin": "corruption avantage indu",
    "patron": "employeur",
    "chef": "employeur",
    "retraite": "pension vieillesse",
    "retraité": "pension vieillesse assuré",
    "virer": "licenciement rupture",
    "renvoyer": "licenciement",
    "salaire": "rémunération",
    "paie": "rémunération salaire",
    "terrain": "foncier immeuble parcelle",
    "maison": "immeuble habitation",
    "héritage": "succession héritier",
    "hériter": "succession héritier",
    "hérite": "succession héritier",
    "veuve": "conjoint survivant",
    "veuf": "conjoint survivant",
    "loyer": "bail preneur bailleur",
    "locataire": "preneur bail",
    "louer": "bail",
    "prison": "emprisonnement peine",
    "amende": "amende pénalité",
    "voter": "électeur scrutin vote",
    "élections": "scrutin électoral",
    "impôts": "imposition contribuable",
    "impôt": "imposition contribuable",
    "douane": "douanier marchandises importation",
    "voiture": "véhicule",
    "moto": "véhicule",
    "frapper": "violences coups blessures",
    "battre": "violences coups",
    "papiers": "acte état civil",
    "bébé": "enfant nouveau-né",
    "grossesse": "femme enceinte maternité",
    "exproprier": "expropriation utilité publique indemnisation",
    "prendre mon terrain": "expropriation utilité publique",
}


def expansion_lexicale(question: str) -> str:
    """Ajoute à la question les termes juridiques de ses mots courants."""
    ql = question.lower()
    extras = [legal for courant, legal in GLOSSAIRE.items() if courant in ql]
    return f"{question} {' '.join(extras)}" if extras else question
