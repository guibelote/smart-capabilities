@echo off
chcp 65001 > nul
setlocal
cd /d "%~dp0"
title Smart Capabilities - Compartilhamento

echo ================================================================
echo  SMART CAPABILITIES - TCC
echo ================================================================
echo Servidor local: http://127.0.0.1:8000
echo Primeira inicializacao: internet necessaria para instalar dependencias.
echo Ollama e opcional.
echo.

if not exist ".venv\Scripts\python.exe" goto create_venv
goto check_dependencies

:create_venv
where py >nul 2>&1
if errorlevel 1 goto use_python_path
py -3.13 --version >nul 2>&1
if not errorlevel 1 (
    echo [*] Criando ambiente Python isolado com Python 3.13...
    py -3.13 -m venv .venv
    if errorlevel 1 goto venv_failed
    goto check_dependencies
)

:use_python_path
where python >nul 2>&1
if errorlevel 1 goto python_missing
python -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)"
if errorlevel 1 goto python_old
echo [*] Criando ambiente Python isolado com o Python do PATH...
python -m venv .venv
if errorlevel 1 goto venv_failed

goto check_dependencies

:check_dependencies
set "PYTHON_EXE=%~dp0.venv\Scripts\python.exe"
"%PYTHON_EXE%" -c "import fastapi, uvicorn, sklearn, xgboost, pandas, numpy, matplotlib, joblib, sqlalchemy, requests"
if errorlevel 1 (
    echo [*] Instalando dependencias somente no ambiente local .venv...
    echo     E necessaria conexao a Internet nesta primeira configuracao.
    "%PYTHON_EXE%" -m pip install -r "%~dp0requirements.txt"
    if errorlevel 1 goto install_failed
)

echo [*] Iniciando a aplicacao no endereco local...
"%PYTHON_EXE%" "%~dp0launcher_no_exe.py" --from-bat
if errorlevel 1 echo [AVISO] O servidor foi encerrado com erro.
echo.
echo Para encerrar, pressione Ctrl+C nesta janela.
pause
goto end

:python_missing
echo [ERRO] Python nao encontrado. Instale Python 3.13 x64 e tente novamente.
echo https://www.python.org/downloads/windows/
pause
goto end

:python_old
echo [ERRO] E necessario Python 3.10 ou superior.
pause
goto end

:venv_failed
echo [ERRO] Nao foi possivel criar o ambiente .venv local.
pause
goto end

:install_failed
echo [ERRO] A instalacao local falhou. Verifique a conexao e leia GUIA_INSTALACAO.md.
pause

:end
endlocal
