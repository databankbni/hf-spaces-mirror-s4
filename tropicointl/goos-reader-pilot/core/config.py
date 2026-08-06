"""Configuracao do GOOS Reader Pilot.

Todo valor ajustavel vive aqui. Nenhum outro modulo do nucleo contem numero
magico. Sobrescrevivel por variavel de ambiente, para permitir ajuste em
producao sem tocar no codigo.
"""
from __future__ import annotations

import os
from pathlib import Path

# Diretorio de trabalho. Em Hugging Face Spaces, /tmp e o unico ponto
# garantidamente gravavel e nao persistente entre reinicios do Space —
# o que se alinha ao requisito de nao reter arquivos.
DATA_DIR = Path(os.getenv("GOOS_DATA_DIR", "/tmp/goos-pilot"))
UPLOAD_DIR = DATA_DIR / "upload"
AUDIO_DIR = DATA_DIR / "audio"

for _d in (DATA_DIR, UPLOAD_DIR, AUDIO_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# --- Retencao ------------------------------------------------------------
# Requisito do piloto: nada sobrevive 24 horas.
RETENTION_HOURS = float(os.getenv("GOOS_RETENTION_HOURS", "24"))
SWEEP_INTERVAL_MIN = float(os.getenv("GOOS_SWEEP_INTERVAL_MIN", "20"))

# --- Audio ---------------------------------------------------------------
SAMPLE_RATE = 24_000          # taxa nativa do Kokoro. Nao alterar.
MP3_BITRATE = int(os.getenv("GOOS_MP3_BITRATE", "64"))   # mono/fala: suficiente

# --- Limites de entrada --------------------------------------------------
MAX_UPLOAD_MB = int(os.getenv("GOOS_MAX_UPLOAD_MB", "20"))
MAX_CHARS = int(os.getenv("GOOS_MAX_CHARS", "30000"))    # ~15-20 min de audio

# --- Segmentacao ---------------------------------------------------------
# UMA FRASE POR BLOCO. Nao e preferencia de estilo: e o que torna a cadencia
# controlavel. Tudo que sobra DENTRO de um bloco e virgula; tudo ENTRE blocos
# e fim de frase. O texto e nosso, entao sabemos qual e qual sem adivinhar
# pelo audio.
CHUNK_MAX_CHARS = int(os.getenv("GOOS_CHUNK_MAX_CHARS", "400"))

# --- Cadencia ------------------------------------------------------------
# Medido no Kokoro (calibracao de 23s, estrutura conhecida, 31 silencios
# mapeados um a um):
#
#   virgula 153ms | ponto 170ms | ponto-e-virgula 160ms | dois-pontos 110ms
#
# Ele NAO diferencia pontuacao na duracao — da ~150ms a todas. Mas DIFERENCIA
# na melodia: antes de virgula o F0 sobe (+0.64 st, continuacao), antes de
# ponto cai (-1.89 st, terminal). Diferenca de 2.53 st. Por isso jamais se
# corta um bloco numa virgula: a oracao isolada ganharia queda terminal.
#
# Alvos: o Diretor escolheu 800ms para fim de frase escutando 410/600/800/950.
# A literatura mede o ponto final da fala humana entre 810 e 1240ms (Liu et
# al. 2022, compilando O'Connell & Kowal, Yamashita & Fuyuno, entre outros):
# a escolha caiu a 1.2% do limite inferior de tudo ja medido em fala humana.
# A virgula sai da proporcao 1:2 que se repete em todos esses estudos, e cai
# dentro da faixa humana medida (380-670ms).
PAUSA_VIRGULA_MS = int(os.getenv("GOOS_PAUSA_VIRGULA_MS", "400"))
PAUSA_FRASE_MS = int(os.getenv("GOOS_PAUSA_FRASE_MS", "800"))
# Paragrafo e titulo sao EXTRAPOLACAO da hierarquia prosodica. A literatura
# para no ponto final. Marcado de proposito: nao e medida.
PAUSA_PARAGRAFO_MS = int(os.getenv("GOOS_PAUSA_PARAGRAFO_MS", "1200"))
# Corte forcado no meio de uma frase gigante (lista sem pontuacao). Nao e
# fronteira linguistica: emenda tecnica, o menor valor possivel.
PAUSA_CORTE_MS = int(os.getenv("GOOS_PAUSA_CORTE_MS", "150"))
