import hashlib
import logging
import os
from functools import lru_cache

from src.language import detect_language

logger = logging.getLogger(__name__)


SWAHILI_TO_MEDICAL = {
    # Pain / body areas
    "kifua": "chest pain chest tightness cough bronchitis angina respiratory cardiovascular",
    "maumivu ya kifua": "chest pain angina cardiovascular bronchitis emergency warning signs",
    "kubana kifua": "chest tightness asthma angina respiratory cardiovascular",
    "moyo": "heart cardiovascular chest pain palpitations hypertension",
    "mapigo ya moyo": "palpitations irregular heartbeat cardiovascular",
    "mgongo": "back pain lower back pain musculoskeletal pain inflammation",
    "mgogo": "back pain lower back pain musculoskeletal pain inflammation",
    "kiuno": "lower back pain waist pain musculoskeletal pain inflammation",
    "shingo": "neck pain stiffness musculoskeletal inflammation",
    "bega": "shoulder pain musculoskeletal inflammation",
    "kichwa": "headache migraine tension headache fever infection pain",
    "maumivu ya kichwa": "headache migraine tension headache fever infection pain",
    "meno": "toothache dental pain gum infection inflammation",
    "jino": "toothache dental pain gum infection inflammation",
    "masikio": "ear pain ear infection inflammation",
    "sikio": "ear pain ear infection inflammation",
    "macho": "eye irritation eye infection allergy inflammation",
    "jicho": "eye irritation eye infection allergy inflammation",

    # Respiratory
    "kikohozi": "cough bronchitis respiratory expectorant demulcent",
    "nakohoa": "cough bronchitis respiratory expectorant demulcent",
    "mafua": "cold flu influenza rhinitis sinusitis respiratory",
    "kamasi": "runny nose rhinitis sinusitis cold flu respiratory",
    "pua": "nasal congestion rhinitis sinusitis cold flu",
    "homa": "fever infection influenza malaria warning signs immune support",
    "koo": "sore throat throat infection pharyngitis respiratory",
    "kuumwa koo": "sore throat throat infection pharyngitis respiratory",
    "kupumua kwa shida": "breathing difficulty breathlessness asthma respiratory emergency warning signs",
    "kupumua": "breathing difficulty asthma respiratory emergency warning signs",
    "pumu": "asthma wheezing breathing difficulty respiratory",
    "kubanwa na pumzi": "shortness of breath asthma respiratory emergency warning signs",

    # Digestive
    "tumbo": "stomach abdominal pain digestive gastritis indigestion",
    "maumivu ya tumbo": "abdominal pain stomach pain digestive gastritis indigestion",
    "kuhara": "diarrhoea diarrhea digestive gut dehydration warning signs",
    "choo cha maji": "diarrhea diarrhoea digestive gut dehydration warning signs",
    "kutapika": "vomiting nausea digestive dehydration warning signs",
    "kichefuchefu": "nausea digestive stomach upset",
    "kiungulia": "heartburn acid reflux gastritis digestive",
    "gesi": "bloating gas indigestion digestive",
    "choo kigumu": "constipation digestive bowel movement",
    "constipation": "constipation digestive bowel movement",

    # Skin
    "chunusi": "acne skin pimples inflammation antibacterial",
    "ngozi": "skin rash eczema acne itching allergy inflammation",
    "upele": "skin rash allergy eczema itching inflammation",
    "muwasho": "itching skin allergy eczema fungal infection",
    "kuwasha": "itching skin allergy eczema fungal infection",
    "fangasi": "fungal infection skin antifungal",
    "vidonda": "wounds sores skin infection healing antimicrobial",
    "jeraha": "wound injury skin healing antimicrobial",

    # Nervous / mental
    "usingizi": "insomnia sleep nervous system relaxation anxiety stress",
    "kukosa usingizi": "insomnia sleep nervous system relaxation anxiety stress",
    "wasiwasi": "anxiety stress nervous tension relaxation",
    "stress": "stress anxiety nervous tension relaxation",
    "msongo": "stress anxiety nervous tension relaxation",
    "kizunguzungu": "dizziness vertigo low blood pressure anemia warning signs",

    # Chronic / metabolic
    "presha": "hypertension high blood pressure cardiovascular safety contraindications",
    "shinikizo la damu": "hypertension high blood pressure cardiovascular safety contraindications",
    "kisukari": "diabetes blood sugar metabolic safety contraindications",
    "sukari": "diabetes blood sugar metabolic safety contraindications",
    "figo": "kidney disease renal safety contraindications",
    "ini": "liver disease hepatic safety contraindications",
    "asthma": "asthma respiratory safety contraindications",

    # Reproductive / safety
    "mjamzito": "pregnancy safety contraindications avoid teratogenic herbs",
    "ujauzito": "pregnancy safety contraindications avoid teratogenic herbs",
    "kunyonyesha": "breastfeeding lactation safety contraindications",
    "nanyonyesha": "breastfeeding lactation safety contraindications",
    "hedhi": "menstrual pain dysmenorrhea reproductive cramps",
    "maumivu ya hedhi": "menstrual cramps dysmenorrhea reproductive pain",
    "uke": "vaginal infection reproductive urinary symptoms safety",
    "uume": "male reproductive urinary symptoms infection safety",
    "mkojo": "urinary tract infection UTI urinary symptoms kidney safety",
    "maumivu wakati wa kukojoa": "urinary tract infection UTI dysuria urinary symptoms",

    # General medical intent
    "dawa": "medicine remedy treatment herbal recommendation preparation dosage safety",
    "mtishamba": "herbal remedy medicinal plant preparation dosage safety contraindications",
    "mitishamba": "herbal remedies medicinal plants preparation dosage safety contraindications",
    "tiba": "treatment remedy herbal recommendation preparation dosage safety",
    "natibu": "treatment remedy herbal recommendation preparation dosage safety",
    "allergy": "allergy hypersensitivity safety contraindications",
    "aleji": "allergy hypersensitivity safety contraindications",
    "mzizio": "allergy hypersensitivity safety contraindications",
}


SWAHILI_SYNONYMS = {
    "naumwa": "I am sick / I have pain",
    "ninaumwa": "I am sick / I have pain",
    "naskia": "I feel symptoms",
    "nasikia": "I feel symptoms",
    "najisikia": "I feel symptoms",
    "maumivu": "pain",
    "makali": "severe",
    "sana": "very",
    "kidogo": "mild",
    "jana": "since yesterday",
    "leo": "today",
    "wiki": "week",
    "siku": "days",
    "mwezi": "month",
    "damu": "bleeding blood",
    "homa kali": "high fever",
    "kupumua kwa shida": "difficulty breathing emergency warning sign",
}


DANGER_SIGN_TERMS = {
    "maumivu ya kifua": "possible cardiac or respiratory danger sign",
    "kubana kifua": "possible cardiac or respiratory danger sign",
    "kupumua kwa shida": "breathing difficulty danger sign",
    "kubanwa na pumzi": "shortness of breath danger sign",
    "damu": "bleeding danger sign",
    "homa kali": "high fever danger sign",
    "kuzimia": "fainting danger sign",
    "kizunguzungu kikali": "severe dizziness danger sign",
    "maumivu makali": "severe pain danger sign",
    "kutapika sana": "persistent vomiting dehydration risk",
    "kuhara sana": "severe diarrhea dehydration risk",
}


def _clean_text(text: str) -> str:
    return " ".join((text or "").strip().split())


def _detect_swahili_medical_expansions(lowered: str) -> list[str]:
    expansions: list[str] = []

    # Prefer longer phrases first so "maumivu ya kifua" is captured before "kifua".
    for phrase, meaning in sorted(SWAHILI_TO_MEDICAL.items(), key=lambda item: len(item[0]), reverse=True):
        if phrase in lowered and meaning not in expansions:
            expansions.append(meaning)

    return expansions


def _detect_swahili_synonyms(lowered: str) -> list[str]:
    synonyms: list[str] = []

    for phrase, meaning in sorted(SWAHILI_SYNONYMS.items(), key=lambda item: len(item[0]), reverse=True):
        if phrase in lowered and meaning not in synonyms:
            synonyms.append(meaning)

    return synonyms


def _detect_danger_signs(lowered: str) -> list[str]:
    danger_signs: list[str] = []

    for phrase, meaning in sorted(DANGER_SIGN_TERMS.items(), key=lambda item: len(item[0]), reverse=True):
        if phrase in lowered and meaning not in danger_signs:
            danger_signs.append(meaning)

    return danger_signs


def _compact_history(chat_history: str, limit: int = 1600) -> str:
    history = _clean_text(chat_history)

    if not history:
        return ""

    # Keep the latest part of history because it usually contains the current consultation details.
    return history[-limit:]


def _looks_swahili(message: str, language: str) -> bool:
    lowered = message.lower()
    swahili_hits = sum(1 for phrase in SWAHILI_TO_MEDICAL if phrase in lowered)
    swahili_hits += sum(1 for phrase in SWAHILI_SYNONYMS if phrase in lowered)

    return language == "Swahili" or swahili_hits > 0


def rewrite_for_retrieval(message: str, chat_history: str = "") -> str:
    """
    Converts a patient message into a stronger retrieval query for the local herbal/medical knowledge base.

    Goals:
    - Preserve the user's original wording.
    - Expand Swahili symptoms into English medical retrieval terms.
    - Include recent conversation context so the bot does not forget previous answers.
    - Emphasize clinical indications, preparation, dosage, safety, and contraindications.
    - Avoid inventing any recommendation; this only improves search.
    """
    message = _clean_text(message)
    lowered = message.lower()
    language = detect_language(message)

    expansions = _detect_swahili_medical_expansions(lowered)
    synonyms = _detect_swahili_synonyms(lowered)
    danger_signs = _detect_danger_signs(lowered)
    compact_history = _compact_history(chat_history)

    parts = [
        f"User language: {language}",
        f"Latest patient message: {message}",
    ]

    if compact_history:
        parts.append(f"Recent conversation context: {compact_history}")

    if _looks_swahili(message, language):
        parts.append(
            "Interpretation instruction: The patient may be using Tanzanian Swahili. "
            "Map Swahili symptom words to English clinical concepts for retrieval, but preserve patient meaning."
        )

    if expansions:
        parts.append(f"Canonical English medical meaning: {'; '.join(expansions)}")

    if synonyms:
        parts.append(f"Swahili phrase interpretation: {'; '.join(synonyms)}")

    if danger_signs:
        parts.append(f"Possible danger signs to prioritize for safety: {'; '.join(danger_signs)}")

    parts.append(
        "Retrieve the most relevant knowledge base entries for: "
        "likely condition, clinical indications, suitable medicinal plants/herbs, preparation, dosage, "
        "route of use, duration of use, safety warnings, contraindications, pregnancy/breastfeeding safety, "
        "children/elderly cautions, medication interactions, and when to refer to hospital."
    )

    parts.append(
        "Ranking preference: prioritize exact symptom/condition matches first, then related herbs, "
        "then safety/contraindication sections. Do not retrieve unrelated herbs."
    )

    return "\n".join(parts)


# ---------------------------------------------------------------------------
# LLM query rewriting (Groq) — understands ANY Swahili phrasing, not just the
# dictionary above. Falls back to rewrite_for_retrieval() when unavailable.
# ---------------------------------------------------------------------------

REWRITE_SYSTEM = (
    "You convert a patient's message (often Tanzanian Swahili, sometimes English or mixed) "
    "into ONE short English medical search query for a herbal-medicine knowledge base. "
    "Include: the symptoms in clinical English, the likely condition name(s), and the words "
    "'herbal remedy preparation dosage safety'. Output ONLY the query text, max 40 words, no quotes."
)


@lru_cache(maxsize=256)
def _cached_llm_rewrite(cache_key: str, message: str, recent_context: str) -> str:
    import httpx

    api_key = os.getenv("GREEN_CURE_LLM_API_KEY", "").strip()
    base_url = os.getenv("GREEN_CURE_LLM_BASE_URL", "").strip().rstrip("/")
    model = os.getenv("GREEN_CURE_REWRITE_MODEL", "llama-3.1-8b-instant").strip()
    if not api_key or not base_url:
        raise RuntimeError("LLM rewrite not configured")

    user = f"Patient message: {message}"
    if recent_context:
        user += f"\nEarlier consultation notes: {recent_context}"

    response = httpx.post(
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": model,
            "messages": [
                {"role": "system", "content": REWRITE_SYSTEM},
                {"role": "user", "content": user},
            ],
            "temperature": 0.0,
            "max_tokens": 80,
        },
        timeout=float(os.getenv("GREEN_CURE_REWRITE_TIMEOUT", "20")),
    )
    response.raise_for_status()
    query = (response.json()["choices"][0]["message"].get("content") or "").strip().strip('"')
    if len(query) < 8:
        raise RuntimeError("empty rewrite")
    return query


def smart_rewrite_for_retrieval(message: str, chat_history: str = "", patient_notes: str = "") -> str:
    """LLM-first retrieval query; dictionary-based rewrite as offline fallback."""
    message = _clean_text(message)
    recent_context = _clean_text(patient_notes)[:400]
    if os.getenv("GREEN_CURE_USE_LLM_REWRITE", "1") == "1":
        cache_key = hashlib.sha1(f"{message}|{recent_context}".encode()).hexdigest()
        try:
            query = _cached_llm_rewrite(cache_key, message, recent_context)
            logger.info("LLM rewrite: %s -> %s", message[:80], query[:120])
            return query
        except Exception as exc:
            logger.warning("LLM rewrite failed (%s); using dictionary rewrite", exc)
    return rewrite_for_retrieval(message, chat_history)
