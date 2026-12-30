"""Rotas de medicamentos da Farmácia CV."""
from fastapi import APIRouter
from fastapi import Depends, HTTPException, Response, UploadFile, File
from ..dependencies import apenas_staff
from ..schemas.medicamento import MedicamentoIn
from ..models.log_model import registar_log
from ..models.medicamento_model import atualizar_medicamento, deletar_medicamento, inserir_medicamento, listar_medicamentos, listar_vencimento_proximo, obter_medicamento_por_id

router = APIRouter()

@router.get('/medicamentos/vencimento-proximo')
def medicamentos_vencimento_proximo(dias: int = 30, user=Depends(apenas_staff)):
    return listar_vencimento_proximo(dias)

@router.get('/medicamentos')
def listar(user=Depends(apenas_staff)):
    return listar_medicamentos()

@router.get('/medicamentos/{id}')
def obter(id: int, user=Depends(apenas_staff)):
    med = obter_medicamento_por_id(id)
    if not med:
        raise HTTPException(status_code=404, detail="Medicamento não encontrado")
    return med

@router.post('/medicamentos', status_code=201)
def criar(med: MedicamentoIn, user=Depends(apenas_staff)):
    inserir_medicamento(med.nome, med.preco, med.estoque, med.validade, med.categoria, med.preco_custo, med.fornecedor_id, med.requer_receita)
    registar_log(user["email"], "criar", "medicamento", "-", f"Criou medicamento '{med.nome}'")
    return {"mensagem": "Medicamento criado com sucesso"}

@router.put('/medicamentos/{id}')
def editar(id: int, med: MedicamentoIn, user=Depends(apenas_staff)):
    if not obter_medicamento_por_id(id):
        raise HTTPException(status_code=404, detail="Medicamento não encontrado")
    atualizar_medicamento(id, med.nome, med.preco, med.estoque, med.validade, med.categoria, med.preco_custo, med.fornecedor_id, med.requer_receita)
    registar_log(user["email"], "editar", "medicamento", id, f"Editou medicamento '{med.nome}'")
    return {"mensagem": "Medicamento atualizado com sucesso"}

@router.delete('/medicamentos/{id}')
def apagar_med(id: int, user=Depends(apenas_staff)):
    med = obter_medicamento_por_id(id)
    if not med:
        raise HTTPException(status_code=404, detail="Medicamento não encontrado")
    try:
        deletar_medicamento(id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    registar_log(user["email"], "apagar", "medicamento", id, f"Apagou medicamento '{med['nome']}'")
    return {"mensagem": "Medicamento removido com sucesso"}