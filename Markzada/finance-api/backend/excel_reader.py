import io
import re
from datetime import datetime
from typing import Optional

import pandas as pd

MESES_PT = {
    "janeiro": 1, "fevereiro": 2, "março": 3, "marco": 3,
    "abril": 4, "maio": 5, "junho": 6, "julho": 7,
    "agosto": 8, "setembro": 9, "outubro": 10,
    "novembro": 11, "dezembro": 12,
}

MESES_LABEL = {
    1: "Jan", 2: "Fev", 3: "Mar", 4: "Abr",
    5: "Mai", 6: "Jun", 7: "Jul", 8: "Ago",
    9: "Set", 10: "Out", 11: "Nov", 12: "Dez",
}

COL_MAP_DB = {
    "B": "mes",
    "C": "receita_boleto",
    "D": "receita_pix",
    "E": "receita_cartao",
    "F": "receita_dinheiro",
    "H": "total_receita",
    "J": "despesa_distribuidores",
    "K": "despesa_luzenetsist",
    "L": "despesa_veiculo",
    "M": "despesa_funsalaplan",
    "N": "despesa_emprestimo",
    "O": "despesa_aluguel",
    "P": "despesa_outros",
    "T": "lucro_planilha",
    "V": "dias_totais",
    "W": "domingos",
    "X": "recesso",
    "Y": "trabalhado",
    "Z": "media_diaria",
    "AB": "saldo_conta",
}


def _col_letter_to_index(letter: str) -> int:
    letter = letter.upper()
    result = 0
    for ch in letter:
        result = result * 26 + (ord(ch) - ord("A") + 1)
    return result - 1


def _safe_float(val) -> float:
    try:
        if val is None or (isinstance(val, float) and pd.isna(val)):
            return 0.0
        if isinstance(val, str):
            val = val.replace(".", "").replace(",", ".").replace("-", "0").strip()
            if val == "" or val == "0":
                return 0.0
        return float(val)
    except (ValueError, TypeError):
        return 0.0


SKIP_LABELS = {"total", "stotal", "subtotal", "média", "media", "average", "anual"}


def _parse_mes_ano(val) -> tuple[Optional[str], Optional[int]]:
    """Retorna (label_mes, ano) ou (None, None) se não for um mês válido."""
    if val is None:
        return None, None
    s = str(val).strip().lower()
    if s in SKIP_LABELS or not s:
        return None, None
    # formato 01/26 ou 01/2026
    m = re.match(r"^(\d{1,2})/(\d{2,4})$", s)
    if m:
        month = int(m.group(1))
        year_raw = int(m.group(2))
        ano = year_raw + 2000 if year_raw < 100 else year_raw
        return MESES_LABEL.get(month), ano
    # nome por extenso com ano (ex: "Janeiro 2026")
    m2 = re.search(r"(20\d{2})", s)
    ano = int(m2.group(1)) if m2 else None
    for nome, num in MESES_PT.items():
        if nome in s:
            return MESES_LABEL[num], ano
    return None, None


def read_db_sheet(excel_bytes: bytes) -> list[dict]:
    xls = pd.ExcelFile(io.BytesIO(excel_bytes), engine="openpyxl")
    if "DB" not in xls.sheet_names:
        return []

    df = pd.read_excel(
        io.BytesIO(excel_bytes),
        sheet_name="DB",
        header=None,
        engine="openpyxl",
    )

    # Linha 2 (índice 1) = cabeçalhos; dados a partir da linha 3 (índice 2)
    col_indices = {name: _col_letter_to_index(letter) for letter, name in COL_MAP_DB.items()}
    rows = []

    for i in range(2, len(df)):
        row = df.iloc[i]
        mes_raw = row.iloc[col_indices["mes"]] if col_indices["mes"] < len(row) else None
        mes_label, ano = _parse_mes_ano(mes_raw)
        if not mes_label:
            continue

        def get(col_name):
            idx = col_indices.get(col_name)
            if idx is None or idx >= len(row):
                return 0.0
            return _safe_float(row.iloc[idx])

        rec_boleto = get("receita_boleto")
        rec_pix = get("receita_pix")
        rec_cartao = get("receita_cartao")
        rec_dinheiro = get("receita_dinheiro")
        total_rec = get("total_receita") or (rec_boleto + rec_pix + rec_cartao + rec_dinheiro)

        desp_dist = get("despesa_distribuidores")
        desp_luz = get("despesa_luzenetsist")
        desp_vei = get("despesa_veiculo")
        desp_fun = get("despesa_funsalaplan")
        desp_emp = get("despesa_emprestimo")
        desp_alu = get("despesa_aluguel")
        desp_out = get("despesa_outros")
        total_desp = desp_dist + desp_luz + desp_vei + desp_fun + desp_emp + desp_alu + desp_out

        saldo_conta_raw = get("saldo_conta")
        saldo_conta = saldo_conta_raw if saldo_conta_raw != 0.0 else None

        def opt(key):
            v = get(key)
            return v if v != 0.0 else None

        rows.append({
            "mes": mes_label,
            "ano": ano,
            "receita_boleto": rec_boleto,
            "receita_pix": rec_pix,
            "receita_cartao": rec_cartao,
            "receita_dinheiro": rec_dinheiro,
            "total_receita": total_rec,
            "despesa_distribuidores": desp_dist,
            "despesa_luzenetsist": desp_luz,
            "despesa_veiculo": desp_vei,
            "despesa_funsalaplan": desp_fun,
            "despesa_emprestimo": desp_emp,
            "despesa_aluguel": desp_alu,
            "despesa_outros": desp_out,
            "total_despesa": total_desp,
            "lucro": total_rec - total_desp,
            "lucro_planilha": opt("lucro_planilha"),
            "saldo_conta": saldo_conta,
            "dias_totais": opt("dias_totais"),
            "domingos": opt("domingos"),
            "recesso": opt("recesso"),
            "trabalhado": opt("trabalhado"),
            "media_diaria": opt("media_diaria"),
        })

    return rows


def read_fechamento_boletos(excel_bytes: bytes) -> dict:
    xls = pd.ExcelFile(io.BytesIO(excel_bytes), engine="openpyxl")
    if "FechamentoBoletos" not in xls.sheet_names:
        return {"distribuidores": [], "contas": []}

    df = pd.read_excel(io.BytesIO(excel_bytes), sheet_name="FechamentoBoletos",
                       header=None, engine="openpyxl")
    if df.empty:
        return {"distribuidores": [], "contas": []}

    # Linha 0: cabeçalhos — col 0=nome, col 1=TOTAL, col 2=MÉDIA, col 3+=meses (MM/YYYY)
    month_cols = {}  # col_idx -> (ano, mes)
    for col_idx in range(3, len(df.columns)):
        val = df.iloc[0, col_idx]
        if val is None or (isinstance(val, float) and pd.isna(val)):
            continue
        # Suporta datetime nativo do pandas e strings "YYYY-MM-DD ..." ou "MM/YYYY"
        if hasattr(val, "year"):
            month_cols[col_idx] = (val.year, val.month)
            continue
        s = str(val).strip()
        m = re.match(r"^(\d{4})-(\d{2})-\d{2}", s)
        if m:
            month_cols[col_idx] = (int(m.group(1)), int(m.group(2)))
            continue
        m = re.match(r"^(\d{1,2})/(\d{4})$", s)
        if m:
            month_cols[col_idx] = (int(m.group(2)), int(m.group(1)))

    distribuidores, contas = [], []
    current = None

    for row_idx in range(1, len(df)):
        row = df.iloc[row_idx]
        nome_raw = row.iloc[0]
        if nome_raw is None or (isinstance(nome_raw, float) and pd.isna(nome_raw)):
            continue
        nome = str(nome_raw).strip()
        if not nome or nome.lower() in ("nan", "total"):
            continue

        if nome.upper() == "DISTRIBUIDORES":
            current = "distribuidores"
            continue
        if nome.upper() == "CONTAS":
            current = "contas"
            continue
        if current is None:
            continue

        total = _safe_float(row.iloc[1])
        if total == 0:
            continue

        por_ano: dict[str, float] = {}
        por_mes: dict[str, float] = {}
        for col_idx, (year, month) in month_cols.items():
            v = _safe_float(row.iloc[col_idx]) if col_idx < len(row) else 0.0
            if v:
                ano_key = str(year)
                por_ano[ano_key] = round(por_ano.get(ano_key, 0.0) + v, 2)
                mes_key = f"{year}-{month:02d}"
                por_mes[mes_key] = round(por_mes.get(mes_key, 0.0) + v, 2)

        item = {"nome": nome, "total": round(total, 2), "por_ano": por_ano, "por_mes": por_mes}
        (distribuidores if current == "distribuidores" else contas).append(item)

    return {"distribuidores": distribuidores, "contas": contas}


def read_daily_sheet(excel_bytes: bytes, sheet_name: str, tipo: str) -> list[dict]:
    """
    Lê abas matriciais (Pix/Caixa/Boleto) e retorna lista de {data, valor, categoria}.
    tipo: 'receita' ou 'despesa'
    """
    xls = pd.ExcelFile(io.BytesIO(excel_bytes), engine="openpyxl")
    if sheet_name not in xls.sheet_names:
        return []

    df = pd.read_excel(
        io.BytesIO(excel_bytes),
        sheet_name=sheet_name,
        header=None,
        engine="openpyxl",
    )

    if df.empty or len(df) < 2:
        return []

    nome_lower = sheet_name.lower()
    categoria_base = "receita"
    if nome_lower.startswith("boleto"):
        categoria_base = "despesa_boleto"
    elif nome_lower.startswith("pix"):
        categoria_base = "receita_pix"
    elif nome_lower.startswith("caixa"):
        categoria_base = "receita_caixa"

    # Linha 0 = datas nas colunas (a partir da col 2 para Boleto, col 1 para Pix/Caixa)
    date_row = df.iloc[0]
    entries = []

    # Detectar linhas de dados e linhas a ignorar conforme tipo de aba
    if nome_lower.startswith("pix"):
        data_start_row = 2   # linha 3 (índice 2)
        ignore_rows = {1}    # linha 2 = TOTAL
        date_col_start = 1
    elif nome_lower.startswith("caixa"):
        data_start_row = 5          # linha TOTAL (Boleto+Pix+Cartão+Dinheiro somados)
        ignore_rows = set(range(6, 10000))  # ignora tudo após o TOTAL
        date_col_start = 1
    else:  # boleto
        data_start_row = 1          # linha TOTAL (inclui distribuidores + contas)
        ignore_rows = set(range(2, 10000))
        date_col_start = 2

    for col_idx in range(date_col_start, len(date_row)):
        raw_date = date_row.iloc[col_idx]
        if raw_date is None or (isinstance(raw_date, float) and pd.isna(raw_date)):
            continue
        try:
            if isinstance(raw_date, datetime):
                date_str = raw_date.strftime("%Y-%m-%d")
            else:
                date_str = pd.to_datetime(raw_date).strftime("%Y-%m-%d")
        except Exception:
            continue

        for row_idx in range(data_start_row, len(df)):
            if row_idx in ignore_rows:
                continue
            val = _safe_float(df.iloc[row_idx, col_idx])
            if val == 0.0:
                continue
            entries.append({
                "data": date_str,
                "valor": val,
                "categoria": categoria_base,
                "tipo": tipo,
            })

    return entries


_CAIXA_LABEL_MAP = {
    "boleto": "Boleto", "pix": "PIX",
    "cartão": "Cartão", "cartao": "Cartão", "dinheiro": "Dinheiro",
}

def read_caixa_breakdown(excel_bytes: bytes) -> list[dict]:
    """Lê abas CaixaMes e retorna entradas diárias por tipo (Boleto/PIX/Cartão/Dinheiro)."""
    xls = pd.ExcelFile(io.BytesIO(excel_bytes), engine="openpyxl")
    entries = []
    for sheet in xls.sheet_names:
        if not sheet.lower().startswith("caixa"):
            continue
        df = pd.read_excel(io.BytesIO(excel_bytes), sheet_name=sheet, header=None, engine="openpyxl")
        if df.empty or len(df) < 2:
            continue
        date_row = df.iloc[0]
        for col_idx in range(1, len(date_row)):
            raw_date = date_row.iloc[col_idx]
            if raw_date is None or (isinstance(raw_date, float) and pd.isna(raw_date)):
                continue
            try:
                date_str = raw_date.strftime("%Y-%m-%d") if isinstance(raw_date, datetime) \
                    else pd.to_datetime(raw_date).strftime("%Y-%m-%d")
            except Exception:
                continue
            for row_idx in range(1, 5):
                if row_idx >= len(df):
                    break
                label_raw = df.iloc[row_idx, 0]
                if label_raw is None or (isinstance(label_raw, float) and pd.isna(label_raw)):
                    continue
                label_key = str(label_raw).strip().lower()
                nome = next((v for k, v in _CAIXA_LABEL_MAP.items() if k in label_key), None)
                if not nome:
                    continue
                val = _safe_float(df.iloc[row_idx, col_idx])
                if val > 0:
                    entries.append({"data": date_str, "valor": val, "nome": nome})
    return entries


def _parse_formula_values(cell_val) -> list[float]:
    """Extrai sub-valores de uma célula: número simples ou fórmula =a+b+c."""
    if cell_val is None:
        return []
    if isinstance(cell_val, (int, float)):
        return [float(cell_val)] if cell_val > 0 else []
    s = str(cell_val).strip()
    if s in ("-", "", "nan"):
        return []
    if s.startswith("="):
        nums = re.findall(r"-?\d+(?:[.,]\d+)?", s[1:])
        vals = []
        for n in nums:
            try:
                vals.append(float(n.replace(",", ".")))
            except ValueError:
                pass
        return [v for v in vals if v > 0]
    try:
        v = float(s.replace(",", "."))
        return [v] if v > 0 else []
    except ValueError:
        return []


def _boleto_sheet_month(sheet_name: str) -> int | None:
    """Extrai o mês esperado do nome do sheet (ex: BoletoAgosto → 8). Retorna None se não reconhecer."""
    lower = sheet_name.lower().replace("boleto", "").strip()
    for nome, num in MESES_PT.items():
        if lower.startswith(nome[:4]):
            return num
    return None


_CONTAS_FIXAS = {
    "Aluguel", "Cartão", "Empréstimo", "Funcionários", "Imposto", "Internet",
    "Luz", "Outros", "Plano de Saúde", "Salário", "Sistema", "Veículo",
}


def read_boleto_breakdown(excel_bytes: bytes) -> list[dict]:
    """Lê abas BoletoMes via openpyxl (data_only=False) para capturar fórmulas com sub-valores.

    Cada sheet só contribui com datas do seu próprio mês para evitar duplicação quando
    um sheet (ex: BoletoJulho) tem colunas de datas que se estendem para o mês seguinte.
    """
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(excel_bytes), data_only=False)
    entries = []
    for sheet_name in wb.sheetnames:
        if not sheet_name.lower().startswith("boleto"):
            continue
        ws = wb[sheet_name]
        all_rows = list(ws.iter_rows(values_only=False))
        if len(all_rows) < 3:
            continue

        expected_month = _boleto_sheet_month(sheet_name)

        # Linha 0: cabeçalho de datas (col 2+)
        date_map: dict[int, str] = {}
        for ci, cell in enumerate(all_rows[0]):
            if ci < 2:
                continue
            val = cell.value
            if val is None:
                continue
            try:
                date_str = (val if isinstance(val, datetime) else pd.to_datetime(val)).strftime("%Y-%m-%d")
                # Só inclui a data se ela pertence ao mês deste sheet
                if expected_month is None or int(date_str[5:7]) == expected_month:
                    date_map[ci] = date_str
            except Exception:
                pass

        # Linhas 2+: contas individuais (linha 1 = TOTAL, ignorar)
        current_section = None
        sheet_entries: list[dict] = []
        notas: list[str] = []
        for row in all_rows[2:]:
            nome_cell = row[0].value
            nome = str(nome_cell).strip() if nome_cell is not None else ""

            if not nome or nome.lower() in ("nan", "total"):
                # Coluna A vazia: dentro de CONTAS pode ser uma nota de texto livre
                # solta em qualquer célula da linha (ex.: "- TERRA -" sob a coluna
                # do dia do pagamento), explicando o que é o "Outros" pago no mês
                if current_section == "contas":
                    texto = next(
                        (str(c.value).strip() for c in row if c.value not in (None, "-", "")),
                        None,
                    )
                    if texto:
                        notas.append(texto.strip(" -").strip())
                continue

            if current_section != "contas":
                # Ainda não entrou em CONTAS — cabeçalhos de seção são todos maiúsculos
                if nome == nome.upper() and len(nome) > 2:
                    current_section = "distribuidores" if "distrib" in nome.lower() else "contas"
                    continue
                if current_section is None:
                    continue
            elif nome not in _CONTAS_FIXAS:
                # Dentro de CONTAS, nome (na coluna A) fora da lista fixa = nota
                notas.append(nome.strip(" -").strip())
                continue

            for ci, cell in enumerate(row):
                if ci not in date_map:
                    continue
                sub = _parse_formula_values(cell.value)
                if not sub:
                    continue
                total = round(sum(sub), 2)
                fill = cell.fill
                pago = (
                    fill.patternType == "solid" and
                    fill.fgColor.rgb not in ("00000000", "FFFFFFFF", "FFffffff")
                )
                sheet_entries.append({
                    "data": date_map[ci],
                    "nome": nome,
                    "valor": total,
                    "sub": sub if len(sub) > 1 else None,
                    "pago": pago,
                    "secao": current_section,
                })

        # Atribui a(s) nota(s) ao(s) "Outros" do mês: se só uma seção teve Outros
        # pago, a nota é dela; se as duas tiveram, a 1ª nota é de distribuidores
        # e a 2ª de contas (ordem em que a usuária escreve as notas na planilha).
        if notas:
            outros_dist = any(e["nome"] == "Outros" and e["secao"] == "distribuidores" for e in sheet_entries)
            outros_contas = any(e["nome"] == "Outros" and e["secao"] == "contas" for e in sheet_entries)
            nota_dist = nota_contas = None
            if len(notas) == 1:
                if outros_contas and not outros_dist:
                    nota_contas = notas[0]
                elif outros_dist:
                    nota_dist = notas[0]
            else:
                nota_dist, nota_contas = notas[0], notas[1]
            for e in sheet_entries:
                if e["nome"] == "Outros" and e["secao"] == "distribuidores" and nota_dist:
                    e["nota"] = nota_dist
                elif e["nome"] == "Outros" and e["secao"] == "contas" and nota_contas:
                    e["nota"] = nota_contas

        entries.extend(sheet_entries)
    return entries


def read_dias_trabalhados(excel_bytes: bytes) -> dict:
    """Lê abas FechamentoXXXX e retorna {ano: {mes_label: dias_trabalhados}}."""
    xls = pd.ExcelFile(io.BytesIO(excel_bytes), engine="openpyxl")
    result: dict[int, dict[str, int]] = {}
    for sheet in xls.sheet_names:
        m = re.match(r"fechamento(\d{4})", sheet.lower())
        if not m:
            continue
        ano = int(m.group(1))
        df = pd.read_excel(io.BytesIO(excel_bytes), sheet_name=sheet, header=None, engine="openpyxl")

        # 1. Acha coluna TRABALHADO no cabeçalho
        header_row = col_trabalhado = None
        for ri in range(min(30, len(df))):
            for ci in range(len(df.columns)):
                val = df.iloc[ri, ci]
                if isinstance(val, str) and "trabalhado" in val.lower():
                    header_row, col_trabalhado = ri, ci
                    break
            if header_row is not None:
                break
        if header_row is None:
            continue

        # 2. Acha coluna com nomes de meses nas linhas de dados (busca nas linhas após o cabeçalho)
        col_nome = None
        for ri in range(header_row + 1, min(header_row + 15, len(df))):
            for ci in range(col_trabalhado):
                val = df.iloc[ri, ci]
                if isinstance(val, str) and val.strip().lower() in MESES_PT:
                    col_nome = ci
                    break
            if col_nome is not None:
                break
        if col_nome is None:
            continue

        # 3. Lê os meses
        meses: dict[str, int] = {}
        for ri in range(header_row + 1, len(df)):
            nome_raw = df.iloc[ri, col_nome]
            if nome_raw is None or (isinstance(nome_raw, float) and pd.isna(nome_raw)):
                continue
            num = MESES_PT.get(str(nome_raw).strip().lower())
            if num is None:
                continue
            trab = _safe_float(df.iloc[ri, col_trabalhado])
            if trab > 0:
                meses[MESES_LABEL[num]] = int(trab)
        if meses:
            result[ano] = meses
    return result


def get_all_daily_data(excel_bytes: bytes) -> list[dict]:
    xls = pd.ExcelFile(io.BytesIO(excel_bytes), engine="openpyxl")
    all_entries = []
    for sheet in xls.sheet_names:
        lower = sheet.lower()
        if lower.startswith("pix") or lower.startswith("caixa"):
            all_entries.extend(read_daily_sheet(excel_bytes, sheet, "receita"))
        elif lower.startswith("boleto"):
            all_entries.extend(read_daily_sheet(excel_bytes, sheet, "despesa"))
    return all_entries
