"""Rotas de auth da Farmácia CV."""
from fastapi import APIRouter
from fastapi import Depends, HTTPException, Response, UploadFile, File
from ..schemas.auth import LoginDados
from ..schemas.usuario import UsuarioIn
from ..auth.auth import criar_token
from ..auth.rate_limit import esta_bloqueado, limpar_tentativas, registar_falha, tentativas_restantes
from ..models.cliente_model import criar_cliente
from ..models.db import is_hash_legado
from ..models.usuario_model import alterar_password, criar_usuario, obter_usuario_por_email, verificar_password, vincular_cliente

router = APIRouter()

@router.post('/login')
def login(dados: LoginDados):
    if esta_bloqueado(dados.email):
        raise HTTPException(
            status_code=429,
            detail="Demasiadas tentativas falhadas. Tenta novamente daqui a 15 minutos."
        )
    user = obter_usuario_por_email(dados.email)
    if not user or not verificar_password(dados.password, user["password"]):
        registar_falha(dados.email)
        restantes = tentativas_restantes(dados.email)
        if restantes == 0:
            raise HTTPException(
                status_code=429,
                detail="Demasiadas tentativas falhadas. Tenta novamente daqui a 15 minutos."
            )
        raise HTTPException(
            status_code=401,
            detail=f"Credenciais inválidas ({restantes} tentativa(s) restante(s) antes de bloquear)"
        )
    limpar_tentativas(dados.email)
    # Migração transparente: se a password ainda estava em SHA-256 antigo,
    # re-grava no formato seguro (PBKDF2) agora que sabemos a password.
    if is_hash_legado(user["password"]):
        alterar_password(user["id"], dados.password)
    token = criar_token(dados.email)
    return {
        "access_token": token,
        "token_type": "bearer",
        "nome": user["nome"],
        "perfil": user["perfil"]
    }

@router.post('/registar', status_code=201)
def registar_publico(dados: UsuarioIn):
    if not dados.password:
        raise HTTPException(status_code=400, detail="Password obrigatória")
    if len(dados.password) < 4:
        raise HTTPException(status_code=400, detail="A password deve ter pelo menos 4 caracteres")
    ok = criar_usuario(dados.nome, dados.email, dados.password, "cliente")
    if not ok:
        raise HTTPException(status_code=400, detail="Este email já está registado")

    # Cria o registo de cliente correspondente e liga-o à conta, para que a
    # pessoa consiga ver o seu próprio histórico de compras no portal.
    novo_usuario = obter_usuario_por_email(dados.email)
    cliente_id = criar_cliente(dados.nome, "", dados.email, "")
    vincular_cliente(novo_usuario["id"], cliente_id)

    token = criar_token(dados.email)
    return {
        "mensagem": "Conta criada com sucesso",
        "access_token": token,
        "token_type": "bearer"
    }
