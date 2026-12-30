"""Rotas de alertas da Farmácia CV."""
from fastapi import APIRouter
from fastapi import Depends, HTTPException, Response, UploadFile, File
from ..dependencies import apenas_staff
from ..models.alerta_model import gerar_alertas, listar_alertas

router = APIRouter()

@router.get('/alertas')
def obter_alertas(limite_stock: int = 10, dias_validade: int = 30, user=Depends(apenas_staff)):
    return listar_alertas(limite_stock, dias_validade)

@router.post('/alertas/verificar')
def verificar_alertas(limite_stock: int = 10, dias_validade: int = 30, user=Depends(apenas_staff)):
    novos = gerar_alertas(limite_stock, dias_validade)
    return {"novos": novos}
