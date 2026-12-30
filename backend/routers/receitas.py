"""Rotas de receitas médicas."""
import json
import os
import uuid
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from ..dependencies import apenas_admin, apenas_staff
from ..models import receita_model as modelo
from ..models.log_model import registar_log

router = APIRouter()

PASTA = os.getenv("RECEITAS_DIR") or os.path.join(os.path.dirname(__file__), "..", "uploads", "receitas")
TAMANHO_MAX = 5 * 1024 * 1024
ASSINATURAS = {".pdf": b"%PDF", ".png": b"\x89PNG", ".jpg": b"\xff\xd8\xff", ".jpeg": b"\xff\xd8\xff"}


class RejeitarIn(BaseModel):
    motivo: str


@router.post("/receitas", status_code=201)
def carregar(numero: str = Form(...), paciente_nome: str = Form(...), medico_nome: str = Form(...),
             data_emissao: date = Form(...), data_validade: Optional[date] = Form(None),
             itens: str = Form(...), ficheiro: UploadFile = File(...), user=Depends(apenas_staff)):
    numero, paciente, medico = numero.strip(), paciente_nome.strip(), medico_nome.strip()
    if not (numero and paciente and medico):
        raise HTTPException(400, "Número, paciente e médico são obrigatórios")
    try:
        prescritos = {}
        for i in json.loads(itens):
            med_id, qtd = int(i["medicamento_id"]), int(i["quantidade"])
            if qtd <= 0:
                raise ValueError
            prescritos[med_id] = prescritos.get(med_id, 0) + qtd
        if not prescritos:
            raise ValueError
    except (ValueError, KeyError, TypeError):
        raise HTTPException(400, "Indique os medicamentos da receita e quantidades positivas")

    ext = os.path.splitext(ficheiro.filename or "")[1].lower()
    conteudo = ficheiro.file.read(TAMANHO_MAX + 1)
    if ext not in ASSINATURAS or not conteudo.startswith(ASSINATURAS[ext]):
        raise HTTPException(400, "A receita tem de ser um PDF, PNG ou JPG válido")
    if len(conteudo) > TAMANHO_MAX:
        raise HTTPException(400, "Ficheiro demasiado grande (máximo 5 MB)")

    caminho = os.path.join(PASTA, uuid.uuid4().hex + ext)
    try:
        validade = modelo.calcular_validade(data_emissao, data_validade)
        os.makedirs(PASTA, exist_ok=True)
        with open(caminho, "wb") as f:
            f.write(conteudo)
        receita_id = modelo.criar_receita(numero, paciente, medico, data_emissao, validade, prescritos,
                                          ficheiro.filename, caminho, user["email"])
    except ValueError as e:
        if os.path.exists(caminho):
            os.remove(caminho)
        raise HTTPException(400, str(e))
    registar_log(user["email"], "criar", "receita", receita_id, f"Registou a receita {numero}")
    return {"id": receita_id, "estado": "pendente"}


@router.get("/receitas")
def listar(estado: Optional[str] = None, user=Depends(apenas_staff)):
    return modelo.listar_receitas(estado)


@router.get("/receitas/{id}/ficheiro")
def ver_ficheiro(id: int, user=Depends(apenas_staff)):
    r = modelo.obter_receita(id)
    if not r or not os.path.exists(r["ficheiro_caminho"]):
        raise HTTPException(404, "Ficheiro não encontrado")
    return FileResponse(r["ficheiro_caminho"], filename=r["ficheiro_nome"])


def _decidir(id, estado, user, motivo=None):
    try:
        modelo.decidir_receita(id, estado, user["email"], motivo)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))
    registar_log(user["email"], estado, "receita", id, f"Receita #{id} {estado}")
    return {"estado": estado}


@router.post("/receitas/{id}/aprovar")
def aprovar(id: int, user=Depends(apenas_admin)):
    return _decidir(id, "aprovada", user)


@router.post("/receitas/{id}/rejeitar")
def rejeitar(id: int, dados: RejeitarIn, user=Depends(apenas_admin)):
    if not dados.motivo.strip():
        raise HTTPException(400, "Indique o motivo da rejeição")
    return _decidir(id, "rejeitada", user, dados.motivo.strip())