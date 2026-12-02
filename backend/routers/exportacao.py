"""Rotas de exportacao da Farmácia CV."""
from fastapi import APIRouter
from fastapi import Depends, HTTPException, Response, UploadFile, File
from ..dependencies import apenas_admin, apenas_staff
from ..models.cliente_model import listar_clientes
from ..models.fornecedor_model import listar_fornecedores
from ..models.medicamento_model import listar_medicamentos
from ..models.pedido_model import listar_pedidos
from ..models.venda_model import listar_vendas
import csv as _csv
import io as _io

router = APIRouter()

def _csv_resposta(nome_ficheiro: str, cabecalhos: list, linhas: list):
    """Gera uma resposta CSV descarregavel. Usa separador ';' e BOM UTF-8
    para o Excel (em portugues) abrir com colunas e acentos corretos."""

    buf = _io.StringIO()
    escritor = _csv.writer(buf, delimiter=";")
    escritor.writerow(cabecalhos)
    for linha in linhas:
        escritor.writerow(["" if c is None else c for c in linha])
    conteudo = "\ufeff" + buf.getvalue()
    return Response(
        content=conteudo,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{nome_ficheiro}"'}
    )

@router.get('/exportar/medicamentos')
def exportar_medicamentos(user=Depends(apenas_staff)):
    linhas = [[m.get("id"), m.get("nome"), m.get("preco"), m.get("estoque"),
               m.get("validade"), m.get("categoria")] for m in listar_medicamentos()]
    return _csv_resposta("medicamentos.csv",
                         ["ID", "Nome", "Preco (CVE)", "Stock", "Validade", "Categoria"], linhas)

@router.get('/exportar/clientes')
def exportar_clientes(user=Depends(apenas_staff)):
    linhas = [[c.get("id"), c.get("nome"), c.get("telefone"), c.get("email"),
               c.get("endereco"), c.get("latitude"), c.get("longitude")] for c in listar_clientes()]
    return _csv_resposta("clientes.csv",
                         ["ID", "Nome", "Telefone", "Email", "Endereco", "Latitude", "Longitude"], linhas)

@router.get('/exportar/fornecedores')
def exportar_fornecedores(user=Depends(apenas_staff)):
    linhas = [[f.get("id"), f.get("nome"), f.get("nif"), f.get("telefone"), f.get("email"),
               f.get("endereco"), f.get("latitude"), f.get("longitude")] for f in listar_fornecedores()]
    return _csv_resposta("fornecedores.csv",
                         ["ID", "Nome", "NIF", "Telefone", "Email", "Endereco", "Latitude", "Longitude"], linhas)

@router.get('/exportar/vendas')
def exportar_vendas(user=Depends(apenas_admin)):
    linhas = [[v.get("id"), v.get("cliente"), v.get("total"),
               1 if v.get("anulada") else 0, v.get("criado_em"), v.get("criado_por")]
              for v in listar_vendas()]
    return _csv_resposta("vendas.csv",
                         ["ID", "Cliente", "Total (CVE)", "Anulada", "Data", "Registada por"], linhas)

@router.get('/exportar/pedidos')
def exportar_pedidos(user=Depends(apenas_staff)):
    linhas = [[p.get("id"), p.get("cliente_nome"), p.get("estado"), p.get("total"),
               p.get("morada_entrega"), p.get("criado_em")] for p in listar_pedidos()]
    return _csv_resposta("pedidos.csv",
                         ["ID", "Cliente", "Estado", "Total (CVE)", "Morada de entrega", "Data"], linhas)
 