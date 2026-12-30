"""Script utilitário para migrar dados existentes do SQLite (farmacia.db) para PostgreSQL.

Executar a partir da raiz do projeto:
    python -m backend.migrar_sqlite_para_postgres
"""
import os
import sqlite3
import sys

from psycopg import sql

from .models.db import get_connection, init_db
from .routers.backup import TABELAS_ORDEM

SQLITE_PADRAO = os.path.join(os.path.dirname(__file__), "models", "farmacia.db")


def migrar(caminho_sqlite: str = SQLITE_PADRAO):
    if not os.path.exists(caminho_sqlite):
        print(f"Ficheiro SQLite não encontrado em: {caminho_sqlite}")
        print("Se é uma instalação nova em PostgreSQL, basta arrancar a API (init_db cria tudo).")
        return

    # Garante que todas as tabelas PostgreSQL existem
    init_db()

    sq_conn = sqlite3.connect(caminho_sqlite)
    sq_conn.row_factory = sqlite3.Row

    pg_conn = get_connection()
    try:
        sq_cur = sq_conn.cursor()
        pg_cur = pg_conn.cursor()

        # Verifica quais tabelas existem no SQLite
        tabelas_sq = {
            r[0]
            for r in sq_cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }

        if "usuarios" not in tabelas_sq or "medicamentos" not in tabelas_sq:
            raise RuntimeError("O ficheiro SQLite não tem as tabelas esperadas da Farmácia CV.")

        # Limpa os dados de seed iniciais no PostgreSQL para preservar os IDs exatos do SQLite
        identificadores = [sql.Identifier(t) for t in reversed(TABELAS_ORDEM)]
        pg_cur.execute(
            sql.SQL("TRUNCATE TABLE {} RESTART IDENTITY CASCADE").format(
                sql.SQL(", ").join(identificadores)
            )
        )

        total_registos = 0
        for tabela in TABELAS_ORDEM:
            if tabela not in tabelas_sq:
                continue

            rows = sq_cur.execute(f"SELECT * FROM {tabela}").fetchall()
            if not rows:
                continue

            cols_pg = {
                r["column_name"]
                for r in pg_cur.execute(
                    """SELECT column_name FROM information_schema.columns
                       WHERE table_schema = current_schema() AND table_name = %s""",
                    (tabela,),
                ).fetchall()
            }
            colunas = [c for c in rows[0].keys() if c in cols_pg]
            if not colunas:
                continue

            stmt = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
                sql.Identifier(tabela),
                sql.SQL(", ").join(sql.Identifier(c) for c in colunas),
                sql.SQL(", ").join(sql.Placeholder() for _ in colunas),
            )
            valores = [tuple(r[c] for c in colunas) for r in rows]
            pg_cur.executemany(stmt, valores)

            if "id" in colunas:
                pg_cur.execute(
                    sql.SQL(
                        "SELECT setval(pg_get_serial_sequence(%s, 'id'), "
                        "COALESCE((SELECT MAX(id) FROM {}), 1), "
                        "(SELECT COUNT(*) > 0 FROM {}))"
                    ).format(sql.Identifier(tabela), sql.Identifier(tabela)),
                    (tabela,),
                )

            total_registos += len(rows)
            print(f"  - {tabela}: {len(rows)} registo(s) migrado(s)")

        pg_conn.commit()
        print(f"\nMigração concluída com sucesso ({total_registos} registos no total).")
    except Exception as exc:
        pg_conn.rollback()
        print(f"Erro durante a migração: {exc}")
        raise
    finally:
        sq_conn.close()
        pg_conn.close()

    # Garante admin/migrações caso faltem
    init_db()


if __name__ == "__main__":
    caminho = sys.argv[1] if len(sys.argv) > 1 else SQLITE_PADRAO
    migrar(caminho)
