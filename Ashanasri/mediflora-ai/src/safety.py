import re
from dataclasses import dataclass


# Markers are specific clinical phrases on purpose: a single broad word like
# "kifua" (chest) or "damu" (blood) would flag ordinary complaints such as
# "kifua kinabana na kikohozi" (chesty cough) or "shinikizo la damu" (blood
# pressure) as emergencies and trap the whole consultation in urgent mode.
DANGER_SIGNS = {
    "chest_pain": {
        "sw": ("maumivu ya kifua", "kifua kuuma", "kifua kinauma", "maumivu makali ya kifua"),
        "en": ("chest pain", "crushing pain", "crushing chest"),
    },
    "breathing": {
        "sw": ("kupumua kwa shida", "nakosa pumzi", "nashindwa kupumua", "kubanwa na pumzi", "kukosa hewa", "kutweta"),
        "en": ("difficulty breathing", "shortness of breath", "can't breathe", "cannot breathe", "gasping"),
    },
    "blood": {
        "sw": ("nakohoa damu", "kukohoa damu", "kutapika damu", "kinyesi chenye damu", "choo cha damu", "damu kwenye choo", "kukojoa damu", "damu ukeni"),
        "en": ("coughing blood", "coughing up blood", "vomiting blood", "blood in stool", "bloody stool", "blood in urine", "bleeding heavily"),
    },
    "severe_fever": {
        "sw": ("homa kali", "homa kubwa", "homa ya juu"),
        "en": ("high fever", "severe fever"),
    },
    "confusion": {
        "sw": ("kuchanganyikiwa", "kupoteza fahamu", "kuzimia", "kupoteza kumbukumbu ghafla"),
        "en": ("confusion", "fainting", "loss of consciousness", "unconscious", "unresponsive"),
    },
    # New emergency red flags (standard clinical safety rules, not herb data).
    "severe_dehydration": {
        "sw": ("upungufu wa maji", "kupungukiwa na maji", "kupungukiwa maji", "mwili kukauka", "nimekauka sana", "sijakojoa kwa muda mrefu", "mdomo mkavu sana", "macho yamebonyea"),
        "en": ("severe dehydration", "dehydrated", "sunken eyes", "no urine", "not passing urine", "very dry mouth"),
    },
    "persistent_vomiting": {
        "sw": ("kutapika sana", "kutapika mfululizo", "kutapika kusikoisha", "natapika kila kitu", "situlii kutapika", "kutapika kila ninachokula"),
        "en": ("persistent vomiting", "vomiting everything", "can't stop vomiting", "cannot stop vomiting", "cannot keep fluids", "vomiting non-stop"),
    },
    "seizure": {
        "sw": ("degedege", "kifafa", "kutetemeka mwili mzima", "mwili kukakamaa", "mtoto anatetemeka"),
        "en": ("seizure", "convulsion", "convulsions", "convulsing", "fitting", "having fits"),
    },
    "stiff_neck": {
        "sw": ("shingo ngumu", "shingo imekakamaa", "shingo kukakamaa"),
        "en": ("stiff neck", "neck stiffness"),
    },
    # Only VERY young babies (not the "breastfeeding a X-month-old" context,
    # which describes the mother). Kept deliberately narrow.
    "infant": {
        "sw": ("mtoto mchanga", "mtoto wa siku", "mtoto wa wiki", "kichanga"),
        "en": ("newborn", "infant under", "few weeks old", "a few days old"),
    },
    "pregnancy": {
        "sw": ("mjamzito", "ujauzito"),
        "en": ("pregnant", "pregnancy"),
    },
}

# Signs that always warrant urgent, in-person medical care.
URGENT_SIGNS = frozenset({
    "chest_pain", "breathing", "blood", "confusion",
    "severe_dehydration", "persistent_vomiting", "seizure", "stiff_neck",
    "infant", "high_fever",
})

# Fever mentioned with a measured temperature at or above this is an emergency.
HIGH_FEVER_THRESHOLD_C = 39.0


@dataclass
class SafetyAssessment:
    danger_signs: list[str]
    needs_urgent_referral: bool


def _has_high_measured_fever(text: str) -> bool:
    """Detect a measured fever >= 39 C (e.g. 'homa ya nyuzi 39.5', '40 degrees')."""
    for match in re.findall(r"(\d{2}(?:\.\d)?)\s*(?:°|nyuzi|degrees|celsius|c\b)", text):
        try:
            if float(match) >= HIGH_FEVER_THRESHOLD_C:
                return True
        except ValueError:
            continue
    # bare "homa ... 39/40/41" near a fever word
    if re.search(r"(homa|joto|fever|temperature)[^\d]{0,20}(39|40|41|42)(\.\d)?\b", text):
        return True
    return False


def assess_safety(text: str) -> SafetyAssessment:
    lowered = text.lower()
    found = []
    for label, phrases in DANGER_SIGNS.items():
        if label == "pregnancy" and any(
            negation in lowered
            for negation in ("sina ujauzito", "si mjamzito", "not pregnant", "not breastfeeding")
        ):
            continue
        if any(phrase in lowered for phrase in phrases["sw"] + phrases["en"]):
            found.append(label)

    if _has_high_measured_fever(lowered) and "high_fever" not in found:
        found.append("high_fever")

    urgent = any(label in URGENT_SIGNS for label in found)
    return SafetyAssessment(danger_signs=found, needs_urgent_referral=urgent)


def referral_text(language: str) -> str:
    if language == "Swahili":
        return (
            "Tahadhari: dalili kama maumivu ya kifua, kupumua kwa shida, damu, kuchanganyikiwa, "
            "homa kali (zaidi ya nyuzi 39), kutapika kusikoisha, upungufu mkubwa wa maji mwilini, "
            "degedege, au shingo ngumu zinahitaji kuonana na daktari/kliniki haraka."
        )
    return (
        "Safety note: symptoms such as chest pain, difficulty breathing, bleeding, confusion, "
        "high fever (above 39 C), persistent vomiting, severe dehydration, seizures, or a stiff "
        "neck need urgent medical assessment."
    )
