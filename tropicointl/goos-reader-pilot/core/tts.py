"""Motor de voz: Kokoro-82M real.

Requisito do piloto: este pacote nao contem nenhum motor alternativo. Se o
Kokoro nao carregar, a aplicacao falha de forma visivel e explicita. Nenhum
caminho de codigo produz audio que nao venha do modelo.

ESTADO DE VERIFICACAO
    Este arquivo nao foi executado no ambiente onde foi escrito (huggingface.co
    bloqueado, 403). A logica de tolerancia ao formato de retorno vem do
    notebook GOOS Voice Engine v1.0, esse sim executado com sucesso.
    A prova de funcionamento real e o `selfcheck.py`, que roda no servidor.

Requisito de sistema, nao resolvivel por pip:
    espeak-ng   (em Hugging Face Spaces: uma linha em packages.txt)
"""
from __future__ import annotations

import logging
import threading

import numpy as np

from .config import SAMPLE_RATE
from .voices import Voice

log = logging.getLogger(__name__)


class TTSError(Exception):
    """Falha de sintese, com mensagem destinada ao usuario final."""


class KokoroEngine:
    """Um pipeline por idioma, carregado sob demanda e reaproveitado."""

    name = "kokoro"
    sample_rate = SAMPLE_RATE

    def __init__(self) -> None:
        self._pipelines: dict[str, object] = {}
        # O Kokoro nao e seguro para uso concorrente. A interface ja serializa
        # os pedidos, mas o lock torna a garantia explicita e local.
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    def _pipeline(self, lang_code: str):
        if lang_code not in self._pipelines:
            try:
                from kokoro import KPipeline
            except ImportError as e:
                raise TTSError(
                    "O motor Kokoro nao esta instalado neste servidor. "
                    "Verifique o requirements.txt do Space."
                ) from e
            log.info("Carregando KPipeline (lang_code=%s)...", lang_code)
            try:
                self._pipelines[lang_code] = KPipeline(lang_code=lang_code)
            except Exception as e:
                raise TTSError(
                    f"Falha ao carregar o modelo de voz: {e}. "
                    "Causa mais comum: espeak-ng ausente (packages.txt)."
                ) from e
            log.info("KPipeline pronto.")
        return self._pipelines[lang_code]

    def warmup(self) -> None:
        """Baixa o modelo e aquece o pipeline antes do primeiro pedido real.

        Chamado na subida. Sem isto, o primeiro usuario esperaria o download
        de ~350 MB sem entender por que.
        """
        with self._lock:
            self._pipeline("p")

    # ------------------------------------------------------------------
    @staticmethod
    def _extract_audio(item) -> np.ndarray:
        """Normaliza as formas de retorno do Kokoro.

        Conforme a versao, o gerador entrega uma tupla (graphemes, phonemes,
        audio) ou um objeto com atributo `.audio`. Tolerar as duas evita que
        um upgrade da biblioteca derrube o piloto em producao.
        """
        audio = None
        if isinstance(item, (tuple, list)) and len(item) >= 3:
            audio = item[2]
        elif hasattr(item, "audio"):
            audio = item.audio
        if audio is None:
            raise TTSError("O motor de voz devolveu um formato inesperado.")
        if hasattr(audio, "detach"):      # torch.Tensor
            audio = audio.detach().cpu().numpy()
        return np.asarray(audio, dtype=np.float32).reshape(-1)

    def synth(self, text: str, voice: Voice) -> np.ndarray:
        """Sintetiza `text`. Devolve float32 mono em [-1, 1]."""
        if not text.strip():
            return np.zeros(0, dtype=np.float32)
        with self._lock:
            pipe = self._pipeline(voice.lang_code)
            try:
                partes = [
                    self._extract_audio(item)
                    for item in pipe(text, voice=voice.engine_voice, speed=voice.speed)
                ]
            except TTSError:
                raise
            except Exception as e:
                log.exception("Falha na sintese")
                raise TTSError(f"O motor de voz falhou: {e}") from e
        partes = [p for p in partes if p.size]
        return np.concatenate(partes) if partes else np.zeros(0, dtype=np.float32)


_engine: KokoroEngine | None = None


def get_engine() -> KokoroEngine:
    """Motor unico da aplicacao (singleton preguicoso)."""
    global _engine
    if _engine is None:
        _engine = KokoroEngine()
    return _engine
