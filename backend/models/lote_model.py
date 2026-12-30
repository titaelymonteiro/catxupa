from .db import get_connection


def criar_lote(medicamento_id, fornecedor_id, numero_lote, quantidade, validade, preco_custo, criado_por):
    """Regista um lote recebido e aumenta o stock do medicamento correspondente
    (receber um lote é, na prática, uma entrada de stock)."""
    conn = get_connection()
    try:
        medicamento = conn.execute(
            "SELECT id FROM medicamentos WHERE id = %s", (medicamento_id,)
        ).fetchone()
        if not medicamento:
            raise ValueError("Medicamento não encontrado")

        if fornecedor_id is not None:
            fornecedor = conn.execute(
                "SELECT id FROM fornecedores WHERE id = %s", (fornecedor_id,)
            ).fetchone()
            if not fornecedor:
                raise ValueError("Fornecedor não encontrado")

        cursor = conn.execute(
            """INSERT INTO lotes (medicamento_id, fornecedor_id, numero_lote, quantidade, validade, preco_custo, criado_por)
               VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id""",
            (medicamento_id, fornecedor_id, numero_lote, quantidade, validade, preco_custo, criado_por),
        )
        lote_id = cursor.fetchone()["id"]

        conn.execute(
            "UPDATE medicamentos SET estoque = estoque + %s WHERE id = %s",
            (quantidade, medicamento_id),
        )

        conn.commit()
        return lote_id
    finally:
        conn.close()


def listar_lotes():
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT lotes.*, medicamentos.nome AS medicamento_nome, fornecedores.nome AS fornecedor_nome
            FROM lotes
            JOIN medicamentos ON medicamentos.id = lotes.medicamento_id
            LEFT JOIN fornecedores ON fornecedores.id = lotes.fornecedor_id
            ORDER BY lotes.validade ASC
        """).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def listar_lotes_por_medicamento(medicamento_id):
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT lotes.*, fornecedores.nome AS fornecedor_nome
            FROM lotes
            LEFT JOIN fornecedores ON fornecedores.id = lotes.fornecedor_id
            WHERE medicamento_id = %s
            ORDER BY lotes.validade ASC
            """,
            (medicamento_id,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def obter_lote_por_id(id):
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM lotes WHERE id = %s", (id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def deletar_lote(id):
    """Remove o lote e desconta a quantidade correspondente do stock
    (nunca deixa o stock ficar negativo)."""
    conn = get_connection()
    try:
        lote = conn.execute("SELECT * FROM lotes WHERE id = %s", (id,)).fetchone()
        if not lote:
            raise ValueError("Lote não encontrado")

        conn.execute(
            "UPDATE medicamentos SET estoque = GREATEST(0, estoque - %s) WHERE id = %s",
            (lote["quantidade"], lote["medicamento_id"]),
        )
        conn.execute("DELETE FROM lotes WHERE id = %s", (id,))
        conn.commit()
    finally:
        conn.close()
