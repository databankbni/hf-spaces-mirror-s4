from pydantic import BaseModel
from typing import Optional


class MonthData(BaseModel):
    mes: str
    ano: Optional[int] = None
    receita_boleto: float
    receita_pix: float
    receita_cartao: float
    receita_dinheiro: float
    total_receita: float
    despesa_distribuidores: float
    despesa_luzenetsist: float
    despesa_veiculo: float
    despesa_funsalaplan: float
    despesa_emprestimo: float
    despesa_aluguel: float
    despesa_outros: float
    total_despesa: float
    lucro: float
    lucro_planilha: Optional[float] = None
    saldo_conta: Optional[float] = None
    dias_totais: Optional[float] = None
    domingos: Optional[float] = None
    recesso: Optional[float] = None
    trabalhado: Optional[float] = None
    media_diaria: Optional[float] = None


class Summary(BaseModel):
    total_receita: float
    total_despesa: float
    lucro_total: float
    saldo_conta: Optional[float] = None
    saldo_variacao: Optional[float] = None
    saldo_mes_anterior: Optional[str] = None
    melhor_mes: str
    melhor_mes_ano: Optional[int] = None
    melhor_mes_lucro: float
    ultimo_update: str


class DailyEntry(BaseModel):
    data: str
    valor: float
    categoria: str


class BreakdownItem(BaseModel):
    categoria: str
    valor: float
    percentual: float
