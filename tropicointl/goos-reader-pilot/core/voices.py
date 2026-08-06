"""Catalogo de vozes.

Unica ponte entre o nome publico ("Dora") e os parametros do Kokoro
("pf_dora", speed 0.90). O usuario nunca ve o segundo.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Voice:
    id: str            # nome publico
    label: str         # texto exibido na interface
    engine_voice: str  # identificador interno do Kokoro
    lang_code: str     # "p" = portugues brasileiro
    speed: float


# Piloto: exatamente duas vozes, no ponto de operacao validado como V0
# da GOOS Reading Voice. Nenhum pos-processamento e aplicado — por decisao
# explicita de escopo desta fase.
VOICES: dict[str, Voice] = {
    "Dora-A": Voice("Dora-A", "Dora-A — feminina (PT-BR)", "pf_dora", "p", 0.90),
    "Alex-A": Voice("Alex-A", "Alex-A — masculina (PT-BR)", "pm_alex", "p", 0.90),
}

DEFAULT_VOICE = "Dora-A"


def get(voice_id: str) -> Voice:
    try:
        return VOICES[voice_id]
    except KeyError:
        raise KeyError(f"Voz desconhecida: {voice_id!r}. Disponiveis: {list(VOICES)}") from None


def labels() -> list[str]:
    return [v.id for v in VOICES.values()]
