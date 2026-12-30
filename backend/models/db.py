import hashlib
import hmac
import logging
import os
import secrets

import psycopg
from dotenv import load_dotenv

# Carrega variáveis de backend/.env e da raiz (.env), caso exista, antes de qualquer acesso à BD.
_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_ROOT_DIR = os.path.abspath(os.path.join(_BACKEND_DIR, ".."))
load_dotenv(os.path.join(_BACKEND_DIR, ".env"))
load_dotenv(os.path.join(_ROOT_DIR, ".env"))

logger = logging.getLogger(__name__)

# Opcional: usado pelos testes automáticos para isolar cada execução num schema próprio.
DB_SCHEMA = None

# Parâmetros do PBKDF2 (stdlib, sem dependências externas).
_PBKDF2_ITERATIONS = 200_000
_PBKDF2_ALGO = "pbkdf2_sha256"


class PgRow(dict):
    """Linha compatível com dict(r), r['coluna'] e r[0] (tal como sqlite3.Row)."""

    def __init__(self, cols, values):
        super().__init__(zip(cols, values))
        self._values = tuple(values)

    def __getitem__(self, key):
        if isinstance(key, int):
            return self._values[key]
        return super().__getitem__(key)


def _pg_row_factory(cursor):
    if cursor.description is None:
        return lambda values: ()
    cols = [desc.name for desc in cursor.description]

    def make_row(values):
        return PgRow(cols, values)

    return make_row


def get_database_url() -> str:
    """Obtém a string de ligação ao PostgreSQL exclusivamente a partir de variáveis de ambiente."""
    url = os.getenv("DATABASE_URL")
    if url:
        return url

    host = os.getenv("DB_HOST")
    port = os.getenv("DB_PORT", "5432")
    name = os.getenv("DB_NAME")
    user = os.getenv("DB_USER")
    password = os.getenv("DB_PASSWORD")

    if host and name and user and password is not None:
        return f"postgresql://{user}:{password}@{host}:{port}/{name}"

    raise RuntimeError(
        "DATABASE_URL não definida. Configura DATABASE_URL (ou DB_HOST/DB_NAME/DB_USER/DB_PASSWORD) "
        "no ficheiro backend/.env."
    )


def get_connection():
    """Abre uma nova ligação PostgreSQL configurada com PgRow."""
    url = get_database_url()
    kwargs = {"row_factory": _pg_row_factory}
    if DB_SCHEMA:
        kwargs["options"] = f"-c search_path={DB_SCHEMA}"
    return psycopg.connect(url, **kwargs)


def hash_password(password: str) -> str:
    """Gera um hash com salt usando PBKDF2-SHA256.
    Formato guardado: pbkdf2_sha256$<iteracoes>$<salt_hex>$<hash_hex>
    """
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, _PBKDF2_ITERATIONS)
    return f"{_PBKDF2_ALGO}${_PBKDF2_ITERATIONS}${salt.hex()}${dk.hex()}"


def verificar_password(password: str, hashed: str) -> bool:
    """Verifica a password. Retrocompatível com hashes SHA-256 antigos
    (sem salt) para que os utilizadores existentes continuem a entrar."""
    if not hashed:
        return False
    if hashed.startswith(_PBKDF2_ALGO + "$"):
        try:
            _algo, iteracoes, salt_hex, hash_hex = hashed.split("$")
            dk = hashlib.pbkdf2_hmac(
                "sha256", password.encode(), bytes.fromhex(salt_hex), int(iteracoes)
            )
            return hmac.compare_digest(dk.hex(), hash_hex)
        except Exception:
            return False
    # Legado: SHA-256 simples (hex de 64 chars)
    legacy = hashlib.sha256(password.encode()).hexdigest()
    return hmac.compare_digest(legacy, hashed)


def is_hash_legado(hashed: str) -> bool:
    """True se o hash ainda está no formato antigo (SHA-256 sem salt)."""
    return bool(hashed) and not hashed.startswith(_PBKDF2_ALGO + "$")


def init_db():
    conn = get_connection()
    try:
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS medicamentos (
                id             SERIAL PRIMARY KEY,
                nome           TEXT NOT NULL,
                preco          DOUBLE PRECISION NOT NULL,
                estoque        INTEGER NOT NULL,
                validade       TEXT,
                categoria      TEXT,
                preco_custo    DOUBLE PRECISION,
                fornecedor_id  INTEGER,
                requer_receita INTEGER NOT NULL DEFAULT 0
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS usuarios (
                id         SERIAL PRIMARY KEY,
                nome       TEXT NOT NULL DEFAULT 'Sem nome',
                email      TEXT NOT NULL UNIQUE,
                password   TEXT NOT NULL,
                perfil     TEXT NOT NULL DEFAULT 'funcionario',
                criado_em  TIMESTAMP DEFAULT (CURRENT_TIMESTAMP AT TIME ZONE 'UTC'),
                cliente_id INTEGER
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS clientes (
                id                SERIAL PRIMARY KEY,
                nome              TEXT NOT NULL,
                telefone          TEXT,
                email             TEXT,
                endereco          TEXT,
                latitude          DOUBLE PRECISION,
                longitude         DOUBLE PRECISION,
                pontos_fidelidade INTEGER NOT NULL DEFAULT 0,
                criado_em         TIMESTAMP DEFAULT (CURRENT_TIMESTAMP AT TIME ZONE 'UTC')
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS vendas (
                id                SERIAL PRIMARY KEY,
                cliente           TEXT NOT NULL DEFAULT 'Cliente Geral',
                cliente_id        INTEGER REFERENCES clientes(id),
                total             DOUBLE PRECISION NOT NULL,
                valor_recebido    DOUBLE PRECISION,
                troco             DOUBLE PRECISION NOT NULL DEFAULT 0,
                anulada           INTEGER NOT NULL DEFAULT 0,
                anulada_em        TIMESTAMP,
                anulada_por       TEXT,
                motivo_anulacao   TEXT,
                pontos_ganhos     INTEGER NOT NULL DEFAULT 0,
                pontos_resgatados INTEGER NOT NULL DEFAULT 0,
                desconto_pontos          DOUBLE PRECISION NOT NULL DEFAULT 0,
                receita_ficheiro_nome    TEXT,
                receita_ficheiro_caminho TEXT,
                criado_em                TIMESTAMP DEFAULT (CURRENT_TIMESTAMP AT TIME ZONE 'UTC'),
                criado_por               TEXT
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS venda_itens (
                id               SERIAL PRIMARY KEY,
                venda_id         INTEGER NOT NULL REFERENCES vendas(id),
                medicamento_id   INTEGER NOT NULL,
                medicamento_nome TEXT NOT NULL,
                quantidade       INTEGER NOT NULL,
                preco_unitario   DOUBLE PRECISION NOT NULL,
                subtotal         DOUBLE PRECISION NOT NULL,
                receita_numero   TEXT,
                receita_medico   TEXT
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS venda_pagamentos (
                id       SERIAL PRIMARY KEY,
                venda_id INTEGER NOT NULL REFERENCES vendas(id),
                metodo   TEXT NOT NULL,
                valor    DOUBLE PRECISION NOT NULL
            )
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS receitas_medicas(
                id SERIAL PRIMARY KEY,
                numero TEXT NOT NULL,
                paciente_nome TEXT NOT NULL,
                 medico_nome TEXT NOT NULL,
                data_emissao DATE NOT NULL,
                data_validade DATE,
                ficheiro_nome TEXT NOT NULL,
                ficheiro_caminho TEXT NOT NULL,
                estado TEXT NOT NULL DEFAULT 'pendente'
                 CHECK (estado IN ('pendente', 'aprovada', 'rejeitada')),
                carregado_por TEXT NOT NULL,
                validado_por TEXT,
                motivo_rejeicao TEXT,
                criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                validado_em TIMESTAMP)

        
          """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS receita_itens (
                id             SERIAL PRIMARY KEY,
                receita_id     INTEGER NOT NULL REFERENCES receitas_medicas(id),
                medicamento_id INTEGER NOT NULL REFERENCES medicamentos(id),
                quantidade     INTEGER NOT NULL CHECK (quantidade > 0)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS devolucoes (
                id               SERIAL PRIMARY KEY,
                venda_id         INTEGER NOT NULL REFERENCES vendas(id),
                medicamento_id   INTEGER NOT NULL,
                medicamento_nome TEXT NOT NULL,
                quantidade       INTEGER NOT NULL,
                valor            DOUBLE PRECISION NOT NULL,
                motivo           TEXT,
                criado_por       TEXT,
                criado_em        TIMESTAMP DEFAULT (CURRENT_TIMESTAMP AT TIME ZONE 'UTC')
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS logs (
                id            SERIAL PRIMARY KEY,
                usuario_email TEXT NOT NULL,
                acao          TEXT NOT NULL,
                entidade      TEXT NOT NULL,
                entidade_id   TEXT,
                descricao     TEXT NOT NULL,
                criado_em     TIMESTAMP DEFAULT (CURRENT_TIMESTAMP AT TIME ZONE 'UTC')
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS fornecedores (
                id        SERIAL PRIMARY KEY,
                nome      TEXT NOT NULL,
                nif       TEXT,
                telefone  TEXT,
                email     TEXT,
                endereco  TEXT,
                latitude  DOUBLE PRECISION,
                longitude DOUBLE PRECISION,
                criado_em TIMESTAMP DEFAULT (CURRENT_TIMESTAMP AT TIME ZONE 'UTC')
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS lotes (
                id             SERIAL PRIMARY KEY,
                medicamento_id INTEGER NOT NULL REFERENCES medicamentos(id),
                fornecedor_id  INTEGER REFERENCES fornecedores(id),
                numero_lote    TEXT NOT NULL,
                quantidade     INTEGER NOT NULL,
                validade       TEXT NOT NULL,
                preco_custo    DOUBLE PRECISION,
                criado_em      TIMESTAMP DEFAULT (CURRENT_TIMESTAMP AT TIME ZONE 'UTC'),
                criado_por     TEXT
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS pedidos (
                id               SERIAL PRIMARY KEY,
                cliente_id       INTEGER NOT NULL REFERENCES clientes(id),
                estado           TEXT NOT NULL DEFAULT 'pendente',
                total            DOUBLE PRECISION NOT NULL DEFAULT 0,
                nota             TEXT,
                morada_entrega   TEXT,
                entrega_lat      DOUBLE PRECISION,
                entrega_lng      DOUBLE PRECISION,
                metodo_pagamento TEXT,
                pago             INTEGER NOT NULL DEFAULT 0,
                cartao_ultimos4  TEXT,
                criado_em        TIMESTAMP DEFAULT (CURRENT_TIMESTAMP AT TIME ZONE 'UTC'),
                atualizado_em    TIMESTAMP,
                atualizado_por   TEXT
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS pedido_itens (
                id               SERIAL PRIMARY KEY,
                pedido_id        INTEGER NOT NULL REFERENCES pedidos(id),
                medicamento_id   INTEGER NOT NULL REFERENCES medicamentos(id),
                medicamento_nome TEXT NOT NULL,
                quantidade       INTEGER NOT NULL,
                preco_unitario   DOUBLE PRECISION NOT NULL,
                subtotal         DOUBLE PRECISION NOT NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS notificacoes (
                id        SERIAL PRIMARY KEY,
                tipo      TEXT NOT NULL,
                mensagem  TEXT NOT NULL,
                link      TEXT,
                chave     TEXT,
                lida      INTEGER NOT NULL DEFAULT 0,
                criado_em TIMESTAMP DEFAULT (CURRENT_TIMESTAMP AT TIME ZONE 'UTC')
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS pontos_historico (
                id         SERIAL PRIMARY KEY,
                cliente_id INTEGER NOT NULL REFERENCES clientes(id),
                tipo       TEXT NOT NULL,
                pontos     INTEGER NOT NULL,
                motivo     TEXT,
                venda_id   INTEGER REFERENCES vendas(id),
                criado_em  TIMESTAMP DEFAULT (CURRENT_TIMESTAMP AT TIME ZONE 'UTC')
            )
        """)

        # Migração segura de colunas adicionadas ao longo da evolução do esquema
        for tabela, col, definition in [
            ("usuarios", "nome", "TEXT NOT NULL DEFAULT 'Sem nome'"),
            ("usuarios", "perfil", "TEXT NOT NULL DEFAULT 'funcionario'"),
            ("usuarios", "criado_em", "TIMESTAMP DEFAULT (CURRENT_TIMESTAMP AT TIME ZONE 'UTC')"),
            ("usuarios", "cliente_id", "INTEGER"),
            ("vendas", "cliente_id", "INTEGER"),
            ("vendas", "valor_recebido", "DOUBLE PRECISION"),
            ("vendas", "troco", "DOUBLE PRECISION NOT NULL DEFAULT 0"),
            ("vendas", "anulada", "INTEGER NOT NULL DEFAULT 0"),
            ("vendas", "anulada_em", "TIMESTAMP"),
            ("vendas", "anulada_por", "TEXT"),
            ("vendas", "motivo_anulacao", "TEXT"),
            ("vendas", "pontos_ganhos", "INTEGER NOT NULL DEFAULT 0"),
            ("vendas", "pontos_resgatados", "INTEGER NOT NULL DEFAULT 0"),
            ("vendas", "desconto_pontos", "DOUBLE PRECISION NOT NULL DEFAULT 0"),
            ("vendas", "receita_ficheiro_nome", "TEXT"),
            ("vendas", "receita_ficheiro_caminho", "TEXT"),
            ("medicamentos", "preco_custo", "DOUBLE PRECISION"),
            ("medicamentos", "fornecedor_id", "INTEGER"),
            ("medicamentos", "requer_receita", "INTEGER NOT NULL DEFAULT 0"),
            ("venda_itens", "receita_numero", "TEXT"),
            ("venda_itens", "receita_medico", "TEXT"),
            ("venda_itens", "receita_id", "INTEGER"),
            ("clientes", "pontos_fidelidade", "INTEGER NOT NULL DEFAULT 0"),
            ("clientes", "latitude", "DOUBLE PRECISION"),
            ("clientes", "longitude", "DOUBLE PRECISION"),
            ("pedidos", "morada_entrega", "TEXT"),
            ("pedidos", "entrega_lat", "DOUBLE PRECISION"),
            ("pedidos", "entrega_lng", "DOUBLE PRECISION"),
            ("pedidos", "metodo_pagamento", "TEXT"),
            ("pedidos", "pago", "INTEGER NOT NULL DEFAULT 0"),
            ("pedidos", "cartao_ultimos4", "TEXT"),
            ("fornecedores", "latitude", "DOUBLE PRECISION"),
            ("fornecedores", "longitude", "DOUBLE PRECISION"),
            ("notificacoes", "chave", "TEXT"),
        ]:
            cursor.execute(f"ALTER TABLE {tabela} ADD COLUMN IF NOT EXISTS {col} {definition}")

        # Admin inicial a partir das variáveis de ambiente (.env) — nunca hardcoded
        admin_email = os.getenv("ADMIN_EMAIL")
        admin_password = os.getenv("ADMIN_PASSWORD")
        admin_nome = os.getenv("ADMIN_NOME", "Administrador")

        if admin_email and admin_password:
            cursor.execute("SELECT id FROM usuarios WHERE email = %s", (admin_email,))
            if not cursor.fetchone():
                cursor.execute(
                    "INSERT INTO usuarios (nome, email, password, perfil) VALUES (%s, %s, %s, %s)",
                    (admin_nome, admin_email, hash_password(admin_password), "admin"),
                )
        else:
            logger.warning(
                "ADMIN_EMAIL ou ADMIN_PASSWORD não definidos no .env — "
                "nenhum utilizador administrador inicial foi semeado."
            )

        # Medicamentos de exemplo (semeados apenas quando a tabela está vazia)
        cursor.execute("SELECT COUNT(*) FROM medicamentos")
        if cursor.fetchone()[0] == 0:
            exemplos = [
                ("Paracetamol 500mg", 250.0, 50, "2028-12-01", "Analgésico"),
                ("Amoxicilina 250mg", 1200.0, 8, "2028-08-15", "Antibiótico"),
                ("Ibuprofeno 400mg", 400.0, 30, "2027-06-30", "Anti-inflamatório"),
                ("Omeprazol 20mg", 600.0, 20, "2030-03-10", "Antiácido"),
                ("Metformina 500mg", 350.0, 5, "2027-11-20", "Antidiabético"),
            ]
            cursor.executemany(
                "INSERT INTO medicamentos (nome, preco, estoque, validade, categoria) VALUES (%s, %s, %s, %s, %s)",
                exemplos,
            )

        conn.commit()
    finally:
        conn.close()