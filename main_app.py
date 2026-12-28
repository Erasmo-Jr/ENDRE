"""Abre o ENDRE numa janela própria, como um aplicativo de verdade.

Por dentro é a mesma interface web (interfaces/web.py), mas numa janela
separada, sem barra de navegador — usando o pywebview, que no Windows
aproveita o motor do Edge (WebView2) que já vem instalado.

Uso: python main_app.py
Antes, uma vez só: pip install pywebview
"""

import os
import sys

# Processo de geração (Imagens/Vídeos): no .exe, quem é chamado com
# "-c <script>" é o próprio ENDRE.exe, não o python.exe. Tratar isso antes
# de importar o aplicativo evita a trava de instância única e faz o .exe
# se comportar como o Python para esse processo separado.
if __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[1] == "-c":
    codigo = sys.argv[2]
    sys.argv = ["-c"] + sys.argv[3:]  # igual ao python -c: [1]=descrição...
    exec(compile(codigo, "<geracao>", "exec"), {"__name__": "__main__"})
    sys.exit(0)

import asyncio
import threading
import time
import urllib.request

import uvicorn

from core.caminhos import RAIZ

ENDERECO = "http://127.0.0.1:8000"

# Guarda o handle do mutex enquanto o processo viver (ver _ja_esta_aberto).
_mutex = None


def _ja_esta_aberto():
    """Trava de instância única: True se já existe um ENDRE aberto.

    No Windows, cria um mutex com nome fixo. Se o nome já existir, é
    porque outro ENDRE está rodando — aí traz a janela dele para frente
    (restaurando se estiver minimizada) em vez de abrir uma segunda.
    Fora do Windows não trava nada e devolve False.
    """
    global _mutex
    if sys.platform != "win32":
        return False
    import ctypes

    kernel32 = ctypes.windll.kernel32
    _mutex = kernel32.CreateMutexW(None, False, "ENDRE-instancia-unica")
    if kernel32.GetLastError() != 183:  # 183 = ERROR_ALREADY_EXISTS
        return False

    user32 = ctypes.windll.user32
    janela = user32.FindWindowW(None, "ENDRE")
    if janela:
        user32.ShowWindow(janela, 9)  # 9 = SW_RESTORE (desminimiza)
        user32.SetForegroundWindow(janela)
    return True


def _servidor_no_ar():
    try:
        with urllib.request.urlopen(ENDERECO + "/api/status", timeout=1) as resposta:
            return resposta.status == 200
    except Exception:
        return False


def iniciar_servidor():
    """Sobe o servidor local em segundo plano, se ele ainda não estiver no ar."""
    if _servidor_no_ar():
        return None  # já tinha um main_web.py rodando: reaproveita

    from interfaces.web import app

    config = uvicorn.Config(
        app, host="0.0.0.0" if __import__("core.config", fromlist=["x"]).ACESSO_REMOTO else "127.0.0.1", port=8000, log_level="warning",
        log_config=None,  # sem console (pythonw) o uvicorn quebra no log
    )
    servidor = uvicorn.Server(config)

    def rodar_servidor():
        # Loop próprio com filtro: servidor.run() troca a política de
        # loop e o filtro se perdia. Ao fechar a janela, o Windows
        # derruba a conexão local e o asyncio despejava
        # ConnectionResetError (WinError 10054) no console. É só ruído
        # de encerramento: ignora esse caso e mantém o resto visível.
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        def tratar(loop, contexto):
            if isinstance(contexto.get("exception"), ConnectionResetError):
                return
            loop.default_exception_handler(contexto)

        loop.set_exception_handler(tratar)
        try:
            loop.run_until_complete(servidor.serve())
        finally:
            loop.close()

    fio = threading.Thread(target=rodar_servidor, daemon=True)
    fio.start()

    # Espera o servidor responder de verdade antes de abrir a janela
    # (no boot do Windows ele demora mais; janela antes da hora = tela cinza).
    for _ in range(300):
        if _servidor_no_ar():
            break
        time.sleep(0.1)
    return servidor


def main():
    if _ja_esta_aberto():
        return  # já tinha um aberto: a janela dele foi trazida para frente
    iniciar_servidor()

    try:
        import webview
    except ImportError:
        print("Falta o pywebview. Instale com: pip install pywebview")
        print(f"Enquanto isso, a interface está em {ENDERECO}")
        return

    webview.settings["ALLOW_DOWNLOADS"] = True
    janela = webview.create_window(
        "ENDRE",
        ENDERECO,
        width=1200,
        height=800,
        min_size=(760, 520),
        background_color="#202329",  # mesmo fundo escuro da interface
    )
    from core import preferencias

    # Na abertura pelo Windows (--minimizado) com a opção ligada, a janela
    # nasce escondida: fica só o ícone na bandeja, sem barra de tarefas.
    # Clique manual no atalho abre a janela na tela.
    if "--minimizado" in sys.argv and preferencias.ler().get("iniciar_minimizado", True):
        janela.events.loaded += lambda: (time.sleep(1), janela.hide())
    janela.events.loaded += lambda: _bandeja(janela)
    try:
        webview.start(
            icon=str(RAIZ / "endre.ico"),
            gui="edgechromium",
            private_mode=True,
        )
    except TypeError:
        webview.start()


def _bandeja(janela):
    """Ícone na bandeja do Windows (perto do relógio), como Muse e Claude.

    Clique abre a janela; menu tem Abrir e Sair. Fechar a janela só
    esconde para a bandeja — sair de verdade é pelo menu.
    """
    try:
        import pystray
        from PIL import Image
    except ImportError:
        return  # sem pystray, segue sem bandeja

    def abrir(icon=None, item=None):
        janela.show()
        janela.restore()

    def sair(icon, item):
        # Sair de verdade: sem isso o processo fica vivo no Gerenciador
        # de Tarefas e a trava de instância única só traz a janela de volta.
        icon.stop()
        janela.destroy()
        os._exit(0)

    icone = pystray.Icon(
        "ENDRE",
        Image.open(RAIZ / "endre.ico"),
        "ENDRE",
        menu=pystray.Menu(
            pystray.MenuItem("Abrir o ENDRE", abrir, default=True),
            pystray.MenuItem("Sair", sair),
        ),
    )
    threading.Thread(target=icone.run, daemon=True).start()
    janela.events.closing += lambda: (janela.hide(), False)[1]


if __name__ == "__main__":
    # Queda feia (sem exceção Python) também deixa rastro no log.
    import faulthandler

    (RAIZ / "logs").mkdir(exist_ok=True)
    faulthandler.enable(open(RAIZ / "logs" / "app.log", "a", encoding="utf-8"))
    faulthandler.dump_traceback_later(120, repeat=True, file=open(RAIZ / "logs" / "app.log", "a", encoding="utf-8"))
    try:
        main()
    except Exception:
        # Sem console (pythonw), o erro sumiria: grava em logs/app.log.
        import traceback
        from pathlib import Path

        (RAIZ / "logs").mkdir(exist_ok=True)
        with open(RAIZ / "logs" / "app.log", "a", encoding="utf-8") as arquivo:
            arquivo.write(traceback.format_exc() + "\n")
        raise
