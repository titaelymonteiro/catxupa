"""Rotas de fornecedores da Farmácia CV."""
from fastapi import APIRouter
from fastapi import Depends, HTTPException, Response, UploadFile, File
from ..dependencies import apenas_staff
from ..schemas.fornecedor import FornecedorIn
from ..models.fornecedor_model import atualizar_fornecedor, deletar_fornecedor, fornecedor_tem_lotes, inserir_fornecedor, listar_fornecedores, obter_fornecedor_por_id
from ..models.log_model import registar_log

router = APIRouter()

@router.get('/fornecedores')
def listar_forn(user=Depends(apenas_staff)):
    return listar_fornecedores()

@router.get('/fornecedores/{id}')
def obter_forn(id: int, user=Depends(apenas_staff)):
    forn = obter_fornecedor_por_id(id)
    if not forn:
        raise HTTPException(status_code=404, detail="Fornecedor não encontrado")
    return forn

@router.post('/fornecedores', status_code=201)
def criar_forn(forn: FornecedorIn, user=Depends(apenas_staff)):
    inserir_fornecedor(forn.nome, forn.nif, forn.telefone, forn.email, forn.endereco,
                       forn.latitude, forn.longitude)
    registar_log(user["email"], "criar", "fornecedor", "-", f"Criou fornecedor '{forn.nome}'")
    return {"mensagem": "Fornecedor criado com sucesso"}

@router.put('/fornecedores/{id}')
def editar_forn(id: int, forn: FornecedorIn, user=Depends(apenas_staff)):
    if not obter_fornecedor_por_id(id):
        raise HTTPException(status_code=404, detail="Fornecedor não encontrado")
    atualizar_fornecedor(id, forn.nome, forn.nif, forn.telefone, forn.email, forn.endereco,
                         forn.latitude, forn.longitude)
    registar_log(user["email"], "editar", "fornecedor", id, f"Editou fornecedor '{forn.nome}'")
    return {"mensagem": "Fornecedor atualizado com sucesso"}

@router.delete('/fornecedores/{id}')
def apagar_forn(id: int, user=Depends(apenas_staff)):
    forn = obter_fornecedor_por_id(id)
    if not forn:
        raise HTTPException(status_code=404, detail="Fornecedor não encontrado")
    if fornecedor_tem_lotes(id):
        raise HTTPException(status_code=400, detail="Não é possível apagar: existem lotes associados a este fornecedor")
    deletar_fornecedor(id)
    registar_log(user["email"], "apagar", "fornecedor", id, f"Apagou fornecedor '{forn['nome']}'")
    return {"mensagem": "Fornecedor removido com sucesso"}
