"""Rotas de notificacoes da Farmácia CV."""
from fastapi import APIRouter
from fastapi import Depends, HTTPException, Response, UploadFile, File
from ..dependencies import apenas_staff
from ..models.notificacao_model import contar_nao_lidas, listar_notificacoes, marcar_como_lida, marcar_todas_como_lidas

router = APIRouter()

@router.get('/notificacoes')
def obter_notificacoes(limite: int = 20, user=Depends(apenas_staff)):
    return listar_notificacoes(limite)

@router.get('/notificacoes/contagem')
def obter_contagem_notificacoes(user=Depends(apenas_staff)):
    return {"nao_lidas": contar_nao_lidas()}

@router.put('/notificacoes/{id}/lida')
def marcar_notificacao_lida(id: int, user=Depends(apenas_staff)):
    marcar_como_lida(id)
    return {"mensagem": "Notificação marcada como lida"}

@router.put('/notificacoes/marcar-todas-lidas')
def marcar_todas_notificacoes_lidas(user=Depends(apenas_staff)):
    marcar_todas_como_lidas()
    return {"mensagem": "Todas as notificações marcadas como lidas"}
