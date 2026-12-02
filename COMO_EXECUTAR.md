# Como executar a Farmácia CV

Este projeto tem **duas partes**: o **servidor** (backend em Python + PostgreSQL) e as **páginas** (frontend em HTML/CSS/JS). As páginas só funcionam com a base de dados PostgreSQL e o servidor API ligados.

---

## ✅ Antes de começar

1. Instala o **Python 3.11 ou superior**: https://www.python.org/downloads/ (no Windows, marca **"Add Python to PATH"**).
2. Instala o **PostgreSQL** e cria uma base de dados chamada `farmacia_cv` (por exemplo via pgAdmin ou `createdb farmacia_cv`).

---

## ⚙️ Configurar as credenciais no `.env`

1. Copia o ficheiro `backend/.env.example` para `backend/.env` (ou `.env` na raiz do projeto).
2. Preenche os teus valores reais:

```env
DATABASE_URL="postgresql://postgres:tua_password@localhost:5432/farmacia_cv"
SECRET_KEY="chave-secreta-aleatoria-e-longa"
JWT_ALGORITHM="HS256"
ACCESS_TOKEN_EXPIRE_HOURS="8"
ADMIN_NOME="Administrador"
ADMIN_EMAIL="admin@farmacia.cv"
ADMIN_PASSWORD="tua_password_de_admin"
```

> **Importante:** Nunca partilhes nem faças commit do ficheiro `.env`.

---

## 🚀 Modo fácil

**Windows:** faz **duplo-clique** em `iniciar.bat`.
**Mac / Linux:** abre um terminal na pasta do projeto e corre `bash iniciar.sh`.

Na primeira execução, se `backend/.env` não existir, o script cria uma cópia do modelo `backend/.env.example` com uma `SECRET_KEY` gerada automaticamente e pede-te para preencheres `DATABASE_URL` e `ADMIN_*`.

Depois de configurado, volta a abrir o script: quando aparecer *"Servidor a arrancar em: http://127.0.0.1:8000"*, abre **`frontend/login.html`** no navegador e entra com o e-mail e palavra-passe definidos em `ADMIN_EMAIL` / `ADMIN_PASSWORD`.

---

## 🔧 Modo manual

Abre um terminal na raiz do projeto e corre, por ordem:

```bash
# 1. Instalar as dependências (inclui driver PostgreSQL psycopg[binary])
pip install -r requirements.txt

# 2. (Opcional) Se tiveres dados antigos em backend/models/farmacia.db:
python -m backend.migrar_sqlite_para_postgres

# 3. Ligar o servidor
python -m uvicorn backend.main:app --reload
```

Depois abre `frontend/login.html` no navegador.

---

## ❓ Problemas comuns

- **"Não consigo escolher medicamentos/clientes nas Vendas"** → confirma que o servidor FastAPI está ligado, que o PostgreSQL está a correr, que `DATABASE_URL` está correto no `.env` e que estás autenticado com uma conta de funcionário ou administrador. Se tinhas dados no SQLite antigo (`farmacia.db`), corre `python -m backend.migrar_sqlite_para_postgres`.
- **"SECRET_KEY não definida" / "DATABASE_URL não definida"** → falta configurar o ficheiro `backend/.env` (ou `.env` na raiz).
- **"Os mapas não aparecem"** → é necessária ligação à internet para carregar os azulejos do OpenStreetMap.

---

## Organização do backend

- `backend/main.py`: cria a aplicação FastAPI, configura CORS e regista os routers.
- `backend/dependencies.py`: dependências comuns de autorização (`apenas_admin` e `apenas_staff`).
- `backend/routers/`: endpoints separados por domínio (autenticação, clientes, medicamentos, vendas, pedidos, relatórios, backup JSON, etc.).
- `backend/schemas/`: modelos Pydantic usados para validar os dados recebidos pela API.
- `backend/models/`: acesso ao PostgreSQL e lógica de negócio, mantidos separados das rotas.
- `backend/auth/`: autenticação JWT e controlo de tentativas de login.
