from .db import get_connection


def listar_clientes():
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM clientes ORDER BY nome").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def obter_cliente_por_id(id: int):
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM clientes WHERE id = %s", (id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def criar_cliente(nome: str, telefone: str, email: str, endereco: str,
                  latitude: float = None, longitude: float = None):
    conn = get_connection()
    try:
        cursor = conn.execute(
            "INSERT INTO clientes (nome, telefone, email, endereco, latitude, longitude) "
            "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
            (nome, telefone, email, endereco, latitude, longitude),
        )
        novo_id = cursor.fetchone()["id"]
        conn.commit()
        return novo_id
    finally:
        conn.close()


def atualizar_cliente(id: int, nome: str, telefone: str, email: str, endereco: str,
                      latitude: float = None, longitude: float = None):
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE clientes SET nome=%s, telefone=%s, email=%s, endereco=%s, latitude=%s, longitude=%s WHERE id=%s",
            (nome, telefone, email, endereco, latitude, longitude, id),
        )
        conn.commit()
    finally:
        conn.close()


def deletar_cliente(id: int):
    conn = get_connection()
    try:
        conn.execute("DELETE FROM clientes WHERE id = %s", (id,))
        conn.commit()
    finally:
        conn.close()


def contar_clientes():
    conn = get_connection()
    try:
        return conn.execute("SELECT COUNT(*) FROM clientes").fetchone()[0]
    finally:
        conn.close()


def historico_compras_cliente(cliente_id: int):
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM vendas WHERE cliente_id = %s ORDER BY id DESC", (cliente_id,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
