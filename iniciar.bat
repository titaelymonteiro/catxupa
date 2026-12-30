@echo off
REM ============================================================
REM   Farmacia CV - Arranque automatico (Windows)
REM   Basta fazer duplo-clique neste ficheiro.
REM ============================================================
title Farmacia CV - Servidor
cd /d "%~dp0"

echo.
echo ====== Farmacia CV ======
echo.

REM 1) Confirmar que o Python esta instalado
py --version >nul 2>&1
if errorlevel 1 (
    echo [ERRO] O Python nao esta instalado.
    echo Instala o Python em https://www.python.org/downloads/
    echo Ao instalar, marca a opcao "Add Python to PATH".
    pause
    exit /b
)

REM 2) Criar o ambiente virtual (so na primeira vez)
if not exist "venv" (
    echo A preparar o ambiente pela primeira vez...
    py -m venv venv
)

REM 3) Ativar o ambiente e instalar as dependencias
call venv\Scripts\activate.bat
echo A instalar/atualizar as dependencias...
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt

REM 4) Preparar backend\.env a partir de backend\.env.example (so se nao existir)
if not exist "backend\.env" (
    copy /Y "backend\.env.example" "backend\.env" >nul
    python -c "import pathlib, secrets; p = pathlib.Path('backend/.env'); txt = p.read_text(encoding='utf-8').replace('substitui-por-uma-chave-aleatoria-forte', secrets.token_hex(32)); p.write_text(txt, encoding='utf-8')"
    echo [AVISO] Foi criado backend\.env a partir do modelo com uma nova SECRET_KEY.
    echo         Edita backend\.env com a tua DATABASE_URL do PostgreSQL e as credenciais ADMIN_* antes de arrancar.
    pause
    exit /b
)

REM 5) Arrancar o servidor
echo.
echo ============================================================
echo   Servidor a arrancar em: http://127.0.0.1:8000
echo.
echo   AGORA: abre o ficheiro  frontend\login.html  no navegador.
echo   Entra com o utilizador administrador configurado em backend\.env.
echo.
echo   (Deixa esta janela ABERTA enquanto usas o sistema.)
echo   (Para desligar, fecha esta janela ou carrega Ctrl+C.)
echo ============================================================
echo.
python -m uvicorn backend.main:app --reload

pause
