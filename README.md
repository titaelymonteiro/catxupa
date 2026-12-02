# Farmácia CV — Sistema de Gestão de Farmácia

Sistema completo de gestão para uma farmácia, com **API REST em FastAPI**, base de dados **PostgreSQL** e um **frontend em HTML + Bootstrap + JavaScript**. Cobre todo o ciclo do negócio: stock e lotes, vendas com fidelidade e devoluções, encomendas online, clientes e fornecedores, relatórios, alertas automáticos, mapas, exportação de dados e cópias de segurança.

> Projeto desenvolvido como Trabalho de Conclusão de Curso (TCC).
> Os endpoints da API estão separados em `backend/routers/`, os schemas em `backend/schemas/`, os modelos PostgreSQL em `backend/models/` e as permissões comuns em `backend/dependencies.py`.

---

## Índice

- [Funcionalidades](#funcionalidades)
- [Tecnologias](#tecnologias)
- [Estrutura do projeto](#estrutura-do-projeto)
- [Instalação e execução](#instalação-e-execução)
- [Migrar dados antigos do SQLite para PostgreSQL](#migrar-dados-antigos-do-sqlite-para-postgresql)
- [Perfis de utilizador](#perfis-de-utilizador)
- [Testes](#testes)
- [Notas de configuração](#notas-de-configuração)

---

## Funcionalidades

**Stock e produtos**
- Gestão de medicamentos (CRUD, preço, stock, validade, categoria)
- Lotes com validade e preço de custo (entradas de mercadoria)
- Alertas automáticos de **stock baixo**, **validade próxima** e **expirados**, com notificações no sino da aplicação

**Vendas (POS)**
- Registo de vendas com múltiplos itens e pagamentos (Cartão 24 / Visa)
- Pesquisa rápida de clientes e medicamentos existentes no momento da venda
- Programa de **fidelidade** (ganho e resgate de pontos)
- **Anulação** de vendas com reposição de stock
- **Devoluções/trocas** parciais por item, com reposição de stock
- Recibo imprimível

**Encomendas online**
- Portal do cliente com catálogo e carrinho
- Estados da encomenda (pendente → confirmado → pronto → concluído / cancelado)
- **Morada de entrega** com marcação no mapa
- Talão imprimível (staff e cliente)

**Clientes e fornecedores**
- CRUD completo, com **localização no mapa** (coordenadas e endereço)

**Gestão e análise**
- Dashboard com estatísticas e **receita líquida** (vendas − devoluções)
- Relatórios (vendas por período, top produtos, margem, pagamentos, receitas)
- Log de auditoria de todas as operações sensíveis
- **Exportação** de listas para CSV (Excel)
- **Backup e restauro** lógico da base de dados em formato JSON (só administrador)

**Segurança**
- Autenticação por **JWT**, com três perfis (`admin`, `funcionario`, `cliente`)
- Limitação de tentativas de login (*rate limiting*)
- Credenciais da base de dados, segredo JWT e conta administradora inicial configurados exclusivamente em `.env` (fora do controlo de versões)

---

## Tecnologias

| Camada | Tecnologias |
|---|---|
| Backend | Python, FastAPI, Uvicorn, PyJWT, Pydantic, psycopg 3 |
| Base de dados | PostgreSQL |
| Frontend | HTML, Bootstrap, JavaScript (*vanilla*), Leaflet + OpenStreetMap (mapas) |
| Testes | pytest, httpx |

---

## Estrutura do projeto

```text
catxupa/
├── backend/
│   ├── main.py                        # Criação da aplicação e registo dos routers
│   ├── dependencies.py                # Autorização partilhada (admin/staff)
│   ├── migrar_sqlite_para_postgres.py # Utilitário de migração SQLite -> PostgreSQL
│   ├── .env.example                   # Modelo seguro para configurar BD, JWT e admin
│   ├── auth/                          # JWT e limitação de tentativas de login
│   ├── routers/                       # Endpoints separados por domínio
│   │   ├── auth.py
│   │   ├── portal.py
│   │   ├── pedidos.py
│   │   ├── medicamentos.py
│   │   ├── lotes.py
│   │   ├── vendas.py
│   │   ├── clientes.py
│   │   ├── fornecedores.py
│   │   ├── usuarios.py
│   │   ├── notificacoes.py
│   │   ├── alertas.py
│   │   ├── dashboard.py
│   │   ├── relatorios.py
│   │   ├── exportacao.py
│   │   ├── backup.py
│   │   └── logs.py
│   ├── schemas/                       # Modelos Pydantic de entrada
│   └── models/                        # Acesso ao PostgreSQL e lógica de negócio
├── frontend/                          # HTML, CSS, JavaScript e páginas da aplicação
├── tests/                             # Testes automatizados (pytest)
├── requirements.txt
├── requirements-dev.txt
├── iniciar.bat / iniciar.sh
└── README.md
```

---

## Instalação e execução

**Pré-requisitos:** Python 3.11+ e PostgreSQL instalados e em execução.

**1. Criar a base de dados no PostgreSQL**
```sql
CREATE DATABASE farmacia_cv;
```

**2. Criar e ativar um ambiente virtual**
```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate
```

**3. Instalar as dependências**
```bash
pip install -r requirements-dev.txt
```

**4. Configurar as variáveis de ambiente (`.env`)**

Copia `backend/.env.example` para `backend/.env` (ou `.env` na raiz do projeto) e define as tuas credenciais reais:
```env
DATABASE_URL="postgresql://postgres:sua_password@localhost:5432/farmacia_cv"
TEST_DATABASE_URL="postgresql://postgres:sua_password@localhost:5432/farmacia_cv_test"

SECRET_KEY="uma-chave-secreta-bem-aleatoria"
JWT_ALGORITHM="HS256"
ACCESS_TOKEN_EXPIRE_HOURS="8"

ADMIN_NOME="Administrador"
ADMIN_EMAIL="admin@farmacia.cv"
ADMIN_PASSWORD="definir-password-segura"
```

**5. Arrancar a API** (a partir da raiz do projeto)
```bash
python -m uvicorn backend.main:app --reload
```
A API fica em `http://127.0.0.1:8000` e a documentação interativa (Swagger) em `http://127.0.0.1:8000/docs`. As tabelas no PostgreSQL e o utilizador administrador inicial (configurado no `.env`) são criados automaticamente no primeiro arranque.

**6. Abrir o frontend**

Abre `frontend/login.html` no navegador (ou serve a pasta `frontend/` com um servidor estático). O endereço da API está em `frontend/js/config.js`.

---

## Migrar dados antigos do SQLite para PostgreSQL

Se já tinhas registos guardados anteriormente em `backend/models/farmacia.db` (SQLite), depois de configurares o `DATABASE_URL` no `.env` podes transferir todos os dados e sequências com:

```bash
python -m backend.migrar_sqlite_para_postgres
```

---

## Perfis de utilizador

| Perfil | Acesso |
|---|---|
| **Administrador** | Tudo, incluindo utilizadores, backup/restauro JSON e exportação de vendas |
| **Funcionário** | Operação diária: stock, vendas, devoluções, pedidos, clientes, fornecedores |
| **Cliente** | Portal de encomendas online e as suas próprias encomendas |

As credenciais do administrador inicial são definidas em `ADMIN_EMAIL` e `ADMIN_PASSWORD` no `.env`.

---

## Testes

Os testes automáticos (`pytest`) correm num *schema* PostgreSQL temporário e isolado (`farmacia_test_suite`), criado e removido a cada teste para nunca afetar os dados reais.

```bash
python -m pytest -q
```

---

## Notas de configuração

- **`DATABASE_URL`** — obrigatória, definida no `.env`. Liga a aplicação ao servidor PostgreSQL.
- **`SECRET_KEY`** — obrigatória, definida no `.env`. Sem ela a aplicação não arranca. Nunca versionar o `.env`.
- **`ADMIN_EMAIL` / `ADMIN_PASSWORD`** — definidos no `.env` para semear o administrador inicial caso ainda não exista na base de dados.
- **Endereço da API** — centralizado em `frontend/js/config.js` (`API_URL`).
- **Mapas** — usam Leaflet + OpenStreetMap (sem chave de API).
