"""Rotas de pedidos da Farmácia CV."""
from fastapi import APIRouter
from fastapi import Depends, HTTPException, Response, UploadFile, File
from ..dependencies import apenas_staff, verificar_token
from ..schemas.pedido import EstadoPedidoIn, PedidoIn
from ..models.log_model import registar_log
from ..models.notificacao_model import criar_notificacao
from ..models.pedido_model import atualizar_estado_pedido, cancelar_pedido_cliente, catalogo_disponivel, criar_pedido, listar_pedidos, listar_pedidos_por_cliente, obter_pedido
from ..models.usuario_model import obter_usuario_por_email

router = APIRouter()

@router.get('/catalogo')
def obter_catalogo(user=Depends(verificar_token)):
    """Catalogo simplificado para o cliente ver -- sem expor a quantidade
    exata em stock, so se esta disponivel ou nao."""
    return catalogo_disponivel()

@router.post('/pedidos', status_code=201)
def criar_pedido_v(dados: PedidoIn, user=Depends(verificar_token)):
    atual = obter_usuario_por_email(user["email"])
    if not atual or not atual.get("cliente_id"):
        raise HTTPException(status_code=400, detail="Esta conta nao pode fazer pedidos online")

    # Pagamento (simulado): aceita apenas o metodo e os ultimos 4 digitos.
    # NUNCA se recebe nem se guarda o numero completo do cartao ou o CVV.
    metodo = dados.metodo_pagamento
    ultimos4 = dados.cartao_ultimos4
    if metodo is not None:
        if metodo not in ("vinti4", "visa"):
            raise HTTPException(status_code=400, detail="Método de pagamento inválido")
        if not ultimos4 or not (ultimos4.isdigit() and len(ultimos4) == 4):
            raise HTTPException(status_code=400, detail="Dados de cartão inválidos")

    try:
        pedido_id = criar_pedido(
            atual["cliente_id"],
            [item.model_dump() for item in dados.itens],
            dados.nota,
            dados.morada_entrega,
            dados.entrega_lat,
            dados.entrega_lng,
            metodo,
            ultimos4
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    registar_log(user["email"], "criar", "pedido", pedido_id, "Fez um pedido online")
    criar_notificacao(
        "pedido_novo",
        f"Novo pedido online de {atual['nome']} (#{pedido_id})",
        "pedidos.html"
    )
    return {"mensagem": "Pedido enviado com sucesso", "pedido_id": pedido_id}

@router.get('/meus-pedidos')
def meus_pedidos(user=Depends(verificar_token)):
    atual = obter_usuario_por_email(user["email"])
    if not atual or not atual.get("cliente_id"):
        raise HTTPException(status_code=400, detail="Esta conta nao tem pedidos associados")
    return listar_pedidos_por_cliente(atual["cliente_id"])

@router.post('/meus-pedidos/{id}/cancelar')
def cancelar_meu_pedido(id: int, user=Depends(verificar_token)):
    atual = obter_usuario_por_email(user["email"])
    if not atual or not atual.get("cliente_id"):
        raise HTTPException(status_code=400, detail="Esta conta nao tem pedidos associados")
    try:
        cancelar_pedido_cliente(id, atual["cliente_id"])
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"mensagem": "Pedido cancelado com sucesso"}

@router.get('/pedidos')
def listar_pedidos_v(user=Depends(apenas_staff)):
    return listar_pedidos()

@router.get('/pedidos/{id}')
def obter_pedido_v(id: int, user=Depends(apenas_staff)):
    pedido = obter_pedido(id)
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido nao encontrado")
    return pedido

@router.put('/pedidos/{id}/estado')
def mudar_estado_pedido(id: int, dados: EstadoPedidoIn, user=Depends(apenas_staff)):
    pedido = obter_pedido(id)
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido nao encontrado")
    try:
        atualizar_estado_pedido(id, dados.estado, user["email"])
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    registar_log(
        user["email"], "editar", "pedido", id,
        f"Alterou o estado do pedido #{id} para '{dados.estado}'"
    )
    return {"mensagem": f"Pedido atualizado para '{dados.estado}'"}
