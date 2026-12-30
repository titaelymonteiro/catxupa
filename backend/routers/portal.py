"""Rotas de portal da Farmácia CV."""
from fastapi import APIRouter
from fastapi import Depends, HTTPException, Response, UploadFile, File
from ..dependencies import verificar_token
from ..models.cliente_model import historico_compras_cliente
from ..models.pontos_model import VALOR_POR_PONTO, listar_historico, obter_saldo
from ..models.usuario_model import obter_usuario_por_email

router = APIRouter()

@router.get('/minha-conta')
def minha_conta(user=Depends(verificar_token)):
    atual = obter_usuario_por_email(user["email"])
    if not atual:
        raise HTTPException(status_code=404, detail="Utilizador não encontrado")
    return {
        "id": atual["id"],
        "nome": atual["nome"],
        "email": atual["email"],
        "perfil": atual["perfil"],
        "tem_historico": atual.get("cliente_id") is not None
    }

@router.get('/minhas-compras')
def minhas_compras(user=Depends(verificar_token)):
    atual = obter_usuario_por_email(user["email"])
    if not atual or not atual.get("cliente_id"):
        raise HTTPException(status_code=400, detail="Esta conta não tem histórico de compras associado")
    return historico_compras_cliente(atual["cliente_id"])

@router.get('/minha-fidelidade')
def minha_fidelidade(user=Depends(verificar_token)):
    atual = obter_usuario_por_email(user["email"])
    if not atual or not atual.get("cliente_id"):
        raise HTTPException(status_code=400, detail="Esta conta não participa no programa de fidelidade")
    return {
        "saldo": obter_saldo(atual["cliente_id"]),
        "historico": listar_historico(atual["cliente_id"]),
        "valor_por_ponto": VALOR_POR_PONTO
    }
