from .db import get_connection, hash_password, verificar_password


def listar_usuarios():
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT id, nome, email, perfil, criado_em, cliente_id FROM usuarios ORDER BY id"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def obter_usuario_por_email(email: str):
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM usuarios WHERE email = %s", (email,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def obter_usuario_por_id(id: int):
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT id, nome, email, perfil, criado_em, cliente_id FROM usuarios WHERE id = %s",
            (id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def criar_usuario(nome: str, email: str, password: str, perfil: str = "cliente"):
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO usuarios (nome, email, password, perfil) VALUES (%s, %s, %s, %s)",
            (nome, email, hash_password(password), perfil),
        )
        conn.commit()
        return True
    except Exception:
        conn.rollback()
        return False  # email duplicado
    finally:
        conn.close()


def atualizar_usuario(id: int, nome: str, email: str, perfil: str):
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE usuarios SET nome=%s, email=%s, perfil=%s WHERE id=%s",
            (nome, email, perfil, id),
        )
        conn.commit()
        return True
    except Exception:
        conn.rollback()
        return False
    finally:
        conn.close()


def alterar_password(id: int, password_nova: str):
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE usuarios SET password=%s WHERE id=%s",
            (hash_password(password_nova), id),
        )
        conn.commit()
    finally:
        conn.close()


def vincular_cliente(usuario_id: int, cliente_id: int):
    """Liga uma conta de utilizador (perfil 'cliente') ao seu registo
    correspondente na tabela clientes, para poder ver o próprio histórico."""
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE usuarios SET cliente_id=%s WHERE id=%s",
            (cliente_id, usuario_id),
        )
        conn.commit()
    finally:
        conn.close()


def deletar_usuario(id: int):
    conn = get_connection()
    try:
        conn.execute("DELETE FROM usuarios WHERE id = %s", (id,))
        conn.commit()
    finally:
        conn.close()
