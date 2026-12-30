from .db import get_connection


def inserir_medicamento(nome, preco, estoque, validade, categoria, preco_custo=None, fornecedor_id=None, requer_receita=False):
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO medicamentos (nome, preco, estoque, validade, categoria, preco_custo, fornecedor_id, requer_receita) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (nome, preco, estoque, validade, categoria, preco_custo, fornecedor_id, int(bool(requer_receita))),
        )
        conn.commit()
    finally:
        conn.close()


def listar_medicamentos():
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM medicamentos ORDER BY nome").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def obter_medicamento_por_id(id):
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM medicamentos WHERE id = %s", (id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def atualizar_medicamento(id, nome, preco, estoque, validade, categoria, preco_custo=None, fornecedor_id=None, requer_receita=False):
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE medicamentos SET nome=%s, preco=%s, estoque=%s, validade=%s, categoria=%s, "
            "preco_custo=%s, fornecedor_id=%s, requer_receita=%s WHERE id=%s",
            (nome, preco, estoque, validade, categoria, preco_custo, fornecedor_id, int(bool(requer_receita)), id),
        )
        conn.commit()
    finally:
        conn.close()


def deletar_medicamento(id):
    conn = get_connection()
    try:
        if conn.execute("SELECT 1 FROM receita_itens WHERE medicamento_id = %s", (id,)).fetchone():
            raise ValueError("Este medicamento consta em receitas e não pode ser apagado")
        conn.execute("DELETE FROM medicamentos WHERE id = %s", (id,))
        conn.commit()
    finally:
        conn.close()


def contar_stock_baixo(limite=10):
    conn = get_connection()
    try:
        return conn.execute(
            "SELECT COUNT(*) FROM medicamentos WHERE estoque < %s", (limite,)
        ).fetchone()[0]
    finally:
        conn.close()


def contar_vencimento_proximo(dias=30):
    conn = get_connection()
    try:
        return conn.execute(
            """SELECT COUNT(*) FROM medicamentos
               WHERE (CASE WHEN validade ~ '^\\d{4}-\\d{2}-\\d{2}$' THEN validade::date END)
                     BETWEEN CURRENT_DATE AND (CURRENT_DATE + (%s * INTERVAL '1 day'))""",
            (dias,),
        ).fetchone()[0]
    finally:
        conn.close()


def listar_vencimento_proximo(dias=30):
    conn = get_connection()
    try:
        rows = conn.execute(
            """SELECT * FROM medicamentos
               WHERE (CASE WHEN validade ~ '^\\d{4}-\\d{2}-\\d{2}$' THEN validade::date END)
                     BETWEEN CURRENT_DATE AND (CURRENT_DATE + (%s * INTERVAL '1 day'))
               ORDER BY validade ASC""",
            (dias,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def ultimos_medicamentos(n=5):
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM medicamentos ORDER BY id DESC LIMIT %s", (n,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def listar_stock_baixo(limite=10):
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM medicamentos WHERE estoque < %s ORDER BY estoque ASC",
            (limite,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def listar_expirados():
    conn = get_connection()
    try:
        rows = conn.execute(
            """SELECT * FROM medicamentos
               WHERE (CASE WHEN validade ~ '^\\d{4}-\\d{2}-\\d{2}$' THEN validade::date END) < CURRENT_DATE
               ORDER BY validade ASC"""
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
