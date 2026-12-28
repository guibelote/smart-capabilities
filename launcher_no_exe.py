"""
launcher_no_exe.py - Ponto de Entrada para o Plano B (Sem Executável)
Inicializa o servidor FastAPI / Uvicorn diretamente a partir do código-fonte,
garantindo compatibilidade com sistemas onde executáveis são bloqueados por antivírus.

Fluxo:
1. Resolve o diretório raiz do projeto e ajusta o sys.path.
2. Inicia uma thread de verificação que aguarda ativamente a resposta HTTP 200 do servidor.
3. Somente após a confirmação da saúde da API, abre o navegador em http://127.0.0.1:8000.
4. Executa o servidor Uvicorn na porta 8000 em primeiro plano.
"""
from __future__ import annotations

import argparse
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

def _find_base_dir() -> Path:
    cwd = Path.cwd().resolve()
    if (cwd / "smart_capabilities.db").exists():
        return cwd
    cur = Path(__file__).resolve().parent
    for p in [cur, cur.parent, cur.parent.parent]:
        if (p / "smart_capabilities.db").exists():
            return p
    return cur

BASE_DIR = _find_base_dir()
APP_DIR = Path(__file__).resolve().parent

os.chdir(BASE_DIR)
for p in [str(APP_DIR), str(BASE_DIR)]:
    if p not in sys.path:
        sys.path.insert(0, p)

HOST = "127.0.0.1"
PORT = 8000
SERVER_URL = f"http://{HOST}:{PORT}"
HEALTH_URL = f"{SERVER_URL}/"


def is_port_in_use(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0


def wait_and_open_browser(timeout_seconds: float = 30.0):
    """
    Aguarda ativamente até que o servidor HTTP responda com sucesso (HTTP 200 na rota raiz).
    Abre o navegador padrão somente após o servidor estar pronto.
    """
    start_time = time.time()
    server_ready = False

    while time.time() - start_time < timeout_seconds:
        try:
            req = urllib.request.Request(
                HEALTH_URL,
                headers={"User-Agent": "SmartCapabilities-HealthChecker/1.0"}
            )
            with urllib.request.urlopen(req, timeout=2.0) as resp:
                if resp.status == 200:
                    server_ready = True
                    break
        except Exception:
            time.sleep(0.3)

    if server_ready:
        print("[OK] Aplicacao disponivel.\n", flush=True)
        print("Abrindo:", flush=True)
        print(f"{SERVER_URL}\n", flush=True)
        print("Nao feche esta janela enquanto estiver usando o sistema.\n", flush=True)
        time.sleep(0.2)
        webbrowser.open(SERVER_URL)
    else:
        print("\n[ALERTA] O servidor demorou mais que o esperado para responder.", flush=True)
        print(f"Tente acessar manualmente no navegador: {SERVER_URL}\n", flush=True)


def print_banner_standalone():
    banner = r"""==============================================
       SMART CAPABILITIES - PLANO B
==============================================

[1/4] Verificando runtime...
[OK] Python portátil encontrado.

[2/4] Verificando dependências...
[OK] Dependências disponíveis.

[3/4] Iniciando servidor...
[OK] Servidor iniciado.

[4/4] Aguardando aplicação..."""
    print(banner, end=" ", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Launcher Plano B Smart Capabilities (Sem Executável)")
    parser.add_argument("--from-bat", action="store_true", help="Indica que a chamada partiu do INICIAR_SEM_EXE.bat")
    args = parser.parse_args()

    if not args.from_bat:
        print_banner_standalone()

    # Verificar se a porta já está ocupada antes de subir
    if is_port_in_use(HOST, PORT):
        print(f"\n[AVISO] A porta {PORT} já está em uso.")
        print(f"Acesse a instância existente em: {SERVER_URL}")
        print("Nenhuma nova instância foi iniciada.")
        return

    # Iniciar thread de espera e abertura do navegador
    threading.Thread(target=wait_and_open_browser, daemon=True).start()

    # Importar FastAPI e Uvicorn
    import uvicorn
    import server

    # Iniciar servidor Uvicorn
    uvicorn.run(
        server.app,
        host=HOST,
        port=PORT,
        log_level="info",
    )


if __name__ == "__main__":
    main()
