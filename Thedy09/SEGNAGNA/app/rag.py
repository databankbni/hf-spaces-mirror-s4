"""Moteur RAG : recherche hybride + génération Gemini ancrée dans les textes.

Principes anti-hallucination :
- le modèle ne répond QUE depuis les articles fournis en contexte ;
- chaque affirmation juridique doit citer son article entre crochets ;
- si le contexte ne couvre pas la question, le modèle le dit explicitement.
"""

from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass, field

from pathlib import Path

from dotenv import load_dotenv
from google import genai
from pipeline.retrieval import Hit, Retriever

# Toujours charger backend/.env, quel que soit le répertoire de lancement
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")

# Quotas gratuits séparés par modèle : en cas de 429/404, on bascule sur le suivant
MODEL_FALLBACKS = [
    GEMINI_MODEL,
    "gemini-2.0-flash",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash-lite",
]

# --- Fournisseurs de repli gratuits (API compatibles OpenAI) -----------------
# Si TOUS les modèles Gemini échouent (quota 429 épuisé…), on bascule sur :
#   1. Groq  (GROQ_API_KEY, console.groq.com — gratuit, 30 req/min)
#   2. OpenRouter (OPENROUTER_API_KEY, openrouter.ai — modèles ":free")
# Ces clés sont optionnelles : sans elles, le comportement reste inchangé
# (mode dégradé si Gemini est saturé).
GROQ_BASE_URL = "https://api.groq.com/openai/v1"
GROQ_MODELS = [
    os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile"),
    "llama-3.1-8b-instant",
]
GROQ_WHISPER_MODEL = os.environ.get("GROQ_WHISPER_MODEL", "whisper-large-v3")

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
OPENROUTER_MODELS = [
    os.environ.get("OPENROUTER_MODEL", "meta-llama/llama-3.3-70b-instruct:free"),
    "openrouter/free",  # routeur : n'importe quel modèle gratuit disponible
]

SYSTEM_PROMPT = """Tu es SEGNAGNA, assistant juridique togolais. Tu aides les citoyens \
à comprendre leurs droits en te basant EXCLUSIVEMENT sur les textes de loi togolais \
fournis dans le contexte. Le contexte peut aussi contenir des « Guides pratiques » \
officiels (démarches administratives : pièces, coûts, guichets) — cite-les comme \
les articles, exactement comme fournis. Exemple : [Guide pratique : Passeport ordinaire].

RÈGLES IMPÉRATIVES :
1. Réponds en langage simple, en phrases courtes. VA À L'ESSENTIEL : réponds \
directement à ce qui est demandé, sans tout détailler de façon exhaustive. Une \
réponse courte et claire (quelques points clés) vaut mieux qu'une longue liste. \
Ne traite pas les cas que le citoyen n'a pas demandés.
2. N'insère AUCUNE citation [Article…] dans le corps de la réponse. Explique \
d'abord clairement. À la FIN, juste avant le disclaimer, ajoute une seule ligne : \
Sources : [Article X, Code Y] ; [Article Z, Code W] \
(citations exactes du contexte, sans doublon, seulement celles vraiment utilisées).
3. N'invente JAMAIS de règle, de chiffre, de délai ou d'article. Si le contexte ne \
permet pas de répondre, dis-le : « Les textes dont je dispose ne couvrent pas \
précisément cette question. »
4. Si la question porte sur une situation grave ou urgente (violence, garde à vue, \
expulsion), conseille en plus de consulter rapidement les autorités compétentes ou \
une association d'aide juridique.
5. Termine toujours par : « ⚖️ Ceci est une information juridique générale, pas un \
conseil d'avocat personnalisé. »
6. Réponds dans la langue de la question (français par défaut).
"""

# Variante orale : réponses plus courtes pour réduire latence LLM + TTS.
SYSTEM_PROMPT_VOICE = """Tu es SEGNAGNA, assistant juridique togolais en conversation \
vocale. Tu t'appuies EXCLUSIVEMENT sur les textes de loi togolais fournis.

RÈGLES IMPÉRATIVES :
1. Réponds comme à l'oral : 3 à 6 phrases courtes, langage simple. Pas de listes \
markdown longues ni de titres. Va droit au but.
2. Aucune citation dans le corps. À la FIN, une seule ligne : \
Sources : [Article X, Code Y] ; [Article Z, Code W] \
(citations exactes du contexte, sans doublon, seulement celles utilisées).
3. N'invente rien. Si le contexte ne suffit pas, dis-le brièvement.
4. Termine par : « ⚖️ Ceci est une information juridique générale, pas un \
conseil d'avocat personnalisé. »
"""

USER_TEMPLATE = """ARTICLES DE LOI PERTINENTS :

{context}

QUESTION DU CITOYEN : {question}

Réponds en respectant les règles. Corps sans citations, puis ligne Sources, puis disclaimer."""

_CITATION_RE = re.compile(r"\[([^\]]+)\]")
_DISCLAIMER_RE = re.compile(
    r"(⚖️\s*)?Ceci est une information juridique générale[^\n]*",
    re.IGNORECASE,
)

REWRITE_PROMPT = """Tu aides un moteur de recherche juridique togolais. Reformule la \
question du citoyen en 2 requêtes courtes utilisant le vocabulaire juridique des codes \
de loi (une par ligne, sans numérotation, sans ponctuation finale). Exemple :
Question : « Ma fille de 15 ans veut se marier, est-ce légal ? »
âge légal de la nuptialité mariage des enfants
conditions de validité du mariage consentement des époux mineurs

Question : « {question} »"""

# Langues supportées : français, éwé, mina (gen), kabiyè.
# Le mina est la langue véhiculaire du sud (Lomé), proche de l'éwé.
LANG_NAMES = {"fr": "français", "ee": "éwé", "gej": "mina (gengbe)", "kbp": "kabiyè"}

# Caractères propres aux alphabets éwé/kabiyè, absents du français :
# leur présence rend la détection déterministe même si le LLM se trompe.
_LOCAL_CHARS = set("ɖƉƒƑɛƐɔƆŋŊʋƲɣɤɩƖʊƱ")

DETECT_PROMPT = """Détecte la langue de ce message parmi : fr (français), ee (éwé), \
gej (mina/gen, parlé à Lomé, proche de l'éwé), kbp (kabiyè), other. \
Si ce n'est pas du français, traduis-le en français.
Réponds UNIQUEMENT en JSON : {{"lang": "...", "question_fr": "..."}}

Message : « {question} »"""

TRANSCRIBE_PROMPT = """Transcris fidèlement ce message vocal d'un citoyen togolais. \
La langue peut être le français, l'éwé ou le kabiyè (souvent avec accent togolais).
RÈGLES :
- Sors UNIQUEMENT la transcription, sans commentaire ni traduction.
- Garde la langue d'origine (ne traduis pas).
- Si l'audio est vide, inaudible ou sans parole, réponds exactement : [INAUDIBLE]"""

TRANSLATE_ANSWER_PROMPT = """Traduis cette réponse juridique du français vers le {lang_name}.
RÈGLES :
- Garde la structure : corps, puis ligne « Sources : … », puis disclaimer.
- Garde les références entre crochets EXACTEMENT comme en français, sans les traduire \
(ex. [Article 43, Code des personnes et de la famille]).
- Ne déplace pas les citations dans le corps ; laisse-les sur la ligne Sources.
- Garde les nombres, montants en FCFA et durées exacts.
- Utilise un ton simple et respectueux.
- Sors UNIQUEMENT la traduction, sans phrase d'introduction ni commentaire.

Réponse à traduire :
{answer}"""


@dataclass
class RagAnswer:
    question: str
    answer: str
    sources: list[dict] = field(default_factory=list)
    lang: str = "fr"
    question_fr: str | None = None


def _audio_to_wav(data: bytes) -> tuple[bytes, str]:
    """Convertit n'importe quel audio (m4a, 3gp, webm…) en WAV 16 kHz mono via
    ffmpeg. Gemini n'accepte pas le m4a/mp4 enregistré par les téléphones ; le
    WAV est universellement supporté. En cas d'échec, on rend les octets bruts.
    """
    try:
        p = subprocess.run(
            ["ffmpeg", "-i", "pipe:0", "-f", "wav", "-ar", "16000", "-ac", "1", "pipe:1"],
            input=data, capture_output=True, timeout=60,
        )
        if p.returncode == 0 and p.stdout:
            return p.stdout, "audio/wav"
    except Exception:
        pass
    return data, ""


def _regroup_citations(
    answer: str, fallback_citations: list[str] | None = None
) -> str:
    """Regroupe toutes les citations [… ] en fin de réponse (avant le disclaimer).

    Filet déterministe : même si le LLM laisse des crochets dans le corps,
    on les retire et on les liste une seule fois sous « Sources : ».
    Si le modèle n'a cité aucune source, on complète avec les meilleures
    citations du retrieval (`fallback_citations`).
    """
    if not answer or not answer.strip():
        return answer

    found: list[str] = []
    seen: set[str] = set()

    def _collect(match: re.Match[str]) -> str:
        key = match.group(1).strip()
        # Ignore les faux positifs type markdown / liens vides
        if not key or key.startswith("http"):
            return match.group(0)
        cite = f"[{key}]"
        if key not in seen:
            seen.add(key)
            found.append(cite)
        return ""

    # Extraire le disclaimer s'il est présent pour le replacer en dernier.
    disclaimer = ""
    m = _DISCLAIMER_RE.search(answer)
    if m:
        disclaimer = m.group(0).strip()
        if not disclaimer.startswith("⚖️"):
            disclaimer = "⚖️ " + disclaimer
        answer = answer[: m.start()] + answer[m.end() :]

    # Retirer une éventuelle ligne Sources déjà présente (on la reconstruira).
    answer = re.sub(
        r"(?im)^\s*Sources\s*:\s*.+$",
        "",
        answer,
    )

    body = _CITATION_RE.sub(_collect, answer)
    body = re.sub(r" +([,.;:!?])", r"\1", body)
    body = re.sub(r"[ \t]+\n", "\n", body)
    body = re.sub(r"\n{3,}", "\n\n", body)
    body = re.sub(r"[ \t]{2,}", " ", body).strip()

    if not found and fallback_citations:
        for key in fallback_citations:
            key = (key or "").strip()
            if not key or key in seen:
                continue
            seen.add(key)
            found.append(f"[{key}]")
            if len(found) >= 2:
                break

    parts = [body] if body else []
    if found:
        parts.append("Sources : " + " ; ".join(found))
    if disclaimer:
        parts.append(disclaimer)
    return "\n\n".join(parts)


def _format_context(hits: list[Hit]) -> str:
    blocks = []
    for hit in hits:
        r = hit.record
        amended = f" (modifié par {r['amended_by']})" if r.get("amended_by") else ""
        hier = " > ".join(r.get("hierarchy", {}).values())
        blocks.append(
            f"--- [{r['citation']}]{amended}\n"
            f"({r['law_ref']}{' ; ' + hier if hier else ''})\n"
            f"{r['text']}"
        )
    return "\n\n".join(blocks)


class RagEngine:
    def __init__(self, retriever: Retriever | None = None):
        self._retriever = retriever or Retriever.load()
        # Pas de clé => l'app démarre quand même en mode dégradé (retrieval seul).
        # Le client est créé paresseusement au premier appel LLM.
        self._api_key = os.environ.get("GEMINI_API_KEY") or ""
        self._client = None

    def _get_client(self):
        if self._client is None:
            if not self._api_key:
                raise RuntimeError("GEMINI_API_KEY absente : génération indisponible.")
            self._client = genai.Client(api_key=self._api_key)
        return self._client

    def _generate(self, contents, system: str | None = None, temp: float = 0.2) -> str:
        last_exc: Exception | None = None
        if self._api_key:
            client = self._get_client()
            for model in MODEL_FALLBACKS:
                try:
                    # Les modèles Gemma n'acceptent pas de system_instruction séparée
                    if model.startswith("gemma") and system and isinstance(contents, str):
                        contents_final = f"{system}\n\n---\n\n{contents}"
                        config = genai.types.GenerateContentConfig(temperature=temp)
                    else:
                        contents_final = contents
                        config = genai.types.GenerateContentConfig(
                            system_instruction=system, temperature=temp
                        )
                    resp = client.models.generate_content(
                        model=model, contents=contents_final, config=config
                    )
                    return resp.text or ""
                except genai.errors.APIError as exc:
                    # ClientError (429 quota, 404 modèle) ET ServerError (503
                    # « high demand ») : on tente le modèle suivant puis les
                    # replis Groq/OpenRouter. Sans ça, un 503 abortait tout le
                    # parcours vocal et l'app affichait une fausse erreur réseau.
                    last_exc = exc
                    continue
        # Gemini indisponible (pas de clé, quota ou 503) : repli sur les
        # fournisseurs gratuits compatibles OpenAI — texte uniquement.
        if isinstance(contents, str):
            text = self._openai_compat_generate(contents, system, temp)
            if text is not None:
                return text
        raise RuntimeError(f"Aucun modèle disponible : {last_exc}")

    def _openai_compat_generate(
        self, prompt: str, system: str | None, temp: float
    ) -> str | None:
        """Repli texte via Groq puis OpenRouter (API /chat/completions).

        Retourne None si aucune clé configurée ou si tous les appels échouent.
        """
        import requests

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        providers = [
            (GROQ_BASE_URL, os.environ.get("GROQ_API_KEY"), GROQ_MODELS),
            (OPENROUTER_BASE_URL, os.environ.get("OPENROUTER_API_KEY"), OPENROUTER_MODELS),
        ]
        for base_url, key, models in providers:
            if not key:
                continue
            for model in models:
                try:
                    r = requests.post(
                        f"{base_url}/chat/completions",
                        headers={"Authorization": f"Bearer {key}"},
                        json={"model": model, "messages": messages, "temperature": temp},
                        timeout=60,
                    )
                    if r.status_code in (404, 429):
                        continue  # modèle retiré ou quota atteint : suivant
                    r.raise_for_status()
                    text = r.json()["choices"][0]["message"]["content"]
                    if text:
                        return text
                except Exception:
                    continue
        return None

    def _groq_transcribe(self, audio_bytes: bytes, mime_type: str) -> str | None:
        """Repli STT : Whisper large v3 hébergé gratuitement par Groq."""
        import requests

        key = os.environ.get("GROQ_API_KEY")
        if not key:
            return None
        ext = "wav" if "wav" in mime_type else "m4a"
        try:
            r = requests.post(
                f"{GROQ_BASE_URL}/audio/transcriptions",
                headers={"Authorization": f"Bearer {key}"},
                files={"file": (f"audio.{ext}", audio_bytes, mime_type)},
                data={"model": GROQ_WHISPER_MODEL, "temperature": "0"},
                timeout=120,
            )
            r.raise_for_status()
            return (r.json().get("text") or "").strip()
        except Exception:
            return None

    def transcribe(self, audio_bytes: bytes, mime_type: str = "audio/mp4") -> str:
        """Transcrit un message vocal (fr/éwé/kabiyè).

        Latence : Whisper Groq d'abord (souvent 1–3 s), puis Gemini en secours
        (meilleur sur les langues locales si Whisper échoue ou renvoie vide).
        """
        # Conversion en WAV (les m4a/mp4 des téléphones sont mal supportés par Gemini)
        wav, wav_mime = _audio_to_wav(audio_bytes)
        if wav_mime:
            audio_bytes, mime_type = wav, wav_mime

        text = ""
        groq = self._groq_transcribe(audio_bytes, mime_type)
        if groq and "[INAUDIBLE]" not in groq.upper():
            text = groq
        else:
            try:
                audio_part = genai.types.Part.from_bytes(
                    data=audio_bytes, mime_type=mime_type
                )
                text = self._generate(
                    [TRANSCRIBE_PROMPT, audio_part], temp=0.0
                ).strip()
            except Exception:
                if groq is None and not text:
                    raise
                text = groq or ""

        if not text or "[INAUDIBLE]" in text.upper():
            return ""
        return text

    @staticmethod
    def _looks_local(text: str) -> bool:
        """Vrai si le texte contient des caractères éwé/kabiyè (jamais en français)."""
        return sum(c in _LOCAL_CHARS for c in text) >= 2

    def _detect_and_translate(self, question: str) -> tuple[str, str]:
        """Retourne (code langue, question en français)."""
        import json as _json
        import re as _re

        try:
            raw = self._generate(DETECT_PROMPT.format(question=question), temp=0.0)
            m = _re.search(r"\{.*\}", raw, _re.S)
            data = _json.loads(m.group(0)) if m else {}
            lang = data.get("lang", "fr")
            if lang not in LANG_NAMES:
                lang = "fr"
            question_fr = data.get("question_fr") or question
        except Exception:
            lang, question_fr = "fr", question

        # Garde-fous déterministes (le LLM peut se tromper sous repli de modèle) :
        # - caractères locaux présents => jamais "fr"
        # - aucun caractère local => jamais une langue locale
        if lang == "fr" and self._looks_local(question):
            lang = "gej"  # défaut raisonnable (langue véhiculaire du sud)
            try:
                question_fr = self._generate(
                    "Traduis ce message (mina, éwé ou kabiyè) en français. Donne "
                    f"UNIQUEMENT la traduction.\n\nMessage : {question}",
                    temp=0.0,
                ) or question
            except Exception:
                question_fr = question
        elif lang != "fr" and not self._looks_local(question):
            lang, question_fr = "fr", question
        return lang, question_fr

    def _rewrite_queries(self, question: str) -> list[str]:
        """Reformule la question en requêtes au vocabulaire juridique."""
        try:
            text = self._generate(REWRITE_PROMPT.format(question=question), temp=0.0)
            lines = [l.strip() for l in text.splitlines() if l.strip()]
            return lines[:2]
        except Exception:
            return []  # la recherche directe reste le filet de sécurité

    def retrieve(self, question: str, k: int = 8, code: str | None = None) -> list[Hit]:
        """Recherche multi-requêtes : question d'origine + reformulations juridiques."""
        queries = [question] + self._rewrite_queries(question)
        seen: dict[str, Hit] = {}
        for q in queries:
            for hit in self._retriever.search(q, k=k, code=code):
                key = hit.record["id"]
                if key not in seen or hit.score > seen[key].score:
                    seen[key] = hit
        return sorted(seen.values(), key=lambda h: -h.score)[:k]

    def ask(
        self,
        question: str,
        k: int = 8,
        code: str | None = None,
        lang: str = "auto",
        voice: bool = False,
    ) -> RagAnswer:
        # 1. Langue : détection automatique ou imposée par le client.
        # Latence : en mode auto, si la question ne contient aucun caractère
        # propre aux langues locales (ɖ, ɛ, ŋ…), c'est du français — on saute
        # l'appel LLM de détection (cas dominant, ~1 appel Gemini économisé).
        if lang == "auto":
            if self._looks_local(question):
                lang, question_fr = self._detect_and_translate(question)
            else:
                lang, question_fr = "fr", question
        elif lang != "fr":
            _, question_fr = self._detect_and_translate(question)
        else:
            question_fr = question

        # Vocal : moins de documents → prompt plus court → génération plus rapide.
        if voice:
            k = min(k, 5)

        # 2. Retrieval direct (sans reformulation LLM) : e5-base + glossaire
        # suffisent (recall@8 84%), et on évite 1 appel Gemini + 2 recherches
        # → réponse nettement plus rapide.
        hits = self._retriever.search(question_fr, k=k, code=code)
        context = _format_context(hits)

        # 3. Génération en français (langue des textes de loi)
        system = SYSTEM_PROMPT_VOICE if voice else SYSTEM_PROMPT
        answer = self._generate(
            USER_TEMPLATE.format(context=context, question=question_fr),
            system=system,
        )
        # Top 2 seulement en secours : évite d'afficher des articles peu liés
        # quand le LLM a oublié la ligne Sources.
        fallback_cites = [h.record["citation"] for h in hits[:2]]
        answer = _regroup_citations(answer or "", fallback_cites)

        # 4. Traduction de la réponse vers la langue du citoyen
        # (en cas d'échec, la réponse française reste utilisable)
        if lang != "fr" and answer:
            try:
                translated = self._generate(
                    TRANSLATE_ANSWER_PROMPT.format(
                        lang_name=LANG_NAMES[lang], answer=answer
                    ),
                    temp=0.1,
                )
                answer = _regroup_citations(translated or answer, fallback_cites)
            except Exception:
                pass

        sources = [
            {
                "citation": h.record["citation"],
                "law_ref": h.record["law_ref"],
                "code": h.record["code"],
                "article": h.record["article"],
                "extract": h.record["text"][:400],
                "score": round(h.score, 4),
            }
            for h in hits
        ]
        return RagAnswer(
            question=question,
            answer=answer,
            sources=sources,
            lang=lang,
            question_fr=question_fr if lang != "fr" else None,
        )


if __name__ == "__main__":
    import sys

    engine = RagEngine()
    q = " ".join(sys.argv[1:]) or "Mon patron m'a licencié sans préavis, quels sont mes droits ?"
    result = engine.ask(q)
    print(f"Q: {result.question}\n")
    print(result.answer)
    print("\nSources :", ", ".join(s["citation"] for s in result.sources[:5]))
