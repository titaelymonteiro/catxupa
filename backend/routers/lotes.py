"""Rotas de lotes da Farmácia CV."""
from fastapi import APIRouter
from fastapi import Depends, HTTPException, Response, UploadFile, File
from ..dependencies import apenas_staff
from ..schemas.lote import LoteIn
from ..models.log_model import registar_log
from ..models.lote_model import criar_lote, deletar_lote, listar_lotes, listar_lotes_por_medicamento, obter_lote_por_id
from ..models.medicamento_model import obter_medicamento_por_id

router = APIRouter()

@router.get('/lotes')
def listar_lts(user=Depends(apenas_staff)):
    return listar_lotes()

@router.get('/lotes/{id}')
def obter_lt(id: int, user=Depends(apenas_staff)):
    lote = obter_lote_por_id(id)
    if not lote:
        raise HTTPException(status_code=404, detail="Lote não encontrado")
    return lote

@router.get('/medicamentos/{id}/lotes')
def listar_lts_do_medicamento(id: int, user=Depends(apenas_staff)):
    if not obter_medicamento_por_id(id):
        raise HTTPException(status_code=404, detail="Medicamento não encontrado")
    return listar_lotes_por_medicamento(id)

@router.post('/lotes', status_code=201)
def criar_lt(lote: LoteIn, user=Depends(apenas_staff)):
    try:
        lote_id = criar_lote(
            lote.medicamento_id, lote.fornecedor_id, lote.numero_lote,
            lote.quantidade, lote.validade, lote.preco_custo, user["email"]
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    registar_log(
        user["email"], "criar", "lote", lote_id,
        f"Registou lote '{lote.numero_lote}' ({lote.quantidade} un.) — repõe stock"
    )
    return {"mensagem": "Lote registado e stock atualizado com sucesso", "lote_id": lote_id}

@router.delete('/lotes/{id}')
def apagar_lt(id: int, user=Depends(apenas_staff)):
    lote = obter_lote_por_id(id)
    if not lote:
        raise HTTPException(status_code=404, detail="Lote não encontrado")
    deletar_lote(id)
    registar_log(
        user["email"], "apagar", "lote", id,
        f"Apagou lote '{lote['numero_lote']}' — desconta {lote['quantidade']} un. do stock"
    )
    return {"mensagem": "Lote removido e stock ajustado com sucesso"}
