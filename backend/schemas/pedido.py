"""Schemas de entrada da API: pedido."""
from typing import List, Optional
from pydantic import BaseModel

class PedidoItemIn(BaseModel):
    medicamento_id: int
    quantidade: int

class PedidoIn(BaseModel):
    itens: List[PedidoItemIn]
    nota: Optional[str] = None
    morada_entrega: Optional[str] = None
    entrega_lat: Optional[float] = None
    entrega_lng: Optional[float] = None
    metodo_pagamento: Optional[str] = None
    cartao_ultimos4: Optional[str] = None

class EstadoPedidoIn(BaseModel):
    estado: str
