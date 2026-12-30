"""Schemas de entrada da API: lote."""
from typing import List, Optional
from pydantic import BaseModel

class LoteIn(BaseModel):
    medicamento_id: int
    fornecedor_id: Optional[int] = None
    numero_lote: str
    quantidade: int
    validade: str
    preco_custo: Optional[float] = None
