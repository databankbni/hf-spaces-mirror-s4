import json
import logging
import os
import re
from google.oauth2 import service_account
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

# Normalização de nomes com capitalização incorreta (ex: vindo diretamente da planilha)
_NOME_NORM: dict[str, str] = {
    "c&a": "C&A",
    "mercado pago": "Mercado Pago",
}

def _normalizar_nome(nome: str) -> str:
    return _NOME_NORM.get(nome.strip().lower(), nome.strip())

CATEGORIAS = {
    "MORADIA":      ["Aluguel", "Condomínio", "Taxas", "Energia", "Internet", "Gás", "Faxineira"],
    "ALIMENTAÇÃO":  ["Mercado", "Mercadinho", "Padaria", "Fastfood", "Restaurante"],
    "COMPRINHAS":   ["Roupa", "Mobília", "Entretenimento"],
    "AUTOCUIDADO":  ["Farmácia", "Beleza", "Barbearia", "Cultura"],
    "PETER":        ["Petshop", "Veterinário"],
    "CARTÃO":       ["C6", "C&A", "Itaú", "Nu1", "Nu2", "Neon", "PicPay", "Mercado Pago"],
    "IMPREVISTOS":  ["Transporte"],
}

ROW_MAP = {
    "MORADIA": 3, "Aluguel": 4, "Condomínio": 5, "Taxas": 6,
    "Energia": 7, "Internet": 8, "Gás": 9, "Faxineira": 10,
    "ALIMENTAÇÃO": 11, "Mercado": 12, "Mercadinho": 13, "Padaria": 14, "Ifood": 15, "Fastfood": 15, "Restaurante": 16,
    "COMPRINHAS": 17, "Roupa": 18, "Casa": 19, "Mobília": 19, "Entretenimento": 20,
    "AUTOCUIDADO": 21, "Farmácia": 22, "Beleza": 23, "Barbearia": 24, "Cultura": 25,
    "PETER": 26, "Petshop": 27, "Veterinário": 28,
    "CARTÃO": 29, "C6": 30, "C&A": 31, "Itaú": 32, "Nu1": 33, "Nu2": 34, "Neon": 35, "PicPay": 36, "Mercado Pago": 37,
    "IMPREVISTOS": 38, "Transporte": 39,
}

MES_SAIDAS = {
    1: "SaídasJaneiro",  2: "SaídasFevereiro", 3: "SaídasMarço",
    4: "SaídasAbril",    5: "SaídasMaio",      6: "SaídasJunho",
    7: "SaídasJulho",    8: "SaídasAgosto",    9: "SaídasSetembro",
    10: "SaídasOutubro", 11: "SaídasNovembro", 12: "SaídasDezembro",
}

MES_ENTRADAS = {
    1: "EntradasJaneiro",  2: "EntradasFevereiro", 3: "EntradasMarço",
    4: "EntradasAbril",    5: "EntradasMaio",      6: "EntradasJunho",
    7: "EntradasJulho",    8: "EntradasAgosto",    9: "EntradasSetembro",
    10: "EntradasOutubro", 11: "EntradasNovembro", 12: "EntradasDezembro",
}

# row_idx é 0-indexed; quem já é conhecido pela posição na aba Entradas
ENTRADAS_ITEMS = [
    {"sub": "Salário",    "row_idx": 3,  "quem": "Matheus"},
    {"sub": "Fólio",      "row_idx": 4,  "quem": "Matheus"},
    {"sub": "Rendimento", "row_idx": 5,  "quem": "Matheus"},
    {"sub": "Outros",     "row_idx": 6,  "quem": "Matheus"},
    {"sub": "Salário",    "row_idx": 8,  "quem": "Fabiana"},
    {"sub": "Instant",    "row_idx": 9,  "quem": "Fabiana"},
    {"sub": "Rendimento", "row_idx": 10, "quem": "Fabiana"},
    {"sub": "Outros",     "row_idx": 11, "quem": "Fabiana"},
]

LOG_SHEET = "Log"
LOG_HEADERS = ["data", "categoria", "subcategoria", "valor", "quem", "tipo", "timestamp", "status"]


def _get_service():
    creds_json = os.environ.get("GOOGLE_CREDENTIALS_JSON")
    if not creds_json:
        raise ValueError("GOOGLE_CREDENTIALS_JSON não definida.")
    creds = service_account.Credentials.from_service_account_info(
        json.loads(creds_json), scopes=SCOPES
    )
    return build("sheets", "v4", credentials=creds, cache_discovery=False)


def _ensure_log_sheet(service, spreadsheet_id: str):
    """Cria a aba Log com cabeçalhos se ela ainda não existir."""
    meta = service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
    existing = [s["properties"]["title"] for s in meta["sheets"]]
    if LOG_SHEET not in existing:
        service.spreadsheets().batchUpdate(
            spreadsheetId=spreadsheet_id,
            body={"requests": [{"addSheet": {"properties": {"title": LOG_SHEET}}}]},
        ).execute()
    # Verifica se já tem cabeçalho
    result = service.spreadsheets().values().get(
        spreadsheetId=spreadsheet_id,
        range=f"'{LOG_SHEET}'!A1:H1",
    ).execute()
    headers = result.get("values", [[]])[0] if result.get("values") else []
    if not headers:
        service.spreadsheets().values().update(
            spreadsheetId=spreadsheet_id,
            range=f"'{LOG_SHEET}'!A1",
            valueInputOption="RAW",
            body={"values": [LOG_HEADERS]},
        ).execute()
    elif len(headers) < len(LOG_HEADERS):
        # Adiciona coluna status se ainda não existe
        service.spreadsheets().values().update(
            spreadsheetId=spreadsheet_id,
            range=f"'{LOG_SHEET}'!H1",
            valueInputOption="RAW",
            body={"values": [["status"]]},
        ).execute()


def _append_log(service, spreadsheet_id: str, data: str, categoria: str,
                subcategoria: str | None, valor: float, quem: str,
                tipo: str = "saida", status: str = "criado"):
    """Adiciona uma linha ao log de transações."""
    from datetime import datetime
    _ensure_log_sheet(service, spreadsheet_id)
    ts = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    row = [data, categoria, subcategoria or "", round(valor, 2), quem, tipo, ts, status]
    service.spreadsheets().values().append(
        spreadsheetId=spreadsheet_id,
        range=f"'{LOG_SHEET}'!A1",
        valueInputOption="RAW",
        insertDataOption="INSERT_ROWS",
        body={"values": [row]},
    ).execute()


def _parse_valores(raw) -> list[float]:
    """
    Extrai valores individuais de uma célula da matriz.
    '=350+200'   → [350.0, 200.0]
    '=350,5+200' → [350.5, 200.0]
    '130'        → [130.0]
    130 (int/float) → [130.0]
    ''  / '-'    → []
    """
    if raw in ("", "-", None, "0"):
        return []
    # Valor numérico nativo (UNFORMATTED_VALUE retorna int/float)
    if isinstance(raw, (int, float)):
        v = round(float(raw), 2)
        return [v] if v > 0 else []
    s = str(raw).strip()
    if s.startswith("="):
        s = s[1:]
    partes = s.split("+")
    valores = []
    for p in partes:
        p = p.strip().replace(",", ".")
        try:
            v = round(float(p), 2)
            if v > 0:
                valores.append(v)
        except (ValueError, TypeError):
            continue
    return valores


def _get_sheet_id(service, spreadsheet_id: str, sheet_name: str) -> int | None:
    """Retorna o sheetId numérico de uma aba pelo nome."""
    meta = service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
    for s in meta.get("sheets", []):
        if s["properties"]["title"] == sheet_name:
            return s["properties"]["sheetId"]
    return None


def _col_letter(n: int) -> str:
    """Converte índice de coluna 0-indexed para letra(s) A1 notation."""
    result = ""
    n += 1
    while n:
        n, r = divmod(n - 1, 26)
        result = chr(65 + r) + result
    return result


# Cinza-claro 3 do Google Sheets ≈ #d9d9d9
_GRAY  = {"red": 0.953, "green": 0.953, "blue": 0.953}  # #f3f3f3 = cinza-claro 3
_WHITE = {"red": 1.0,   "green": 1.0,   "blue": 1.0}

MES_BOLETO = {
    1: "BoletoJaneiro", 2: "BoletoFevereiro", 3: "BoletoMarço",
    4: "BoletoAbril",   5: "BoletoMaio",      6: "BoletoJunho",
    7: "BoletoJulho",   8: "BoletoAgosto",    9: "BoletoSetembro",
    10: "BoletoOutubro", 11: "BoletoNovembro", 12: "BolotoDezembro",
}


def paint_empresa_cell(spreadsheet_id: str, data: str, nome: str, pago: bool) -> dict:
    """Pinta (ou limpa) a célula de um fornecedor na aba BoletoMes da planilha Empresa."""
    from datetime import datetime as dt, date as _date, timedelta
    d = dt.strptime(data, "%Y-%m-%d")
    mes = d.month

    service = _get_service()
    sheets  = service.spreadsheets()

    sheet_name = MES_BOLETO.get(mes)
    if not sheet_name:
        return {"ok": False, "erro": f"Mês {mes} sem aba mapeada"}

    # Tenta o nome exato; se não achar, busca prefixo "boleto" case-insensitive
    sheet_id = _get_sheet_id(service, spreadsheet_id, sheet_name)
    if sheet_id is None:
        meta = sheets.get(spreadsheetId=spreadsheet_id).execute()
        for s in meta.get("sheets", []):
            title = s["properties"]["title"]
            if title.lower().startswith("boleto") and str(mes) in title or \
               title.lower() == sheet_name.lower():
                sheet_name = title
                sheet_id = s["properties"]["sheetId"]
                break
    if sheet_id is None:
        return {"ok": False, "erro": f"Aba '{sheet_name}' não encontrada"}

    # Lê linha 1 para encontrar a coluna da data (FORMATTED_VALUE = "07/07/2026")
    res = sheets.values().get(
        spreadsheetId=spreadsheet_id,
        range=f"'{sheet_name}'!1:1",
        valueRenderOption="FORMATTED_VALUE",
    ).execute()
    header = res.get("values", [[]])[0] if res.get("values") else []

    col_idx = None
    target = dt.strptime(data, "%Y-%m-%d")
    for ci, val in enumerate(header):
        if ci < 2:
            continue
        try:
            # Tenta DD/MM/YYYY ou YYYY-MM-DD
            for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%m/%d/%Y"):
                try:
                    if dt.strptime(str(val).strip(), fmt).date() == target.date():
                        col_idx = ci
                        break
                except ValueError:
                    continue
            if col_idx is not None:
                break
        except Exception:
            continue

    if col_idx is None:
        return {"ok": False, "erro": f"Data {data} não encontrada na linha 1"}

    # Lê coluna A para encontrar a linha do fornecedor
    res2 = sheets.values().get(
        spreadsheetId=spreadsheet_id,
        range=f"'{sheet_name}'!A:A",
        valueRenderOption="UNFORMATTED_VALUE",
    ).execute()
    col_a = res2.get("values", [])

    row_idx = None
    for ri, row_val in enumerate(col_a):
        if ri < 2:
            continue
        cell_val = str(row_val[0]).strip() if row_val else ""
        if cell_val.lower() == nome.lower():
            row_idx = ri
            break

    if row_idx is None:
        return {"ok": False, "erro": f"Fornecedor '{nome}' não encontrado na coluna A"}

    # Aplica fundo cinza (pago) ou branco (pendente)
    color = _GRAY if pago else _WHITE
    sheets.batchUpdate(
        spreadsheetId=spreadsheet_id,
        body={"requests": [{
            "repeatCell": {
                "range": {
                    "sheetId": sheet_id,
                    "startRowIndex": row_idx,
                    "endRowIndex":   row_idx + 1,
                    "startColumnIndex": col_idx,
                    "endColumnIndex":   col_idx + 1,
                },
                "cell":   {"userEnteredFormat": {"backgroundColor": color}},
                "fields": "userEnteredFormat.backgroundColor",
            }
        }]},
    ).execute()

    return {"ok": True, "cell": f"{sheet_name}!row{row_idx+1}col{col_idx+1}", "pago": pago}


def write_empresa_cell(spreadsheet_id: str, data: str, nome: str, valor: float, pago: bool = False) -> dict:
    """Escreve o valor de uma conta nova na célula correta da aba BoletoMes."""
    from datetime import datetime as dt
    d = dt.strptime(data, "%Y-%m-%d")
    mes = d.month

    service = _get_service()
    sheets  = service.spreadsheets()

    sheet_name = MES_BOLETO.get(mes)
    if not sheet_name:
        return {"ok": False, "erro": f"Mês {mes} sem aba mapeada"}

    sheet_id = _get_sheet_id(service, spreadsheet_id, sheet_name)
    if sheet_id is None:
        return {"ok": False, "erro": f"Aba '{sheet_name}' não encontrada"}

    # Coluna da data (linha 1)
    res = sheets.values().get(
        spreadsheetId=spreadsheet_id,
        range=f"'{sheet_name}'!1:1",
        valueRenderOption="FORMATTED_VALUE",
    ).execute()
    header = res.get("values", [[]])[0] if res.get("values") else []

    col_idx = None
    target = d.date()
    for ci, val in enumerate(header):
        if ci < 2:
            continue
        for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%m/%d/%Y"):
            try:
                if dt.strptime(str(val).strip(), fmt).date() == target:
                    col_idx = ci
                    break
            except ValueError:
                continue
        if col_idx is not None:
            break

    if col_idx is None:
        return {"ok": False, "erro": f"Data {data} não encontrada na linha 1"}

    # Linha do nome (coluna A)
    res2 = sheets.values().get(
        spreadsheetId=spreadsheet_id,
        range=f"'{sheet_name}'!A:A",
        valueRenderOption="UNFORMATTED_VALUE",
    ).execute()
    col_a = res2.get("values", [])

    row_idx = None
    for ri, row_val in enumerate(col_a):
        if ri < 2:
            continue
        cell_val = str(row_val[0]).strip() if row_val else ""
        if cell_val.lower() == nome.lower():
            row_idx = ri
            break

    if row_idx is None:
        return {"ok": False, "erro": f"Nome '{nome}' não encontrado na coluna A"}

    # Converte índice de coluna para letra (A=0, B=1, ...)
    def col_letter(n):
        s = ""
        while True:
            s = chr(65 + n % 26) + s
            n = n // 26 - 1
            if n < 0:
                break
        return s

    cell_ref = f"'{sheet_name}'!{col_letter(col_idx)}{row_idx + 1}"

    # Lê valor atual para somar (não sobrescrever)
    existing_res = sheets.values().get(
        spreadsheetId=spreadsheet_id,
        range=cell_ref,
        valueRenderOption="UNFORMATTED_VALUE",
    ).execute()
    existing_rows = existing_res.get("values", [])
    existing_val = 0.0
    if existing_rows and existing_rows[0]:
        try:
            existing_val = float(existing_rows[0][0])
        except (ValueError, TypeError):
            existing_val = 0.0

    novo_valor = round(existing_val + valor, 2)
    sheets.values().update(
        spreadsheetId=spreadsheet_id,
        range=cell_ref,
        valueInputOption="USER_ENTERED",
        body={"values": [[novo_valor]]},
    ).execute()

    # Atualiza cor de fundo: branco se pendente, cinza se pago
    color = _GRAY if pago else _WHITE
    sheets.batchUpdate(
        spreadsheetId=spreadsheet_id,
        body={"requests": [{
            "repeatCell": {
                "range": {
                    "sheetId": sheet_id,
                    "startRowIndex":    row_idx,
                    "endRowIndex":      row_idx + 1,
                    "startColumnIndex": col_idx,
                    "endColumnIndex":   col_idx + 1,
                },
                "cell":   {"userEnteredFormat": {"backgroundColor": color}},
                "fields": "userEnteredFormat.backgroundColor",
            }
        }]},
    ).execute()

    return {"ok": True, "cell": cell_ref, "valor": novo_valor, "anterior": existing_val}


def confirmar_pagamento(spreadsheet_id: str, data: str, categoria: str,
                        subcategoria: str | None, valor: float, quem: str) -> dict:
    """Registra no Log e aplica fundo cinza-claro na célula da matriz."""
    from datetime import datetime as dt
    d = dt.strptime(data, "%Y-%m-%d")
    mes, dia = d.month, d.day

    service = _get_service()
    _, log_fallback, _ = _read_log(service, spreadsheet_id)
    sub_label = subcategoria if subcategoria else categoria
    status = "atualizado" if (data, sub_label) in log_fallback else "criado"
    _append_log(service, spreadsheet_id, data, categoria, subcategoria, valor, quem, "saida", status)

    # Atualiza célula na matriz e aplica fundo cinza
    matrix_ok = False
    matrix_error = None
    sheet_name = MES_SAIDAS.get(mes)
    if sheet_name:
        item = subcategoria if subcategoria else categoria
        row = ROW_MAP.get(item)
        if row is None:
            row = _find_row_dynamic(service, spreadsheet_id, sheet_name, item, categoria)
        if row is None:
            row = ROW_MAP.get(categoria)
        if row is not None:
            col_idx = dia + 2 - 1  # 0-indexed
            cell_range = f"'{sheet_name}'!{_col_letter(col_idx)}{row}"
            logging.info("Atualizando célula %s para %s (valor=%s)", cell_range, sheet_name, valor)
            try:
                service.spreadsheets().values().update(
                    spreadsheetId=spreadsheet_id,
                    range=cell_range,
                    valueInputOption="USER_ENTERED",
                    body={"values": [[valor]]},
                ).execute()
                matrix_ok = True
            except Exception as e:
                matrix_error = str(e)
                logging.error("Erro ao atualizar célula %s: %s", cell_range, e)

            # Aplica fundo cinza (requer sheetId numérico)
            sheet_id = _get_sheet_id(service, spreadsheet_id, sheet_name)
            row_idx = row - 1  # 0-indexed
            if sheet_id is not None:
                try:
                    service.spreadsheets().batchUpdate(
                        spreadsheetId=spreadsheet_id,
                        body={"requests": [{
                            "repeatCell": {
                                "range": {
                                    "sheetId": sheet_id,
                                    "startRowIndex": row_idx,
                                    "endRowIndex": row_idx + 1,
                                    "startColumnIndex": col_idx,
                                    "endColumnIndex": col_idx + 1,
                                },
                                "cell": {"userEnteredFormat": {"backgroundColor": _GRAY}},
                                "fields": "userEnteredFormat.backgroundColor",
                            }
                        }]},
                    ).execute()
                except Exception as e:
                    logging.error("Erro ao aplicar cinza na célula %s: %s", cell_range, e)
        else:
            matrix_error = f"Linha não encontrada para '{item}' / '{categoria}'"
            logging.warning(matrix_error)
    else:
        matrix_error = f"Aba não mapeada para mês {mes}"
        logging.warning(matrix_error)

    return {"ok": True, "matrix_ok": matrix_ok, "matrix_error": matrix_error}


def get_saldo_inicial(spreadsheet_id: str, mes: int) -> dict:
    """Lê o saldo de carry-over do mês (seção CONTA) da aba EntradasMes, A16:B19."""
    from datetime import datetime as _dt
    if mes == _dt.now().month:
        ensure_month_sheets(spreadsheet_id, mes, _dt.now().year)
    service = _get_service()
    sheet_name = MES_ENTRADAS.get(mes, "")
    if not sheet_name:
        return {"matheus": 0, "fabiana": 0, "juntos": 0}
    try:
        result = service.spreadsheets().values().get(
            spreadsheetId=spreadsheet_id,
            range=f"'{sheet_name}'!A16:B19",
            valueRenderOption="UNFORMATTED_VALUE",
        ).execute()
    except Exception:
        return {"matheus": 0, "fabiana": 0, "juntos": 0}

    rows = result.get("values", [])
    saldos = {"matheus": 0.0, "fabiana": 0.0, "juntos": 0.0}
    for row in rows[1:]:  # pula a linha de cabeçalho (CONTA | 01/07 | ...)
        if len(row) < 2:
            continue
        label = str(row[0]).strip().lower()
        try:
            valor = round(float(str(row[1]).replace(",", ".")), 2)
        except (ValueError, TypeError):
            valor = 0.0
        if "matheus" in label:
            saldos["matheus"] = valor
        elif "fabiana" in label:
            saldos["fabiana"] = valor
        elif "junto" in label:
            saldos["juntos"] = valor
    return saldos


def _is_category_label(label: str) -> bool:
    """Label em MAIÚSCULAS sem dígitos = cabeçalho de categoria.
    Exige ao menos 3 letras para não confundir siglas como 'C&A' com categorias."""
    s = str(label).strip()
    alpha_count = sum(1 for c in s if c.isalpha())
    return (
        bool(s)
        and s.isupper()
        and alpha_count >= 3
        and not any(c.isdigit() for c in s)
        and s not in ("TOTAL", "SUBTOTAL", "SOMA", "SALDO", "CONTA")
    )


def _build_leaf_items_from_col_a(rows: list) -> list:
    """
    Descobre categorias e subcategorias lendo a coluna A (índice 0) da aba.
    Retorna leaf_items prontos para get_transacoes, ou lista vazia se falhar.
    """
    leaf_items = []
    current_cat = None
    current_cat_row = None
    cat_has_subs = False

    for row_idx, row in enumerate(rows):
        if row_idx < 2:
            continue
        label = str(row[0]).strip() if row else ""
        if not label:
            continue

        if _is_category_label(label):
            if current_cat and not cat_has_subs:
                leaf_items.append({"cat": current_cat, "sub": current_cat, "row": current_cat_row})
            current_cat = label
            current_cat_row = row_idx + 1
            cat_has_subs = False
        elif current_cat:
            leaf_items.append({"cat": current_cat, "sub": label, "row": row_idx + 1})
            cat_has_subs = True

    if current_cat and not cat_has_subs:
        leaf_items.append({"cat": current_cat, "sub": current_cat, "row": current_cat_row})

    return leaf_items


def _google_serial(d) -> int:
    """Converte um date() para o número de série usado pelo Google Sheets."""
    from datetime import date as _date
    return (d - _date(1899, 12, 30)).days


_ensured_months: set[tuple] = set()
_ensuring_now: set[tuple] = set()


def _duplicate_and_reset_sheet(service, spreadsheet_id: str, src_name: str, dst_name: str,
                                src_sheet_id: int, insert_index: int,
                                mes: int, ano: int) -> tuple[int, list[dict]]:
    """Duplica src_name -> dst_name, atualiza o cabeçalho de datas para o mês novo e
    zera os valores das linhas-folha, preservando as fórmulas das linhas de categoria.

    Algumas categorias com uma única subcategoria referenciam a linha-filha diretamente
    (ex: '=B39') em vez de somar um intervalo ('=SUM(B4:B10)'). Nesses casos a linha-filha
    precisa ficar com 0 numérico (não '-'), senão a soma quebra com #VALUE!.
    """
    import calendar
    from datetime import date

    resp = service.spreadsheets().batchUpdate(
        spreadsheetId=spreadsheet_id,
        body={"requests": [{
            "duplicateSheet": {
                "sourceSheetId": src_sheet_id,
                "insertSheetIndex": insert_index,
                "newSheetName": dst_name,
            }
        }]},
    ).execute()
    new_sheet_id = resp["replies"][0]["duplicateSheet"]["properties"]["sheetId"]

    dias_no_mes = calendar.monthrange(ano, mes)[1]
    primeiro_serial = _google_serial(date(ano, mes, 1))
    last_col = _col_letter(1 + dias_no_mes)

    labels_res = service.spreadsheets().values().get(
        spreadsheetId=spreadsheet_id, range=f"'{src_name}'!A1:A60",
        valueRenderOption="UNFORMATTED_VALUE",
    ).execute()
    labels = labels_res.get("values", [])
    formulas_res = service.spreadsheets().values().get(
        spreadsheetId=spreadsheet_id, range=f"'{src_name}'!B1:B60",
        valueRenderOption="FORMULA",
    ).execute()
    formulas = formulas_res.get("values", [])

    leaf_rows = []
    direct_ref_rows = set()
    for idx in range(2, len(labels)):  # pula linha 1 (datas) e linha 2 (TOTAL)
        row_n = idx + 1
        label = str(labels[idx][0]).strip() if labels[idx] else ""
        if not label:
            continue
        if _is_category_label(label):
            formula = str(formulas[idx][0]) if idx < len(formulas) and formulas[idx] else ""
            m = re.match(r"^=([A-Z]+)(\d+)$", formula)
            if m:
                direct_ref_rows.add(int(m.group(2)))
        else:
            leaf_rows.append(row_n)

    value_ranges = [{
        "range": f"'{dst_name}'!C1:{last_col}1",
        "values": [[primeiro_serial + d for d in range(dias_no_mes)]],
    }]
    for row_n in leaf_rows:
        fill = 0 if row_n in direct_ref_rows else "-"
        value_ranges.append({
            "range": f"'{dst_name}'!C{row_n}:{last_col}{row_n}",
            "values": [[fill] * dias_no_mes],
        })
    return new_sheet_id, value_ranges


def _fix_entradas_conta_block(service, spreadsheet_id: str, src_name: str, dst_name: str,
                               mes: int, ano: int, value_ranges: list[dict]) -> None:
    """Ajusta o bloco 'CONTA' (saldo inicial) da aba EntradasMes recém-criada: atualiza a
    data para o 1º dia do mês novo e calcula o saldo de abertura como
    saldo de abertura do mês anterior + entradas - saídas do mês anterior (por pessoa)."""
    from datetime import date

    rows_res = service.spreadsheets().values().get(
        spreadsheetId=spreadsheet_id, range=f"'{src_name}'!A1:C25",
        valueRenderOption="UNFORMATTED_VALUE",
    ).execute()
    rows = rows_res.get("values", [])
    conta_row = None
    for idx, row in enumerate(rows):
        if row and str(row[0]).strip().upper() == "CONTA":
            conta_row = idx + 1
            break
    if conta_row is None:
        logging.warning("_fix_entradas_conta_block: bloco CONTA não encontrado em %s", src_name)
        return

    primeiro_serial = _google_serial(date(ano, mes, 1))
    value_ranges.append({"range": f"'{dst_name}'!B{conta_row}", "values": [[primeiro_serial]]})
    value_ranges.append({"range": f"'{dst_name}'!C{conta_row}:D{conta_row}", "values": [["", ""]]})

    mes_anterior = mes - 1 if mes > 1 else 12
    ano_anterior = ano if mes > 1 else ano - 1
    saldo_anterior = get_saldo_inicial(spreadsheet_id, mes_anterior)
    txs = get_transacoes(spreadsheet_id)
    prefixo = f"{ano_anterior}-{mes_anterior:02d}"
    fechamento = {}
    for quem in ("matheus", "fabiana"):
        qtx = [t for t in txs if t["data"].startswith(prefixo) and (t.get("quem") or "").lower() == quem]
        entradas = sum(t["valor"] for t in qtx if t["tipo"] == "entrada")
        saidas = sum(t["valor"] for t in qtx if t["tipo"] == "saida")
        fechamento[quem] = round(saldo_anterior.get(quem, 0) + entradas - saidas, 2)

    for idx in range(conta_row, min(conta_row + 4, len(rows) + 3)):
        row = rows[idx] if idx < len(rows) else []
        label = str(row[0]).strip().lower() if row else ""
        row_num = idx + 1
        if "matheus" in label:
            value_ranges.append({"range": f"'{dst_name}'!B{row_num}", "values": [[fechamento["matheus"]]]})
            value_ranges.append({"range": f"'{dst_name}'!C{row_num}:D{row_num}", "values": [["", ""]]})
        elif "fabiana" in label:
            value_ranges.append({"range": f"'{dst_name}'!B{row_num}", "values": [[fechamento["fabiana"]]]})
            value_ranges.append({"range": f"'{dst_name}'!C{row_num}:D{row_num}", "values": [["", ""]]})
        elif "junto" in label:
            # linha JUNTOS é fórmula (=SUM das duas linhas acima), só limpa a coluna extra
            value_ranges.append({"range": f"'{dst_name}'!C{row_num}:D{row_num}", "values": [["", ""]]})


def ensure_month_sheets(spreadsheet_id: str, mes: int, ano: int) -> None:
    """Garante que as abas SaídasMes/EntradasMes do mês pedido existem na planilha.

    Se não existirem, cria duplicando o mês anterior disponível mais recente (mesmo
    ano), com a estrutura de categorias preservada, valores diários zerados e o saldo
    inicial (bloco CONTA) já calculado a partir do fechamento do mês anterior.
    Autocura o bug de virada de mês sem precisar de intervenção manual.
    """
    cache_key = (spreadsheet_id, mes, ano)
    if cache_key in _ensured_months or cache_key in _ensuring_now:
        return

    target_saidas = MES_SAIDAS.get(mes)
    target_entradas = MES_ENTRADAS.get(mes)
    if not target_saidas or not target_entradas:
        return

    _ensuring_now.add(cache_key)
    try:
        service = _get_service()
        meta = service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
        sheets_by_name = {s["properties"]["title"]: s["properties"] for s in meta.get("sheets", [])}

        if target_saidas in sheets_by_name and target_entradas in sheets_by_name:
            _ensured_months.add(cache_key)
            return

        src_mes = None
        for m in range(mes - 1, 0, -1):
            if MES_SAIDAS.get(m) in sheets_by_name and MES_ENTRADAS.get(m) in sheets_by_name:
                src_mes = m
                break
        if src_mes is None:
            logging.warning(
                "ensure_month_sheets: nenhum mês anterior encontrado para criar %s/%s",
                target_saidas, target_entradas,
            )
            return

        src_saidas = MES_SAIDAS[src_mes]
        src_entradas = MES_ENTRADAS[src_mes]
        value_ranges: list[dict] = []

        try:
            if target_saidas not in sheets_by_name:
                props = sheets_by_name[src_saidas]
                _, vr = _duplicate_and_reset_sheet(
                    service, spreadsheet_id, src_saidas, target_saidas,
                    props["sheetId"], props["index"] + 1, mes, ano,
                )
                value_ranges.extend(vr)
                # sheetId/index mudaram na planilha — recarrega antes de duplicar a próxima
                meta = service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
                sheets_by_name = {s["properties"]["title"]: s["properties"] for s in meta.get("sheets", [])}

            if target_entradas not in sheets_by_name:
                props = sheets_by_name[src_entradas]
                _, vr = _duplicate_and_reset_sheet(
                    service, spreadsheet_id, src_entradas, target_entradas,
                    props["sheetId"], props["index"] + 1, mes, ano,
                )
                value_ranges.extend(vr)
                _fix_entradas_conta_block(service, spreadsheet_id, src_entradas, target_entradas,
                                           mes, ano, value_ranges)

            if value_ranges:
                service.spreadsheets().values().batchUpdate(
                    spreadsheetId=spreadsheet_id,
                    body={"valueInputOption": "USER_ENTERED", "data": value_ranges},
                ).execute()
            logging.info(
                "ensure_month_sheets: criadas abas %s/%s a partir do mês %d",
                target_saidas, target_entradas, src_mes,
            )
        except Exception as e:
            logging.error("ensure_month_sheets: falha ao criar abas do mês %d: %s", mes, e)
            return  # não marca como concluído — tenta de novo na próxima chamada

        _ensured_months.add(cache_key)
    finally:
        _ensuring_now.discard(cache_key)


def _find_row_dynamic(service, spreadsheet_id: str, sheet_name: str, item: str, categoria: str = None) -> int | None:
    """Busca o número de linha de um item lendo coluna A da aba (fallback dinâmico)."""
    try:
        result = service.spreadsheets().values().get(
            spreadsheetId=spreadsheet_id,
            range=f"'{sheet_name}'!A1:A60",
            valueRenderOption="UNFORMATTED_VALUE",
        ).execute()
        rows = result.get("values", [])
        for row_idx, row in enumerate(rows):
            label = str(row[0]).strip() if row else ""
            if label.lower() == item.lower():
                return row_idx + 1
    except Exception:
        pass
    return None


def get_categorias() -> list:
    return [
        {"categoria": cat, "subcategorias": subs}
        for cat, subs in CATEGORIAS.items()
    ]


def get_categorias_dynamic(spreadsheet_id: str) -> list:
    """Lê a estrutura real da planilha para retornar categorias/subcategorias atualizadas."""
    import calendar
    from datetime import datetime
    mes = datetime.now().month
    sheet_name = MES_SAIDAS.get(mes)
    if not sheet_name:
        return get_categorias()
    ensure_month_sheets(spreadsheet_id, mes, datetime.now().year)
    try:
        service = _get_service()
        result = service.spreadsheets().values().get(
            spreadsheetId=spreadsheet_id,
            range=f"'{sheet_name}'!A1:A60",
            valueRenderOption="UNFORMATTED_VALUE",
        ).execute()
        rows = result.get("values", [])
        if not rows:
            return get_categorias()

        categorias = {}
        current_cat = None
        for row_idx, row in enumerate(rows):
            if row_idx < 2:
                continue
            label = str(row[0]).strip() if row else ""
            if not label:
                continue
            if _is_category_label(label):
                current_cat = label
                if label not in categorias:
                    categorias[label] = []
            elif current_cat:
                categorias[current_cat].append(label)

        if not categorias:
            return get_categorias()

        return [{"categoria": cat, "subcategorias": subs} for cat, subs in categorias.items()]
    except Exception:
        return get_categorias()


def _read_log(service, spreadsheet_id: str) -> tuple[dict, dict, dict]:
    """Retorna (index_completo, index_fallback, valor_fallback).
    index_completo:  (data, sub, valor) → list[{quem, ts}]
    index_fallback:  (data, sub)        → {quem, ts}
    valor_fallback:  (data, valor)      → {quem, ts}  — último recurso quando sub não bate
    """
    try:
        result = service.spreadsheets().values().get(
            spreadsheetId=spreadsheet_id,
            range=f"'{LOG_SHEET}'!A:H",
            valueRenderOption="UNFORMATTED_VALUE",
        ).execute()
    except Exception:
        return {}, {}, {}
    rows = result.get("values", [])
    index = {}    # (data, sub, valor) → list[{quem, ts}]
    fallback = {} # (data, sub) → {quem, ts}
    vfallback = {} # (data, valor) → {quem, ts}  (só salva se quem não vazio)
    for row in rows[1:]:
        while len(row) < 7:
            row.append("")
        tx_data, cat, sub, val, quem, tipo, ts = row[:7]
        status = row[7] if len(row) > 7 else ""
        if status == "deletado":
            continue
        try:
            fval = round(float(str(val).replace(",", ".")), 2)
            label = sub if sub else cat
            key = (tx_data, label, f"{fval:.2f}")
            fb_key = (tx_data, label)
            v_key = (tx_data, f"{fval:.2f}")
            entry = {"quem": quem, "ts": str(ts)}
            is_update = status == "atualizado"
            if is_update:
                # Entrada de confirmação/atualização sobrescreve entradas anteriores do mesmo key
                index[key] = [entry]
                fallback[fb_key] = entry
            else:
                index.setdefault(key, []).append(entry)
                if fb_key not in fallback or (not fallback[fb_key]["quem"] and quem):
                    fallback[fb_key] = entry
            # valor_fallback — sempre sobrescreve se tem quem real e status="atualizado" ou ainda vazio
            if quem and quem not in ("", "-"):
                if is_update or v_key not in vfallback or not vfallback[v_key]["quem"]:
                    vfallback[v_key] = entry
        except (ValueError, TypeError):
            pass
    return index, fallback, vfallback


def popular_log_from_matriz(spreadsheet_id: str) -> int:
    """
    Lê todas as transações das abas SaídasMes/EntradasMes e adiciona ao Log
    apenas as entradas que ainda não existem (aditivo, não destrói dados existentes).
    Retorna o número de linhas adicionadas.
    """
    import calendar
    from datetime import datetime

    ano = datetime.now().year
    service = _get_service()
    _ensure_log_sheet(service, spreadsheet_id)

    # Lê entradas já existentes no Log para evitar duplicatas
    existing: set[tuple] = set()
    try:
        res = service.spreadsheets().values().get(
            spreadsheetId=spreadsheet_id,
            range=f"'{LOG_SHEET}'!A:F",
        ).execute()
        for row in res.get("values", [])[1:]:
            while len(row) < 4:
                row.append("")
            try:
                v = round(float(str(row[3]).replace(",", ".")), 2)
                sub = row[2] if row[2] else row[1]
                existing.add((row[0], sub, v))
            except (ValueError, TypeError):
                pass
    except Exception:
        pass

    rows_to_add = []

    for mes, sheet_name in MES_SAIDAS.items():
        days_in_month = calendar.monthrange(ano, mes)[1]
        try:
            result = service.spreadsheets().values().get(
                spreadsheetId=spreadsheet_id,
                range=f"'{sheet_name}'!A1:AJ60",
                valueRenderOption="FORMULA",
            ).execute()
        except Exception:
            continue

        rows = result.get("values", [])
        if not rows:
            continue

        leaf_items = _build_leaf_items_from_col_a(rows)
        if not leaf_items:
            leaf_items = []
            for cat, subs in CATEGORIAS.items():
                subs_com_linha = [s for s in subs if s in ROW_MAP]
                if subs_com_linha:
                    for sub in subs_com_linha:
                        leaf_items.append({"cat": cat, "sub": sub, "row": ROW_MAP[sub]})
                else:
                    leaf_items.append({"cat": cat, "sub": cat, "row": ROW_MAP[cat]})

        for item in leaf_items:
            row_idx = item["row"] - 1
            if row_idx >= len(rows):
                continue
            row = rows[row_idx]

            for day in range(1, days_in_month + 1):
                col_idx = day + 1
                if col_idx >= len(row):
                    continue
                for valor in _parse_valores(row[col_idx]):
                    data_str = f"{ano}-{mes:02d}-{day:02d}"
                    key = (data_str, item["sub"], valor)
                    if key not in existing:
                        rows_to_add.append([data_str, item["cat"], item["sub"], valor, "", "saida"])

    # Entradas (quem já é conhecido pela posição na aba)
    for mes, sheet_name in MES_ENTRADAS.items():
        days_in_month = calendar.monthrange(ano, mes)[1]
        try:
            result = service.spreadsheets().values().get(
                spreadsheetId=spreadsheet_id,
                range=f"'{sheet_name}'!A1:AJ15",
                valueRenderOption="UNFORMATTED_VALUE",
            ).execute()
        except Exception:
            continue
        rows = result.get("values", [])
        if not rows:
            continue
        for item in ENTRADAS_ITEMS:
            row_idx = item["row_idx"]
            if row_idx >= len(rows):
                continue
            row = rows[row_idx]
            for day in range(1, days_in_month + 1):
                col_idx = day + 1
                if col_idx >= len(row):
                    continue
                for valor in _parse_valores(row[col_idx]):
                    data_str = f"{ano}-{mes:02d}-{day:02d}"
                    sub_label = item["sub"] if item["sub"] != "Salário" else item["quem"]
                    key = (data_str, sub_label, valor)
                    if key not in existing:
                        rows_to_add.append([data_str, "Salário", sub_label, valor, item["quem"], "entrada"])

    if rows_to_add:
        rows_to_add.sort(key=lambda r: r[0])
        service.spreadsheets().values().append(
            spreadsheetId=spreadsheet_id,
            range=f"'{LOG_SHEET}'!A1",
            valueInputOption="RAW",
            insertDataOption="INSERT_ROWS",
            body={"values": rows_to_add},
        ).execute()

    return len(rows_to_add)


def get_transacoes(spreadsheet_id: str) -> list:
    """
    Lê todas as abas SaídasMes e converte a matriz em transações.
    Descobre categorias/subcategorias dinamicamente da coluna A da planilha.
    Enriquece com 'quem' quando disponível no Log.
    """
    import calendar
    from datetime import datetime

    ano = datetime.now().year
    ensure_month_sheets(spreadsheet_id, datetime.now().month, ano)

    service = _get_service()
    log_index, log_fallback, log_vfallback = _read_log(service, spreadsheet_id)

    transacoes = []
    tx_id = 0

    for mes, sheet_name in MES_SAIDAS.items():
        days_in_month = calendar.monthrange(ano, mes)[1]
        try:
            result = service.spreadsheets().values().get(
                spreadsheetId=spreadsheet_id,
                range=f"'{sheet_name}'!A1:AJ60",
                valueRenderOption="FORMULA",
            ).execute()
        except Exception:
            continue

        rows = result.get("values", [])
        if not rows:
            continue

        # Descobre categorias/subcategorias desta aba dinamicamente
        leaf_items = _build_leaf_items_from_col_a(rows)
        # Fallback para ROW_MAP hardcoded se a descoberta dinâmica falhar
        if not leaf_items:
            leaf_items = []
            for cat, subs in CATEGORIAS.items():
                subs_com_linha = [s for s in subs if s in ROW_MAP]
                if subs_com_linha:
                    for sub in subs_com_linha:
                        leaf_items.append({"cat": cat, "sub": sub, "row": ROW_MAP[sub]})
                else:
                    leaf_items.append({"cat": cat, "sub": cat, "row": ROW_MAP[cat]})

        for item in leaf_items:
            row_idx = item["row"] - 1
            if row_idx >= len(rows):
                continue
            row = rows[row_idx]

            for day in range(1, days_in_month + 1):
                col_idx = day + 1
                if col_idx >= len(row):
                    continue
                for valor in _parse_valores(row[col_idx]):
                    tx_id += 1
                    data_str = f"{ano}-{mes:02d}-{day:02d}"
                    sub = _normalizar_nome(item["sub"])
                    # Se sub é ele mesmo um label de categoria (ex: C&A era sub de CARTÃO antes),
                    # promove para cat, evitando exibir "C&A" ao mesmo nível que subcategorias reais.
                    tx_cat = sub if _is_category_label(sub) and sub != item["cat"] else item["cat"]
                    key = (data_str, sub, f"{valor:.2f}")
                    entries = log_index.get(key, [])
                    entry = (entries.pop(0) if entries
                             else log_fallback.get((data_str, sub))
                             or log_vfallback.get((data_str, f"{valor:.2f}"), {}))
                    transacoes.append({
                        "id": tx_id,
                        "data": data_str,
                        "cat": tx_cat,
                        "sub": sub,
                        "valor": valor,
                        "quem": entry.get("quem", ""),
                        "ts": entry.get("ts", ""),
                        "tipo": "saida",
                    })

    # Entradas (quem já determinado pela posição na linha)
    for mes, sheet_name in MES_ENTRADAS.items():
        days_in_month = calendar.monthrange(ano, mes)[1]
        try:
            result = service.spreadsheets().values().get(
                spreadsheetId=spreadsheet_id,
                range=f"'{sheet_name}'!A1:AJ15",
                valueRenderOption="UNFORMATTED_VALUE",
            ).execute()
        except Exception:
            continue
        rows = result.get("values", [])
        if not rows:
            continue
        for item in ENTRADAS_ITEMS:
            row_idx = item["row_idx"]
            if row_idx >= len(rows):
                continue
            row = rows[row_idx]
            for day in range(1, days_in_month + 1):
                col_idx = day + 1
                if col_idx >= len(row):
                    continue
                for valor in _parse_valores(row[col_idx]):
                    tx_id += 1
                    data_str = f"{ano}-{mes:02d}-{day:02d}"
                    sub_label = item["sub"] if item["sub"] != "Salário" else item["quem"]
                    cat_label = "Salário" if item["sub"] == "Salário" else item["sub"]
                    log_entries = log_index.get((data_str, sub_label, f"{valor:.2f}"), [])
                    log_entry = log_entries[0] if log_entries else {}
                    transacoes.append({
                        "id": tx_id,
                        "data": data_str,
                        "cat": cat_label,
                        "sub": sub_label,
                        "valor": valor,
                        "quem": item["quem"],
                        "ts": log_entry.get("ts", ""),
                        "tipo": "entrada",
                    })

    return sorted(transacoes, key=lambda x: x["data"], reverse=True)


def write_lancamento(
    spreadsheet_id: str,
    data: str,
    categoria: str,
    subcategoria: str | None,
    valor: float,
    quem: str,
    tipo: str = "saida",
    log_status: str = "criado",
) -> dict:
    """
    Escreve o valor na matriz SaídasMes (soma ao existente) e registra no Log.
    """
    from datetime import datetime as dt
    d = dt.strptime(data, "%Y-%m-%d")
    mes, dia = d.month, d.day
    ensure_month_sheets(spreadsheet_id, mes, d.year)

    service = _get_service()
    sheets = service.spreadsheets()

    # ── Grava no log primeiro (não depende do mapa de linhas) ──
    _append_log(service, spreadsheet_id, data, categoria, subcategoria, valor, quem, tipo, log_status)

    col_letter = _col_letter(dia + 1)  # A=col0, B=col1(TOTAL), C=dia1 → dia N = col N+1

    if tipo == "entrada":
        # ── Grava na matriz EntradasMes ──
        sheet_name = MES_ENTRADAS.get(mes)
        if not sheet_name:
            raise ValueError(f"Mês {mes} sem aba de entradas mapeada.")
        # Encontrar a linha correta em ENTRADAS_ITEMS.
        # Casos:
        #  - "Salário" + subcategoria="Fabiana"/"Matheus" → sub="Salário", quem=subcategoria
        #  - "Fólio"/"Rendimento"/"Outros" → sub=categoria, quem=quem
        entry_item = None
        cat_key = categoria.strip()
        sub_key = (subcategoria or "").strip()
        quem_key = quem.strip().lower()
        # Tenta combinar sub=categoria e quem=subcategoria (caso Salário)
        if sub_key:
            for ei in ENTRADAS_ITEMS:
                if ei["sub"].lower() == cat_key.lower() and ei["quem"].lower() == sub_key.lower():
                    entry_item = ei
                    break
        # Tenta combinar sub=categoria e quem=quem
        if entry_item is None:
            for ei in ENTRADAS_ITEMS:
                if ei["sub"].lower() == cat_key.lower() and ei["quem"].lower() == quem_key:
                    entry_item = ei
                    break
        # Fallback: primeiro item do quem
        if entry_item is None:
            for ei in ENTRADAS_ITEMS:
                if ei["quem"].lower() == quem_key:
                    entry_item = ei
                    break
        if entry_item is None:
            raise ValueError(f"Linha de entrada não encontrada para categoria='{cat_key}', quem='{quem}'.")
        row = entry_item["row_idx"] + 1  # row_idx é 0-indexed
        cell = f"'{sheet_name}'!{col_letter}{row}"
    else:
        # ── Grava na matriz SaídasMes ──
        sheet_name = MES_SAIDAS.get(mes)
        if not sheet_name:
            raise ValueError(f"Mês {mes} sem aba mapeada.")
        item = subcategoria if subcategoria else categoria
        row = ROW_MAP.get(item)
        if row is None:
            row = _find_row_dynamic(service, spreadsheet_id, sheet_name, item, categoria)
        if row is None:
            row = ROW_MAP.get(categoria)
        if row is None:
            raise ValueError(f"Item '{item}' não encontrado no mapa de linhas.")
        cell = f"'{sheet_name}'!{col_letter}{row}"

    result = sheets.values().get(
        spreadsheetId=spreadsheet_id,
        range=cell,
        valueRenderOption="FORMULA",
    ).execute()
    existing_raw = result.get("values", [[]])[0][0] if result.get("values") else ""

    # Monta fórmula acumulativa: =anterior+novo
    # Google Sheets pt-BR usa vírgula como separador decimal
    vstr = str(round(valor, 2)).replace(".", ",")
    ex = str(existing_raw).strip()
    if not ex or ex in ("", "-", "0"):
        formula = vstr
    elif ex.startswith("="):
        # Já é fórmula: só concatena
        formula = f"{ex}+{vstr}"
    else:
        # Era número simples: converte ponto→vírgula e vira fórmula
        formula = f"={ex.replace('.', ',')}+{vstr}"

    sheets.values().update(
        spreadsheetId=spreadsheet_id,
        range=cell,
        valueInputOption="USER_ENTERED",
        body={"values": [[formula]]},
    ).execute()

    return {
        "cell": cell,
        "sheet": sheet_name,
        "formula": formula,
        "quem": quem,
    }


def delete_transacao(
    spreadsheet_id: str,
    data: str,
    categoria: str,
    subcategoria: str | None,
    valor: float,
    quem: str = "",
    tipo: str = "saida",
) -> dict:
    """
    Remove uma transação subtraindo o valor da célula na matriz.
    Se a célula ficar vazia (≤0), coloca '-' em vez de apagar.
    Registra no Log com tipo='deletado'.
    """
    from datetime import datetime as dt
    d = dt.strptime(data, "%Y-%m-%d")
    mes, dia = d.month, d.day

    sheet_name = MES_SAIDAS.get(mes)
    if not sheet_name:
        raise ValueError(f"Mês {mes} sem aba mapeada.")

    service = _get_service()
    sheets = service.spreadsheets()

    # Registra no Log como deletado
    _append_log(service, spreadsheet_id, data, categoria, subcategoria, valor, quem, tipo, "deletado")

    item = subcategoria if subcategoria else categoria
    row = ROW_MAP.get(item)
    if row is None:
        row = _find_row_dynamic(service, spreadsheet_id, sheet_name, item, categoria)
    if row is None:
        row = ROW_MAP.get(categoria)
    if row is None:
        raise ValueError(f"Item '{item}' não encontrado no mapa de linhas.")

    col_letter = _col_letter(dia + 1)
    cell = f"'{sheet_name}'!{col_letter}{row}"

    result = sheets.values().get(
        spreadsheetId=spreadsheet_id,
        range=cell,
        valueRenderOption="UNFORMATTED_VALUE",
    ).execute()

    current_raw = result.get("values", [[]])[0][0] if result.get("values") else 0
    try:
        current_val = round(float(str(current_raw).replace(",", ".")), 2)
    except (ValueError, TypeError):
        current_val = 0.0

    valor_r = round(valor, 2)
    new_val = round(current_val - valor_r, 2)
    # Se sobrou valor positivo, mantém; se zerou, coloca '-' (não apaga a célula)
    new_formula = str(new_val).replace(".", ",") if new_val > 0 else "-"

    sheets.values().update(
        spreadsheetId=spreadsheet_id,
        range=cell,
        valueInputOption="USER_ENTERED",
        body={"values": [[new_formula]]},
    ).execute()

    return {"cell": cell, "removed": valor_r, "remaining": max(new_val, 0)}


def editar_transacao(
    spreadsheet_id: str,
    data_orig: str, cat_orig: str, sub_orig: str | None, valor_orig: float, quem_orig: str, tipo_orig: str,
    data_novo: str, cat_novo: str, sub_novo: str | None, valor_novo: float, quem_novo: str, tipo_novo: str,
) -> dict:
    """Remove a transação original e cria a nova (delete + write_lancamento)."""
    del_result = delete_transacao(spreadsheet_id, data_orig, cat_orig, sub_orig, valor_orig, quem_orig, tipo_orig)
    new_result = write_lancamento(spreadsheet_id, data_novo, cat_novo, sub_novo, valor_novo, quem_novo, tipo_novo, log_status="atualizado")
    return {"ok": True, "deleted": del_result, "created": new_result}


# ─── Patches de empresa (persistência via Sheets) ─────────────────────────────
PATCHES_SHEET = "Patches"
_PATCH_HEADERS = ["_id", "nome", "valor", "data", "pago", "subPago"]


def _ensure_patches_sheet(service, spreadsheet_id: str):
    meta = service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
    existing = [s["properties"]["title"] for s in meta["sheets"]]
    if PATCHES_SHEET not in existing:
        service.spreadsheets().batchUpdate(
            spreadsheetId=spreadsheet_id,
            body={"requests": [{"addSheet": {"properties": {"title": PATCHES_SHEET}}}]},
        ).execute()
    result = service.spreadsheets().values().get(
        spreadsheetId=spreadsheet_id, range=f"'{PATCHES_SHEET}'!A1:F1",
    ).execute()
    if not result.get("values"):
        service.spreadsheets().values().update(
            spreadsheetId=spreadsheet_id, range=f"'{PATCHES_SHEET}'!A1",
            valueInputOption="RAW", body={"values": [_PATCH_HEADERS]},
        ).execute()


def load_patches_from_sheet(spreadsheet_id: str) -> dict:
    try:
        service = _get_service()
        _ensure_patches_sheet(service, spreadsheet_id)
        result = service.spreadsheets().values().get(
            spreadsheetId=spreadsheet_id, range=f"'{PATCHES_SHEET}'!A2:F",
        ).execute()
        patches = {}
        for row in result.get("values", []):
            if not row:
                continue
            _id = row[0] if row else None
            if not _id:
                continue
            patch = {}
            if len(row) > 1 and row[1]: patch["nome"] = row[1]
            if len(row) > 2 and row[2]:
                try: patch["valor"] = float(row[2])
                except ValueError: pass
            if len(row) > 3 and row[3]: patch["data"] = row[3]
            if len(row) > 4 and row[4]: patch["pago"] = row[4].upper() == "TRUE"
            if len(row) > 5 and row[5]:
                try: patch["subPago"] = json.loads(row[5])
                except Exception: pass
            patches[_id] = patch
        return patches
    except Exception as e:
        logging.warning("load_patches_from_sheet falhou: %s", e)
        return {}


def save_patches_to_sheet(spreadsheet_id: str, patches: dict):
    try:
        service = _get_service()
        _ensure_patches_sheet(service, spreadsheet_id)
        service.spreadsheets().values().clear(
            spreadsheetId=spreadsheet_id, range=f"'{PATCHES_SHEET}'!A2:F",
        ).execute()
        if not patches:
            return
        rows = []
        for _id, patch in patches.items():
            rows.append([
                _id,
                patch.get("nome", ""),
                str(patch.get("valor", "")) if "valor" in patch else "",
                patch.get("data", ""),
                "TRUE" if patch.get("pago") else ("FALSE" if "pago" in patch else ""),
                json.dumps(patch["subPago"]) if "subPago" in patch else "",
            ])
        service.spreadsheets().values().update(
            spreadsheetId=spreadsheet_id, range=f"'{PATCHES_SHEET}'!A2",
            valueInputOption="RAW", body={"values": rows},
        ).execute()
    except Exception as e:
        logging.warning("save_patches_to_sheet falhou: %s", e)
