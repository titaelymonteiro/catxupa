"""Schemas de entrada da API: fornecedor."""
from typing import List, Optional
from pydantic import BaseModel

class FornecedorIn(BaseModel):
    nome: str
    nif: Optional[str] = ""
    telefone: Optional[str] = ""
    email: Optional[str] = ""
    endereco: Optional[str] = "" #foram retirados 2 latitudes
    latitude: Optional[float] = None
    longitude: Optional[float] = None
