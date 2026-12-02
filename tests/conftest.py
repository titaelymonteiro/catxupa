"""
Configuração partilhada dos testes (PostgreSQL).

Cada teste corre num schema PostgreSQL isolado (`farmacia_test_suite`),
recriado de raiz por cada teste — nunca tocamos nos dados de produção.
Se `TEST_DATABASE_URL` estiver definido no .env, será usado em
preferência a `DATABASE_URL`.
"""
import os
import sys

from dotenv import load_dotenv
import psycopg

# Torna o pacote "backend" importável quando o pytest corre a partir da raiz.
_RAIZ_PROJETO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _RAIZ_PROJETO not in sys.path:
    sys.path.insert(0, _RAIZ_PROJETO)

# Carrega backend/.env e .env da raiz (se existirem)
load_dotenv(os.path.join(_RAIZ_PROJETO, "backend", ".env"))
load_dotenv(os.path.join(_RAIZ_PROJETO, ".env"))
os.environ.setdefault("SECRET_KEY", "chave-de-teste-nao-usar-em-producao")

import pytest
from fastapi.testclient import TestClient

_TEST_SCHEMA = "farmacia_test_suite"


@pytest.fixture()
def client(monkeypatch):
    """Cliente de testes ligado a um schema PostgreSQL limpo por teste."""
    from backend.models import db as db_module

    # Credenciais determinísticas exclusivas da suíte de testes (não dependem do .env local)
    monkeypatch.setenv("ADMIN_NOME", "Administrador")
    monkeypatch.setenv("ADMIN_EMAIL", "admin@farmacia.cv")
    monkeypatch.setenv("ADMIN_PASSWORD", "admin123")

    test_url = os.getenv("TEST_DATABASE_URL") or db_module.get_database_url()
    monkeypatch.setenv("DATABASE_URL", test_url)
    monkeypatch.setattr(db_module, "DB_SCHEMA", _TEST_SCHEMA)

    # Garante um schema totalmente limpo antes do teste
    with psycopg.connect(test_url, autocommit=True) as admin_conn:
        admin_conn.execute(f"DROP SCHEMA IF EXISTS {_TEST_SCHEMA} CASCADE")
        admin_conn.execute(f"CREATE SCHEMA {_TEST_SCHEMA}")

    db_module.init_db()

    from backend.main import app
    from backend.auth.rate_limit import resetar_tudo
    resetar_tudo()

    with TestClient(app) as c:
        yield c

    # Limpa o schema temporário no fim do teste
    with psycopg.connect(test_url, autocommit=True) as admin_conn:
        admin_conn.execute(f"DROP SCHEMA IF EXISTS {_TEST_SCHEMA} CASCADE")


@pytest.fixture()
def admin_token(client):
    """Faz login com o admin semeado nos testes e devolve o token."""
    resp = client.post(
        "/login",
        json={"email": "admin@farmacia.cv", "password": "admin123"},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


@pytest.fixture()
def admin_headers(admin_token):
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture()
def funcionario_headers(client, admin_headers):
    """Cria uma conta com perfil 'funcionario' (via admin) e devolve os headers."""
    client.post(
        "/usuarios",
        json={
            "nome": "Funcionário Teste",
            "email": "funcionario@farmacia.cv",
            "password": "func1234",
            "perfil": "funcionario",
        },
        headers=admin_headers,
    )
    resp = client.post(
        "/login",
        json={"email": "funcionario@farmacia.cv", "password": "func1234"},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def cliente_headers(client):
    """Regista uma conta pública (perfil 'cliente') e devolve os headers."""
    resp = client.post(
        "/registar",
        json={
            "nome": "Cliente Teste",
            "email": "cliente@example.com",
            "password": "abcd",
        },
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def criar_medicamento(client, admin_headers, **overrides):
    """Atalho para criar um medicamento de teste e devolver o seu id."""
    dados = {
        "nome": "Medicamento de Teste",
        "preco": 150.0,
        "estoque": 20,
        "validade": "2027-01-01",
        "categoria": "Categoria Teste",
    }
    dados.update(overrides)
    resp = client.post("/medicamentos", json=dados, headers=admin_headers)
    assert resp.status_code == 201, resp.text
    listagem = client.get("/medicamentos", headers=admin_headers).json()
    candidatos = [m for m in listagem if m["nome"] == dados["nome"]]
    return max(candidatos, key=lambda m: m["id"])["id"]


def criar_venda(client, headers, med_id, medicamento_nome="Medicamento de Teste",
                 quantidade=1, preco_unitario=150.0, metodo="visa"):
    """Atalho para registar uma venda de teste e devolver o seu id."""
    subtotal = round(quantidade * preco_unitario, 2)
    resp = client.post(
        "/vendas",
        json={
            "itens": [
                {
                    "medicamento_id": med_id,
                    "medicamento_nome": medicamento_nome,
                    "quantidade": quantidade,
                    "preco_unitario": preco_unitario,
                    "subtotal": subtotal,
                }
            ],
            "pagamentos": [{"metodo": metodo, "valor": subtotal}],
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["venda_id"]
