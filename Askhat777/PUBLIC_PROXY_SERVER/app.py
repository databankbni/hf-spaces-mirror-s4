#!/usr/bin/env python3
"""
GVP PUBLIC PROXY SERVER v5.0 — SHIELD ARCHITECTURE + ROUND-ROBIN
===================================================
КРИТИЧЕСКИЕ ИЗМЕНЕНИЯ v5.0 (ROUND-ROBIN: ВСЕ DTE-РЕЖИМЫ ОДНОВРЕМЕННО):
 
  - КОРЕНЬ ПРОБЛЕМЫ v3.2: приватник физически сидел на ОДНОМ DTE-режиме —
    какой бы клиент последним ни отправил /cmd, ВСЕ остальные клиенты
    временно видели ЕГО режим вместо своего.
 
  - [ARCH] atm_parser.py v3.0 теперь обходит по кругу ВСЕ режимы (0/1/2)
    независимо, без внешних команд. _dte_warmer_loop делает ОДИН запрос
    (proxy_mode=true, БЕЗ dte_mode) и получает ВСЕ ТРИ режима разом
    ({..общее.., "modes": {"0":..,"1":..,"2":..}}), раскладывая их по
    3 независимым кэш-слотам за 1 HTTP-вызов — экономия трафика к
    приватнику по сравнению со старой схемой "1 запрос на 1 слот".
 
  - [CMD] /cmd БОЛЬШЕ НЕ пересылается физически на приватник (round-robin
    работает независимо от команд) — только запоминает предпочтение uid
    локально (_cache.set_user_dte), как и раньше, за <1мс.
 
  - [LITE] Кэш на прокси теперь ВСЕГДА хранит FULL payload (warmer/_fetch_dte
    всегда используют client_ts=0) — LITE-редукция происходит НА ЛЕТУ в
    _merge() для каждого конкретного клиента, на основе ЕГО client_ts
    против PER-MODE entry.chain_ts (не общий _cache.chain_ts — режимы
    обновляются в разное время круговым обходом на приватнике).
 
  - [FETCH] _fetch_dte передаёт dte_mode ЯВНО (было dte_mode_hint, который
    main.py игнорировал) — main.py v5.0 реально читает этот параметр.
 
ИЗМЕНЕНИЯ v3.2 (для истории, всё ещё частично актуально):
 
[SESS]  UID-сессии: прокси сохраняет выбранный DTE-режим для каждого UID локально.
        Ответ на /cmd от советника отдается за < 1 мс из RAM.
"""
 
import os
import json
import asyncio
import time
import random
import logging
from typing import Optional, Dict, Any, Tuple, List
from contextlib import asynccontextmanager
 
import httpx
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
 
# ─── ЛОГИРОВАНИЕ ───────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO, format="%(asctime)s [PROXY v3.2] %(message)s")
log = logging.getLogger(__name__)
 
# Отключаем логи доступа uvicorn
logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
 
# ─── ENV ПЕРЕМЕННЫЕ ────────────────────────────────────────────────
HF_TOKEN     = os.environ.get("HF_TOKEN", "")
PROXY_SECRET = os.environ.get("PROXY_SECRET", "")
PRIVATE_URL  = os.environ.get(
    "PRIVATE_SPACE_URL",
    "https://askhat777-quikstrikecqgcstrike.hf.space"
)
 
# Глобальные переменные для кэширования истории сигналов в RAM
HF_DATASET: str = os.environ.get("HF_DATASET", "")  # Будет определено автоматически при старте
_history_cache = {
    "data": None,
    "ts": 0.0,
    "lock": asyncio.Lock()
}
HISTORY_CACHE_TTL = 10.0  # 10 секунд жизни кэша для защиты от DDOS со стороны MT5
 
# ─── КОНСТАНТЫ TTL И ЛИМИТОВ ───────────────────────────────────────
LITE_TTL           = 2.0     # сек  — LITE кэш рыночных данных
FULL_TTL           = 60.0    # сек  — FULL кэш рыночных данных
LICENSE_TTL        = 900.0   # сек  — 15 минут на кэш лицензии
LICENSE_TTL_JITTER = 120.0   # сек  — ± разброс TTL лицензии, чтобы обновления разных uid не кучковались
STALE_MARKET_MAX   = 30.0    # сек  — допустимый возраст устаревших рыночных данных
STALE_LIC_MAX      = 1800.0  # сек  — 30 минут для устаревшей лицензии (защита от падений)
MAX_MARKET_KEYS    = 100     # LRU  — максимум ключей в dte cache (по режимам и страйкам)
MAX_LICENSE_KEYS   = 2000    # LRU  — максимум uid в license cache
SELF_PING_INTERVAL = 1500    # сек  — пинг каждые 25 минут (HF Space не спит)
CMD_FORWARD_LIMIT  = 15.0    # сек  — минимальный интервал между физическими переключениями Selenium
WARMER_BACKOFF_MAX = 30.0    # сек  — потолок бэкоффа warmer-цикла при повторных 429/ошибках
 
 
# ─── CACHE ENTRIES ─────────────────────────────────────────────────
 
class DteCacheEntry:
    """Кэш рыночных данных для конкретного DTE-режима (0 или 1) и страйка."""
    __slots__ = ("body", "ts", "status", "ct", "updating", "lock", "chain_ts", "dte_mode", "strike_key", "last_used")
 
    def __init__(self, dte_mode: int, strike_key: str = ""):
        self.body: bytes      = b""
        self.ts: float        = 0.0
        self.status: int      = 200
        self.ct: str          = "application/json"
        self.updating: bool   = False
        self.lock             = asyncio.Lock()
        self.chain_ts: int    = 0
        self.dte_mode: int    = dte_mode
        self.strike_key: str  = strike_key
        self.last_used: float = time.monotonic()
 
 
class LicenseCacheEntry:
    """Кэш статуса лицензии для одного uid/key. Обновляется раз в ~15 минут (± джиттер)."""
    __slots__ = ("data", "ts", "updating", "lock", "last_used", "ttl")
 
    def __init__(self):
        self.data: Optional[Dict[str, Any]] = None  # {valid, lic_type, time_left, ...}
        self.ts: float      = 0.0
        self.updating: bool = False
        self.lock           = asyncio.Lock()
        self.last_used: float = time.monotonic()
        # [FIX 429] Джиттер персонально на запись — иначе много uid, созданных
        # почти одновременно (например сразу после рестарта прокси), обновлялись
        # бы все в одну и ту же секунду каждые 900 сек, давая пачку запросов разом.
        self.ttl: float = LICENSE_TTL + random.uniform(-LICENSE_TTL_JITTER, LICENSE_TTL_JITTER)
 
 
# ─── ДВОЙНОЙ КЭШ DTE И ЛИЦЕНЗИЙ ────────────────────────────────────
 
class DualCache:
    """
    Два независимых кэша:
      dte_cache      — по ключу (dte_mode, strike_key)
      license_cache  — по ключу uid (или key если задан)
      user_dte       — хранилище выбранного режима DTE для каждого пользователя
    """
 
    def __init__(self):
        self._dte: Dict[Tuple[int, str], DteCacheEntry] = {}
        self._license: Dict[str, LicenseCacheEntry] = {}
        self._user_dte: Dict[str, int] = {}  # uid -> preferred dte_mode
        self._dte_lock = asyncio.Lock()
        self._license_lock = asyncio.Lock()
        self.global_chain_ts: int = 0
        
        # Системные переменные для управления Selenium-сервером
        self.active_dte_mode: int = 0          # Глобальный дефолт
        self.current_private_dte_mode: int = 0 # Какой режим сейчас реально включен в Selenium
        self.last_cmd_sent_ts: float = 0.0     # Время последней отправки физической команды /cmd
 
    async def get_dte_entry(self, mode: int, strike_key: str) -> DteCacheEntry:
        key = (mode, strike_key)
        async with self._dte_lock:
            if key not in self._dte:
                if len(self._dte) >= MAX_MARKET_KEYS:
                    lru = min(self._dte, key=lambda k: self._dte[k].last_used)
                    del self._dte[lru]
                    log.debug(f"LRU evict DTE cache key={lru!r}")
                self._dte[key] = DteCacheEntry(mode, strike_key)
            entry = self._dte[key]
            entry.last_used = time.monotonic()
            return entry
 
    async def set_user_dte(self, uid: str, mode: int):
        async with self._dte_lock:
            self._user_dte[uid] = mode
            self.active_dte_mode = mode
 
    async def get_user_dte(self, uid: str) -> int:
        async with self._dte_lock:
            return self._user_dte.get(uid, self.active_dte_mode)
 
    async def invalidate_dte(self, mode: int):
        async with self._dte_lock:
            keys_to_reset = [k for k in self._dte.keys() if k[0] == mode]
            for k in keys_to_reset:
                self._dte[k].ts = 0.0
                self._dte[k].body = b""
        log.info(f"DTE cache[{mode}] invalidated")
 
    async def clear_dte_cache(self):
        async with self._dte_lock:
            self._dte.clear()
            self.global_chain_ts = 0
        log.info("DTE cache cleared entirely")
 
    async def set_chain_ts(self, ts: int):
        """Атомарная запись chain_ts."""
        async with self._dte_lock:
            if ts > self.global_chain_ts:
                self.global_chain_ts = ts
 
    async def get_chain_ts(self) -> int:
        async with self._dte_lock:
            return self.global_chain_ts
 
    async def get_license(self, lic_key: str) -> LicenseCacheEntry:
        async with self._license_lock:
            if lic_key not in self._license:
                if len(self._license) >= MAX_LICENSE_KEYS:
                    lru = min(self._license, key=lambda k: self._license[k].last_used)
                    del self._license[lru]
                self._license[lic_key] = LicenseCacheEntry()
            entry = self._license[lic_key]
            entry.last_used = time.monotonic()
            return entry
 
    async def status(self) -> dict:
        async with self._dte_lock:
            mk = [f"DTE{k[0]}:{k[1]}" for k in self._dte.keys()]
            cts = self.global_chain_ts
            active = self.active_dte_mode
            user_count = len(self._user_dte)
        async with self._license_lock:
            lk = len(self._license)
        return {
            "market_keys": mk,
            "market_count": len(mk),
            "license_count": lk,
            "global_chain_ts": cts,
            "active_dte_mode": active,
            "active_users_mapped": user_count,
        }
 
 
_cache = DualCache()
_http:  Optional[httpx.AsyncClient] = None
 
 
def _get_client_ip(request: Request) -> str:
    """Извлекает реальный IP клиента (учитывает Cloudflare / HF Spaces)."""
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return getattr(request.client, "host", "0.0.0.0")
 
 
def _get_prv_headers(client_ip: str = "") -> dict:
    token  = os.environ.get("HF_TOKEN",     HF_TOKEN)
    secret = os.environ.get("PROXY_SECRET", PROXY_SECRET)
    if not token or not secret:
        log.error("❌ HF_TOKEN или PROXY_SECRET не заданы — запросы к core будут отклонены!")
    headers = {
        "Authorization":  f"Bearer {token}",
        "X-Proxy-Secret": secret,
        "User-Agent":     "GVP-Proxy/3.2",
    }
    # Пробрасываем реальный IP клиента в Приватный Сервер
    if client_ip:
        headers["X-Forwarded-For"] = client_ip
        headers["X-Real-IP"] = client_ip
    return headers
 
 
# ─── LIFESPAN (Инициализация и запуск процессов) ───────────────────
 
@asynccontextmanager
async def lifespan(app: FastAPI):
    global _http, HF_DATASET
    _http = httpx.AsyncClient(
        timeout=httpx.Timeout(connect=10.0, read=15.0, write=5.0, pool=5.0),
        follow_redirects=True,
        limits=httpx.Limits(max_connections=12, max_keepalive_connections=6),
    )
    
    # === ВСТАВКА: Автоопределение имени датасета по HF_TOKEN ===
    if HF_TOKEN and not HF_DATASET:
        try:
            headers = {"Authorization": f"Bearer {HF_TOKEN}"}
            async with httpx.AsyncClient() as client:
                r = await client.get("https://huggingface.co/api/whoami-v2", headers=headers, timeout=5.0)
                if r.status_code == 200:
                    username = r.json().get("name")
                    HF_DATASET = f"{username}/quikstrike-data"
                    log.info(f"☁️ [Lifespan] Автоматически определен целевой датасет: {HF_DATASET}")
        except Exception as e:
            log.warning(f"⚠️ [Lifespan] Не удалось автоматически разрешить имя датасета: {e}")
    # ============================================================
 
    asyncio.create_task(_self_ping_loop())
    asyncio.create_task(_dte_warmer_loop())
    log.info("GVP-Proxy/3.2 запущен. Автономный Dual-DTE-cache активен.")
    yield
    await _http.aclose()
    log.info("GVP-Proxy/3.2 остановлен.")
 
 
app = FastAPI(
    title="GVP Public Proxy v3.2",
    docs_url=None,
    redoc_url=None,
    lifespan=lifespan,
)
 
 
# ─── SELF-PING (Защита от засыпания) ──────────────────────────────
 
async def _self_ping_loop():
    await asyncio.sleep(120)
    while True:
        try:
            async with httpx.AsyncClient(timeout=5) as c:
                await c.get("http://localhost:7860/health")
            log.debug("Self-ping OK")
        except Exception as e:
            log.debug(f"Self-ping: {e}")
        await asyncio.sleep(SELF_PING_INTERVAL)
 
 
# ─── AUTONOMOUS DTE WARMER LOOP (Автономный фоновый сборщик) ─────────
 
async def _dte_warmer_loop():
    """
    [ROUND-ROBIN v5.0] Фоновый автономный опрос приватного сервера.
 
    РАНЬШЕ: приватник физически сидел на ОДНОМ DTE-режиме за раз (переключаемом
    командой /cmd), варнер узнавал "какой сейчас активен" из ответа и клал
    данные в соответствующий ОДИН слот — остальные слоты "подмораживались"
    до следующего физического переключения (могли неделями не обновляться,
    если никто не просил именно тот режим).
 
    ТЕПЕРЬ: atm_parser.py v3.0 круговым обходом обновляет ВСЕ ТРИ режима
    независимо и параллельно (в смысле кэша) — они ВСЕГДА все актуальны
    одновременно, просто с разным возрастом данных (когда каждый последний
    раз попадал в очередь round-robin). Значит ОДИН HTTP-запрос без dte_mode
    (proxy_mode=true, без параметра dte_mode) отдаёт ответ вида
    {..общее.., "modes": {"0":.., "1":.., "2":..}} — и варнер раскладывает
    ВСЕ ТРИ секции по ТРЕМ кэш-слотам за ОДИН вызов, а не тремя отдельными
    запросами. Это даже ЭКОНОМИТ трафик к приватнику по сравнению со старой
    схемой (был 1 запрос на 1 актуальный слот — теперь 1 запрос на 3 слота).
    """
    await asyncio.sleep(5)  # Дать приватной платформе полностью подняться
    fail_count = 0
    while True:
        sleep_after = 2.0
        try:
            p = {"proxy_mode": "true", "client_ts": "0"}  # БЕЗ dte_mode — просим ВСЕ режимы разом
            try:
                resp = await _http.get(
                    f"{PRIVATE_URL}/data",
                    headers=_get_prv_headers(),
                    params=p,
                    timeout=10.0
                )
                if resp.status_code == 200:
                    fail_count = 0
                    raw = resp.content
                    try:
                        d = json.loads(raw)
                        modes = d.get("modes", {})
                        common_price_ts = int(d.get("price_ts", 0))
                        captured = []
                        for mode_key, mode_data in modes.items():
                            try:
                                srv_mode = int(mode_key)
                            except (TypeError, ValueError):
                                continue
                            if not isinstance(mode_data, dict):
                                continue
 
                            flat = dict(mode_data)
                            # per-mode "свежесть" — берём data_ts ЭТОГО режима
                            # (не общий chain_ts — режимы обновляются в разное
                            # время круговым обходом на приватнике)
                            mode_chain_ts = int(flat.get("data_ts", 0))
                            flat["price_ts"]  = common_price_ts
                            flat["chain_ts"]  = mode_chain_ts
                            flat["ts"]        = mode_chain_ts
                            flat["lite"]      = False
                            flat["current_dte_mode"] = srv_mode
                            for k in ("expired", "lic_type", "time_left", "expiry_time"):
                                flat.pop(k, None)
 
                            entry = await _cache.get_dte_entry(srv_mode, "")
                            entry.body = json.dumps(flat, ensure_ascii=False, separators=(",", ":")).encode()
                            entry.ts = time.time()
                            entry.status = 200
                            if mode_chain_ts > 0:
                                entry.chain_ts = mode_chain_ts
 
                            captured.append(f"{srv_mode}:{len(entry.body)}B")
 
                        if common_price_ts > 0:
                            await _cache.set_chain_ts(common_price_ts)
 
                        if captured:
                            log.info(f"[Warmer] Auto-captured ALL modes from private space: {', '.join(captured)}")
                        else:
                            log.warning("[Warmer] Ответ приватника не содержал секции 'modes' — проверь версию atm_parser.py/main.py")
                    except Exception as parse_err:
                        log.warning(f"Error parsing captured JSON: {parse_err}")
                elif resp.status_code == 429:
                    # [FIX 429] Бэкофф вместо долбёжки с той же частотой —
                    # часть причины на стороне инфраструктуры HF (Space-to-Space
                    # трафик), долбить с прежней скоростью только продлевает инцидент.
                    fail_count += 1
                    sleep_after = min(2.0 * (2 ** fail_count), WARMER_BACKOFF_MAX)
                    log.warning(f"Private space returned status 429 (подряд #{fail_count}, бэкофф {sleep_after:.0f}с)")
                else:
                    log.warning(f"Private space returned status {resp.status_code}")
            except Exception as fetch_err:
                log.warning(f"Background fetch connection error: {fetch_err}")
        except Exception as loop_err:
            log.error(f"Error in warmer loop: {loop_err}")
 
        # Опрашиваем приватный сервер каждые 2 секунды для поддержания высокой реалтайм точности
        # (или дольше — если только что словили 429/ошибку подряд, см. sleep_after выше)
        await asyncio.sleep(sleep_after)
 
 
# ─── ФОНОВАЯ ОТПРАВКА КОМАНДЫ ПЕРЕКЛЮЧЕНИЯ НА ПРИВАТНЫЙ СЕРВЕР ───────
# [ROUND-ROBIN v5.0] DEPRECATED — atm_parser.py v3.0 обходит все режимы по
# кругу самостоятельно, физическое переключение больше не требуется и не
# имеет эффекта на стороне приватника (parser_instance.set_dte_mode стал
# no-op). Функция сохранена НЕ вызываемой — на случай отката архитектуры.
 
async def _send_cmd_to_private(dte_mode: int):
    """
    Фоновая задача безопасной отправки команды переключения на приватный сервер.
    """
    try:
        resp = await _http.get(
            f"{PRIVATE_URL}/cmd",
            headers=_get_prv_headers(),
            params={"dte_mode": str(dte_mode)},
            timeout=10.0
        )
        if resp.status_code == 200:
            log.info(f"Successfully switched private server to DTE={dte_mode}")
        else:
            log.warning(f"Private server /cmd returned status {resp.status_code}")
    except Exception as e:
        log.error(f"Error forwarding switch command to private server: {e}")
 
 
# ─── MARKET CACHE: ОБНОВЛЕНИЕ ПРИ ХОЛОДНОМ СТАРТЕ ────────────────────
 
async def _fetch_dte(entry: DteCacheEntry, dte_mode: int, strike: str, extra_params: dict, max_retries: int = 1) -> bool:
    """
    Загружает данные для конкретного DTE-режима с приватного сервера.
    Используется как fallback при холодном старте (кэш ещё пуст) И для
    ленивого обновления протухших/ручных (mode,strike) слотов через _bg_dte.
 
    [ROUND-ROBIN v5.0] Параметр раньше назывался dte_mode_hint и main.py его
    ИГНОРИРОВАЛ (сервер физически был в одном режиме, hint ничего не решал).
    Теперь main.py реально читает "dte_mode" Query-параметр и отдаёт ПЛОСКИЙ
    payload именно ЭТОГО режима (см. main.py _get_mode_data) — переименовано
    в dte_mode, это больше не подсказка, а обязательный рабочий параметр.
    """
    p = dict(extra_params)
    p["proxy_mode"] = "true"
    p["client_ts"]  = "0"
    p["dte_mode"] = str(dte_mode)
    if strike:
        p["manual_strike"] = strike
 
    for attempt in range(1, max_retries + 1):
        try:
            resp = await _http.get(
                f"{PRIVATE_URL}/data",
                headers=_get_prv_headers(),
                params=p
            )
            if resp.status_code == 200:
                raw = resp.content
                mode_chain_ts = 0
                try:
                    d = json.loads(raw)
                    # per-mode свежесть — main.py кладёт "data_ts" именно
                    # ЭТОГО режима (не общий chain_ts, который у round-robin
                    # для разных режимов отличается)
                    mode_chain_ts = int(d.get("data_ts", d.get("chain_ts", 0)))
                    d["chain_ts"] = mode_chain_ts
                    d["ts"]       = mode_chain_ts
                    # Убираем лицензионный блок для устранения утечек
                    for k in ("expired", "lic_type", "time_left", "expiry_time"):
                        d.pop(k, None)
                    raw = json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode()
                except Exception as e:
                    log.warning(f"DTE[{dte_mode}] parse check error: {e}")
 
                entry.body   = raw
                entry.ts     = time.time()
                entry.status = 200
 
                if mode_chain_ts > 0:
                    entry.chain_ts = mode_chain_ts
                    await _cache.set_chain_ts(mode_chain_ts)
 
                log.info(f"DTE[{dte_mode}:{strike!r}] FULL refreshed {len(raw)}B")
                return True
        except Exception as e:
            log.warning(f"DTE[{dte_mode}] fetch error: {e}")
    return False
 
 
# ─── LICENSE CACHE: ОБНОВЛЕНИЕ ─────────────────────────────────────
 
async def _fetch_license(entry: LicenseCacheEntry, uid: str, key: str, client_ip: str = ""):
    params: dict = {"uid": uid}
    if key:
        params["key"] = key
    try:
        resp = await _http.get(
            f"{PRIVATE_URL}/validate_license",
            headers=_get_prv_headers(client_ip),  # <--- Передаем IP сюда
            params=params,
        )
        if resp.status_code == 200:
            entry.data = resp.json()
            entry.ts   = time.time()
        elif resp.status_code == 403:
            try: body = resp.json()
            except Exception: body = {}
            entry.data = {
                "valid": False, "expired": True, "lic_type": body.get("lic_type", "EXPIRED"),
                "time_left": "0d 0h 0m", "status": body.get("status", "EXPIRED"),
            }
            entry.ts = time.time()
    except Exception as e:
        log.warning(f"License fetch error: {e}")
 
async def _bg_license(entry: LicenseCacheEntry, uid: str, key: str, client_ip: str):
    try:
        await _fetch_license(entry, uid, key, client_ip)
    finally:
        async with entry.lock:
            entry.updating = False
 
 
async def _bg_dte(entry: DteCacheEntry, dte_mode: int, strike: str, extra_params: dict):
    """
    [FIX 429] Фоновое обновление DTE-записи по факту обращения (не блокирует
    текущий запрос — он уже отдал клиенту то, что было в entry.body). Нужен
    именно для ручных manual_strike теперь, когда их убрали из вечного
    _dte_warmer_loop(): без этого такая запись обновилась бы один раз на
    холодном старте и больше никогда — пользователь получал бы всё более
    устаревшие данные. Тот же паттерн, что уже используется для лицензий
    (_bg_license) — обновление раз в TTL, только по факту чтения, а не заранее.
    """
    try:
        await _fetch_dte(entry, dte_mode, strike, extra_params, max_retries=1)
    finally:
        async with entry.lock:
            entry.updating = False
 
 
# ─── UTILS ─────────────────────────────────────────────────────────
 
def _lic_key(uid: str, key: str) -> str:
    k = (key or "").strip()
    return k if k else uid
 
 
# ─── UTILS (ИСПРАВЛЕНО v3.2 + ПАТЧ Д) ──────────────────────────────
 
_LITE_FIELD_KEYS = (
    "status", "future_price", "atm_strike", "straddle_premium", "session_iv",
    "dte_days", "active_tab", "sigma_pts", "center", "qs_method",
    "atm_frozen", "premiums_frozen", "frozen_strike", "frozen_straddle",
    "frozen_call_pr", "frozen_put_pr", "gex_walls", "current_dte_mode",
    "selected_tab_info",
)
 
 
def _merge(market_body: bytes, lic: dict, client_ts: int = 0, entry_chain_ts: int = 0) -> bytes:
    """
    Вставляет лицензионный блок в рыночные данные.
    Это единственное место, где лицензионный блок соединяется с рыночными данными.
 
    [ROUND-ROBIN v5.0] Кэш на прокси теперь ВСЕГДА хранит FULL payload
    (warmer и _fetch_dte всегда шлют client_ts=0 на приватник, получая
    полный набор полей) — иначе разным клиентам с разным client_ts
    пришлось бы держать отдельные закэшированные lite/full версии одного
    и того же (mode,strike) слота. Вместо этого LITE-редукция происходит
    ЗДЕСЬ, на лету, для каждого конкретного клиента: если ЕГО client_ts
    говорит "у меня уже есть эти же самые страйки" (>= entry_chain_ts —
    per-mode timestamp, НЕ общий, т.к. round-robin режимы обновляются
    в разное время) — возвращаем компактное подмножество полей вместо
    полного strikes[]-массива, экономя парсинг на клиенте. JSON и так
    парсится здесь ради мёржа лицензии — LITE-извлечение не добавляет
    отдельного decode-прохода.
    """
    try:
        d = json.loads(market_body)
        is_lite = (client_ts > 0 and entry_chain_ts > 0 and client_ts >= entry_chain_ts)
        if is_lite:
            out = {k: d.get(k) for k in _LITE_FIELD_KEYS if k in d}
            out["lite"]     = True
            out["price_ts"] = d.get("price_ts", 0)
            out["chain_ts"] = entry_chain_ts
            out["ts"]       = entry_chain_ts
        else:
            out = d
            out["lite"] = False
        out["lic_type"]    = lic.get("lic_type",    "UNKNOWN")
        out["time_left"]   = lic.get("time_left",   "?")
        # [PATCH Д: Expired flag] Динамический флаг блокировки в зависимости от валидности лицензии
        out["expired"]     = not lic.get("valid", False)
        out["expiry_time"] = lic.get("expiry_time", 0)
        return json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode()
    except Exception:
        return market_body  # fallback — отдаём рыночные данные без лицензионного блока
 
 
# ─── СКАЧИВАНИЕ ИСТОРИИ СИГНАЛОВ ИЗ HF ─────────────────────────────
 
async def get_signal_history_from_hf(limit: int = 100) -> List[Dict[str, Any]]:
    """
    Асинхронно скачивает историю сигналов напрямую из Hugging Face.
    Использует RAM-кэш на 10 секунд для минимизации задержек и нагрузки на API.
    Возвращает список сигналов в обратном хронологическом порядке (сначала новые).
    """
    global HF_DATASET
    if not HF_DATASET:
        return []
 
    now = time.monotonic()
 
    # Быстрый возврат из кэша (без блокировки)
    if _history_cache["data"] is not None and (now - _history_cache["ts"]) < HISTORY_CACHE_TTL:
        return _history_cache["data"][:limit]
 
    async with _history_cache["lock"]:
        # Повторная проверка под блокировкой
        if _history_cache["data"] is not None and (now - _history_cache["ts"]) < HISTORY_CACHE_TTL:
            return _history_cache["data"][:limit]
 
        url = f"https://huggingface.co/datasets/{HF_DATASET}/resolve/main/composite_signal_history.json"
        headers = {}
        if HF_TOKEN:
            headers["Authorization"] = f"Bearer {HF_TOKEN}"
            
        try:
            resp = await _http.get(url, headers=headers, timeout=10.0)
            if resp.status_code == 200:
                data = resp.json()
                if isinstance(data, list):
                    # Разворачиваем список, чтобы новые сигналы шли первыми
                    data.reverse()
                    _history_cache["data"] = data
                    _history_cache["ts"] = now
                    return data[:limit]
            else:
                log.warning(f"⚠️ Ошибка получения истории из HF: HTTP {resp.status_code}")
        except Exception as e:
            log.error(f"❌ Ошибка при запросе файла истории сигналов из HF: {e}")
        
        # Если запрос не удался, но в кэше есть старые данные, возвращаем их
        if _history_cache["data"] is not None:
            return _history_cache["data"][:limit]
        
        return []
 
 
# ─── ГЛАВНЫЙ ENDPOINT /data (Поток из кэша) ──────────────────────────
 
@app.get("/data")
async def proxy_data(request: Request):
    """
    Основной клиентский endpoint для MT5.
    Полностью обслуживает клиента из RAM-кэша прокси.
    """
    params  = dict(request.query_params)
    uid     = params.get("uid", "")
    key     = params.get("key", "")
    strike  = params.get("manual_strike", "")
    lkey    = _lic_key(uid, key)
    now     = time.time()
    
    # === ИЗВЛЕЧЕНИЕ IP-АДРЕСА ===
    client_ip = _get_client_ip(request)
 
    # ════════════════════════════════════════════════════════════
    # ШАГ 1: ПРОВЕРКА ЛИЦЕНЗИИ (LicenseCache)
    # ════════════════════════════════════════════════════════════
    le = await _cache.get_license(lkey)
 
    if le.ts == 0:
        async with le.lock:
            if le.ts == 0:
                # Передаем IP в функцию проверки лицензии
                await _fetch_license(le, uid, key, client_ip)
 
    if le.data is None:
        return JSONResponse(status_code=503, content={
            "error": "License server unavailable",
            "status": "OFFLINE",
        })
 
    lic_age = now - le.ts
 
    if lic_age >= le.ttl and not le.updating:
        async with le.lock:
            if not le.updating:
                le.updating = True
                # Передаем IP в фоновую функцию обновления
                asyncio.create_task(_bg_license(le, uid, key, client_ip))
 
    if not le.data.get("valid", False):
        return JSONResponse(status_code=200, content={
            "expired":   True,
            "status":    le.data.get("status",    "EXPIRED"),
            "lic_type":  le.data.get("lic_type",  "EXPIRED"),
            "time_left": le.data.get("time_left", "0d 0h 0m"),
            "uid":       uid,
            "message":   "License expired or invalid. Contact @ASKHAT_1985",
        })
 
    # ════════════════════════════════════════════════════════════
    # ШАГ 2: ПОЛУЧЕНИЕ ПРЕДПОЧТЕНИЯ DTE И РЫНОЧНЫХ ДАННЫХ
    # ════════════════════════════════════════════════════════════
    active_dte = await _cache.get_user_dte(uid)
    entry = await _cache.get_dte_entry(active_dte, strike)
 
    # [ROUND-ROBIN v5.0] chain_ts теперь PER-MODE (entry.chain_ts), а не
    # общий _cache.get_chain_ts() — режимы 0/1/2 обновляются в разное время
    # круговым обходом на приватнике, общий timestamp дал бы неверное
    # "свежо"/"устарело" решение для режима, который давно не обновлялся.
    client_ts  = int(params.get("client_ts", 0) or 0)
    is_lite    = (entry.chain_ts > 0) and (client_ts > 0) and (client_ts >= entry.chain_ts)
    ttl        = LITE_TTL if is_lite else FULL_TTL
 
    age = now - entry.ts
    x_cache = ""
 
    if entry.ts == 0 or not entry.body:
        # Холодный старт: если планировщик еще не успел прогреть, забираем синхронно
        async with entry.lock:
            if entry.ts == 0 or not entry.body:
                await _fetch_dte(entry, active_dte, strike, params, max_retries=1)
        x_cache = "MISS"
    else:
        # Все последующие запросы идут ИСКЛЮЧИТЕЛЬНО из RAM-кэша!
        if age >= ttl:
            x_cache = f"HIT-STALE-DTE{active_dte}"
            # [FIX 429] Раньше "" обновлялся вечным warmer'ом, а ручные manual_strike
            # тоже держались свежими им же (побочный эффект размножения потоков).
            # Теперь warmer держит только "" — эта строка обновляет В ФОНЕ (не
            # блокируя текущий ответ) ЛЮБОЙ устаревший ключ по факту обращения,
            # включая ручные strike. Не чаще одного фонового обновления за раз на ключ.
            if not entry.updating:
                async with entry.lock:
                    if not entry.updating:
                        entry.updating = True
                        asyncio.create_task(_bg_dte(entry, active_dte, strike, params))
        else:
            x_cache = f"HIT-DTE{active_dte}"
 
    if not entry.body:
        return JSONResponse(status_code=503, content={
            "error": "Market data unavailable. Parser warming up.",
            "status": "WARMING",
        })
 
    # ════════════════════════════════════════════════════════════
    # ШАГ 3: СБОРКА ОТВЕТА (Dynamic Merge + per-client LITE редукция)
    # ════════════════════════════════════════════════════════════
    final = _merge(entry.body, le.data, client_ts=client_ts, entry_chain_ts=entry.chain_ts)
 
    return Response(
        final,
        status_code=200,
        media_type="application/json",
        headers={
            "X-Cache":     x_cache,
            "X-Cache-Lic": f"AGE={int(lic_age)}s",
            "X-DTE":       str(active_dte),
        },
    )
 
 
# ─── /cmd: ПЕРЕКЛЮЧЕНИЕ DTE (Интеллектуальная маршрутизация) ─────────
 
@app.get("/cmd")
async def proxy_cmd(request: Request):
    """
    Переключение DTE-режима для конкретного пользователя.
    Обновляет локальную UID-сессию за < 1 мс.
 
    [ROUND-ROBIN v5.0] Физическая пересылка /cmd на приватный сервер
    УБРАНА — atm_parser.py v3.0 обходит все режимы (0/1/2) по кругу
    самостоятельно и непрерывно, независимо от того, что кто-то выбрал.
    Эта команда теперь ТОЛЬКО запоминает предпочтение uid локально на
    прокси (_cache.set_user_dte) — дальнейшие /data-запросы этого uid
    достают нужный слот из уже готового (постоянно свежего) кэша.
    """
    try:
        dte_mode = int(request.query_params.get("dte_mode", 0))
        uid      = request.query_params.get("uid", "")
        
        if uid:
            # Запоминаем DTE режим только для этого пользователя
            await _cache.set_user_dte(uid, dte_mode)
            log.info(f"Local session DTE set to {dte_mode} for uid={uid[:15]!r}")
 
        return JSONResponse(content={"status": "ok", "dte_mode": dte_mode})
    except Exception as e:
        log.error(f"/cmd error: {e}")
        return JSONResponse(status_code=500, content={"error": str(e)})
 
 
# ─── /signal_history: ИСТОРИЯ СИГНАЛОВ ──────────────────────────────
 
@app.get("/signal_history")
async def proxy_signal_history(request: Request):
    """
    API эндпоинт для отдачи истории изменения торговых сигналов.
    Параметры:
    limit - максимальное количество возвращаемых записей (1-500, по умолчанию 100)
    """
    params = dict(request.query_params)
    limit_val = 100
    try:
        limit_val = int(params.get("limit", 100))
        if limit_val > 500:
            limit_val = 500
        if limit_val < 1:
            limit_val = 1
    except ValueError:
        pass
 
    history = await get_signal_history_from_hf(limit=limit_val)
    return JSONResponse(content={"history": history})
 
 
# ─── /health и /status ──────────────────────────────────────────────
 
@app.get("/")
@app.get("/health")
async def health():
    s = await _cache.status()
    return {
        "status":           "ok",
        "proxy":            "GVP-Proxy/3.2",
        "global_chain_ts":  s["global_chain_ts"],
        "market_entries":   s["market_count"],
        "license_entries":  s["license_count"],
        "active_users":     s["active_users_mapped"],
        "private_url":      PRIVATE_URL[:35] + "...",
    }
 
 
@app.get("/status")
async def status():
    s = await _cache.status()
    return {
        "proxy_version": "3.2",
        "global_chain_ts": s["global_chain_ts"],
        "market_cache": {
            "entries": s["market_count"],
            "max":     MAX_MARKET_KEYS,
            "keys":    s["market_keys"][:15],
        },
        "license_cache": {
            "entries": s["license_count"],
            "max":     MAX_LICENSE_KEYS,
        },
        "config": {
            "lite_ttl":     LITE_TTL,
            "full_ttl":     FULL_TTL,
            "license_ttl":  LICENSE_TTL,
            "private_url":  PRIVATE_URL[:40] + "...",
            "token_set":    bool(HF_TOKEN),
            "secret_set":   bool(PROXY_SECRET),
        },
    }
 
 
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=7860, access_log=False)