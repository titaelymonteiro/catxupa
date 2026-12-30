"""Schemas de entrada da API: venda."""
from typing import List, Optional
from pydantic import BaseModel

class VendaItemIn(BaseModel):
    medicamento_id: int
    medicamento_nome: str
    quantidade: int
    preco_unitario: float
    subtotal: float
    receita_numero: Optional[str] = None
    receita_medico: Optional[str] = None
    receita_id: Optional[int] = None


class PagamentoIn(BaseModel):
    metodo: str  # "cartao24" | "visa"
    valor: float

class VendaIn(BaseModel):
    cliente: str = "Cliente Geral"
    cliente_id: Optional[int] = None
    itens: List[VendaItemIn]
    pagamentos: List[PagamentoIn]
    pontos_resgatados: Optional[int] = 0

class AnularVendaIn(BaseModel):
    motivo: Optional[str] = None

class DevolucaoIn(BaseModel):
    medicamento_id: int
    quantidade: int
    motivo: Optional[str] = None
