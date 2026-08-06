import asyncio
import calendar
import json
import logging
import os
from collections import defaultdict
from contextlib import asynccontextmanager
from datetime import datetime

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from pathlib import Path

CACHE_DIR = Path(__file__).parent / "cache"
APP_CACHE_FILE = CACHE_DIR / "app_cache.json"


def _save_app_cache():
    """Persiste app_state em JSON para carregamento rápido no próximo início."""
    try:
        CACHE_DIR.mkdir(exist_ok=True)
        data = {
            "monthly": app_state["monthly"],
            "daily": app_state["daily"],
            "fechamento": app_state["fechamento"],
            "dias_trabalhados": {str(k): v for k, v in app_state["dias_trabalhados"].items()},
            "caixa_breakdown": app_state["caixa_breakdown"],
            "boleto_breakdown": app_state["boleto_breakdown"],
            "sheet_names": app_state["sheet_names"],
            "last_update": app_state["last_update"],
            "last_modified": str(app_state["last_modified"]) if app_state["last_modified"] else None,
        }
        APP_CACHE_FILE.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        logging.info("Cache app salvo: %d meses.", len(app_state["monthly"]))
    except Exception as e:
        logging.warning("Erro ao salvar cache app: %s", e)


def _load_app_cache() -> bool:
    """Carrega cache JSON no app_state. Retorna True se carregou."""
    if not APP_CACHE_FILE.exists():
        return False
    try:
        data = json.loads(APP_CACHE_FILE.read_text(encoding="utf-8"))
        app_state["monthly"] = data.get("monthly", [])
        app_state["daily"] = data.get("daily", [])
        app_state["fechamento"] = data.get("fechamento", {"distribuidores": [], "contas": []})
        app_state["dias_trabalhados"] = {int(k): v for k, v in data.get("dias_trabalhados", {}).items()}
        app_state["caixa_breakdown"] = data.get("caixa_breakdown", [])
        app_state["boleto_breakdown"] = data.get("boleto_breakdown", [])
        app_state["sheet_names"] = data.get("sheet_names", [])
        app_state["last_update"] = data.get("last_update")
        app_state["last_modified"] = data.get("last_modified")
        app_state["is_cache"] = True
        logging.info("Cache local carregado: %d meses.", len(app_state["monthly"]))
        return True
    except Exception as e:
        logging.warning("Erro ao carregar cache app: %s", e)
        return False


def _save_daily_cache(daily_entries: list[dict]):
    """Salva totais diários de anos anteriores em JSON (não mudam)."""
    current_year = datetime.now().year
    CACHE_DIR.mkdir(exist_ok=True)
    by_year: dict[int, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for e in daily_entries:
        if e.get("tipo") == "receita" and e.get("data"):
            year = int(e["data"][:4])
            if year < current_year:
                by_year[year][e["data"]] += e["valor"]
    for year, dates in by_year.items():
        path = CACHE_DIR / f"daily_{year}.json"
        if not path.exists():
            path.write_text(
                json.dumps({k: round(v, 2) for k, v in sorted(dates.items())},
                           ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            logging.info("Cache diário salvo: %s (%d dias)", path.name, len(dates))

load_dotenv(Path(__file__).parent / ".env")

from excel_reader import get_all_daily_data, read_db_sheet, read_fechamento_boletos, read_dias_trabalhados, read_caixa_breakdown, read_boleto_breakdown
from models import BreakdownItem, DailyEntry, MonthData, Summary
from scheduler import register_queue, start_scheduler, stop_scheduler, unregister_queue

logging.basicConfig(level=logging.INFO)

app_state: dict = {
    "monthly": [],
    "daily": [],
    "fechamento": {"distribuidores": [], "contas": []},
    "dias_trabalhados": {},
    "caixa_breakdown": [],
    "boleto_breakdown": [],
    "last_modified": None,
    "last_update": None,
    "sheet_names": [],
    "excel_bytes": None,
    "is_cache": False,
}


async def _fetch_from_drive(file_id: str):
    """Busca planilha do Drive em background, atualiza app_state e salva cache."""
    try:
        from drive_client import download_excel, get_file_modified_time
        from scheduler import _broadcast_update
        import pandas as pd, io as _io
        logging.info("Buscando planilha do Google Drive...")
        loop = asyncio.get_event_loop()
        excel_bytes = await loop.run_in_executor(None, download_excel, file_id)
        modified = await loop.run_in_executor(None, get_file_modified_time, file_id)
        app_state["excel_bytes"] = excel_bytes
        app_state["monthly"] = read_db_sheet(excel_bytes)
        app_state["daily"] = get_all_daily_data(excel_bytes)
        app_state["fechamento"] = read_fechamento_boletos(excel_bytes)
        app_state["dias_trabalhados"] = read_dias_trabalhados(excel_bytes)
        app_state["caixa_breakdown"] = read_caixa_breakdown(excel_bytes)
        app_state["boleto_breakdown"] = read_boleto_breakdown(excel_bytes)
        app_state["sheet_names"] = pd.ExcelFile(_io.BytesIO(excel_bytes), engine="openpyxl").sheet_names
        app_state["last_modified"] = modified
        app_state["last_update"] = datetime.now().isoformat()
        app_state["is_cache"] = False
        logging.info("Planilha carregada do Drive: %d meses.", len(app_state["monthly"]))
        _save_daily_cache(app_state["daily"])
        _save_app_cache()
        await _broadcast_update()
    except Exception as e:
        logging.error("Erro ao carregar planilha do Drive: %s", e)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 1. Carrega cache local imediatamente (ms)
    _load_app_cache()

    # 2. Inicia busca do Drive em background
    file_id = os.environ.get("DRIVE_FILE_ID", "")
    if file_id:
        asyncio.create_task(_fetch_from_drive(file_id))
    else:
        logging.warning("DRIVE_FILE_ID não configurado — usando dados do cache local.")

    start_scheduler(app_state)
    yield
    stop_scheduler()


app = FastAPI(title="Dashboard Financeiro", lifespan=lifespan)

frontend_url = os.environ.get("FRONTEND_URL", "http://localhost:5173")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[frontend_url, "http://localhost:5173"],
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)

# ─── Patches de contas da empresa ────────────────────────────────────────────
PATCHES_FILE = CACHE_DIR / "empresa_patches.json"
_patches_cache: dict | None = None


def _load_patches() -> dict:
    global _patches_cache
    if _patches_cache is not None:
        return _patches_cache
    # Fonte primária: aba "Patches" na planilha (persiste entre restarts)
    spreadsheet_id = os.environ.get("DRIVE_FILE_ID", "")
    if spreadsheet_id:
        try:
            from sheets_client import load_patches_from_sheet
            _patches_cache = load_patches_from_sheet(spreadsheet_id)
            return _patches_cache
        except Exception as e:
            logging.warning("Sheets patches load falhou, usando arquivo local: %s", e)
    # Fallback: arquivo local
    try:
        if PATCHES_FILE.exists():
            _patches_cache = json.loads(PATCHES_FILE.read_text(encoding="utf-8"))
            return _patches_cache
    except Exception as e:
        logging.warning("Erro ao carregar patches: %s", e)
    _patches_cache = {}
    return _patches_cache


def _save_patches(patches: dict):
    global _patches_cache
    _patches_cache = patches
    # Fonte primária: aba "Patches" na planilha
    spreadsheet_id = os.environ.get("DRIVE_FILE_ID", "")
    if spreadsheet_id:
        try:
            from sheets_client import save_patches_to_sheet
            save_patches_to_sheet(spreadsheet_id, patches)
        except Exception as e:
            logging.warning("Sheets patches save falhou: %s", e)
    # Backup local
    try:
        CACHE_DIR.mkdir(exist_ok=True)
        PATCHES_FILE.write_text(json.dumps(patches, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        logging.warning("Erro ao salvar patches localmente: %s", e)


def _filter_by_year(monthly: list, year: int | None) -> list:
    if year is None:
        return monthly
    return [m for m in monthly if m.get("ano") == year]


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/summary", response_model=Summary)
def get_summary(year: int = Query(None)):
    all_monthly = app_state["monthly"]
    if not all_monthly:
        raise HTTPException(status_code=503, detail="Dados ainda não carregados.")

    monthly = _filter_by_year(all_monthly, year)
    if not monthly:
        monthly = all_monthly  # fallback se o ano não tiver dados

    total_rec = sum(m["total_receita"] for m in monthly)
    total_desp = sum(m["total_despesa"] for m in monthly)
    lucro = total_rec - total_desp

    melhor = max(monthly, key=lambda m: m["total_receita"])

    # último saldo_conta não-nulo do período (ordenado por ano/mês)
    MESES_IDX = ["Jan","Fev","Mar","Abr","Mai","Jun","Jul","Ago","Set","Out","Nov","Dez"]
    monthly_sorted = sorted(
        monthly,
        key=lambda m: (m.get("ano") or 0, MESES_IDX.index(m["mes"]) if m["mes"] in MESES_IDX else 99)
    )
    saldo_conta = None
    saldo_variacao = None
    com_saldo = [m for m in monthly_sorted if m.get("saldo_conta") is not None]
    saldo_mes_anterior = None
    if com_saldo:
        saldo_conta = com_saldo[-1]["saldo_conta"]
        if len(com_saldo) >= 2:
            saldo_variacao = round(com_saldo[-1]["saldo_conta"] - com_saldo[-2]["saldo_conta"], 2)
            saldo_mes_anterior = com_saldo[-2].get("mes")

    return Summary(
        total_receita=round(total_rec, 2),
        total_despesa=round(total_desp, 2),
        lucro_total=round(lucro, 2),
        saldo_conta=saldo_conta,
        saldo_variacao=saldo_variacao,
        saldo_mes_anterior=saldo_mes_anterior,
        melhor_mes=melhor["mes"],
        melhor_mes_ano=melhor.get("ano"),
        melhor_mes_lucro=round(melhor["total_receita"], 2),
        ultimo_update=app_state["last_update"] or "",
    )


@app.get("/api/monthly", response_model=list[MonthData])
def get_monthly(year: int = Query(None)):
    monthly = app_state["monthly"]
    if not monthly:
        raise HTTPException(status_code=503, detail="Dados ainda não carregados.")
    return [MonthData(**m) for m in _filter_by_year(monthly, year)]


@app.post("/api/refresh")
async def force_refresh():
    file_id = os.environ.get("DRIVE_FILE_ID", "")
    if not file_id:
        raise HTTPException(status_code=503, detail="DRIVE_FILE_ID não configurado.")
    try:
        from drive_client import download_excel, get_file_modified_time
        from excel_reader import get_all_daily_data, read_db_sheet
        from scheduler import _broadcast_update
        modified = get_file_modified_time(file_id)
        excel_bytes = download_excel(file_id)
        app_state["monthly"] = read_db_sheet(excel_bytes)
        app_state["daily"] = get_all_daily_data(excel_bytes)
        app_state["dias_trabalhados"] = read_dias_trabalhados(excel_bytes)
        app_state["caixa_breakdown"] = read_caixa_breakdown(excel_bytes)
        app_state["boleto_breakdown"] = read_boleto_breakdown(excel_bytes)
        app_state["fechamento"] = read_fechamento_boletos(excel_bytes)
        app_state["last_modified"] = modified
        app_state["last_update"] = datetime.now().isoformat()
        await _broadcast_update()
        return {"ok": True, "meses": len(app_state["monthly"]), "update": app_state["last_update"]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/breakdown", response_model=list[BreakdownItem])
def get_breakdown(type: str = Query("receita"), month: int = Query(None)):
    monthly = app_state["monthly"]
    if not monthly:
        raise HTTPException(status_code=503, detail="Dados ainda não carregados.")

    if month is not None and 1 <= month <= len(monthly):
        data = [monthly[month - 1]]
    else:
        data = monthly

    if type == "receita":
        totals = {
            "Boleto": sum(m["receita_boleto"] for m in data),
            "PIX": sum(m["receita_pix"] for m in data),
            "Cartão": sum(m["receita_cartao"] for m in data),
            "Dinheiro": sum(m["receita_dinheiro"] for m in data),
        }
    else:
        totals = {
            "Distribuidores": sum(m["despesa_distribuidores"] for m in data),
            "Luzenetsist": sum(m["despesa_luzenetsist"] for m in data),
            "Veículo": sum(m["despesa_veiculo"] for m in data),
            "Funsalaplan": sum(m["despesa_funsalaplan"] for m in data),
        }

    total_geral = sum(totals.values())
    return [
        BreakdownItem(
            categoria=cat,
            valor=round(val, 2),
            percentual=round((val / total_geral * 100) if total_geral else 0, 1),
        )
        for cat, val in totals.items()
        if val > 0
    ]


@app.get("/api/daily", response_model=list[DailyEntry])
def get_daily(month: int = Query(..., ge=1, le=12)):
    daily = app_state["daily"]
    filtered = [
        DailyEntry(data=e["data"], valor=e["valor"], categoria=e["categoria"])
        for e in daily
        if int(e["data"][5:7]) == month
    ]
    return filtered


@app.get("/events")
async def sse_events():
    queue: asyncio.Queue = asyncio.Queue(maxsize=10)
    register_queue(queue)

    async def stream():
        try:
            yield "data: connected\n\n"
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=30)
                    yield f"data: {event}\n\n"
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
        finally:
            unregister_queue(queue)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/health")
def health():
    return {"status": "ok", "meses_carregados": len(app_state["monthly"])}


@app.get("/api/fechamento")
def get_fechamento(section: str = Query("distribuidores")):
    data = app_state["fechamento"]
    return data.get(section, [])


@app.get("/api/resumo-mes")
def get_resumo_mes(mes: int = Query(..., ge=1, le=12), ano: int = Query(...)):
    MESES_LABEL_LIST = ["Jan","Fev","Mar","Abr","Mai","Jun","Jul","Ago","Set","Out","Nov","Dez"]
    mes_label = MESES_LABEL_LIST[mes - 1]
    mes_str = f"{ano}-{mes:02d}"
    today_str = datetime.now().strftime("%Y-%m-%d")

    # Entradas diárias de receita para o mês — apenas Caixa (já inclui Boleto+Pix+Cartão+Dinheiro)
    # Ignoramos as abas Pix separadas pois o Caixa já as contém, evitando dupla contagem
    daily_all = app_state["daily"]
    entries = [e for e in daily_all if e["data"].startswith(mes_str) and e.get("categoria") == "receita_caixa"]

    dias_dict: dict[str, float] = defaultdict(float)
    for e in entries:
        dias_dict[e["data"]] += e["valor"]

    dias = sorted([{"data": k, "total": round(v, 2)} for k, v in dias_dict.items()], key=lambda x: x["data"])

    is_current = mes_str == today_str[:7]

    # "Hoje" ou último dia com dados de entradas (ignora dias zerados)
    hoje = None
    if dias:
        dias_ate_hoje = [d for d in dias if d["data"] <= today_str]
        found_today = next((d for d in dias_ate_hoje if d["data"] == today_str and d["total"] > 0), None)
        if found_today:
            hoje = found_today
        elif is_current:
            # Usa último dia com entradas reais em vez de mostrar hoje zerado
            ultimo_com_dados = next((d for d in reversed(dias_ate_hoje) if d["total"] > 0), None)
            hoje = ultimo_com_dados  # None se não tiver dado algum no mês
        else:
            hoje = dias[-1]

    # Último dia com saídas reais no mês (independente do hoje de entradas)
    saidas_dias = sorted(
        set(e["data"] for e in app_state["boleto_breakdown"]
            if e["data"].startswith(mes_str) and e["data"] <= today_str),
        reverse=True,
    )
    ref_date_saidas = saidas_dias[0] if saidas_dias else (hoje["data"] if hoje else None)
    saidas_hoje = None
    if ref_date_saidas:
        total_saidas = sum(
            e["valor"] for e in app_state["boleto_breakdown"]
            if e["data"] == ref_date_saidas
        )
        saidas_hoje = round(total_saidas, 2) if total_saidas > 0 else 0.0

    # Breakdown de entradas por dia do mês (Boleto/PIX/Cartão/Dinheiro do Caixa)
    dias_entradas: dict[str, list] = defaultdict(lambda: defaultdict(float))
    for e in app_state["caixa_breakdown"]:
        if e["data"].startswith(mes_str):
            dias_entradas[e["data"]][e["nome"]] += e["valor"]
    _ORDEM_ENTRADAS = ["Boleto", "PIX", "Cartão", "Dinheiro"]
    dias_entradas_detail = {
        d: [{"nome": n, "valor": round(tipos.get(n, 0.0), 2)} for n in _ORDEM_ENTRADAS]
        for d, tipos in dias_entradas.items()
    }

    # Breakdown de saídas por dia do mês (BoletoMes — contas individuais com sub-valores)
    # Chave interna: "nome::secao" para separar "Outros" de distribuidores vs contas
    patches = _load_patches()
    dias_saidas_raw: dict[str, dict] = defaultdict(dict)
    for e in app_state["boleto_breakdown"]:
        orig_d, orig_nome = e["data"], e["nome"]
        secao = e.get("secao") or ""
        # patch_id tenta versão com seção primeiro, depois sem (backward compat)
        patch_id_secao = f"{orig_d}:{orig_nome}::{secao}" if secao else f"{orig_d}:{orig_nome}"
        patch_id_base  = f"{orig_d}:{orig_nome}"
        patch_id = patch_id_secao if patch_id_secao in patches else patch_id_base
        p = patches.get(patch_id, {})
        d    = p.get("data",  orig_d)
        nome = p.get("nome",  orig_nome)
        # Filtra pela data efetiva (já considerando um patch que tenha movido a conta
        # de mês) em vez da data original — senão uma conta editada pra outro mês some
        # dos dois: não aparece mais no mês de origem nem no mês de destino.
        if not d.startswith(mes_str):
            continue
        # Chave de agrupamento inclui seção para separar homônimos de seções diferentes
        group_key = f"{nome}::{secao}" if secao else nome
        if group_key not in dias_saidas_raw[d]:
            dias_saidas_raw[d][group_key] = {"nome": nome, "secao": secao, "valor": 0.0, "sub": [], "pago": False, "nota": None, "_id": patch_id}
        dias_saidas_raw[d][group_key]["valor"] = round(dias_saidas_raw[d][group_key]["valor"] + e["valor"], 2)
        if e.get("sub"):
            dias_saidas_raw[d][group_key]["sub"].extend(e["sub"])
        if e.get("nota"):
            dias_saidas_raw[d][group_key]["nota"] = e["nota"]
        if e.get("pago") or p.get("pago") is True:
            dias_saidas_raw[d][group_key]["pago"] = True
        if p.get("pago") is False:
            dias_saidas_raw[d][group_key]["pago"] = False
    dias_saidas_detail: dict[str, list] = {}
    for d, contas in dias_saidas_raw.items():
        items = []
        for k, v in contas.items():
            patch_id = v["_id"]
            p = patches.get(patch_id, {})
            if p.get("_deleted"):
                continue
            valor = p.get("valor", v["valor"])
            items.append({
                "_id":    patch_id,
                "nome":   v["nome"],
                "secao":  v.get("secao", ""),
                "valor":  round(valor, 2),
                "sub":    v["sub"] if len(v["sub"]) > 1 else None,
                "subPago": p.get("subPago"),
                "pago":   v["pago"],
                "nota":   v.get("nota"),
            })
        dias_saidas_detail[d] = sorted(items, key=lambda x: x["valor"], reverse=True)

    # Contas adicionadas manualmente (prefixo "new:")
    for patch_id, p in patches.items():
        if not patch_id.startswith("new:"):
            continue
        d = p.get("data", "")
        if not d or not d.startswith(mes_str):
            continue
        nome_new = p.get("nome", "Nova conta")
        # Pula se já existe entrada com mesmo nome e seção nessa data (evita duplicata)
        nomes_do_dia = {item["nome"] for item in dias_saidas_detail.get(d, [])}
        if nome_new in nomes_do_dia:
            continue
        entry = {
            "_id":     patch_id,
            "nome":    nome_new,
            "secao":   "",
            "valor":   round(float(p.get("valor", 0)), 2),
            "sub":     None,
            "subPago": None,
            "pago":    bool(p.get("pago", False)),
        }
        if d not in dias_saidas_detail:
            dias_saidas_detail[d] = []
        dias_saidas_detail[d].append(entry)

    hoje_data_str = hoje["data"] if hoje else None
    hoje_entradas_detail = dias_entradas_detail.get(hoje_data_str, [{"nome": n, "valor": 0.0} for n in _ORDEM_ENTRADAS])

    cutoff = today_str if is_current else f"{ano}-{mes:02d}-31"
    total_caixa = sum(d["total"] for d in dias if d["data"] <= cutoff)
    dias_com_dados = len([d for d in dias if d["data"] <= cutoff])
    media_diaria_caixa = round(total_caixa / dias_com_dados, 2) if dias_com_dados else 0

    # Dados mensais do DB (fonte oficial — inclui boleto receita que não fica no Caixa)
    monthly = app_state["monthly"]
    mes_db = next((m for m in monthly if m.get("ano") == ano and m.get("mes") == mes_label), None)
    total_despesa_mes = round(mes_db["total_despesa"], 2) if mes_db else 0
    total_receita_db = round(mes_db["total_receita"], 2) if mes_db else 0
    dias_trabalhados = (mes_db.get("trabalhado") if mes_db else None) or \
        app_state["dias_trabalhados"].get(ano, {}).get(mes_label)

    # Acumulado: DB é fonte oficial; caixa diário como fallback p/ mês atual sem DB
    total_acumulado = total_receita_db if total_receita_db > 0 else total_caixa
    # Média diária = total feito / dias que tiveram entradas até hoje
    media_diaria = round(total_acumulado / dias_com_dados, 2) if dias_com_dados else 0

    # Calendário
    dias_no_mes = calendar.monthrange(ano, mes)[1]
    dia_hoje = int(today_str[8:10]) if is_current else dias_no_mes

    # Dias restantes excluindo domingos (weekday 6)
    # Hoje conta como dia restante se o expediente ainda não encerrou (seg-sex até 18h, sáb até 13h)
    _now = datetime.now()
    _hora_limite = 13 if _now.weekday() == 5 else 18
    _hoje_conta = is_current and _now.weekday() != 6 and _now.hour < _hora_limite
    start_day = dia_hoje if _hoje_conta else dia_hoje + 1
    dias_restantes = sum(
        1 for d in range(start_day, dias_no_mes + 1)
        if datetime(ano, mes, d).weekday() != 6
    ) if is_current else 0

    # Projeção: já acumulado + média dos dias com dados × dias restantes
    projecao = round(total_acumulado + media_diaria * dias_restantes, 2) if is_current else 0

    # Saldo e meta diária para empatar
    saldo_atual = round(total_acumulado - total_despesa_mes, 2)
    meta_diaria_necessaria = 0
    if dias_restantes > 0 and saldo_atual < 0:
        meta_diaria_necessaria = round(abs(saldo_atual) / dias_restantes, 2)

    # Comparação histórica (mesmo mês, outros anos)
    historico: dict[str, dict] = {}
    for m in monthly:
        m_ano = m.get("ano")
        if m_ano and m_ano != ano and m.get("mes") == mes_label:
            historico[str(m_ano)] = {
                "total_receita": round(m["total_receita"], 2),
                "total_despesa": round(m["total_despesa"], 2),
                "media_diaria": m.get("media_diaria"),
            }

    # Contas do mês (valor real desse mês específico)
    contas = []
    for c in app_state["fechamento"].get("contas", []):
        val = c.get("por_mes", {}).get(mes_str, 0)
        if val > 0:
            contas.append({"nome": c["nome"], "valor": round(val, 2)})
    contas.sort(key=lambda x: x["valor"], reverse=True)

    # Distribuidores do mês
    distribuidores_mes = []
    for d in app_state["fechamento"].get("distribuidores", []):
        val = d.get("por_mes", {}).get(mes_str, 0)
        if val > 0:
            distribuidores_mes.append({"nome": d["nome"], "valor": round(val, 2)})
    distribuidores_mes.sort(key=lambda x: x["valor"], reverse=True)

    # Breakdown de receitas por tipo
    receita_breakdown = []
    if mes_db:
        tipos = [
            ("Boleto", mes_db.get("receita_boleto", 0)),
            ("PIX", mes_db.get("receita_pix", 0)),
            ("Cartão", mes_db.get("receita_cartao", 0)),
            ("Dinheiro", mes_db.get("receita_dinheiro", 0)),
        ]
        total_tipos = sum(v for _, v in tipos)
        for nome, val in sorted(tipos, key=lambda x: x[1], reverse=True):
            if val > 0:
                receita_breakdown.append({
                    "nome": nome,
                    "valor": round(val, 2),
                    "pct": round(val / total_tipos * 100, 1) if total_tipos else 0,
                })

    return {
        "mes": mes,
        "ano": ano,
        "dias": dias,
        "hoje": hoje,
        "saidas_hoje": saidas_hoje,
        "saidas_hoje_data": ref_date_saidas,
        "total_acumulado": round(total_acumulado, 2),
        "total_despesa_mes": total_despesa_mes,
        "total_receita_db": total_receita_db,
        "dias_com_dados": dias_com_dados,
        "media_diaria": media_diaria,
        "dias_no_mes": dias_no_mes,
        "dias_restantes": dias_restantes,
        "projecao": projecao,
        "saldo_atual": saldo_atual,
        "meta_diaria_necessaria": meta_diaria_necessaria,
        "dias_trabalhados": dias_trabalhados,
        "historico": historico,
        "contas": contas,
        "distribuidores_mes": distribuidores_mes,
        "receita_breakdown": receita_breakdown,
        "hoje_entradas_detail": hoje_entradas_detail,
        "dias_entradas_detail": dias_entradas_detail,
        "dias_saidas_detail": dias_saidas_detail,
        "is_cache": app_state.get("is_cache", False),
        "last_update": app_state.get("last_update"),
    }


@app.get("/api/casa/debug")
async def debug_casa():
    """Diagnóstico: lê matriz julho + chama get_transacoes e conta resultado."""
    from sheets_client import _get_service, MES_SAIDAS, get_transacoes
    spreadsheet_id = os.environ.get("CASA_SPREADSHEET_ID", "")
    if not spreadsheet_id:
        return {"erro": "CASA_SPREADSHEET_ID não configurado"}

    out = {}

    # 1. Lê linha Energia da aba julho para verificar índices
    try:
        service = _get_service()
        sheet_name = MES_SAIDAS[7]
        result = service.spreadsheets().values().get(
            spreadsheetId=spreadsheet_id,
            range=f"'{sheet_name}'!A1:AJ35",
            valueRenderOption="UNFORMATTED_VALUE",
        ).execute()
        rows = result.get("values", [])
        out["total_rows_julho"] = len(rows)
        out["row6_energia"] = rows[6] if len(rows) > 6 else "N/A"
        out["row22_C6"] = rows[22] if len(rows) > 22 else "N/A"
    except Exception as e:
        out["erro_leitura"] = str(e)

    # 2. Chama get_transacoes e captura resultado ou erro
    try:
        txs = get_transacoes(spreadsheet_id)
        out["transacoes_count"] = len(txs)
        out["primeiras_3"] = txs[:3]
    except Exception as e:
        out["erro_get_transacoes"] = str(e)

    return out


@app.post("/api/casa/write-log-bulk")
async def write_log_bulk(payload: dict):
    """Substitui todo o conteúdo do Log pelas linhas fornecidas."""
    from sheets_client import _get_service, _ensure_log_sheet, LOG_SHEET, LOG_HEADERS
    spreadsheet_id = os.environ.get("CASA_SPREADSHEET_ID", "")
    if not spreadsheet_id:
        raise HTTPException(status_code=503, detail="CASA_SPREADSHEET_ID não configurado.")
    rows = payload.get("values", [])
    if not rows:
        raise HTTPException(status_code=422, detail="Nenhuma linha fornecida.")
    try:
        def _write():
            service = _get_service()
            _ensure_log_sheet(service, spreadsheet_id)
            service.spreadsheets().values().clear(
                spreadsheetId=spreadsheet_id,
                range=f"'{LOG_SHEET}'!A2:Z9999",
            ).execute()
            service.spreadsheets().values().append(
                spreadsheetId=spreadsheet_id,
                range=f"'{LOG_SHEET}'!A1",
                valueInputOption="RAW",
                insertDataOption="INSERT_ROWS",
                body={"values": rows},
            ).execute()
            return len(rows)
        loop = asyncio.get_event_loop()
        count = await loop.run_in_executor(None, _write)
        return {"linhas_gravadas": count}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/casa/editar-transacao")
async def editar_transacao_endpoint(payload: dict):
    """Edita uma transação: remove a original e cria a nova."""
    from sheets_client import editar_transacao
    spreadsheet_id = os.environ.get("CASA_SPREADSHEET_ID", "")
    if not spreadsheet_id:
        raise HTTPException(status_code=503, detail="CASA_SPREADSHEET_ID não configurado.")
    orig = payload.get("original", {})
    novo = payload.get("updated", {})
    try:
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            lambda: editar_transacao(
                spreadsheet_id,
                orig["data"], orig["cat"], orig.get("sub") or None, float(orig["valor"]), orig.get("quem", ""), orig.get("tipo", "saida"),
                novo["data"], novo["cat"], novo.get("sub") or None, float(novo["valor"]), novo.get("quem", ""), novo.get("tipo", "saida"),
            ),
        )
        _invalidar_cache_casa()
        return result
    except Exception as e:
        logging.error("Erro ao editar transação: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/casa/excluir-transacao")
async def excluir_transacao(payload: dict):
    """Zera (ou subtrai) o valor de uma transação na célula da planilha matriz."""
    from sheets_client import delete_transacao
    spreadsheet_id = os.environ.get("CASA_SPREADSHEET_ID", "")
    if not spreadsheet_id:
        raise HTTPException(status_code=503, detail="CASA_SPREADSHEET_ID não configurado.")
    data = payload.get("data")
    categoria = payload.get("categoria")
    subcategoria = payload.get("subcategoria") or None
    valor = payload.get("valor")
    quem = payload.get("quem", "")
    tipo = payload.get("tipo", "saida")
    if not data or not categoria or valor is None:
        raise HTTPException(status_code=422, detail="Campos obrigatórios: data, categoria, valor.")
    try:
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            lambda: delete_transacao(spreadsheet_id, data, categoria, subcategoria, float(valor), quem, tipo),
        )
        _invalidar_cache_casa()
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/casa/reset-log")
async def reset_log():
    """Apaga todo o conteúdo do Log e repopula a partir da matriz."""
    from sheets_client import _get_service, _ensure_log_sheet, popular_log_from_matriz, LOG_SHEET
    spreadsheet_id = os.environ.get("CASA_SPREADSHEET_ID", "")
    if not spreadsheet_id:
        raise HTTPException(status_code=503, detail="CASA_SPREADSHEET_ID não configurado.")
    try:
        loop = asyncio.get_event_loop()
        def _reset():
            service = _get_service()
            _ensure_log_sheet(service, spreadsheet_id)
            service.spreadsheets().values().clear(
                spreadsheetId=spreadsheet_id,
                range=f"'{LOG_SHEET}'!A2:Z9999",
            ).execute()
            return popular_log_from_matriz(spreadsheet_id)
        count = await loop.run_in_executor(None, _reset)
        return {"linhas_adicionadas": count}
    except Exception as e:
        logging.error("Erro ao resetar log: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/casa/popular-log")
async def popular_log():
    """Popula a aba Log com todas as transações da matriz (quem vazio). Usar após apagar o Log."""
    from sheets_client import popular_log_from_matriz
    spreadsheet_id = os.environ.get("CASA_SPREADSHEET_ID", "")
    if not spreadsheet_id:
        raise HTTPException(status_code=503, detail="CASA_SPREADSHEET_ID não configurado.")
    try:
        loop = asyncio.get_event_loop()
        count = await loop.run_in_executor(None, lambda: popular_log_from_matriz(spreadsheet_id))
        return {"linhas_adicionadas": count}
    except Exception as e:
        logging.error("Erro ao popular log: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/casa/peek-sheet")
async def casa_peek_sheet(sheet: str = Query(...), rows: int = Query(20)):
    from sheets_client import _get_service
    spreadsheet_id = os.environ.get("CASA_SPREADSHEET_ID", "")
    if not spreadsheet_id:
        raise HTTPException(status_code=503, detail="CASA_SPREADSHEET_ID não configurado.")
    try:
        service = _get_service()
        result = service.spreadsheets().values().get(
            spreadsheetId=spreadsheet_id,
            range=f"'{sheet}'!A1:Z{rows}",
            valueRenderOption="UNFORMATTED_VALUE",
        ).execute()
        return {"sheet": sheet, "dados": result.get("values", [])}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/casa/saldo-inicial")
async def get_casa_saldo_inicial(mes: int = Query(None)):
    from sheets_client import get_saldo_inicial
    from datetime import datetime
    spreadsheet_id = os.environ.get("CASA_SPREADSHEET_ID", "")
    if not spreadsheet_id:
        raise HTTPException(status_code=503, detail="CASA_SPREADSHEET_ID não configurado.")
    mes_atual = mes or datetime.now().month
    try:
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, lambda: get_saldo_inicial(spreadsheet_id, mes_atual))
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/casa/categorias")
async def get_casa_categorias():
    from sheets_client import get_categorias_dynamic, get_categorias
    spreadsheet_id = os.environ.get("CASA_SPREADSHEET_ID", "")
    if not spreadsheet_id:
        return get_categorias()
    try:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, lambda: get_categorias_dynamic(spreadsheet_id))
    except Exception:
        return get_categorias()


_casa_cache: dict = {"data": None, "ts": 0}
_CASA_CACHE_TTL = 5 * 60  # segundos

def _invalidar_cache_casa():
    _casa_cache["data"] = None
    _casa_cache["ts"] = 0

@app.get("/api/casa/transacoes")
async def get_casa_transacoes():
    from sheets_client import get_transacoes
    import time
    spreadsheet_id = os.environ.get("CASA_SPREADSHEET_ID", "")
    if not spreadsheet_id:
        raise HTTPException(status_code=503, detail="CASA_SPREADSHEET_ID não configurado.")
    agora = time.time()
    if _casa_cache["data"] is not None and agora - _casa_cache["ts"] < _CASA_CACHE_TTL:
        return _casa_cache["data"]
    try:
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, lambda: get_transacoes(spreadsheet_id))
        _casa_cache["data"] = result
        _casa_cache["ts"] = agora
        return result
    except Exception as e:
        logging.error("Erro ao ler transações casa: %s", e)
        if _casa_cache["data"] is not None:
            return _casa_cache["data"]
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/casa/lancamento")
async def post_casa_lancamento(payload: dict):
    from sheets_client import write_lancamento
    spreadsheet_id = os.environ.get("CASA_SPREADSHEET_ID", "")
    if not spreadsheet_id:
        raise HTTPException(status_code=503, detail="CASA_SPREADSHEET_ID não configurado.")
    required = {"data", "categoria", "valor"}
    missing = required - payload.keys()
    if missing:
        raise HTTPException(status_code=422, detail=f"Campos obrigatórios ausentes: {missing}")
    try:
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            lambda: write_lancamento(
                spreadsheet_id=spreadsheet_id,
                data=payload["data"],
                categoria=payload["categoria"],
                subcategoria=payload.get("subcategoria") or None,
                valor=float(payload["valor"]),
                quem=payload.get("quem", ""),
                tipo=payload.get("tipo", "saida"),
            ),
        )
        # Insere a nova transação no cache em vez de invalidar
        if _casa_cache["data"] is not None:
            nova_tx = {
                "id": len(_casa_cache["data"]) + 1,
                "data": payload["data"],
                "cat": payload["categoria"],
                "sub": payload.get("subcategoria") or payload["categoria"],
                "valor": float(payload["valor"]),
                "quem": payload.get("quem", ""),
                "ts": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
                "tipo": payload.get("tipo", "saida"),
            }
            _casa_cache["data"] = [nova_tx] + _casa_cache["data"]
        else:
            _invalidar_cache_casa()
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logging.error("Erro ao gravar lançamento casa: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/casa/confirmar-pagamento")
async def post_confirmar_pagamento(payload: dict):
    from sheets_client import confirmar_pagamento
    spreadsheet_id = os.environ.get("CASA_SPREADSHEET_ID", "")
    if not spreadsheet_id:
        raise HTTPException(status_code=503, detail="CASA_SPREADSHEET_ID não configurado.")
    required = {"data", "categoria", "valor", "quem"}
    missing = required - payload.keys()
    if missing:
        raise HTTPException(status_code=422, detail=f"Campos obrigatórios ausentes: {missing}")
    try:
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            lambda: confirmar_pagamento(
                spreadsheet_id=spreadsheet_id,
                data=payload["data"],
                categoria=payload["categoria"],
                subcategoria=payload.get("subcategoria") or None,
                valor=float(payload["valor"]),
                quem=payload["quem"],
            ),
        )
        _invalidar_cache_casa()
        return result
    except Exception as e:
        logging.error("Erro ao confirmar pagamento: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/empresa/patches")
def get_patches():
    return _load_patches()


@app.post("/api/empresa/patch")
async def post_patch(payload: dict):
    """Salva ou atualiza um patch de conta. Campos aceitos: nome, valor, data, pago, subPago."""
    patch_id = payload.get("_id")
    if not patch_id:
        raise HTTPException(status_code=422, detail="_id obrigatório")
    patches = _load_patches()
    patch = patches.get(patch_id, {})
    pago_anterior = patch.get("pago")
    valor_anterior = float(patch.get("valor", 0))
    # subPago: array de booleans para pagamento parcial; só pinta planilha quando todos pagos
    if "subPago" in payload:
        sub_pago = payload["subPago"]
        patch["subPago"] = sub_pago
        payload["pago"] = bool(sub_pago) and all(sub_pago)
    for field in ("nome", "valor", "data", "pago"):
        if field in payload:
            patch[field] = payload[field]
    patches[patch_id] = patch
    _save_patches(patches)

    spreadsheet_id = os.environ.get("DRIVE_FILE_ID", "")
    if spreadsheet_id:
        data  = patch.get("data")  or (patch_id.split(":")[0] if ":" in patch_id else None)
        nome  = patch.get("nome")  or (patch_id.split(":", 1)[1] if ":" in patch_id else None)
        pago  = bool(patch.get("pago", False))

        # Para contas manuais (new:), atualiza valor na planilha quando valor muda
        if patch_id.startswith("new:") and "valor" in payload and data and nome:
            novo_valor = float(payload["valor"])
            delta = round(novo_valor - valor_anterior, 2)
            if delta != 0:
                try:
                    loop = asyncio.get_event_loop()
                    from sheets_client import write_empresa_cell
                    await loop.run_in_executor(
                        None, lambda: write_empresa_cell(spreadsheet_id, data, nome, delta, pago)
                    )
                except Exception as e:
                    logging.warning("write_empresa_cell (edit) falhou: %s", e)

        # Pinta/limpa célula na planilha quando pago muda
        if "pago" in payload and payload["pago"] != pago_anterior and data and nome:
            try:
                loop = asyncio.get_event_loop()
                from sheets_client import paint_empresa_cell
                await loop.run_in_executor(
                    None, lambda: paint_empresa_cell(spreadsheet_id, data, nome, pago)
                )
            except Exception as e:
                logging.warning("paint_empresa_cell falhou: %s", e)

    return {"ok": True, "_id": patch_id, "patch": patch}


@app.delete("/api/empresa/patch/{patch_id:path}")
async def delete_patch(patch_id: str):
    """Remove um patch ou conta manual. Para contas da planilha, marca como _deleted."""
    patches = _load_patches()

    if patch_id.startswith("new:"):
        # Conta manual: remove completamente e subtrai da planilha
        patch = patches.get(patch_id, {})
        if patch_id in patches:
            del patches[patch_id]
        _save_patches(patches)
        spreadsheet_id = os.environ.get("DRIVE_FILE_ID", "")
        data  = patch.get("data", "")
        nome  = patch.get("nome", "")
        valor = float(patch.get("valor", 0))
        if spreadsheet_id and data and nome and valor != 0:
            try:
                loop = asyncio.get_event_loop()
                from sheets_client import write_empresa_cell
                await loop.run_in_executor(
                    None, lambda: write_empresa_cell(spreadsheet_id, data, nome, -valor, False)
                )
            except Exception as e:
                logging.warning("write_empresa_cell (delete) falhou: %s", e)
    else:
        # Conta da planilha: marca como deletada para esconder no app
        patch = patches.get(patch_id, {})
        patch["_deleted"] = True
        patches[patch_id] = patch
        _save_patches(patches)

    return {"ok": True}


@app.post("/api/empresa/patch/{patch_id:path}/revert")
async def revert_patch(patch_id: str):
    """Remove o patch completamente, revertendo ao valor original da planilha.
    Para contas new:, também subtrai o valor da planilha."""
    patches = _load_patches()
    patch = patches.pop(patch_id, {})
    _save_patches(patches)

    if patch_id.startswith("new:"):
        spreadsheet_id = os.environ.get("DRIVE_FILE_ID", "")
        data  = patch.get("data", "")
        nome  = patch.get("nome", "")
        valor = float(patch.get("valor", 0))
        if spreadsheet_id and data and nome and valor != 0:
            try:
                loop = asyncio.get_event_loop()
                from sheets_client import write_empresa_cell
                await loop.run_in_executor(
                    None, lambda: write_empresa_cell(spreadsheet_id, data, nome, -valor, False)
                )
            except Exception as e:
                logging.warning("write_empresa_cell (revert) falhou: %s", e)

    return {"ok": True, "patch_removido": patch_id}


@app.post("/api/empresa/patches/restore-hidden")
async def restore_hidden_patches():
    """Remove o flag _deleted de todos os patches ocultos (recuperação de emergência)."""
    patches = _load_patches()
    restaurados = []
    removidos = []
    for pid in list(patches.keys()):
        p = patches[pid]
        if not p.get("_deleted"):
            continue
        other_fields = {k: v for k, v in p.items() if k != "_deleted"}
        if not other_fields:
            del patches[pid]
            removidos.append(pid)
        else:
            del p["_deleted"]
            restaurados.append(pid)
    _save_patches(patches)
    return {"ok": True, "restaurados": restaurados, "removidos": removidos}


@app.get("/api/empresa/diagnostico-mes")
def diagnostico_mes(mes: int = Query(..., ge=1, le=12), ano: int = Query(...)):
    """Mostra dados brutos do BoletoMes + patches para comparar com o app."""
    mes_str = f"{ano}-{mes:02d}"
    patches = _load_patches()

    # Dados brutos da planilha para o mês
    boleto_bruto = [
        {"data": e["data"], "nome": e["nome"], "valor": e["valor"]}
        for e in app_state["boleto_breakdown"]
        if e["data"].startswith(mes_str)
    ]
    boleto_bruto.sort(key=lambda x: (x["data"], x["nome"]))

    # Patches do mês
    patches_mes = {}
    for pid, p in patches.items():
        d = p.get("data") or (pid.split(":")[0] if ":" in pid and not pid.startswith("new:") else None)
        if d and d.startswith(mes_str):
            patches_mes[pid] = p
        elif pid.startswith("new:") and p.get("data", "").startswith(mes_str):
            patches_mes[pid] = p

    # Nomes únicos na planilha
    nomes_planilha = sorted(set(e["nome"] for e in boleto_bruto))
    # Totais por nome na planilha
    totais_por_nome: dict = {}
    for e in boleto_bruto:
        totais_por_nome[e["nome"]] = round(totais_por_nome.get(e["nome"], 0) + e["valor"], 2)

    return {
        "mes": mes,
        "ano": ano,
        "boleto_bruto": boleto_bruto,
        "patches_mes": patches_mes,
        "nomes_planilha": nomes_planilha,
        "totais_por_nome": totais_por_nome,
    }


@app.post("/api/empresa/add")
async def add_conta(payload: dict):
    """Adiciona uma nova conta manualmente (não vem da planilha)."""
    import uuid as _uuid
    nome  = payload.get("nome", "Nova conta")
    valor = float(payload.get("valor", 0))
    data  = payload.get("data", "")
    pago  = bool(payload.get("pago", False))

    patches = _load_patches()
    write_result = {"ok": False, "erro": "DRIVE_FILE_ID não configurado"}
    spreadsheet_id = os.environ.get("DRIVE_FILE_ID", "")

    if spreadsheet_id and data and nome:
        try:
            from sheets_client import write_empresa_cell
            write_result = write_empresa_cell(spreadsheet_id, data, nome, valor, pago)
        except Exception as e:
            write_result = {"ok": False, "erro": str(e)}

    if write_result.get("ok"):
        # Nome existe na planilha — usa patch regular (data:nome) para não duplicar
        patch_id = f"{data}:{nome}"
        novo_total = float(write_result.get("valor", valor))
        patch = patches.get(patch_id, {})
        patch["valor"] = novo_total
        patch["pago"]  = pago
        patches[patch_id] = patch
        # Remove patches new: conflitantes com mesmo nome+data
        for pid in [k for k, v in patches.items()
                    if k.startswith("new:") and v.get("nome") == nome and v.get("data") == data]:
            del patches[pid]
    else:
        # Nome não encontrado na planilha — cria entrada manual (new:)
        patch_id = f"new:{_uuid.uuid4().hex[:12]}"
        patches[patch_id] = {
            "nome":  nome,
            "valor": valor,
            "data":  data,
            "pago":  pago,
            "_new":  True,
        }

    _save_patches(patches)
    return {"ok": True, "_id": patch_id, "sheet_write": write_result}


@app.get("/api/sheets")
def list_sheets():
    return {"abas": app_state["sheet_names"]}


@app.get("/api/peek-sheet")
def peek_sheet(name: str = Query(...), rows: int = Query(10)):
    import pandas as pd, io as _io
    excel_bytes = app_state.get("excel_bytes")
    if not excel_bytes:
        raise HTTPException(status_code=503, detail="Planilha não carregada.")
    df = pd.read_excel(_io.BytesIO(excel_bytes), sheet_name=name, header=None, engine="openpyxl", nrows=rows)
    return {"colunas": len(df.columns), "linhas": rows, "dados": df.fillna("").astype(str).values.tolist()}


# ─── Frontend estático (deve vir por último) ──────────────────────────────────
_DIST = Path(__file__).parent / "dist"
if _DIST.exists():
    app.mount("/assets", StaticFiles(directory=_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str):
        if full_path.startswith("api/") or full_path in ("events", "api"):
            raise HTTPException(status_code=404, detail="Not found")
        return FileResponse(_DIST / "index.html")
