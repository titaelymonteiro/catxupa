"""Schemas de entrada da API: medicamento."""
from typing import List, Optional
from pydantic import BaseModel

class MedicamentoIn(BaseModel):
    nome: str
    preco: float
    estoque: int
    validade: Optional[str] = ""
    categoria: Optional[str] = ""
    preco_custo: Optional[float] = None
    fornecedor_id: Optional[int] = None
    requer_receita: Optional[bool] = False
