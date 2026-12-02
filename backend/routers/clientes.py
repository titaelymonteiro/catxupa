"""Rotas de clientes da Farmácia CV."""
from fastapi import APIRouter
from fastapi import Depends, HTTPException, Response, UploadFile, File
from ..dependencies import apenas_staff
from ..schemas.cliente import ClienteIn
from ..models.cliente_model import atualizar_cliente, criar_cliente, deletar_cliente, historico_compras_cliente, listar_clientes, obter_cliente_por_id
from ..models.log_model import registar_log
from ..models.pontos_model import listar_historico, obter_saldo

router = APIRouter()

@router.get('/clientes')
def listar_c(user=Depends(apenas_staff)):
    return listar_clientes()

@router.get('/clientes/{id}')
def obter_c(id: int, user=Depends(apenas_staff)):
    c = obter_cliente_por_id(id)
    if not c:
        raise HTTPException(status_code=404, detail="Cliente não encontrado")
    return c

@router.get('/clientes/{id}/historico')
def historico_c(id: int, user=Depends(apenas_staff)):
    if not obter_cliente_por_id(id):
        raise HTTPException(status_code=404, detail="Cliente não encontrado")
    return historico_compras_cliente(id)

@router.get('/clientes/{id}/pontos')
def pontos_cliente_v(id: int, user=Depends(apenas_staff)):
    if not obter_cliente_por_id(id):
        raise HTTPException(status_code=404, detail="Cliente não encontrado")
    return {"saldo": obter_saldo(id), "historico": listar_historico(id)}

@router.post('/clientes', status_code=201)
def criar_c(dados: ClienteIn, user=Depends(apenas_staff)):
    novo_id = criar_cliente(dados.nome, dados.telefone, dados.email, dados.endereco,
                            dados.latitude, dados.longitude)
    registar_log(user["email"], "criar", "cliente", novo_id, f"Criou cliente '{dados.nome}'")
    return {"mensagem": "Cliente criado com sucesso", "id": novo_id}

@router.put('/clientes/{id}')
def editar_c(id: int, dados: ClienteIn, user=Depends(apenas_staff)):
    if not obter_cliente_por_id(id):
        raise HTTPException(status_code=404, detail="Cliente não encontrado")
    atualizar_cliente(id, dados.nome, dados.telefone, dados.email, dados.endereco,
                      dados.latitude, dados.longitude)
    registar_log(user["email"], "editar", "cliente", id, f"Editou cliente '{dados.nome}'")
    return {"mensagem": "Cliente atualizado com sucesso"}

@router.delete('/clientes/{id}')
def apagar_c(id: int, user=Depends(apenas_staff)):
    c = obter_cliente_por_id(id)
    if not c:
        raise HTTPException(status_code=404, detail="Cliente não encontrado")
    deletar_cliente(id)
    registar_log(user["email"], "apagar", "cliente", id, f"Apagou cliente '{c['nome']}'")
    return {"mensagem": "Cliente removido com sucesso"}
