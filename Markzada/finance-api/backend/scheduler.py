import asyncio
import logging
import os
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler

logger = logging.getLogger(__name__)

_scheduler: AsyncIOScheduler | None = None
_sse_queues: list[asyncio.Queue] = []


def register_queue(q: asyncio.Queue):
    _sse_queues.append(q)


def unregister_queue(q: asyncio.Queue):
    try:
        _sse_queues.remove(q)
    except ValueError:
        pass


async def _broadcast_update():
    for q in list(_sse_queues):
        try:
            q.put_nowait("update")
        except asyncio.QueueFull:
            pass


async def _poll(app_state: dict):
    from drive_client import download_excel, get_file_modified_time
    from excel_reader import get_all_daily_data, read_db_sheet

    file_id = os.environ.get("DRIVE_FILE_ID", "")
    if not file_id:
        return

    try:
        modified = get_file_modified_time(file_id)
        if modified == app_state.get("last_modified"):
            return

        logger.info("Planilha alterada em %s — recarregando dados...", modified)
        excel_bytes = download_excel(file_id)
        app_state["monthly"] = read_db_sheet(excel_bytes)
        app_state["daily"] = get_all_daily_data(excel_bytes)
        app_state["last_modified"] = modified
        app_state["last_update"] = datetime.now().isoformat()

        await _broadcast_update()
        logger.info("Dados atualizados e evento SSE enviado.")
    except Exception as exc:
        logger.error("Erro ao verificar planilha: %s", exc)


def start_scheduler(app_state: dict):
    global _scheduler
    interval = int(os.environ.get("POLL_INTERVAL_SECONDS", "300"))
    _scheduler = AsyncIOScheduler()
    _scheduler.add_job(_poll, "interval", seconds=interval, args=[app_state])
    _scheduler.start()
    logger.info("Scheduler iniciado — verificando a cada %d segundos.", interval)


def stop_scheduler():
    if _scheduler:
        _scheduler.shutdown(wait=False)
