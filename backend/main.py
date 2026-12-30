"""Ponto de entrada da API Farmácia CV.

Executar a partir da raiz do repositório com:
    python -m uvicorn backend.main:app --reload
"""

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .models.db import init_db
from .routers import (
    alertas, auth, backup, clientes, dashboard, exportacao, fornecedores,
    logs, lotes, medicamentos, notificacoes, pedidos, portal, receitas, relatorios,
    usuarios, vendas,
)

# Mantém a inicialização da base de dados no arranque da aplicação.
init_db()

app = FastAPI(title="Farmácia CV API", version="2.0.0")

# Autenticação via Bearer Token: não são necessários cookies/credentials.
_origins = [origem.strip() for origem in os.getenv("CORS_ORIGINS", "*").split(",") if origem.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# A ordem é intencional: rotas estáticas e específicas antes das dinâmicas.
for modulo_router in (
    auth, portal, pedidos, notificacoes, alertas, exportacao, backup,
    dashboard, medicamentos, fornecedores, lotes, usuarios, vendas,
    clientes, relatorios, logs, receitas,
):
    app.include_router(modulo_router.router)