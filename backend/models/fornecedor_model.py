from .db import get_connection


def inserir_fornecedor(nome, nif, telefone, email, endereco, latitude=None, longitude=None):
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO fornecedores (nome, nif, telefone, email, endereco, latitude, longitude) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (nome, nif, telefone, email, endereco, latitude, longitude),
        )
        conn.commit()
    finally:
        conn.close()


def listar_fornecedores():
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM fornecedores ORDER BY nome").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def obter_fornecedor_por_id(id):
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM fornecedores WHERE id = %s", (id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def atualizar_fornecedor(id, nome, nif, telefone, email, endereco, latitude=None, longitude=None):
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE fornecedores SET nome=%s, nif=%s, telefone=%s, email=%s, endereco=%s, "
            "latitude=%s, longitude=%s WHERE id=%s",
            (nome, nif, telefone, email, endereco, latitude, longitude, id),
        )
        conn.commit()
    finally:
        conn.close()


def deletar_fornecedor(id):
    conn = get_connection()
    try:
        conn.execute("DELETE FROM fornecedores WHERE id = %s", (id,))
        conn.commit()
    finally:
        conn.close()


def fornecedor_tem_lotes(id):
    conn = get_connection()
    try:
        count = conn.execute(
            "SELECT COUNT(*) FROM lotes WHERE fornecedor_id = %s", (id,)
        ).fetchone()[0]
        return count > 0
    finally:
        conn.close()
