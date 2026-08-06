# import logging
# from typing import Any

# from src.local_doctor import (
#     get_or_create_session,
#     handle_local_chat,
#     reset_session,
# )


# logger = logging.getLogger(__name__)


# def handle_chat(session_id: str, user_message: str) -> dict[str, Any]:
#     """
#     Local, no-OpenAI chat entrypoint.

#     Returns a structured response with answer text, retrieval metadata,
#     recommended herbs, and image data_uri payloads.
#     """
#     logger.info("Local chat session=%s message=%s", session_id, user_message)
#     return handle_local_chat(session_id=session_id, user_message=user_message)


# def reset_chat(session_id: str) -> None:
#     reset_session(session_id)


import logging
from typing import Any

from src.local_doctor import (
    handle_local_chat,
    reset_session,
)


logger = logging.getLogger(__name__)


DEFAULT_ERROR_MESSAGES = {
    "Swahili": (
        "Samahani, kumetokea hitilafu ya muda mfupi wakati wa kushughulikia ujumbe wako. "
        "Tafadhali jaribu tena, au eleza dalili zako kwa kifupi kama: zimeanza lini, makali yake 1 hadi 10, umri, na dawa unazotumia."
    ),
    "English": (
        "Sorry, a temporary error occurred while handling your message. "
        "Please try again, or briefly describe your symptoms, when they started, severity from 1 to 10, age, and any medication you use."
    ),
}


def _clean_text(value: Any) -> str:
    return " ".join(str(value or "").strip().split())


def _fallback_language(user_message: str) -> str:
    lowered = user_message.lower()

    swahili_markers = (
        "habari",
        "mambo",
        "naumwa",
        "ninaumwa",
        "nasikia",
        "naskia",
        "maumivu",
        "kifua",
        "kichwa",
        "tumbo",
        "mgongo",
        "kiuno",
        "kikohozi",
        "mafua",
        "homa",
        "kuhara",
        "dawa",
        "mtishamba",
        "mitishamba",
    )

    if any(marker in lowered for marker in swahili_markers):
        return "Swahili"

    return "English"


def _empty_message_response(session_id: str, language: str = "Swahili") -> dict[str, Any]:
    if language == "Swahili":
        answer = (
            "Karibu MediFlora AI. Tafadhali andika dalili zako au tatizo la kiafya unalotaka kusaidiwa nalo."
        )
    else:
        answer = (
            "Welcome to MediFlora AI. Please describe your symptoms or the health concern you want help with."
        )

    return {
        "session_id": session_id,
        "answer": answer,
        "doctor": answer,
        "language": language,
        "mode": "empty_message",
        "turn_count": 0,
        "danger_signs": [],
        "conversation": [],
        "retrieved": [],
        "recommended_herbs": [],
        "recommended_image": None,
        "retrieval_query": "",
        "error": None,
    }


def _error_response(session_id: str, user_message: str, error: Exception) -> dict[str, Any]:
    language = _fallback_language(user_message)
    answer = DEFAULT_ERROR_MESSAGES.get(language, DEFAULT_ERROR_MESSAGES["English"])

    logger.exception(
        "Local chat failed session=%s language=%s error=%s",
        session_id,
        language,
        error,
    )

    return {
        "session_id": session_id,
        "answer": answer,
        "doctor": answer,
        "language": language,
        "mode": "error",
        "turn_count": 0,
        "danger_signs": [],
        "conversation": [],
        "retrieved": [],
        "recommended_herbs": [],
        "recommended_image": None,
        "retrieval_query": "",
        "error": str(error),
    }


def _normalize_response(session_id: str, response: dict[str, Any]) -> dict[str, Any]:
    answer = response.get("answer") or response.get("doctor") or ""

    response.setdefault("type", "medical_response")
    response.setdefault("session_id", session_id)
    response.setdefault("answer", answer)
    response.setdefault("doctor", answer)
    response.setdefault("language", "Swahili")
    response.setdefault("mode", "chat")
    response.setdefault("turn_count", 0)
    response.setdefault("summary", "")
    response.setdefault("possible_conditions", [])
    response.setdefault("red_flags", [])
    response.setdefault("danger_signs", [])
    response.setdefault("follow_up_question", "")
    response.setdefault("conversation", [])
    response.setdefault("retrieved", [])
    response.setdefault("recommended_herbs", [])
    response.setdefault("recommended_image", None)
    response.setdefault("images", [])
    response.setdefault("retrieval_query", "")
    response.setdefault("error", None)

    return response


def handle_chat(session_id: str, user_message: str) -> dict[str, Any]:
    """
    Local, no-OpenAI chat entrypoint.

    This wrapper keeps the public chat API stable while local_doctor handles:
    - consultation memory
    - language handling
    - safety checks
    - retrieval
    - herbal recommendation formatting

    Returns a structured response with:
    - answer / doctor text
    - language
    - mode
    - danger signs
    - retrieval metadata
    - recommended herbs
    - image payloads
    """
    clean_session_id = _clean_text(session_id) or "default"
    clean_message = _clean_text(user_message)

    logger.info(
        "Local chat request session=%s message_chars=%s",
        clean_session_id,
        len(clean_message),
    )

    if not clean_message:
        return _empty_message_response(clean_session_id)

    try:
        response = handle_local_chat(
            session_id=clean_session_id,
            user_message=clean_message,
        )
        return _normalize_response(clean_session_id, response)

    except Exception as exc:
        return _error_response(clean_session_id, clean_message, exc)


def reset_chat(session_id: str) -> dict[str, Any]:
    """
    Clears a user's local doctor conversation session.
    """
    clean_session_id = _clean_text(session_id) or "default"

    logger.info("Resetting local chat session=%s", clean_session_id)
    reset_session(clean_session_id)

    answer = "Mazungumzo yameanzishwa upya. Unaweza kuanza kueleza dalili zako tena."

    return {
        "session_id": clean_session_id,
        "answer": answer,
        "doctor": answer,
        "language": "Swahili",
        "mode": "reset",
        "turn_count": 0,
        "danger_signs": [],
        "conversation": [],
        "retrieved": [],
        "recommended_herbs": [],
        "recommended_image": None,
        "retrieval_query": "",
        "error": None,
    }