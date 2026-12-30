"""Rotas de vendas da Farmácia CV."""
import os
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import ValidationError

from ..dependencies import apenas_admin, apenas_staff
from ..models.log_model import registar_log
from ..models.medicamento_model import obter_medicamento_por_id
from ..models.pontos_model import calcular_desconto, obter_saldo
from ..models.venda_model import (
    anular_venda,
    atualizar_ficheiro_venda,
    criar_devolucao,
    criar_venda,
    listar_vendas,
    obter_ficheiro_venda,
    obter_venda,
    resumo_vendas,
)
from ..schemas.venda import AnularVendaIn, DevolucaoIn, VendaIn

router = APIRouter()

PASTA_UPLOADS_VENDAS = os.getenv("VENDAS_UPLOADS_DIR") or os.path.join(
    os.path.dirname(__file__), "..", "uploads", "vendas"
)
TAMANHO_MAX_FICHEIRO = 5 * 1024 * 1024
ASSINATURAS_FICHEIRO = {
    ".pdf": b"%PDF",
    ".png": b"\x89PNG",
    ".jpg": b"\xff\xd8\xff",
    ".jpeg": b"\xff\xd8\xff",
}


def _validar_e_ler_ficheiro(ficheiro: UploadFile) -> tuple[str, str, bytes]:
    """Valida extensão, assinatura mágica e tamanho máximo de um anexo de venda."""
    nome_seguro = os.path.basename((ficheiro.filename or "").strip())
    ext = os.path.splitext(nome_seguro)[1].lower()
    conteudo = ficheiro.file.read(TAMANHO_MAX_FICHEIRO + 1)
    if ext not in ASSINATURAS_FICHEIRO or not conteudo.startswith(ASSINATURAS_FICHEIRO[ext]):
        raise HTTPException(status_code=400, detail="O ficheiro tem de ser um PDF, PNG ou JPG válido")
    if len(conteudo) > TAMANHO_MAX_FICHEIRO:
        raise HTTPException(status_code=400, detail="Ficheiro demasiado grande (máximo 5 MB)")
    return nome_seguro or f"anexo{ext}", ext, conteudo


def _gravar_ficheiro_em_disco(conteudo: bytes, ext: str) -> str:
    """Guarda o conteúdo validado na pasta de anexos de vendas com nome único."""
    os.makedirs(PASTA_UPLOADS_VENDAS, exist_ok=True)
    caminho = os.path.join(PASTA_UPLOADS_VENDAS, uuid.uuid4().hex + ext)
    with open(caminho, "wb") as f:
        f.write(conteudo)
    return caminho


def _remover_ficheiro_silencioso(caminho: Optional[str]):
    if caminho and os.path.exists(caminho):
        try:
            os.remove(caminho)
        except OSError:
            pass


def _executar_criacao_venda(dados: VendaIn, user_email: str, ficheiro: Optional[UploadFile] = None):
    if not dados.itens:
        raise HTTPException(status_code=400, detail="A venda precisa de pelo menos um item")
    if not dados.pagamentos:
        raise HTTPException(status_code=400, detail="A venda precisa de pelo menos uma forma de pagamento")

    # Construir os itens com preços vindos da BASE DE DADOS (nunca do cliente).
    itens = []
    exige_anexo = False
    for item in dados.itens:
        if item.quantidade <= 0:
            raise HTTPException(status_code=400, detail="A quantidade tem de ser positiva")
        med = obter_medicamento_por_id(item.medicamento_id)
        if not med:
            raise HTTPException(status_code=404, detail=f"Medicamento '{item.medicamento_nome}' não encontrado")
        if med["estoque"] < item.quantidade:
            raise HTTPException(status_code=400, detail=f"Stock insuficiente para '{med['nome']}' (disponível: {med['estoque']})")
        if med.get("requer_receita") and not (item.receita_numero or "").strip():
            exige_anexo = True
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
            "receita_id": item.receita_id,
        })

    if exige_anexo and ficheiro is None:
        raise HTTPException(
            status_code=400,
            detail="Esta venda inclui medicamentos que exigem receita médica — anexe o ficheiro (PDF, PNG ou JPG).",
        )

    total_itens = round(sum(i["subtotal"] for i in itens), 2)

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

    METODOS_VALIDOS = {"cartao24", "visa"}
    for p in dados.pagamentos:
        if p.metodo not in METODOS_VALIDOS:
            raise HTTPException(status_code=400, detail=f"Forma de pagamento invalida: '{p.metodo}'")
        if p.valor <= 0:
            raise HTTPException(status_code=400, detail="O valor de cada pagamento tem de ser positivo")

    total_recebido = round(sum(p.valor for p in dados.pagamentos), 2)
    total_nao_dinheiro = round(sum(p.valor for p in dados.pagamentos if p.metodo != "dinheiro"), 2)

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

    nome_ficheiro = None
    caminho_ficheiro = None
    if ficheiro is not None:
        nome_ficheiro, ext, conteudo = _validar_e_ler_ficheiro(ficheiro)
        caminho_ficheiro = _gravar_ficheiro_em_disco(conteudo, ext)

    try:
        venda_id = criar_venda(
            dados.cliente, itens, user_email, dados.cliente_id,
            pagamentos, valor_recebido=total_recebido, troco=troco,
            pontos_resgatados=pontos_resgatados,
            receita_ficheiro_nome=nome_ficheiro,
            receita_ficheiro_caminho=caminho_ficheiro,
        )
    except ValueError as e:
        _remover_ficheiro_silencioso(caminho_ficheiro)
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        _remover_ficheiro_silencioso(caminho_ficheiro)
        raise

    registar_log(user_email, "criar", "venda", venda_id, f"Registou venda para '{dados.cliente}'")
    return {
        "mensagem": "Venda registada com sucesso",
        "venda_id": venda_id,
        "troco": troco,
        "receita_ficheiro_nome": nome_ficheiro,
    }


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


@router.get('/vendas/{id}/ficheiro')
def ver_ficheiro_v(id: int, user=Depends(apenas_staff)):
    """Descarrega/abre o ficheiro anexado à venda."""
    reg = obter_ficheiro_venda(id)
    if not reg or not reg.get("receita_ficheiro_caminho") or not os.path.exists(reg["receita_ficheiro_caminho"]):
        raise HTTPException(status_code=404, detail="Ficheiro não encontrado para esta venda")
    return FileResponse(reg["receita_ficheiro_caminho"], filename=reg.get("receita_ficheiro_nome") or "anexo")


@router.post('/vendas', status_code=201)
def criar_v(dados: VendaIn, user=Depends(apenas_staff)):
    return _executar_criacao_venda(dados, user["email"])


@router.post('/vendas/com-ficheiro', status_code=201)
def criar_v_com_ficheiro(
    dados: str = Form(...),
    ficheiro: UploadFile = File(...),
    user=Depends(apenas_staff),
):
    """Regista uma venda com ficheiro anexado (PDF, PNG ou JPG) numa operação atómica."""
    try:
        venda_dados = VendaIn.model_validate_json(dados)
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=e.errors())
    return _executar_criacao_venda(venda_dados, user["email"], ficheiro=ficheiro)


@router.post('/vendas/{id}/ficheiro')
def anexar_ficheiro_v(id: int, ficheiro: UploadFile = File(...), user=Depends(apenas_staff)):
    """Anexa ou substitui o ficheiro de receita/documento numa venda já existente."""
    if not obter_venda(id):
        raise HTTPException(status_code=404, detail="Venda não encontrada")
    nome_ficheiro, ext, conteudo = _validar_e_ler_ficheiro(ficheiro)
    novo_caminho = _gravar_ficheiro_em_disco(conteudo, ext)
    try:
        caminho_antigo, ok = atualizar_ficheiro_venda(id, nome_ficheiro, novo_caminho)
        if not ok:
            _remover_ficheiro_silencioso(novo_caminho)
            raise HTTPException(status_code=404, detail="Venda não encontrada")
    except Exception:
        _remover_ficheiro_silencioso(novo_caminho)
        raise

    if caminho_antigo and caminho_antigo != novo_caminho:
        _remover_ficheiro_silencioso(caminho_antigo)

    registar_log(user["email"], "anexar_ficheiro", "venda", id, f"Anexou '{nome_ficheiro}' à venda #{id}")
    return {"mensagem": "Ficheiro anexado com sucesso", "receita_ficheiro_nome": nome_ficheiro}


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
