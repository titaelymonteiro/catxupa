"""Schemas de entrada da API: auth."""
from typing import List, Optional
from pydantic import BaseModel

class LoginDados(BaseModel):
    email: str
    password: str
