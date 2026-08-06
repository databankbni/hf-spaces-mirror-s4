import json
import logging
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from src.dataset_store import find_herb_by_name, get_page
from src.image_payloads import get_image_payload
from src.language import detect_language, tokenize
from src.local_llm import get_local_llm
from src.local_search import LocalHerbalSearch
from src.query_rewriter import rewrite_for_retrieval, smart_rewrite_for_retrieval
from src.safety import assess_safety, referral_text
from src.swahili_names import (
    herb_swahili,
    availability_swahili,
    is_tanzania_common,
    tanzania_first_slugs,
    scientific_name,
)


logger = logging.getLogger(__name__)

DEFAULT_RETRIEVAL_K = int(os.getenv("GREEN_CURE_RETRIEVAL_K", "3"))
DEFAULT_CONTEXT_CHARS_PER_CHUNK = int(os.getenv("GREEN_CURE_CONTEXT_CHARS_PER_CHUNK", "1200"))

FINAL_TRIGGERS = {
    "nimekueleza yote",
    "nipe jibu sasa",
    "toa ushauri",
    "tell me now",
    "final answer",
    "give me the recommendation",
}

FOLLOW_UPS = {
    "Swahili": [
        "Dalili hizi zimeanza lini, na ni kali kiasi gani kati ya 1 hadi 10?",
        "Una umri gani, na je una ujauzito/unyonyesha au una ugonjwa sugu kama presha, kisukari, figo au ini?",
        "Je una dalili hatari kama kupumua kwa shida, damu, homa kali, au maumivu makali ya kifua?",
    ],
    "English": [
        "When did these symptoms start, and how severe are they from 1 to 10?",
        "How old are you, and are you pregnant/breastfeeding or living with a chronic condition such as hypertension, diabetes, kidney or liver disease?",
        "Do you have any danger signs such as difficulty breathing, bleeding, high fever, or severe chest pain?",
    ],
}

SWAHILI_GREETINGS = {
    "habari",
    "mambo",
    "shikamoo",
    "salama",
    "sal",
    "salam",
    "salaam",
    "assalam",
    "assalamu",
    "hujambo",
    "sijambo",
}

ENGLISH_GREETINGS = {
    "hello",
    "hi",
    "hey",
    "good morning",
    "good afternoon",
    "good evening",
}

SWAHILI_LANGUAGE_MARKERS = {
    "habari", "mambo", "shikamoo", "salama", "naitaji", "nahitaji",
    "unaitaji", "unahitaji", "kutoka", "kwangu", "ili", "uweze",
    "kunishauri", "naumwa", "ninaumwa", "naskia", "nasikia", "nahisi",
    "najisikia", "najiskia", "dalili", "zimeanza", "juzi", "jana",
    "leo", "maumivu", "maumiv", "kichwa", "kifua", "tumbo", "mgongo",
    "mgogo", "kiuno", "mafua", "kikohozi", "homa", "naharisha",
    "kuhara", "kizunguzungu", "mwanamke", "mwanaume", "kike", "kiume",
    "miaka", "jinsia", "ujauzito", "mjamzito", "kunyonyesha", "dawa",
    "hospitali", "presha", "kisukari", "pumu", "figo", "ini", "hapana",
    "ndiyo", "ndio", "sina",
}

ENGLISH_LANGUAGE_MARKERS = {
    "hello", "symptoms", "pain", "cough", "fever", "diarrhea",
    "diarrhoea", "dizzy", "dizziness", "pregnant", "breastfeeding",
    "medicine", "medication", "allergy", "hospital",
}

SWAHILI_MEDICAL_QUERY = {
    "kifua": "chest pain chest tightness cough bronchitis angina respiratory cardiovascular",
    "maumivu ya kifua": "chest pain angina cardiovascular bronchitis",
    "mgongo": "back pain lower back pain musculoskeletal pain inflammation",
    "mgogo": "back pain lower back pain musculoskeletal pain inflammation",
    "kiuno": "lower back pain waist pain musculoskeletal pain",
    "kikohozi": "cough bronchitis respiratory expectorant demulcent",
    "mafua": "cold flu influenza rhinitis sinusitis respiratory",
    "homa": "fever infection influenza immune support",
    "koo": "sore throat throat infection respiratory",
    "kupumua": "breathing difficulty asthma respiratory",
    "tumbo": "stomach abdominal digestive gastritis indigestion",
    "kuhara": "diarrhoea diarrhea digestive gut",
    "kichwa": "headache pain migraine tension",
    "chunusi": "acne skin pimples",
    "ngozi": "skin rash eczema acne itching",
    "usingizi": "insomnia sleep nervous system",
    "wasiwasi": "anxiety stress nervous tension",
    "presha": "hypertension high blood pressure cardiovascular",
    "kisukari": "diabetes blood sugar metabolic",
    "pumu": "asthma breathing respiratory",
}


@dataclass
class DoctorSession:
    memory: list[dict[str, str]] = field(default_factory=list)
    turn_count: int = 0
    language: str | None = None
    symptom_query: str = ""
    answers: dict[str, str] = field(default_factory=dict)
    pending_question: str = ""
    asked_slots: dict[str, int] = field(default_factory=dict)
    last_question: str = ""
    final_given: bool = False
    urgent_warned: bool = False
    last_herbs: list[dict[str, Any]] = field(default_factory=list)


session_store: dict[str, DoctorSession] = {}
searcher: LocalHerbalSearch | None = None


def get_or_create_session(session_id: str) -> DoctorSession:
    if session_id not in session_store:
        session_store[session_id] = DoctorSession()
    return session_store[session_id]


def get_searcher(index_dir: str | None = None) -> LocalHerbalSearch:
    global searcher
    if searcher is None:
        kwargs = {"index_dir": Path(index_dir)} if index_dir else {}
        searcher = LocalHerbalSearch(**kwargs)
    return searcher


def chat_history_text(memory: list[dict[str, str]]) -> str:
    return "\n".join(
        f"USER: {item['user']}\nASSISTANT: {item['assistant']}" for item in memory[-6:]
    )


def conversation_messages(memory: list[dict[str, str]]) -> list[dict[str, str]]:
    messages = []
    for item in memory:
        messages.append({"role": "patient", "content": item["user"]})
        messages.append({"role": "doctor", "content": item["assistant"]})
    return messages


def wants_final(message: str) -> bool:
    lowered = message.lower()
    return any(trigger in lowered for trigger in FINAL_TRIGGERS)


IMAGE_REQUEST_MARKERS = (
    "picha", "onekana", "nionyeshe", "nioneshe", "ionyeshe", "onyesha picha",
    "show image", "show me", "photo", "picture", "display image", "image ya",
    "picha ya", "naomba picha", "onesha",
)


def wants_image(message: str) -> bool:
    lowered = message.lower()
    return any(marker in lowered for marker in IMAGE_REQUEST_MARKERS)


def images_response(
    session_id: str, language: str, herbs: list[dict[str, Any]], turn_count: int
) -> dict[str, Any]:
    """Structured image payload: every matching herb photo, per the frontend
    image contract ({type: 'images', images: [...]})."""
    images = []
    for herb in herbs:
        image = herb.get("image")
        if not image:
            continue
        images.append(
            {
                "id": f"{herb.get('slug', '')}_{image.get('image_index', 1)}",
                "name": herb.get("name", ""),
                "name_swahili": herb.get("name_swahili", ""),
                "alt": image.get("alt") or herb.get("name", ""),
                "mime_type": image.get("mime_type", "image/jpeg"),
                "data_uri": image.get("data_uri", ""),
                "source_url": image.get("source_url", ""),
            }
        )
    if images:
        answer = (
            f"Hizi hapa picha za mimea niliyokupendekeza ({', '.join(i['name'] for i in images)})."
            if language == "Swahili"
            else f"Here are the photos of the herbs I recommended ({', '.join(i['name'] for i in images)})."
        )
    else:
        answer = (
            "Samahani, sina picha ya mmea huu kwa sasa."
            if language == "Swahili"
            else "Sorry, I do not have a photo for this herb right now."
        )
    return {
        "type": "images",
        "session_id": session_id,
        "answer": answer,
        "doctor": answer,
        "language": language,
        "mode": "images",
        "turn_count": turn_count,
        "danger_signs": [],
        "conversation": [],
        "retrieved": [],
        "recommended_herbs": [],
        "recommended_image": images[0] if images else None,
        "images": images,
        "retrieval_query": "",
        "error": None,
    }


def has_symptom_intent(message: str) -> bool:
    lowered = message.lower()
    symptom_markers = (
        "naumwa",
        "naumia",
        "umwa",
        "naskia",
        "nasikia",
        "najiskia",
        "najisikia",
        "nina",
        "maumivu",
        "maumiv",
        "kifua",
        "kichwa",
        "tumbo",
        "mgongo",
        "mgogo",
        "kiuno",
        "kikohozi",
        "mafua",
        "homa",
        "naharisha",
        "kuhara",
        "choo cha maji",
        "kutapika",
        "kichefuchefu",
        "kizunguzungu",
        "kupumua",
        "usingizi",
        "kulala",
        "sijalala",
        "wasiwasi",
        "msongo",
        "huzuni",
        "uchovu",
        "nimechoka",
        "kufunga choo",
        "nimefunga choo",
        "choo kigumu",
        "kuvimbiwa",
        "kiungulia",
        "chunusi",
        "upele",
        "ngozi",
        "kuwasha",
        "muwasho",
        "jino",
        "meno",
        "sikio",
        "jicho",
        "macho",
        "hedhi",
        "kukojoa",
        "mkojo",
        "nguvu za kiume",
        "presha",
        "kisukari",
        "pumu",
        "vidonda",
        "jeraha",
        "kuvimba",
        "mgonjwa",
        "sijisikii vizuri",
        "pain",
        "ache",
        "hurt",
        "sore",
        "cough",
        "flu",
        "cold",
        "fever",
        "chest",
        "stomach",
        "diarrhea",
        "diarrhoea",
        "headache",
        "sleep",
        "insomnia",
        "anxiety",
        "anxious",
        "stress",
        "depress",
        "tired",
        "fatigue",
        "dizzy",
        "nausea",
        "vomit",
        "constipat",
        "heartburn",
        "rash",
        "itch",
        "acne",
        "skin",
        "wound",
        "swollen",
        "tooth",
        "ear",
        "eye",
        "period",
        "menstrual",
        "urinat",
        "urine",
        "sick",
        "unwell",
    )
    return any(marker in lowered for marker in symptom_markers)


def is_greeting(message: str) -> bool:
    lowered = message.lower().strip()
    lowered = lowered.strip("!?. ,")
    words = set(lowered.split())
    if len(words) > 5:
        return False
    return lowered in ENGLISH_GREETINGS or lowered in SWAHILI_GREETINGS or bool(
        words & (SWAHILI_GREETINGS | ENGLISH_GREETINGS)
    )


def greeting_language(message: str, detected_language: str) -> str:
    lowered = message.lower().strip("!?. ,")
    words = set(lowered.split())
    if lowered in SWAHILI_GREETINGS or words & SWAHILI_GREETINGS:
        return "Swahili"
    return detected_language


def greeting_response(language: str) -> str:
    if language == "Swahili":
        return (
            "Habari, karibu kwenye MediFlora AI. Mimi ni daktari msaidizi wa mitishamba. "
            "Unaweza kuniambia dalili zako au tatizo la kiafya unalotaka kushauriwa?"
        )
    return (
        "Hello, welcome to MediFlora AI. I am your herbal medicine assistant. "
        "You can tell me your symptoms or the health concern you want guidance on."
    )


def first_help_response(language: str) -> str:
    if language == "Swahili":
        return (
            "Nipo hapa kukusaidia kuhusu ushauri wa mitishamba kwa njia salama. "
            "Niambie dalili unazopata, zimeanza lini, na sehemu gani ya mwili ina tatizo."
        )
    return (
        "I am here to help with safe herbal guidance. "
        "Tell me your symptoms, when they started, and which part of the body is affected."
    )


def interview_prefix(language: str, safety_note: str, urgent: bool = False) -> str:
    if urgent:
        return f"{safety_note} "
    if language == "Swahili":
        return "Sawa, nimekupata. "
    return "I understand. "


def is_standard_safety_note(language: str, safety_note: str) -> bool:
    if language == "Swahili":
        return safety_note == "Kumbuka: ushauri huu hauchukui nafasi ya daktari."
    return safety_note == "Note: this advice does not replace medical care."


def retrieval_text_for_language(language: str, message: str, patient_answers: dict[str, str]) -> str:
    if language != "Swahili":
        details = f"\nPatient details: {json.dumps(patient_answers, ensure_ascii=False)}" if patient_answers else ""
        return f"{message}{details}"

    lowered = message.lower()
    expansions = [
        meaning
        for phrase, meaning in SWAHILI_MEDICAL_QUERY.items()
        if phrase in lowered
    ]
    if not expansions:
        expansions = ["herbal medicine clinical indications preparation dosage safety contraindications"]

    details = f"\nPatient details: {json.dumps(patient_answers, ensure_ascii=False)}" if patient_answers else ""
    return (
        "English retrieval query for a Swahili patient:\n"
        f"{'; '.join(expansions)}"
        f"{details}"
    )


SWAHILI_NUMBER_WORDS = {
    "moja": 1,
    "mbili": 2,
    "tatu": 3,
    "nne": 4,
    "tano": 5,
    "sita": 6,
    "saba": 7,
    "nane": 8,
    "tisa": 9,
    "kumi": 10,
}

SWAHILI_NEGATIONS = {
    "hapana",
    "sina",
    "si",
    "sio",
    "sijawahi",
    "hakuna",
    "la",
    "bado",
    "haina",
    "sinyonyeshi",
    "sijapata",
}

ENGLISH_NEGATIONS = {
    "no",
    "not",
    "none",
    "never",
    "without",
    "negative",
    "nope",
}

# Exact-token gender words (spelling variants handled separately below).
GENDER_WORDS = {
    # female
    "mwanamke": "female", "mwanamdke": "female", "mwanake": "female",
    "wanamke": "female", "manamke": "female",
    "female": "female", "woman": "female", "girl": "female", "lady": "female",
    "msichana": "female", "binti": "female", "dada": "female",
    "kike": "female", "mke": "female",
    # male
    "mwanaume": "male", "mwanamume": "male", "mwanamme": "male",
    "mwanaumme": "male", "mwaname": "male", "mwananaume": "male",
    "wanaume": "male", "mwanaume": "male", "manaume": "male",
    "male": "male", "man": "male", "boy": "male", "gentleman": "male",
    "mvulana": "male", "kijana": "male", "mume": "male",
    "kiume": "male", "dume": "male",
}

CORE_FINAL_SLOTS = ("duration", "severity", "age")
MAX_REPEAT_SLOT_QUESTIONS = 2


def normalized_text(text: str) -> str:
    return " ".join((text or "").lower().strip().split())


def choose_conversation_language(
    user_message: str,
    detected_language: str,
    session_language: str | None,
) -> str:
    tokens = tokenize(user_message)
    if tokens & SWAHILI_LANGUAGE_MARKERS:
        return "Swahili"
    if tokens & ENGLISH_LANGUAGE_MARKERS:
        return "English"
    return session_language or detected_language


def yes_no_value(text: str) -> str | None:
    lowered = normalized_text(text)
    tokens = tokenize(lowered)
    if tokens & (SWAHILI_NEGATIONS | ENGLISH_NEGATIONS):
        return "no"
    if any(word in lowered for word in ("ndiyo", "ndio", "yes", "yeah", "yep", "ipo", "ninayo", "natumia", "i do", "i have")):
        return "yes"
    return None


def extract_gender(text: str) -> str | None:
    lowered = normalized_text(text)
    tokens = tokenize(lowered)

    # explicit "jinsia ... kike/kiume" phrasing
    if re.search(r"jinsia\s*(?:ni|yangu\s*ni)?\s*(?:ya\s*)?ki[kj]e", lowered):
        return "female"
    if re.search(r"jinsia\s*(?:ni|yangu\s*ni)?\s*(?:ya\s*)?kiume", lowered):
        return "male"

    # exact token match (male checked first so "mwanamume" is not mis-scored)
    for word in tokens:
        if GENDER_WORDS.get(word) == "male":
            return "male"
    for word in tokens:
        if GENDER_WORDS.get(word) == "female":
            return "female"

    # prefix fallback for any spelling variant we did not enumerate:
    # "mwana...um/mume/mme" = male, "mwana...mke/mdke" = female.
    for word in tokens:
        if word.startswith(("mwanaum", "mwanamum", "mwanamm", "mwanaumm")):
            return "male"
        if word.startswith(("mwanamk", "mwanamdk", "mwanake")):
            return "female"
    return None


def extract_age(text: str, pending_question: str = "") -> str | None:
    lowered = normalized_text(text)
    age_patterns = (
        r"\b(?:n+amiaka|namiaka|nina\s*miaka|miaka)\s*(\d{1,3})\b",
        r"\b(?:nina|umri\s*wangu\s*ni|miaka)\s*(\d{1,3})\b",
        r"\b(\d{1,3})\s*(?:miaka|yrs|years|year|old)\b",
        r"\bage\s*(?:is|ni)?\s*(\d{1,3})\b",
    )
    for pattern in age_patterns:
        match = re.search(pattern, lowered)
        if match:
            age = int(match.group(1))
            if 0 < age < 120:
                return str(age)

    if pending_question == "age_gender":
        nums = [int(x) for x in re.findall(r"\b\d{1,3}\b", lowered)]
        plausible = [x for x in nums if 0 < x < 120]
        if plausible:
            return str(plausible[0])

    return None


def slot_was_asked(session: DoctorSession, slot: str) -> bool:
    return session.asked_slots.get(slot, 0) >= MAX_REPEAT_SLOT_QUESTIONS


def record_question(session: DoctorSession, slot: str, question: str) -> str:
    session.pending_question = slot
    session.last_question = question
    session.asked_slots[slot] = session.asked_slots.get(slot, 0) + 1
    return question


def has_minimum_for_final(session: DoctorSession) -> bool:
    return all(slot in session.answers for slot in CORE_FINAL_SLOTS)


def required_fields_collected(session: DoctorSession) -> bool:
    required = {"duration", "severity", "age", "gender", "chronic", "medication"}
    if session.answers.get("gender") == "female":
        required.add("pregnancy")
    return required.issubset(session.answers)


def should_move_to_final(session: DoctorSession, user_message: str, next_question: str | None) -> bool:
    if wants_final(user_message) and has_minimum_for_final(session):
        return True
    if next_question is None and required_fields_collected(session):
        return True
    if session.turn_count >= 6 and {"duration", "severity", "age", "gender"}.issubset(session.answers):
        return True
    return False


def contains_duration(text: str) -> bool:
    lowered = text.lower()
    return any(
        marker in lowered
        for marker in (
            "siku",
            "day",
            "days",
            "wiki",
            "week",
            "weeks",
            "mwezi",
            "month",
            "months",
            "leo",
            "jana",
            "asubuhi",
            "jioni",
            "imeanza",
            "zimeanza",
            "meanza",
            "zimeaza",
            "imeaza",
            "started",
            "since",
        )
    )


def severity_value(text: str) -> int | None:
    lowered = text.lower()
    for match in re.findall(r"\b\d{1,2}\b", lowered):
        value = int(match)
        if 1 <= value <= 10:
            return value

    tokens = tokenize(text)
    for word, value in SWAHILI_NUMBER_WORDS.items():
        if word in tokens:
            return value

    return None


def update_consultation_state(session: DoctorSession, message: str) -> None:
    lowered = normalized_text(message)
    tokens = tokenize(message)
    pending = session.pending_question

    if has_symptom_intent(message) and not session.symptom_query:
        session.symptom_query = message
        session.answers["symptom"] = message

    if contains_duration(message) or pending in {"duration", "duration_severity"}:
        if contains_duration(message):
            session.answers["duration"] = message

    sev = severity_value(message)
    has_numeric_digit = bool(re.search(r"\b\d{1,2}\b", lowered))
    has_severity_marker = any(
        word in lowered
        for word in ("10", "kati", "severity", "makali", "pain", "maumivu", "maumiv", "kiwango", "scale")
    )
    if sev is not None and (
        pending in {"severity", "duration_severity"}
        or has_severity_marker
        or (has_symptom_intent(message) and has_numeric_digit)
    ):
        session.answers["severity"] = str(sev)

    age = extract_age(message, pending)
    if age:
        session.answers["age"] = age

    gender = extract_gender(message)
    if gender:
        session.answers["gender"] = gender

    pregnancy_terms = (
        "pregnant",
        "pregnancy",
        "mjamzito",
        "ujauzito",
        "mimba",
    )
    breastfeeding_terms = (
        "breastfeeding",
        "breastfeed",
        "lactating",
        "kunyonyesha",
        "nanyonyesha",
        "ninanyonyesha",
        "unyonyeshaji",
    )
    if pending == "pregnancy" or any(word in lowered for word in pregnancy_terms + breastfeeding_terms):
        yn = yes_no_value(message)
        if yn == "no":
            session.answers["pregnancy"] = "no"
            session.answers.setdefault("breastfeeding", "no")
        else:
            if any(word in lowered for word in breastfeeding_terms):
                session.answers["breastfeeding"] = "yes"
                session.answers.setdefault("pregnancy", "no")
            if any(word in lowered for word in pregnancy_terms) or yn == "yes":
                session.answers.setdefault("pregnancy", "yes")

    chronic_terms = (
        "chronic",
        "ugonjwa",
        "sugu",
        "diabetes",
        "kisukari",
        "pressure",
        "presha",
        "hypertension",
        "figo",
        "kidney",
        "ini",
        "liver",
        "asthma",
        "pumu",
    )
    if pending == "chronic" or any(word in lowered for word in chronic_terms):
        yn = yes_no_value(message)
        if yn == "no":
            session.answers["chronic"] = "no"
        elif any(word in lowered for word in chronic_terms) or yn == "yes":
            session.answers["chronic"] = message

    medication_terms = (
        "medicine",
        "medication",
        "dawa",
        "allergy",
        "aleji",
        "mzizio",
        "panadol",
        "paracetamol",
        "warfarin",
        "insulin",
        "aspirin",
        "antibiotic",
    )
    if pending == "medication" or any(word in lowered for word in medication_terms):
        yn = yes_no_value(message)
        if yn == "no":
            session.answers["medication"] = "no"
        elif any(word in lowered for word in medication_terms) or yn == "yes":
            session.answers["medication"] = message


def next_consultation_question(session: DoctorSession, language: str, safety_needs_referral: bool) -> str | None:
    def ask(slot: str, sw: str, en: str) -> str | None:
        return record_question(session, slot, sw if language == "Swahili" else en)

    if "duration" not in session.answers and "severity" not in session.answers:
        return ask(
            "duration_severity",
            "Dalili zimeanza lini, na makali yake ni kiwango gani kati ya 1 hadi 10?",
            "When did the symptoms start, and how severe are they from 1 to 10?",
        )
    if "duration" not in session.answers:
        return ask("duration", "Dalili zimeanza lini?", "When did the symptoms start?")
    if "severity" not in session.answers:
        return ask("severity", "Makali ya maumivu ni kiwango gani kati ya 1 hadi 10?", "How severe is it from 1 to 10?")
    if "age" not in session.answers or "gender" not in session.answers:
        return ask("age_gender", "Una umri gani na jinsia yako ni ipi?", "How old are you, and what is your gender?")
    if session.answers.get("gender") == "female" and "pregnancy" not in session.answers:
        return ask("pregnancy", "Je, una ujauzito au unanyonyesha?", "Are you pregnant or breastfeeding?")
    if "chronic" not in session.answers:
        return ask("chronic", "Una ugonjwa sugu kama presha, kisukari, pumu, figo au ini?", "Do you have any chronic condition such as hypertension, diabetes, asthma, kidney or liver disease?")
    if "medication" not in session.answers:
        return ask("medication", "Kwa sasa unatumia dawa yoyote ya hospitali au una allergy yoyote?", "Are you currently taking any medication, or do you have any allergies?")
    if safety_needs_referral:
        return ask(
            "urgent",
            "Je, maumivu ni makali, yanakwenda mkononi/shingoni, unaishiwa pumzi, unatoka jasho sana au una kizunguzungu?",
            "Is the pain severe, spreading to the arm/neck, or associated with shortness of breath, sweating, or dizziness?",
        )

    session.pending_question = ""
    session.last_question = ""
    return None


def consultation_interview_response(language: str, safety_note: str, question: str) -> str:
    urgent = not is_standard_safety_note(language, safety_note)
    if not urgent:
        return question

    if language == "Swahili":
        return (
            f"{interview_prefix(language, safety_note, urgent)}"
            "Nahitaji taarifa chache ili nikushauri kwa usalama. "
            f"{question}"
        )

    return (
        f"{interview_prefix(language, safety_note, urgent)}"
        "I need a few details so I can guide you safely. "
        f"{question}"
    )


def urgent_response(language: str, safety_note: str) -> str:
    if language == "Swahili":
        return (
            f"{safety_note} "
            "Kwa dalili hii, si salama kupendekeza mtishamba kabla ya uchunguzi wa daktari. "
            "Tafadhali nenda kliniki/hospitali haraka au piga huduma ya dharura ikiwa maumivu ni makali, yanakwenda mkononi/shingoni, unaishiwa pumzi, unatoka jasho sana, au una kizunguzungu."
        )

    return (
        f"{safety_note} "
        "For this symptom, it is not safe to recommend an herb before medical assessment. "
        "Please seek urgent clinical care, especially if the pain is severe, spreads to the arm/neck, comes with shortness of breath, sweating, or dizziness."
    )


RED_FLAG_LABELS = {
    "chest_pain": {"sw": "Maumivu ya kifua", "en": "Chest pain"},
    "breathing": {"sw": "Kupumua kwa shida", "en": "Difficulty breathing"},
    "blood": {"sw": "Kutokwa na damu (kohozi/choo/mkojo)", "en": "Bleeding (cough/stool/urine)"},
    "severe_fever": {"sw": "Homa kali", "en": "High fever"},
    "high_fever": {"sw": "Homa ya juu (zaidi ya nyuzi 39)", "en": "High fever (above 39 C)"},
    "confusion": {"sw": "Kuchanganyikiwa au kupoteza fahamu", "en": "Confusion or fainting"},
    "severe_dehydration": {"sw": "Upungufu mkubwa wa maji mwilini", "en": "Severe dehydration"},
    "persistent_vomiting": {"sw": "Kutapika kusikoisha", "en": "Persistent vomiting"},
    "seizure": {"sw": "Degedege / kifafa", "en": "Seizure / convulsions"},
    "stiff_neck": {"sw": "Shingo ngumu", "en": "Stiff neck"},
    "infant": {"sw": "Mtoto mchanga (anahitaji daktari)", "en": "Young infant (needs a doctor)"},
    "pregnancy": {"sw": "Ujauzito (tahadhari ya dawa)", "en": "Pregnancy (medication caution)"},
}


def red_flag_labels(danger_signs: list[str], language: str) -> list[str]:
    key = "sw" if language == "Swahili" else "en"
    return [RED_FLAG_LABELS[d][key] for d in danger_signs if d in RED_FLAG_LABELS]


def likelihood_from_score(score: float, language: str) -> str:
    if language == "Swahili":
        if score >= 0.85:
            return "Kubwa"
        if score >= 0.80:
            return "Wastani"
        return "Ndogo"
    if score >= 0.85:
        return "High"
    if score >= 0.80:
        return "Moderate"
    return "Low"


def build_differential(results: list[dict[str, Any]], language: str, limit: int = 3) -> list[dict[str, Any]]:
    """Ranked possible conditions, derived ONLY from the retrieved condition
    pages (never invented). Likelihood comes from the retrieval score."""
    conditions: list[dict[str, Any]] = []
    seen = set()
    for item in results:
        if item.get("page_type") != "condition":
            continue
        slug = item.get("slug", "")
        title = item.get("title", "")
        if not title or slug in seen:
            continue
        # skip meta "perspective" pages (Ayurvedic / TCM overviews) - they are
        # not real differential diagnoses.
        lowered_title = title.lower()
        if "perspective" in lowered_title or ":" in title:
            continue
        seen.add(slug)
        score = float(item.get("reranked_score", item.get("score", 0.0)) or 0.0)
        conditions.append(
            {
                "condition": title,
                "likelihood": likelihood_from_score(score, language),
                "reason": (
                    "Inalingana na dalili ulizoeleza kwenye knowledge base."
                    if language == "Swahili"
                    else "Matches the symptoms you described, from the knowledge base."
                ),
                "score": round(score, 4),
            }
        )
        if len(conditions) >= limit:
            break
    return conditions


def build_context(results: list[dict[str, Any]]) -> str:
    blocks = []
    for item in results:
        text = concise(item.get("text", ""), DEFAULT_CONTEXT_CHARS_PER_CHUNK)
        blocks.append(
            "\n".join(
                [
                    f"Title: {item.get('title')}",
                    f"Type: {item.get('page_type')}",
                    f"Section: {item.get('section_type', '')}",
                    f"URL: {item.get('url', '')}",
                    f"Text: {text}",
                ]
            )
        )
    return "\n\n---\n\n".join(blocks)


def herb_payload(page: dict[str, Any]) -> dict[str, Any]:
    slug = page.get("slug", "")
    # local herbs carry their own Swahili names + availability; herbalreality
    # herbs get theirs from the swahili_names dictionary.
    kiswahili_names = page.get("kiswahili_names") or []
    sw_name = ", ".join(kiswahili_names) if kiswahili_names else herb_swahili(slug)
    availability = page.get("availability_sw") or availability_swahili(slug)
    payload = {
        "name": page.get("title", ""),
        "name_swahili": sw_name,
        "slug": slug,
        "source": page.get("source", "herbalreality"),
        "tanzania_available": is_tanzania_common(slug),
        "availability_sw": availability,
        "scientific_name": page.get("botanical_name", "") or scientific_name(slug),
        "conditions_treated": concise(page.get("indications", ""), 300),
        # honest provenance instead of a fabricated evidence grade
        "source_label": (
            "Utafiti wa tiba asili Tanzania (jadi)" if page.get("source") == "local"
            else "Herbal reference (herbalreality)"
        ),
        "summary": concise(page.get("summary", ""), 350),
        "preparation": concise(page.get("preparation", "") or page.get("indications", ""), 700),
        "dosage": concise(page.get("dosage", ""), 500),
        "safety": concise(page.get("safety", ""), 600),
        "contraindications": concise(page.get("contraindications", ""), 500),
        "habitat": concise(page.get("habitat", ""), 300),
    }

    image = get_image_payload("herb", slug)
    if image:
        payload["image"] = image

    return payload


def candidate_herbs(
    results: list[dict[str, Any]],
    limit: int = 3,
    boost_slugs: list[str] | None = None,
) -> list[dict[str, Any]]:
    herbs = []
    seen = set()
    # allow a couple of extra slots so injected Tanzania-first herbs do not
    # crowd out genuinely retrieved matches.
    hard_limit = limit + (2 if boost_slugs else 0)

    def add_page(page: dict[str, Any] | None) -> None:
        if not page:
            return

        slug = page.get("slug", "")
        if not slug or slug in seen or len(herbs) >= hard_limit:
            return

        herbs.append(herb_payload(page))
        seen.add(slug)

    # Tanzania-first: inject cheap locally-available herbs indicated for this
    # complaint, so they become real candidates (they rank first via local_rank).
    for slug in boost_slugs or []:
        add_page(get_page("herb", slug))

    for item in results:
        if item.get("page_type") != "herb":
            continue

        slug = item.get("slug", "")
        if not slug or slug in seen:
            continue

        add_page(get_page("herb", slug))
        if len(herbs) >= limit:
            break

    if len(herbs) < limit:
        for item in results:
            if item.get("page_type") != "condition":
                continue

            condition = get_page("condition", item.get("slug", ""))
            if not condition:
                continue

            for name in condition.get("related_herbs", []):
                add_page(find_herb_by_name(name))
                if len(herbs) >= limit:
                    break

            if len(herbs) >= limit:
                break

    # Tanzania-first: keep retrieval relevance order, but float herbs a patient
    # can actually obtain locally (and that have a photo) to the top.
    def local_rank(herb: dict[str, Any]) -> tuple[int, int]:
        return (
            0 if herb.get("tanzania_available") else 1,
            0 if herb.get("image") else 1,
        )

    herbs.sort(key=local_rank)
    return herbs


def follow_up_question(language: str, turn_count: int) -> str:
    options = FOLLOW_UPS[language]
    return options[min(turn_count, len(options) - 1)]


def structured_interview_response(language: str, message: str, safety_note: str, question: str) -> str:
    urgent = not is_standard_safety_note(language, safety_note)
    if not urgent:
        return question

    if language == "Swahili":
        return (
            f"{interview_prefix(language, safety_note, urgent)}"
            "Nahitaji taarifa chache ili nikushauri kwa usalama. "
            f"{question}"
        )

    return (
        f"{interview_prefix(language, safety_note, urgent)}"
        "I need a few details so I can guide you safely. "
        f"{question}"
    )


def structured_final_response(
    language: str,
    herbs: list[dict[str, Any]],
    safety_note: str,
    patient_answers: dict[str, str] | None = None,
) -> str:
    patient_answers = patient_answers or {}
    summary = patient_summary(patient_answers, language)
    hospital_warning = hospital_warning_text(language, patient_answers)
    diarrhea_advice = diarrhea_support_text(language, patient_answers)

    if not herbs:
        if language == "Swahili":
            return (
                f"{safety_note}\n\n"
                f"Muhtasari: {summary}\n\n"
                "Sijapata pendekezo salama la mtishamba linalolingana wazi kutoka kwenye knowledge base kwa maelezo haya. "
                "Ni bora kuonana na mtoa huduma wa afya au herbalist mwenye sifa.\n\n"
                f"{hospital_warning}"
            )

        return (
            f"{safety_note}\n\n"
            f"Summary: {summary}\n\n"
            "I could not find a clearly safe matching herb in the knowledge base for this description. "
            "Please consult a qualified healthcare provider or medical herbalist.\n\n"
            f"{hospital_warning}"
        )

    herb = herbs[0]
    preparation = concise(herb.get("preparation", ""), 650)
    dosage = concise(herb.get("dosage", ""), 350)
    safety = concise(herb.get("safety", "") or herb.get("contraindications", ""), 500)

    if patient_answers.get("gender") == "male" and any(
        marker in safety.lower()
        for marker in ("pregnancy", "pregnant", "lactation", "breastfeeding", "ujauzito", "kunyonyesha")
    ):
        safety = ""

    if normalize_for_compare(preparation) == normalize_for_compare(dosage):
        dosage = ""

    if language == "Swahili":
        prep_text = to_swahili_field(preparation) or "Maelezo ya maandalizi hayajapatikana wazi kwenye knowledge base."
        if dosage:
            dosage_text = to_swahili_field(dosage)
        elif any(marker in prep_text.lower() for marker in ("dozi", "g/kwa siku", "ml kwa siku")):
            dosage_text = "Dozi imejumuishwa kwenye sehemu ya maandalizi hapo juu."
        else:
            dosage_text = "Dozi haijathibitishwa wazi kwenye knowledge base; tumia chini ya ushauri wa mtaalamu."
        safe_text = (
            to_swahili_field(safety)
            or "Epuka kama una allergy, una ugonjwa sugu, au unatumia dawa za hospitali bila ushauri wa mtaalamu."
        )
        pregnancy_note = ""
        if patient_answers.get("gender") == "female" and patient_answers.get("pregnancy") in {None, "yes"}:
            pregnancy_note = "\n\nUjauzito/kunyonyesha: Epuka kutumia bila ushauri wa daktari au herbalist mwenye sifa."
        return (
            f"{safety_note}\n\n"
            f"Muhtasari: {summary}\n\n"
            "Hisia ya awali: hii si diagnosis ya uhakika, lakini knowledge base imepata chaguo linaloweza kuendana na maelezo yako.\n\n"
            f"Mmea uliopendekezwa: {herb['name']}.\n\n"
            "Sababu: umeonekana kwenye knowledge base kama chaguo linalohusiana na dalili ulizotaja. "
            "Hili ni pendekezo la kielimu, si uthibitisho wa tiba.\n\n"
            f"Maandalizi: {prep_text}\n\n"
            f"Dozi: {dosage_text}\n\n"
            f"Tahadhari: {safe_text}"
            f"{pregnancy_note}"
            f"{diarrhea_advice}\n\n"
            f"{hospital_warning}"
        )

    safe_text = (
        safety
        or "Avoid use if you have allergies, chronic illness, or take medication unless guided by a qualified professional."
    )
    dosage_text = dosage or "Dosage is not clearly confirmed in the knowledge base; use only with qualified guidance."

    return (
        f"{safety_note}\n\n"
        f"Summary: {summary}\n\n"
        "Preliminary impression: this is not a confirmed diagnosis, but the knowledge base found an educational herbal option that may match your description.\n\n"
        f"Recommended herb: {herb['name']}.\n\n"
        f"Why: {herb.get('summary') or 'It was retrieved as related to your symptoms.'}\n\n"
        f"Preparation/use: {preparation or 'Preparation details were not clearly available in the data.'}\n\n"
        f"Dosage: {dosage_text}\n\n"
        f"Safety: {safe_text}\n\n"
        f"{diarrhea_advice}\n\n"
        f"{hospital_warning}"
    )


def normalize_for_compare(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


def patient_summary(patient_answers: dict[str, str], language: str) -> str:
    parts = []
    symptom = patient_answers.get("symptom")
    if symptom:
        parts.append(symptom)
    if patient_answers.get("duration"):
        parts.append(
            f"muda: {patient_answers['duration']}"
            if language == "Swahili"
            else f"duration: {patient_answers['duration']}"
        )
    if patient_answers.get("severity"):
        parts.append(
            f"ukali: {patient_answers['severity']}/10"
            if language == "Swahili"
            else f"severity: {patient_answers['severity']}/10"
        )
    if patient_answers.get("age"):
        parts.append(
            f"umri: {patient_answers['age']}"
            if language == "Swahili"
            else f"age: {patient_answers['age']}"
        )
    if patient_answers.get("gender"):
        gender = patient_answers["gender"]
        if language == "Swahili":
            gender = "mwanamke" if gender == "female" else "mwanaume"
            parts.append(f"jinsia: {gender}")
        else:
            parts.append(f"gender: {gender}")
    fallback = "dalili ulizoeleza kwenye mazungumzo" if language == "Swahili" else "symptoms described during the consultation"
    return "; ".join(parts) if parts else fallback


def combined_patient_text(patient_answers: dict[str, str]) -> str:
    return " ".join(str(value) for value in patient_answers.values()).lower()


def has_diarrhea_context(patient_answers: dict[str, str]) -> bool:
    text = combined_patient_text(patient_answers)
    return any(marker in text for marker in ("kuhara", "naharisha", "diarrhea", "diarrhoea", "choo cha maji"))


def diarrhea_support_text(language: str, patient_answers: dict[str, str]) -> str:
    if not has_diarrhea_context(patient_answers):
        return ""
    if language == "Swahili":
        return "\n\nMsaada wa awali kwa kuharisha: kunywa maji ya kutosha au ORS kidogo kidogo mara kwa mara ili kuzuia upungufu wa maji mwilini."
    return "For diarrhea support: take frequent small sips of fluids or ORS to reduce dehydration risk."


def hospital_warning_text(language: str, patient_answers: dict[str, str]) -> str:
    text = combined_patient_text(patient_answers)
    danger_markers = (
        "kuhara", "naharisha", "diarrhea", "diarrhoea", "damu", "blood",
        "homa kali", "high fever", "kizunguzungu", "dizzy", "dizziness",
        "udhaifu", "weakness", "kutapika", "vomiting", "kupumua",
        "breathing", "maumivu ya kifua", "chest pain",
    )
    has_danger_context = any(marker in text for marker in danger_markers)
    if language == "Swahili":
        base = (
            "Muone daktari/kliniki haraka kama dalili zinaendelea au zinazidi, au ukipata damu kwenye choo, homa kali, "
            "kizunguzungu kikali, udhaifu mkubwa, kutapika sana, kupumua kwa shida, au maumivu makali ya kifua."
        )
        return base if has_danger_context else (
            "Kama dalili zinaendelea, zinazidi, au una dalili hatari kama kupumua kwa shida, maumivu makali ya kifua, damu, au homa kali, muone daktari/kliniki haraka."
        )
    base = (
        "Seek clinic/hospital care promptly if symptoms continue or worsen, or if you develop blood in stool, high fever, "
        "severe dizziness, severe weakness, persistent vomiting, breathing difficulty, or severe chest pain."
    )
    return base if has_danger_context else (
        "If symptoms continue, worsen, or you develop danger signs such as breathing difficulty, severe chest pain, bleeding, or high fever, seek clinical care promptly."
    )


def concise(text: str, limit: int) -> str:
    text = " ".join((text or "").split())
    noise_markers = (" Contents Open all ", " References ", " Related herbs ")

    for marker in noise_markers:
        if marker in text:
            text = text.split(marker, 1)[0].strip()

    if len(text) <= limit:
        return text

    return text[:limit].rsplit(" ", 1)[0].strip() + "..."


def to_swahili_field(text: str) -> str:
    text = " ".join((text or "").split())
    long_pregnancy = "Herbs are generally best-avoided in pregnancy"
    if long_pregnancy in text:
        text = text.split(long_pregnancy, 1)[0].strip()
        if not text:
            return "Epuka wakati wa ujauzito au kunyonyesha isipokuwa chini ya ushauri wa mtaalamu."
    replacements = {
        "Preperation and dosage:": "Maandalizi na dozi:",
        "Preparation and dosage:": "Maandalizi na dozi:",
        "Preparation:": "Maandalizi:",
        "Preparations:": "Maandalizi:",
        "Dosage:": "Dozi:",
        "Safety:": "Usalama:",
        "Dried herb": "Mmea uliokaushwa",
        "Tincture": "Tinktcha",
        "Infusion": "Chai/infusion",
        "Decoction": "Mchemsho",
        "decoction": "decoction/mchemsho",
        "daily": "kwa siku",
        "per day": "kwa siku",
        "Root": "Mzizi",
        "Leaf": "Jani",
        "Flower": "Ua",
        "Avoid in pregnancy and lactation": "Epuka wakati wa ujauzito na kunyonyesha",
        "Interactions": "Mwingiliano na dawa",
        "Contraindications": "Watu/hali zinazopaswa kuepuka",
        "Use with children under": "Matumizi kwa watoto chini ya",
        "is not recommended": "hayapendekezwi",
    }

    for english, swahili in replacements.items():
        text = text.replace(english, swahili)

    return text.strip(" :-")


PREGNANCY_RISK_MARKERS = (
    "pregnan", "lactation", "breastfeed", "ujauzito", "kunyonyesha",
    "emmenagogue", "abortifacient", "teratogen", "miscarriage", "uterine stimulant",
)

CHILD_RISK_MARKERS = (
    "children under", "not recommended for children", "not suitable for children",
    "under 12", "under 18", "watoto chini",
)

CHRONIC_RISK_MAP = {
    "kidney": ("kidney", "renal", "figo"),
    "liver": ("liver", "hepatic", "ini"),
    "hypertension": ("hypertension", "high blood pressure", "presha", "shinikizo"),
    "diabetes": ("diabetes", "blood sugar", "hypoglyc", "kisukari"),
    "heart": ("cardiac", "heart condition", "arrhythmia", "moyo"),
}


def _herb_risk_text(herb: dict[str, Any]) -> str:
    return " ".join(
        str(herb.get(key, "") or "") for key in ("safety", "contraindications")
    ).lower()


def patient_age(answers: dict[str, str]) -> int | None:
    try:
        return int(answers.get("age", ""))
    except (TypeError, ValueError):
        return None


def filter_herbs_for_patient(
    herbs: list[dict[str, Any]], answers: dict[str, str]
) -> tuple[list[dict[str, Any]], list[str]]:
    """Hard safety filter: remove herbs contraindicated for THIS patient
    (pregnancy/breastfeeding, young children, declared chronic conditions).

    Returns (allowed_herbs, exclusion_notes). This runs in code, before the
    LLM ever sees the herbs, so a hallucination cannot bypass it.
    """
    pregnant_or_bf = answers.get("pregnancy") == "yes" or answers.get("breastfeeding") == "yes"
    age = patient_age(answers)
    chronic_text = str(answers.get("chronic", "")).lower()
    active_chronic = [
        label
        for label, markers in CHRONIC_RISK_MAP.items()
        if chronic_text not in ("", "no") and any(m in chronic_text for m in markers)
    ]

    allowed: list[dict[str, Any]] = []
    excluded: list[str] = []
    for herb in herbs:
        risk = _herb_risk_text(herb)
        name = herb.get("name", "?")
        if pregnant_or_bf:
            # Positive-evidence rule: during pregnancy/breastfeeding a herb is
            # allowed ONLY if its safety text explicitly says it is safe then.
            # "No data" is treated as unsafe - that is what a real doctor does.
            explicitly_safe = any(
                phrase in risk
                for phrase in (
                    "safe in pregnancy",
                    "safe during pregnancy",
                    "safe in lactation",
                    "safe during breastfeeding",
                    "safe while breastfeeding",
                    "considered safe for pregnancy",
                )
            )
            if not explicitly_safe:
                excluded.append(f"{name}: no established pregnancy/breastfeeding safety data")
                continue
        if age is not None and age < 12:
            # Children also need positive evidence: adult dosing must never be
            # extrapolated downwards. No explicit child guidance -> exclude.
            child_safe = any(
                phrase in risk
                for phrase in (
                    "safe for children",
                    "suitable for children",
                    "children over",
                    "can be used for children",
                    "gentle enough for children",
                )
            )
            if not child_safe or any(marker in risk for marker in CHILD_RISK_MARKERS):
                excluded.append(f"{name}: no established dosing/safety for a child of {age}")
                continue
        blocked = next(
            (c for c in active_chronic if any(m in risk for m in CHRONIC_RISK_MAP[c])),
            None,
        )
        if blocked:
            excluded.append(f"{name}: interacts with patient's {blocked} condition")
            continue
        allowed.append(herb)
    return allowed, excluded


def allowed_herbs_block(herbs: list[dict[str, Any]]) -> str:
    if not herbs:
        return "(No herb matched safely in the knowledge base. Do NOT name any herb.)"
    blocks = []
    for herb in herbs:
        sw_name = herb.get("name_swahili") or herb_swahili(herb.get("slug", ""))
        name_line = f"- Herb: {herb.get('name', '')}"
        if sw_name:
            name_line += f" (Kiswahili: {sw_name})"
        tz = "YES - easy to get in Tanzania" if herb.get("tanzania_available") else "check local availability"
        blocks.append(
            "\n".join(
                [
                    name_line,
                    f"  Available in Tanzania: {tz}",
                    f"  Where to find (Kiswahili): {herb.get('availability_sw', '') or 'not specified'}",
                    f"  Why/summary: {concise(herb.get('summary', ''), 300) or 'not specified'}",
                    f"  Preparation: {concise(herb.get('preparation', ''), 500) or 'not available in knowledge base'}",
                    f"  Dosage: {concise(herb.get('dosage', ''), 300) or 'not available in knowledge base'}",
                    f"  Safety/contraindications: {concise(herb.get('safety', '') or herb.get('contraindications', ''), 400) or 'not specified'}",
                ]
            )
        )
    return "\n".join(blocks)


PATIENT_FIELD_LABELS = {
    "symptom": "symptoms",
    "duration": "duration",
    "severity": "severity (1-10)",
    "age": "age",
    "gender": "gender",
    "pregnancy": "pregnant",
    "breastfeeding": "breastfeeding",
    "chronic": "chronic disease",
    "medication": "medication/allergies",
}


def patient_state_block(answers: dict[str, str]) -> tuple[str, str]:
    """Returns (known_details, still_missing) summaries for the system prompt."""
    known = [
        f"- {label}: {answers[key]}"
        for key, label in PATIENT_FIELD_LABELS.items()
        if answers.get(key)
    ]
    required = ["symptom", "duration", "severity", "age", "gender", "chronic", "medication"]
    if answers.get("gender") == "female":
        required.insert(5, "pregnancy")
    missing = [PATIENT_FIELD_LABELS[k] for k in required if not answers.get(k)]
    return (
        "\n".join(known) or "- nothing recorded yet",
        ", ".join(missing) or "none - everything needed is collected",
    )


def build_doctor_messages(
    language: str,
    mode: str,
    session: "DoctorSession",
    user_message: str,
    context: str,
    safety_note: str,
    herbs: list[dict[str, Any]],
    excluded_notes: list[str],
) -> list[dict[str, str]]:
    """Full chat-message conversation for the LLM: a real doctor's consult.

    The system prompt carries the consultation state (so the model never
    re-asks answered questions) and the code-filtered allowed-herbs list
    (so it cannot recommend anything unsafe for this patient).
    """
    known, missing = patient_state_block(session.answers)
    allowed_names = ", ".join(h.get("name", "") for h in herbs) or "(none)"
    excluded_text = "\n".join(f"- {n}" for n in excluded_notes) or "- none"

    if mode == "interview":
        phase_task = (
            "PHASE: INTERVIEW. Reply like a real doctor mid-consultation: briefly acknowledge what the "
            "patient just said (one short empathetic sentence), then ask exactly ONE question chosen from "
            "the STILL MISSING list, most clinically important first. Never re-ask known details. "
            "2-3 short sentences total. No herb recommendation yet. If the patient asked a question, "
            "answer it briefly first, then ask your one question."
        )
    else:
        phase_task = (
            "PHASE: FINAL RECOMMENDATION. Give the full consultation result like a real doctor, in this order: "
            "(1) short warm summary of the patient's details; "
            "(2) POSSIBLE CONDITIONS ranked by likelihood (High/Moderate/Low) with a one-line reason each - make "
            "clear this is NOT a confirmed diagnosis; "
            "(3) recommend the 2-3 BEST-matched herbs from the ALLOWED list, as a ranked list (1, 2, 3). Choose the "
            "herbs that genuinely fit the symptoms - do NOT default to the same herb every time, and do not always "
            "lead with ginger. Prefer herbs marked 'Available in Tanzania: YES' when they fit equally well. For EACH "
            "herb give: its Kiswahili name (when provided), why it fits this patient, where to find it in Tanzania, "
            "the exact preparation, and the exact dosage (or say it is not clearly recorded - never invent one); "
            "(4) personalised safety cautions for this patient's age, gender, and conditions; "
            "(5) close by telling the patient to see a doctor/clinic if it does not improve in a few days or worsens, "
            "and list the specific danger signs that mean go to hospital now. Warm, clear, practical."
        )

    system = f"""You are Daktari MediFlora, an experienced, warm Tanzanian herbal-medicine doctor holding a live consultation.

LANGUAGE: Reply ONLY in {language}. {"Use natural, fluent Tanzanian Swahili - the kind a caring doctor in Dar es Salaam uses. NEVER answer in English. Glossary: 'dawa' = prescribed medicine (never narcotics); allergy = 'aleji' or 'mzio'; dosage = 'dozi'; preparation = 'maandalizi'; chronic disease = 'ugonjwa sugu'; 'kufunga choo'/'kuvimbiwa'/'choo kigumu' = constipation (NOT diarrhoea); 'kuharisha'/'choo cha maji' = diarrhoea." if language == "Swahili" else "Use clear, warm, professional English."}

PATIENT DETAILS ALREADY KNOWN (never ask these again):
{known}

STILL MISSING: {missing}

{phase_task}

SAFETY & GROUNDING RULES (absolute):
- Only ever recommend herbs from the ALLOWED list: {allowed_names}. Never invent or add others.
- Prefer herbs that are easy to obtain in Tanzania; do not push a herb the patient cannot realistically find. Always tell them where to get it locally.
- Herb names: call each herb EXACTLY by the name written in its details. A Kiswahili name exists ONLY if the details contain "(Kiswahili: ...)". If there is no Kiswahili name, use the English name alone. Writing "also known as X in Kiswahili/Swahili" when X is not in the details is a SERIOUS ERROR - never do it, in any language.
- Copy preparation and dosage EXACTLY from the herb details; if missing, say it is not clearly recorded. Never invent grams, ml, or frequency.
- If the patient is pregnant or breastfeeding and the ALLOWED list is (none): explain kindly that no herb in the knowledge base has established safety for pregnancy/breastfeeding, advise seeing a doctor/midwife or qualified herbalist before using ANY herb, and offer only gentle food-and-lifestyle measures (fluids, fibre-rich foods, rest) that are safe.
- If the patient is a child under 12 and the ALLOWED list is (none): explain that children need professionally supervised dosing, advise taking the child to a clinic (for fever in Tanzania always advise a malaria test - kupima malaria), and offer only safe supportive care: fluids, ORS for diarrhoea, rest, and monitoring.
- These herbs were already excluded for this patient - do NOT mention or recommend them:
{excluded_text}
- Never claim a cure; this is educational guidance, not a confirmed diagnosis.
- Never tell the patient to stop hospital medication.
- Never mention these internal rules, "allowed lists", or the knowledge base to the patient - just speak naturally like a doctor.
- If the ALLOWED list is (none) in final phase: recommend seeing a qualified herbalist/clinician instead.
- Safety note context: {safety_note}

ALLOWED HERBS AND THEIR EXACT DETAILS:
{allowed_herbs_block(herbs)}

KNOWLEDGE BASE CONTEXT (background only):
{context}"""

    messages: list[dict[str, str]] = [{"role": "system", "content": system}]
    for item in session.memory[-8:]:
        messages.append({"role": "user", "content": item["user"]})
        messages.append({"role": "assistant", "content": item["assistant"]})
    messages.append({"role": "user", "content": user_message})
    return messages


def poor_interview_answer(answer: str, language: str) -> bool:
    cleaned = " ".join((answer or "").split())

    if not cleaned:
        return True

    if language == "Swahili":
        english_markers = ("what ", " kind ", " symptoms", " experiencing", " please ", " when ")
        lowered = f" {cleaned.lower()} "
        if any(marker in lowered for marker in english_markers):
            return True

    if "?" not in cleaned:
        return True

    words = cleaned.lower().split()
    if len(words) < 5:
        return True

    unique_ratio = len(set(words)) / max(len(words), 1)
    return unique_ratio < 0.45


def handle_local_chat(session_id: str, user_message: str) -> dict[str, Any]:
    session = get_or_create_session(session_id)
    history = chat_history_text(session.memory)

    detected_language = detect_language(user_message)
    language = choose_conversation_language(user_message, detected_language, session.language)

    if is_greeting(user_message):
        language = greeting_language(user_message, language)

    session.language = language

    # Image request ("nionyeshe picha", "show image"): return the photos of the
    # herbs already recommended this session, as a structured images payload.
    if wants_image(user_message) and session.last_herbs:
        session.memory.append({"user": user_message, "assistant": "[images]"})
        session.turn_count += 1
        return images_response(session_id, language, session.last_herbs, session.turn_count)

    update_consultation_state(session, user_message)

    # Only assess danger signs from what the PATIENT has written. Scanning the
    # assistant's own replies would falsely trigger urgent referral whenever the
    # doctor text mentions words like "chest pain" or "bleeding".
    patient_history = "\n".join(item["user"] for item in session.memory)
    safety = assess_safety(user_message + "\n" + patient_history)

    # High fever in a young child (or any 'mtoto' consult) is an emergency in
    # Tanzania - malaria must be ruled out at a clinic before herbal support.
    child_age = patient_age(session.answers)
    child_context = (child_age is not None and child_age < 12) or "mtoto" in (
        user_message + " " + patient_history
    ).lower()
    if "severe_fever" in safety.danger_signs and child_context:
        safety.needs_urgent_referral = True
    safety_note = referral_text(language) if safety.needs_urgent_referral else (
        "Kumbuka: ushauri huu hauchukui nafasi ya daktari." if language == "Swahili"
        else "Note: this advice does not replace medical care."
    )

    if is_greeting(user_message):
        answer = greeting_response(language)
        session.memory.append({"user": user_message, "assistant": answer})
        session.turn_count += 1
        print("Doctor greeting answer:", answer, flush=True)

        return {
            "session_id": session_id,
            "answer": answer,
            "doctor": answer,
            "language": language,
            "mode": "greeting",
            "turn_count": session.turn_count,
            "danger_signs": [],
            "conversation": conversation_messages(session.memory[-6:]),
            "retrieved": [],
            "recommended_herbs": [],
            "retrieval_query": "",
        }

    if not session.symptom_query and not session.answers and not has_symptom_intent(user_message):
        answer = first_help_response(language)
        session.memory.append({"user": user_message, "assistant": answer})
        session.turn_count += 1
        print("Doctor intake answer:", answer, flush=True)

        return {
            "session_id": session_id,
            "answer": answer,
            "doctor": answer,
            "language": language,
            "mode": "intake",
            "turn_count": session.turn_count,
            "danger_signs": [],
            "conversation": conversation_messages(session.memory[-6:]),
            "retrieved": [],
            "recommended_herbs": [],
            "recommended_image": None,
            "retrieval_query": "",
        }

    # Danger signs: warn clearly ONCE, then continue the consultation like a
    # real doctor (the safety note stays woven into every later LLM turn).
    if safety.needs_urgent_referral and not session.urgent_warned:
        session.urgent_warned = True
        urgent_question = next_consultation_question(session, language, True)

        if urgent_question:
            answer = consultation_interview_response(language, safety_note, urgent_question)
            session.memory.append({"user": user_message, "assistant": answer})
            session.turn_count += 1
            print("Doctor urgent interview answer:", answer, flush=True)

            return {
                "session_id": session_id,
                "answer": answer,
                "doctor": answer,
                "language": language,
                "mode": "urgent_interview",
                "turn_count": session.turn_count,
                "danger_signs": safety.danger_signs,
                "red_flags": red_flag_labels(safety.danger_signs, language),
                "type": "medical_response",
                "conversation": conversation_messages(session.memory[-6:]),
                "retrieved": [],
                "recommended_herbs": [],
                "images": [],
                "retrieval_query": "",
            }

        answer = urgent_response(language, safety_note)
        session.memory.append({"user": user_message, "assistant": answer})
        session.turn_count += 1
        print("Doctor urgent answer:", answer, flush=True)

        return {
            "session_id": session_id,
            "answer": answer,
            "doctor": answer,
            "language": language,
            "mode": "urgent_referral",
            "turn_count": session.turn_count,
            "danger_signs": safety.danger_signs,
            "red_flags": red_flag_labels(safety.danger_signs, language),
            "type": "medical_response",
            "conversation": conversation_messages(session.memory[-6:]),
            "retrieved": [],
            "recommended_herbs": [],
            "images": [],
            "retrieval_query": "",
        }

    base_query = session.symptom_query or user_message
    patient_notes = json.dumps(session.answers, ensure_ascii=False) if session.answers else ""
    query = smart_rewrite_for_retrieval(base_query, history, patient_notes)

    retrieval_k = int(os.getenv("GREEN_CURE_RETRIEVAL_K", str(DEFAULT_RETRIEVAL_K)))
    results = get_searcher().search(query, k=retrieval_k, include_images=False)
    boost_slugs = tanzania_first_slugs(f"{query} {session.symptom_query} {user_message}")
    herbs = candidate_herbs(results, boost_slugs=boost_slugs)
    herbs, excluded_notes = filter_herbs_for_patient(herbs, session.answers)
    if excluded_notes:
        logger.info("Herbs excluded for patient session=%s: %s", session_id, excluded_notes)

    next_question = next_consultation_question(session, language, False)
    final_mode = should_move_to_final(session, user_message, next_question)
    mode = "final" if final_mode else "interview"

    logger.info(
        "RAG retrieved session=%s k=%s results=%s",
        session_id,
        retrieval_k,
        [
            {
                "title": item.get("title"),
                "section": item.get("section_type"),
                "score": round(item.get("score", 0.0), 4),
                "reranked": round(item.get("reranked_score", 0.0), 4),
            }
            for item in results
        ],
    )

    print(
        "RAG retrieved:",
        [
            {
                "title": item.get("title"),
                "section": item.get("section_type"),
                "reranked": round(item.get("reranked_score", 0.0), 4),
            }
            for item in results
        ],
        flush=True,
    )

    context = build_context(results)
    messages = build_doctor_messages(
        language, mode, session, user_message, context, safety_note, herbs, excluded_notes
    )

    if mode == "interview" and os.getenv("GREEN_CURE_USE_LLM_FOR_INTERVIEW", "1") != "1":
        llm_answer = ""
    elif mode == "final" and os.getenv("GREEN_CURE_USE_LLM_FOR_FINAL", "1") != "1":
        llm_answer = ""
    else:
        try:
            max_tokens = 220 if mode == "interview" else 900
            llm_answer = get_local_llm().chat(messages, max_tokens=max_tokens)
        except Exception as exc:
            logger.warning("LLM generation failed; using structured fallback: %s", exc)
            llm_answer = ""

    print("Raw model answer:", (llm_answer or "")[:150].replace("\n", " "), flush=True)

    if llm_answer and not (mode == "interview" and poor_interview_answer(llm_answer, language)):
        answer = llm_answer
    elif mode == "interview":
        question = next_question or follow_up_question(language, min(session.turn_count, 2))
        answer = structured_interview_response(
            language,
            user_message,
            safety_note,
            question,
        )
    else:
        answer = structured_final_response(language, herbs, safety_note, session.answers)

    if mode == "final":
        session.final_given = True

    session.memory.append({"user": user_message, "assistant": answer})
    session.turn_count += 1

    logger.info("Doctor answer session=%s mode=%s answer=%s", session_id, mode, answer)
    print("Doctor final answer:", answer[:150].replace("\n", " "), flush=True)

    debug_payload = os.getenv("GREEN_CURE_DEBUG_PAYLOAD", "0") == "1"

    # Frontend-friendly herb cards: every card has the same shape, an `image`
    # key that is either a payload or null, and the preparation/where-to-find
    # text so the UI can render photo + how-to-use for each recommended herb.
    def herb_card(herb: dict[str, Any], rank: int) -> dict[str, Any]:
        return {
            "rank": rank,
            "name": herb.get("name", ""),
            "name_swahili": herb.get("name_swahili", ""),
            "scientific_name": herb.get("scientific_name", ""),
            "conditions_treated": herb.get("conditions_treated", ""),
            "tanzania_available": bool(herb.get("tanzania_available")),
            "availability": herb.get("availability_sw", ""),
            "source_label": herb.get("source_label", ""),
            "summary": herb.get("summary", ""),
            "preparation": herb.get("preparation", ""),
            "dosage": herb.get("dosage", ""),
            "safety": herb.get("safety", "") or herb.get("contraindications", ""),
            "image": herb.get("image"),  # {data_uri, alt, mime_type, ...} or None
        }

    # primary recommendation + up to 3 ranked alternatives (2-5 herbs per spec)
    herb_cards = (
        [herb_card(h, i + 1) for i, h in enumerate(herbs[:4])] if mode == "final" else []
    )
    if mode == "final":
        session.last_herbs = herbs[:4]  # remembered for later "nionyeshe picha"
    # primary image = first recommended herb that actually has a photo
    recommended_image = next(
        (card["image"] for card in herb_cards if card.get("image")), None
    )

    possible_conditions = build_differential(results, language) if mode in ("final", "interview") else []

    return {
        "type": "medical_response",
        "session_id": session_id,
        "answer": answer,
        "doctor": answer,
        "language": language,
        "mode": mode,
        "turn_count": session.turn_count,
        "summary": patient_summary(session.answers, language),
        "possible_conditions": possible_conditions,
        "red_flags": red_flag_labels(safety.danger_signs, language),
        "danger_signs": safety.danger_signs,
        "follow_up_question": answer if mode == "interview" else "",
        "conversation": conversation_messages(session.memory[-6:]),
        "retrieved": [
            {
                "title": item.get("title"),
                "slug": item.get("slug"),
                "page_type": item.get("page_type"),
                "section_type": item.get("section_type"),
                "score": item.get("score"),
                "reranked_score": item.get("reranked_score"),
            }
            for item in results
        ],
        "recommended_herbs": herb_cards,
        "recommended_image": recommended_image,
        "images": [c["image"] for c in herb_cards if c.get("image")],
        "retrieval_query": query if debug_payload else "",
    }


def reset_session(session_id: str) -> None:
    session_store.pop(session_id, None)
