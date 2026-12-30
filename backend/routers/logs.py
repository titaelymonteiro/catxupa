"""Rotas de logs da Farmácia CV."""
from fastapi import APIRouter
from fastapi import Depends, HTTPException, Response, UploadFile, File
from ..dependencies import apenas_admin
from ..models.log_model import listar_logs

router = APIRouter()

@router.get('/logs')
def obter_logs(limite: int = 100, user=Depends(apenas_admin)):
    return listar_logs(limite)
