"""Retencao: nada sobrevive 24 horas.

Requisito explicito do piloto. Implementado como varredura periodica por
idade de arquivo, e nao por agendamento por arquivo.

Justificativa: a varredura e resiliente a reinicio do servidor. Um timer por
arquivo morreria junto com o processo e deixaria orfaos para sempre. A
varredura, ao subir, ja limpa o que ficou para tras.
"""
from __future__ import annotations

import logging
import threading
import time
from pathlib import Path

from .config import AUDIO_DIR, DATA_DIR, RETENTION_HOURS, SWEEP_INTERVAL_MIN, UPLOAD_DIR

log = logging.getLogger(__name__)


def sweep(dirs: list[Path] | None = None, max_age_h: float = RETENTION_HOURS) -> int:
    """Apaga arquivos mais velhos que `max_age_h`. Devolve quantos apagou."""
    limite = time.time() - max_age_h * 3600
    n = 0
    for d in (dirs if dirs is not None else [UPLOAD_DIR, AUDIO_DIR]):
        if not d.exists():
            continue
        for p in d.rglob("*"):
            if not p.is_file():
                continue
            try:
                if p.stat().st_mtime < limite:
                    p.unlink()
                    n += 1
            except OSError as e:
                log.warning("Nao consegui apagar %s: %s", p, e)
    if n:
        log.info("Retencao: %d arquivo(s) com mais de %gh apagado(s).", n, max_age_h)
    return n


def _loop() -> None:
    while True:
        try:
            sweep()
        except Exception:
            log.exception("Falha na varredura de retencao")
        time.sleep(SWEEP_INTERVAL_MIN * 60)


def start() -> None:
    """Sobe a varredura. Limpa imediatamente o que sobrou de execucoes antigas."""
    sweep()
    threading.Thread(target=_loop, name="goos-retencao", daemon=True).start()
    log.info("Retencao ativa: %gh, varredura a cada %g min, em %s",
             RETENTION_HOURS, SWEEP_INTERVAL_MIN, DATA_DIR)
