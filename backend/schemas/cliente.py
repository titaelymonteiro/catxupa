"""Schemas de entrada da API: cliente."""
from typing import List, Optional
from pydantic import BaseModel

class ClienteIn(BaseModel):
    nome: str
    telefone: Optional[str] = ""
    email: Optional[str] = ""
    endereco: Optional[str] = "" #2 foram retiradas/latitude
    latitude: Optional[float] = None
    longitude: Optional[float] = None
