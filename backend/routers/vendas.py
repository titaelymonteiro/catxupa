"""Rotas de vendas da Farmácia CV."""
from fastapi import APIRouter
from fastapi import Depends, HTTPException, Response, UploadFile, File
from ..dependencies import apenas_admin, apenas_staff
from ..schemas.venda import AnularVendaIn, DevolucaoIn, VendaIn
from ..models.log_model import registar_log
from ..models.medicamento_model import obter_medicamento_por_id
from ..models.pontos_model import calcular_desconto, obter_saldo
from ..models.venda_model import anular_venda, criar_devolucao, criar_venda, listar_vendas, obter_venda, resumo_vendas

router = APIRouter()

@router.get('/vendas')
def listar_v(user=Depends(apenas_staff)):
    return listar_vendas()

@router.get('/vendas/resumo')
def resumo_v(user=Depends(apenas_staff)):
    return resumo_vendas()

@router.get('/vendas/{id}')
def obter_v(id: int, user=Depends(apenas_staff)):
    v = obter_venda(id)
    if not v:
        raise HTTPException(status_code=404, detail="Venda não encontrada")
    return v

@router.post('/vendas', status_code=201)
def criar_v(dados: VendaIn, user=Depends(apenas_staff)):
    if not dados.itens:
        raise HTTPException(status_code=400, detail="A venda precisa de pelo menos um item")
    if not dados.pagamentos:
        raise HTTPException(status_code=400, detail="A venda precisa de pelo menos uma forma de pagamento")
 
    # Construir os itens com preços vindos da BASE DE DADOS (nunca do cliente).
    # O browser só decide o medicamento e a quantidade; preço, subtotal e nome
    # são sempre recalculados no servidor para não poderem ser falsificados.
    itens = []
    for item in dados.itens:
        if item.quantidade <= 0:
            raise HTTPException(status_code=400, detail="A quantidade tem de ser positiva")
        med = obter_medicamento_por_id(item.medicamento_id)
        if not med:
            raise HTTPException(status_code=404, detail=f"Medicamento '{item.medicamento_nome}' não encontrado")
        if med["estoque"] < item.quantidade:
            raise HTTPException(status_code=400, detail=f"Stock insuficiente para '{med['nome']}' (disponível: {med['estoque']})")
        preco = med["preco"]
        subtotal = round(preco * item.quantidade, 2)
        itens.append({
            "medicamento_id": med["id"],
            "medicamento_nome": med["nome"],
            "quantidade": item.quantidade,
            "preco_unitario": preco,
            "subtotal": subtotal,
            "receita_numero": item.receita_numero,
            "receita_medico": item.receita_medico,
        })
 
    total_itens = round(sum(i["subtotal"] for i in itens), 2)

    # Resgate de pontos de fidelidade -- desconta do total antes de validar
    # o pagamento.
    desconto_pontos = 0.0
    pontos_resgatados = dados.pontos_resgatados or 0
    if pontos_resgatados < 0:
        raise HTTPException(status_code=400, detail="Numero de pontos invalido")
    if pontos_resgatados > 0:
        if not dados.cliente_id:
            raise HTTPException(status_code=400, detail="E preciso associar um cliente para resgatar pontos")
        saldo_atual = obter_saldo(dados.cliente_id)
        if pontos_resgatados > saldo_atual:
            raise HTTPException(
                status_code=400,
                detail=f"Saldo de pontos insuficiente (tem {saldo_atual}, tentou usar {pontos_resgatados})"
            )
        desconto_pontos = calcular_desconto(pontos_resgatados)

    total_a_pagar = round(max(0, total_itens - desconto_pontos), 2)

    # Verificar que a soma dos pagamentos corresponde ao total calculado no servidor
    METODOS_VALIDOS = {"cartao24", "visa"}
    for p in dados.pagamentos:
        if p.metodo not in METODOS_VALIDOS:
            raise HTTPException(status_code=400, detail=f"Forma de pagamento invalida: '{p.metodo}'")
        if p.valor <= 0:
            raise HTTPException(status_code=400, detail="O valor de cada pagamento tem de ser positivo")

    total_recebido = round(sum(p.valor for p in dados.pagamentos), 2)
    total_nao_dinheiro = round(sum(p.valor for p in dados.pagamentos if p.metodo != "dinheiro"), 2)

    # So o dinheiro pode exceder o total (gera troco). Cartao/transferencia nao.
    if total_nao_dinheiro > total_a_pagar + 0.01:
        raise HTTPException(
            status_code=400,
            detail=f"O valor pago ({total_nao_dinheiro} CVE) excede o total da venda ({total_a_pagar} CVE)"
        )
    if total_recebido < total_a_pagar - 0.01:
        falta = round(total_a_pagar - total_recebido, 2)
        raise HTTPException(
            status_code=400,
            detail=f"Falta pagar {falta} CVE (recebido {total_recebido} de {total_a_pagar} CVE)"
        )

    troco = round(total_recebido - total_a_pagar, 2)
 
    # Pagamentos a registar: somam exatamente o total da venda (o troco é
    # descontado do dinheiro), para os relatórios não contarem o troco.
    restante_troco = troco
    pagamentos = []
    for p in dados.pagamentos:
        valor = p.valor
        if p.metodo == "dinheiro" and restante_troco > 0:
            reduz = min(valor, restante_troco)
            valor = round(valor - reduz, 2)
            restante_troco = round(restante_troco - reduz, 2)
        if valor > 0:
            pagamentos.append({"metodo": p.metodo, "valor": valor})
 
    try:
        venda_id = criar_venda(
            dados.cliente, itens, user["email"], dados.cliente_id,
            pagamentos, valor_recebido=total_recebido, troco=troco,
            pontos_resgatados=pontos_resgatados
        )
    except ValueError as e:
        # Stock esgotou entre a verificação e a gravação (corrida concorrente)
        raise HTTPException(status_code=400, detail=str(e))
    registar_log(user["email"], "criar", "venda", venda_id, f"Registou venda para '{dados.cliente}'")
    return {"mensagem": "Venda registada com sucesso", "venda_id": venda_id, "troco": troco}

@router.post('/vendas/{id}/anular')
def anular_v(id: int, dados: AnularVendaIn, user=Depends(apenas_admin)):
    venda = obter_venda(id)
    if not venda:
        raise HTTPException(status_code=404, detail="Venda não encontrada")
    try:
        anular_venda(id, user["email"], dados.motivo)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    registar_log(
        user["email"], "anular", "venda", id,
        f"Anulou a venda #{id} de '{venda['cliente']}'"
        + (f" — motivo: {dados.motivo}" if dados.motivo else "")
    )
    return {"mensagem": "Venda anulada e stock reposto com sucesso"}

@router.post('/vendas/{id}/devolucao')
def devolver_item(id: int, dados: DevolucaoIn, user=Depends(apenas_staff)):
    venda = obter_venda(id)
    if not venda:
        raise HTTPException(status_code=404, detail="Venda não encontrada")
    try:
        res = criar_devolucao(id, dados.medicamento_id, dados.quantidade, user["email"], dados.motivo)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    registar_log(
        user["email"], "devolucao", "venda", id,
        f"Devolveu {res['quantidade']}× {res['medicamento_nome']} da venda #{id} ({res['valor']} CVE)"
        + (f" — motivo: {dados.motivo}" if dados.motivo else "")
    )
    return {"mensagem": "Devolução registada e stock reposto", **res}
