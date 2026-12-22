"""Abre o ENDRE numa janela própria, como um aplicativo de verdade.

Por dentro é a mesma interface web (interfaces/web.py), mas numa janela
separada, sem barra de navegador — usando o pywebview, que no Windows
aproveita o motor do Edge (WebView2) que já vem instalado.

Uso: python main_app.py
Antes, uma vez só: pip install pywebview
"""

import sys
import threading
import time
import urllib.request

import uvicorn

ENDERECO = "http://127.0.0.1:8000"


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

    config = uvicorn.Config(
        "interfaces.web:app", host="127.0.0.1", port=8000, log_level="warning",
        log_config=None,  # sem console (pythonw) o uvicorn quebra no log
    )
    servidor = uvicorn.Server(config)
    fio = threading.Thread(target=servidor.run, daemon=True)
    fio.start()

    # Espera o servidor responder de verdade antes de abrir a janela
    # (no boot do Windows ele demora mais; janela antes da hora = tela cinza).
    for _ in range(300):
        if _servidor_no_ar():
            break
        time.sleep(0.1)
    return servidor


def main():
    iniciar_servidor()

    try:
        import webview
    except ImportError:
        print("Falta o pywebview. Instale com: pip install pywebview")
        print(f"Enquanto isso, a interface está em {ENDERECO}")
        return

    janela = webview.create_window(
        "ENDRE",
        ENDERECO,
        width=1200,
        height=800,
        min_size=(760, 520),
        background_color="#202329",  # mesmo fundo escuro da interface
    )
    from core import preferencias

    # Minimizado só na abertura pelo Windows (--minimizado) e se a opção
    # estiver ligada; clique manual abre a janela na tela.
    if "--minimizado" in sys.argv and preferencias.ler().get("iniciar_minimizado", True):
        janela.events.loaded += lambda: (time.sleep(1), janela.minimize())
    try:
        webview.start(icon="endre.ico")
    except TypeError:
        webview.start()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # Sem console (pythonw), o erro sumiria: grava em logs/app.log.
        import traceback
        from pathlib import Path

        Path("logs").mkdir(exist_ok=True)
        with open("logs/app.log", "a", encoding="utf-8") as arquivo:
            arquivo.write(traceback.format_exc() + "\n")
        raise
