"""Montagem e codificacao do audio final.

`lameenc` em vez de ffmpeg/pydub: instala por pip, sem dependencia de sistema.
Isso reduz o packages.txt do Space a uma unica linha (espeak-ng), que e o
unico componente realmente irredutivel.
"""
from __future__ import annotations

import numpy as np

from .config import (MP3_BITRATE, PAUSA_CORTE_MS, PAUSA_FRASE_MS,
                     PAUSA_PARAGRAFO_MS, PAUSA_VIRGULA_MS, SAMPLE_RATE)


_GAP = {"frase": PAUSA_FRASE_MS, "paragrafo": PAUSA_PARAGRAFO_MS,
        "corte": PAUSA_CORTE_MS, "fim": 0}


def _silencios(a: np.ndarray, min_ms: int = 35, rel_db: float = 30.0):
    """Silencios como (i_inicio, i_fim) em amostras. Envelope RMS de 20ms."""
    fr, hp = int(0.020 * SAMPLE_RATE), int(0.010 * SAMPLE_RATE)
    if len(a) < fr:
        return []
    env = np.array([np.sqrt(np.mean(a[i:i + fr] ** 2))
                    for i in range(0, len(a) - fr + 1, hp)])
    envd = 20 * np.log10(env + 1e-12)
    quieto = envd <= (np.percentile(envd, 95) - rel_db)
    out, i, minf = [], 0, max(1, int(min_ms / 10))
    while i < len(quieto):
        if quieto[i]:
            j = i
            while j < len(quieto) and quieto[j]:
                j += 1
            if j - i >= minf:
                out.append((i * hp, min(j * hp, len(a))))
            i = j
        else:
            i += 1
    return out


def aparar(a: np.ndarray) -> np.ndarray:
    """Remove o silencio de cabeca e cauda do bloco.

    O Kokoro deixa ~466ms de rastro no fim de cada sintese (medido: emenda de
    616ms menos os 150ms que o piloto inseria). Somar o intervalo alvo em cima
    desse rastro daria um valor aproximado e variavel. Aparar primeiro e inserir
    o valor exato depois torna a cadencia deterministica.
    """
    s = _silencios(a, min_ms=35)
    ini = s[0][1] if s and s[0][0] <= int(0.02 * SAMPLE_RATE) else 0
    fim = s[-1][0] if s and s[-1][1] >= len(a) - int(0.02 * SAMPLE_RATE) else len(a)
    return a[ini:fim] if fim > ini else a


def esticar_pausas(a: np.ndarray, n: int, alvo_ms: int = PAUSA_VIRGULA_MS) -> np.ndarray:
    """Estica as `n` maiores pausas internas do bloco ate `alvo_ms`.

    `n` vem da CONTAGEM de pontuacao no texto, nunca de um limiar de duracao.
    Medido na calibracao: uma virgula recebeu 70ms, e os fechamentos de oclusiva
    chegam a 50ms. Nenhum limiar separa os dois. Os N maiores, sim.

    O material inserido e copia do proprio piso de ruido daquela pausa, com
    crossfade. Silencio digital puro criaria um buraco: ruido que liga e desliga
    e mais perceptivel que ruido continuo.

    Nao toca em uma amostra sequer de fala. A taxa de articulacao permanece
    identica — so o silencio entre as palavras muda.
    """
    if n <= 0 or a.size == 0:
        return a
    s = _silencios(a, min_ms=35)
    if not s:
        return a
    alvo = int(alvo_ms / 1000 * SAMPLE_RATE)
    # As N maiores, em ordem de tempo. Guarda: nunca esticar o que ja e curto
    # demais para ser pontuacao — 60ms e o piso, abaixo disso e fonetica.
    piso = int(0.060 * SAMPLE_RATE)
    cand = sorted([p for p in s if (p[1] - p[0]) >= piso],
                  key=lambda p: p[1] - p[0], reverse=True)[:n]
    alvos = sorted(cand)
    if not alvos:
        return a
    out, cur = [], 0
    for i0, i1 in alvos:
        out.append(a[cur:i1])
        extra = alvo - (i1 - i0)
        if extra > 0:
            meio = a[i0 + (i1 - i0) // 4: i1 - (i1 - i0) // 4]
            amb = np.resize(meio if meio.size >= 16 else a[i0:i1], extra).astype(np.float32)
            nf = min(int(0.030 * SAMPLE_RATE), extra // 2)
            if nf > 1:
                r = np.linspace(0, 1, nf, dtype=np.float32)
                amb[:nf] *= r
                amb[-nf:] *= r[::-1]
            out.append(amb)
        cur = i1
    out.append(a[cur:])
    return np.concatenate(out)


def join_chunks(partes: list[np.ndarray], fronteiras: list[str] | None = None) -> np.ndarray:
    """Concatena os blocos com o intervalo exato de cada fronteira.

    Os alvos vivem em config.py. Fim de frase e decisao do Diretor (800ms,
    escolhida escutando 410/600/800/950); paragrafo e extrapolacao declarada.
    """
    partes = [p for p in partes if p is not None and p.size]
    if not partes:
        return np.zeros(0, dtype=np.float32)
    if fronteiras is None:
        fronteiras = ["frase"] * (len(partes) - 1) + ["fim"]

    saida: list[np.ndarray] = []
    for i, p in enumerate(partes):
        saida.append(np.asarray(p, dtype=np.float32).reshape(-1))
        if i < len(partes) - 1:
            ms = _GAP.get(fronteiras[i] if i < len(fronteiras) else "frase", PAUSA_FRASE_MS)
            if ms > 0:
                saida.append(np.zeros(int(ms / 1000 * SAMPLE_RATE), dtype=np.float32))
    return np.concatenate(saida)


def to_mp3(audio: np.ndarray, caminho, bitrate: int = MP3_BITRATE) -> int:
    """Codifica float32 mono em MP3 e grava. Devolve o tamanho em bytes.

    Sem normalizacao de loudness e sem qualquer processamento: o piloto entrega
    exatamente o que o Kokoro produziu. A identidade sonora da GOOS Reading
    Voice e assunto de outra fase e nao entra aqui, por decisao de escopo.
    """
    import lameenc

    if audio.size == 0:
        raise ValueError("Audio vazio: nada para codificar.")

    # Clip antes de converter: evita wrap-around em int16 se algo estourar.
    pcm = (np.clip(audio, -1.0, 1.0) * 32767.0).astype(np.int16)

    enc = lameenc.Encoder()
    enc.set_bit_rate(bitrate)
    enc.set_in_sample_rate(SAMPLE_RATE)
    enc.set_channels(1)
    enc.set_quality(2)          # 0 = melhor/lento, 9 = pior/rapido
    enc.silence()
    dados = bytes(enc.encode(pcm.tobytes()) + enc.flush())
    with open(caminho, "wb") as f:
        f.write(dados)
    return len(dados)


def duration_s(audio: np.ndarray) -> float:
    return round(len(audio) / SAMPLE_RATE, 1)
