"""Schemas de entrada da API: usuario."""
from typing import List, Optional
from pydantic import BaseModel

class UsuarioIn(BaseModel):
    nome: str
    email: str
    password: Optional[str] = None
    perfil: str = "funcionario"

class AlterarPasswordIn(BaseModel):
    password_atual: str
    password_nova: str

class ResetPasswordIn(BaseModel):
    password_nova: str
