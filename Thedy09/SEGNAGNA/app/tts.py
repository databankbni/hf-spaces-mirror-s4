"""Synthèse vocale éwé / kabiyè via Meta MMS-TTS (VITS, CPU).

Le français est lu sur l'appareil par expo-speech : ici on ne sert que les
langues locales, absentes des voix système Android/iOS.

Modèles attendus dans data/models/ (voir docs/VOIX_LOCALES.md) :
- mms-tts-ewe  (éwé,        facebook/mms-tts-ewe)
- mms-tts-gej  (mina/gen,   facebook/mms-tts-gej)
- mms-tts-kbp  (kabiyè,     facebook/mms-tts-kbp)

Licence MMS : CC-BY-NC 4.0 (usage non commercial).
"""

from __future__ import annotations

import io
import re
import threading
import wave
from pathlib import Path

from pipeline.config import DATA_DIR

MODELS_DIR = DATA_DIR / "models"
TTS_MODELS = {"ee": "mms-tts-ewe", "gej": "mms-tts-gej", "kbp": "mms-tts-kbp"}

MAX_TEXT_CHARS = 4000
# VITS reste stable sur des phrases ; on découpe les longs textes.
CHUNK_MAX_CHARS = 350


def clean_for_speech(text: str) -> str:
    """Retire ce qui ne doit pas être lu : citations [Article…], markdown, emojis."""
    text = re.sub(r"\[[^\]]*\]", " ", text)
    text = re.sub(r"[*_#`]", "", text)
    text = text.replace("⚖️", "").replace("🔊", "")
    return re.sub(r"\s+", " ", text).strip()


def _digits_to_french(text: str) -> str:
    """Le vocabulaire MMS n'a pas de chiffres : ils seraient ignorés en silence.

    On les convertit en mots français (les nombres français sont d'usage
    courant au Togo, même chez les non-francophones).
    """
    from num2words import num2words

    def repl(m: re.Match) -> str:
        try:
            return " " + num2words(int(m.group(0)), lang="fr") + " "
        except Exception:
            return m.group(0)

    return re.sub(r"\d+", repl, text)


def _split_chunks(text: str) -> list[str]:
    """Découpe par phrases en blocs ≤ CHUNK_MAX_CHARS."""
    sentences = re.split(r"(?<=[.!?;:])\s+", text)
    chunks: list[str] = []
    current = ""
    for s in sentences:
        if len(current) + len(s) + 1 <= CHUNK_MAX_CHARS:
            current = f"{current} {s}".strip()
        else:
            if current:
                chunks.append(current)
            # phrase isolée trop longue : coupure brute
            while len(s) > CHUNK_MAX_CHARS:
                chunks.append(s[:CHUNK_MAX_CHARS])
                s = s[CHUNK_MAX_CHARS:]
            current = s
    if current:
        chunks.append(current)
    return chunks


class LocalTts:
    """Charge paresseusement un modèle VITS par langue (≈150 Mo chacun)."""

    def __init__(self):
        self._models: dict[str, tuple] = {}
        self._lock = threading.Lock()

    def available(self, lang: str) -> bool:
        return lang in TTS_MODELS and (MODELS_DIR / TTS_MODELS[lang]).exists()

    def _get(self, lang: str):
        with self._lock:
            if lang not in self._models:
                import torch  # noqa: F401 — force l'import avant transformers
                from transformers import VitsModel, VitsTokenizer

                path = MODELS_DIR / TTS_MODELS[lang]
                tokenizer = VitsTokenizer.from_pretrained(path)
                model = VitsModel.from_pretrained(path)
                model.eval()
                self._models[lang] = (tokenizer, model)
            return self._models[lang]

    def synthesize(self, text: str, lang: str) -> bytes:
        """Texte (éwé ou kabiyè) → WAV mono 16 bits. Lève ValueError si vide."""
        import numpy as np
        import torch

        if lang not in TTS_MODELS:
            raise ValueError(f"Langue TTS non supportée : {lang}")
        text = clean_for_speech(text)[:MAX_TEXT_CHARS]
        text = _digits_to_french(text)
        if not text:
            raise ValueError("Texte vide après nettoyage.")

        tokenizer, model = self._get(lang)
        rate = model.config.sampling_rate
        pieces: list[np.ndarray] = []
        silence = np.zeros(int(rate * 0.25), dtype=np.float32)
        for chunk in _split_chunks(text):
            inputs = tokenizer(chunk, return_tensors="pt")
            if inputs["input_ids"].shape[-1] == 0:
                continue
            with torch.no_grad():
                waveform = model(**inputs).waveform[0].cpu().numpy()
            pieces.extend([waveform.astype(np.float32), silence])
        if not pieces:
            raise ValueError("Aucun son généré (texte hors vocabulaire ?).")

        audio = np.concatenate(pieces)
        pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype(np.int16)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(pcm.tobytes())
        return buf.getvalue()
