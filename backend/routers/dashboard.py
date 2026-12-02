"""Rotas de dashboard da Farmácia CV."""
from fastapi import APIRouter
from fastapi import Depends, HTTPException, Response, UploadFile, File
from ..dependencies import apenas_staff
from ..models.cliente_model import contar_clientes
from ..models.medicamento_model import contar_stock_baixo, contar_vencimento_proximo, listar_medicamentos, ultimos_medicamentos
from ..models.venda_model import resumo_vendas

router = APIRouter()

@router.get('/dashboard')
def dashboard(user=Depends(apenas_staff)):
    meds = listar_medicamentos()
    total_valor = sum(m["preco"] * m["estoque"] for m in meds)
    rv = resumo_vendas()
    return {
        "total_vendas": rv["total_geral"],
        "receita_liquida": rv["receita_liquida"],
        "total_devolvido": rv["total_devolvido"],
        "total_medicamentos": len(meds),
        "stock_baixo": contar_stock_baixo(limite=10),
        "vencimento_proximo": contar_vencimento_proximo(dias=30),
        "total_clientes": contar_clientes(),
        "vendas_mensais": [v["total"] for v in rv["mensais"]] or [0],
        "ultimos_medicamentos": ultimos_medicamentos(5),
        "user": user["email"]
    }
