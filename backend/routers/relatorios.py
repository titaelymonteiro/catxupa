"""Rotas de relatorios da Farmácia CV."""
from fastapi import APIRouter
from fastapi import Depends, HTTPException, Response, UploadFile, File
from ..dependencies import apenas_admin, apenas_staff
from ..models.venda_model import auditoria_receitas, relatorio_margem, resumo_pagamentos, top_produtos, vendas_por_periodo, vendas_por_utilizador

router = APIRouter()

@router.get('/relatorios/vendas')
def relatorio_vendas(inicio: str, fim: str, user=Depends(apenas_staff)):
    return vendas_por_periodo(inicio, fim)

@router.get('/relatorios/top-produtos')
def relatorio_top_produtos(inicio: str = None, fim: str = None, user=Depends(apenas_staff)):
    return top_produtos(inicio, fim)

@router.get('/relatorios/utilizadores')
def relatorio_utilizadores(inicio: str = None, fim: str = None, user=Depends(apenas_staff)):
    return vendas_por_utilizador(inicio, fim)

@router.get('/relatorios/pagamentos')
def relatorio_pagamentos(inicio: str = None, fim: str = None, user=Depends(apenas_staff)):
    return resumo_pagamentos(inicio, fim)

@router.get('/relatorios/margem')
def relatorio_margem_v(inicio: str = None, fim: str = None, user=Depends(apenas_admin)):
    return relatorio_margem(inicio, fim)

@router.get('/relatorios/receitas')
def relatorio_receitas_v(inicio: str = None, fim: str = None, user=Depends(apenas_admin)):
    """Auditoria de vendas de medicamentos que exigem receita médica."""
    return auditoria_receitas(inicio, fim)
