"""Dependências de autenticação e autorização partilhadas pelas rotas."""

from fastapi import Depends, HTTPException

from .auth.auth import verificar_token
from .models.usuario_model import obter_usuario_por_email


def apenas_admin(user=Depends(verificar_token)):
    """Permite acesso apenas a utilizadores com perfil admin."""
    utilizador = obter_usuario_por_email(user["email"])
    if not utilizador or utilizador["perfil"] != "admin":
        raise HTTPException(status_code=403, detail="Acesso restrito a administradores")
    return user


def apenas_staff(user=Depends(verificar_token)):
    """Permite admin e funcionário, mas bloqueia contas de cliente."""
    utilizador = obter_usuario_por_email(user["email"])
    if not utilizador or utilizador["perfil"] == "cliente":
        raise HTTPException(status_code=403, detail="Acesso restrito a funcionários")
    return user
