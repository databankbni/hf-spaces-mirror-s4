"""Autoteste do GOOS Reader Pilot — prova de que o Kokoro real esta gerando.

Este arquivo existe porque quem escreveu a aplicacao NAO conseguiu executar o
Kokoro: o ambiente de desenvolvimento bloqueia o huggingface.co. A prova de
funcionamento real precisa, portanto, ser produzida no servidor.

Rode no Space (aba "Files" -> nao; use o Terminal do Space, ou localmente):

    python selfcheck.py

Ele nao pede julgamento nenhum de quem executa. Ou imprime APROVADO, ou
imprime exatamente qual verificacao falhou e por que.

O que ele prova, objetivamente:
  1. espeak-ng esta instalado e visivel;
  2. a biblioteca kokoro importa e o modelo carrega;
  3. Dora e Alex produzem audio de duracao coerente com o texto;
  4. os dois audios sao DIFERENTES entre si (nao e o mesmo arquivo renomeado);
  5. a F0 mediana de Dora e mais aguda que a de Alex, na faixa esperada de
     voz feminina vs masculina — o teste que um motor simulado nao passaria
     por acidente;
  6. o MP3 gravado e um MP3 valido, com o tamanho declarado.
"""
from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

FRASE = ("O GOOS e o sistema operacional da organizacao. "
         "Antes de qualquer arquitetura, vem a auditoria.")

OK, FALHA = [], []


def checar(nome: str, cond: bool, detalhe: str = "") -> bool:
    (OK if cond else FALHA).append(nome)
    print(f"  [{'OK   ' if cond else 'FALHA'}] {nome}" + (f"  ->  {detalhe}" if detalhe else ""))
    return bool(cond)


def f0_mediana(x: np.ndarray, sr: int) -> float:
    """F0 por autocorrelacao em janelas vozeadas. Sem dependencia extra."""
    fl, hl = int(0.04 * sr), int(0.01 * sr)
    vals = []
    for i in range(0, max(0, len(x) - fl), hl):
        fr = x[i:i + fl] - np.mean(x[i:i + fl])
        if np.sqrt(np.mean(fr ** 2)) < 1e-4:
            continue
        c = np.correlate(fr, fr, "full")[len(fr) - 1:]
        c = c / (c[0] + 1e-12)
        lo, hi = int(sr / 350), int(sr / 70)
        if hi >= len(c):
            continue
        k = int(np.argmax(c[lo:hi])) + lo
        if c[k] > 0.35:
            vals.append(sr / k)
    return float(np.median(vals)) if vals else 0.0


def main() -> int:
    print("=" * 68)
    print("  GOOS READER PILOT — AUTOTESTE DO MOTOR DE VOZ")
    print("=" * 68)

    # ---------------------------------------------------------------- 1
    print("\n1. Dependencia de sistema")
    caminho = shutil.which("espeak-ng") or shutil.which("espeak")
    if not checar("espeak-ng instalado", bool(caminho), caminho or
                  "AUSENTE — adicione 'espeak-ng' ao packages.txt do Space"):
        return 1
    try:
        v = subprocess.run([caminho, "--version"], capture_output=True, text=True, timeout=10)
        print(f"         {v.stdout.strip().splitlines()[0][:60]}")
    except Exception:
        pass

    # ---------------------------------------------------------------- 2
    print("\n2. Biblioteca e modelo")
    try:
        import kokoro
        checar("biblioteca kokoro importada", True,
               getattr(kokoro, "__version__", "versao nao declarada"))
    except ImportError as e:
        checar("biblioteca kokoro importada", False, str(e))
        return 1

    from core import voices
    from core.tts import get_engine

    engine = get_engine()
    t0 = time.time()
    try:
        engine.warmup()
    except Exception as e:
        checar("modelo carregado", False, str(e))
        return 1
    checar("modelo carregado", True, f"{time.time() - t0:.1f}s")

    # ---------------------------------------------------------------- 3
    print("\n3. Sintese real das duas vozes")
    from core.config import SAMPLE_RATE

    audios: dict[str, np.ndarray] = {}
    for vid in ("Dora-A", "Alex-A"):
        voz = voices.get(vid)
        t0 = time.time()
        try:
            a = engine.synth(FRASE, voz)
        except Exception as e:
            checar(f"{vid} sintetizou", False, str(e))
            return 1
        audios[vid] = a
        dur = len(a) / SAMPLE_RATE
        rt = dur / max(time.time() - t0, 1e-6)
        checar(f"{vid} sintetizou ({voz.engine_voice}, speed {voz.speed})",
               a.size > 0, f"{dur:.2f}s de audio | {time.time() - t0:.1f}s de CPU "
                           f"| {rt:.2f}x tempo real")

    for vid, a in audios.items():
        dur = len(a) / SAMPLE_RATE
        checar(f"{vid}: duracao coerente com o texto (3-15s)", 3.0 < dur < 15.0, f"{dur:.2f}s")
        pico = float(np.max(np.abs(a)))
        checar(f"{vid}: audio com sinal real (nao silencio)", 0.01 < pico <= 1.0,
               f"pico {20 * np.log10(pico + 1e-12):.1f} dBFS")

    # ---------------------------------------------------------------- 4
    print("\n4. As duas vozes sao mesmo diferentes")
    h = {k: hashlib.sha256(v.tobytes()).hexdigest()[:16] for k, v in audios.items()}
    for k, v in h.items():
        print(f"         sha256 {k}: {v}...")
    checar("Dora != Alex (audios distintos)", h["Dora-A"] != h["Alex-A"])

    f0 = {k: f0_mediana(v, SAMPLE_RATE) for k, v in audios.items()}
    print(f"         F0 mediana Dora: {f0['Dora-A']:.1f} Hz")
    print(f"         F0 mediana Alex: {f0['Alex-A']:.1f} Hz")
    checar("Dora tem F0 de voz feminina (140-260 Hz)", 140 <= f0["Dora-A"] <= 260,
           f"{f0['Dora-A']:.1f} Hz")
    checar("Alex tem F0 de voz masculina (75-165 Hz)", 75 <= f0["Alex-A"] <= 165,
           f"{f0['Alex-A']:.1f} Hz")
    checar("Dora e mais aguda que Alex", f0["Dora-A"] > f0["Alex-A"] + 20,
           f"diferenca de {f0['Dora-A'] - f0['Alex-A']:.1f} Hz")

    # ---------------------------------------------------------------- 5
    print("\n5. Gravacao em MP3")
    from core.audio import to_mp3

    saida = Path("selfcheck_saida")
    saida.mkdir(exist_ok=True)
    for vid, a in audios.items():
        p = saida / f"selfcheck_{vid}.mp3"
        try:
            n = to_mp3(a, p)
        except Exception as e:
            checar(f"MP3 de {vid} gravado", False, str(e))
            continue
        cab = p.read_bytes()[:3]
        checar(f"MP3 de {vid} gravado", p.exists() and n > 1000, f"{p} — {n // 1024} KB")
        checar(f"MP3 de {vid} e um MP3 valido",
               cab[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xfa") or cab == b"ID3",
               f"cabecalho {cab.hex()}")

    # ---------------------------------------------------------------- veredito
    print("\n" + "=" * 68)
    if FALHA:
        print(f"  REPROVADO — {len(FALHA)} verificacao(oes) falharam:")
        for f in FALHA:
            print(f"     - {f}")
        print("=" * 68)
        return 1

    print(f"  APROVADO — {len(OK)} verificacoes, todas passaram.")
    print()
    print("  Fica provado, objetivamente:")
    print("    - o Kokoro-82M real carregou e sintetizou neste servidor;")
    print("    - Dora (pf_dora) e Alex (pm_alex) produziram audios distintos;")
    print(f"    - as F0 medidas ({f0['Dora-A']:.0f} Hz e {f0['Alex-A']:.0f} Hz) sao")
    print("      coerentes com voz feminina e masculina reais;")
    print("    - os MP3 gravados sao validos.")
    print()
    print(f"  Ouca voce mesmo: {saida.resolve()}")
    print("=" * 68)
    return 0


if __name__ == "__main__":
    sys.exit(main())
