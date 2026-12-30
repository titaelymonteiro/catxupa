"""Rotas de backup e restauro da Farmácia CV (PostgreSQL — formato JSON lógico)."""
import datetime as _dt
import json as _json

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from psycopg import sql as _sql

from ..dependencies import apenas_admin
from ..models.db import get_connection, init_db
from ..models.log_model import registar_log

router = APIRouter()

# Ordem respeitando dependências de chaves estrangeiras (pais antes dos filhos).
TABELAS_ORDEM = [
    "clientes",
    "fornecedores",
    "medicamentos",
    "usuarios",
    "lotes",
    "receitas_medicas",
    "receita_itens",
    "vendas",
    "venda_itens",
    "venda_pagamentos",
    "devolucoes",
    "pedidos",
    "pedido_itens",
    "pontos_historico",
    "notificacoes",
    "logs",
]


@router.get("/backup")
def backup_bd(user=Depends(apenas_admin)):
    """Descarrega uma cópia lógica consistente de todas as tabelas em JSON."""
    conn = get_connection()
    try:
        tabelas = {}
        for tabela in TABELAS_ORDEM:
            rows = conn.execute(
                _sql.SQL("SELECT * FROM {} ORDER BY id").format(_sql.Identifier(tabela))
            ).fetchall()
            tabelas[tabela] = [dict(r) for r in rows]
    finally:
        conn.close()

    pacote = {
        "sistema": "Farmácia CV",
        "motor": "postgresql",
        "versao": 1,
        "gerado_em": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "tabelas": tabelas,
    }
    conteudo = _json.dumps(pacote, ensure_ascii=False, indent=2, default=str).encode("utf-8")
    nome = f"farmacia_backup_{_dt.datetime.now():%Y%m%d_%H%M}.json"
    registar_log(user["email"], "backup", "sistema", "-", "Descarregou um backup da base de dados")
    return Response(
        content=conteudo,
        media_type="application/json; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{nome}"'},
    )


@router.post("/restaurar")
async def restaurar_bd(ficheiro: UploadFile = File(...), user=Depends(apenas_admin)):
    """Substitui os dados da base de dados PostgreSQL a partir de um backup JSON. DESTRUTIVO."""
    dados_raw = await ficheiro.read()
    try:
        pacote = _json.loads(dados_raw.decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=400, detail="O ficheiro não é um backup JSON válido.")

    if (
        not isinstance(pacote, dict)
        or not isinstance(pacote.get("tabelas"), dict)
        or "usuarios" not in pacote["tabelas"]
        or "medicamentos" not in pacote["tabelas"]
    ):
        raise HTTPException(
            status_code=400,
            detail="Este ficheiro não parece ser um backup da Farmácia CV (faltam tabelas obrigatórias).",
        )

    tabelas = pacote["tabelas"]
    conn = get_connection()
    try:
        cursor = conn.cursor()

        # Limpa todas as tabelas em cascata e reinicia as sequências num único passo atómico
        identificadores = [_sql.Identifier(t) for t in reversed(TABELAS_ORDEM)]
        cursor.execute(
            _sql.SQL("TRUNCATE TABLE {} RESTART IDENTITY CASCADE").format(
                _sql.SQL(", ").join(identificadores)
            )
        )

        for tabela in TABELAS_ORDEM:
            registos = tabelas.get(tabela) or []
            if not registos:
                continue

            cols_bd = {
                r["column_name"]
                for r in cursor.execute(
                    """SELECT column_name FROM information_schema.columns
                       WHERE table_schema = current_schema() AND table_name = %s""",
                    (tabela,),
                ).fetchall()
            }
            colunas = [c for c in registos[0].keys() if c in cols_bd]
            if not colunas:
                continue

            stmt = _sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
                _sql.Identifier(tabela),
                _sql.SQL(", ").join(_sql.Identifier(c) for c in colunas),
                _sql.SQL(", ").join(_sql.Placeholder() for _ in colunas),
            )
            valores = [tuple(reg.get(c) for c in colunas) for reg in registos]
            cursor.executemany(stmt, valores)

            if "id" in colunas:
                cursor.execute(
                    _sql.SQL(
                        "SELECT setval(pg_get_serial_sequence(%s, 'id'), "
                        "COALESCE((SELECT MAX(id) FROM {}), 1), "
                        "(SELECT COUNT(*) > 0 FROM {}))"
                    ).format(_sql.Identifier(tabela), _sql.Identifier(tabela)),
                    (tabela,),
                )

        conn.commit()
    except HTTPException:
        conn.rollback()
        raise
    except Exception as exc:
        conn.rollback()
        raise HTTPException(status_code=400, detail=f"Falha ao restaurar backup: {exc}")
    finally:
        conn.close()

    init_db()
    registar_log(user["email"], "restaurar", "sistema", "-", "Restaurou a base de dados a partir de um backup")
    return {"mensagem": "Base de dados restaurada com sucesso."}
