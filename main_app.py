"""Abre o ENDRE numa janela própria, como um aplicativo de verdade.

Por dentro é a mesma interface web (interfaces/web.py), mas numa janela
separada, sem barra de navegador — usando o pywebview, que no Windows
aproveita o motor do Edge (WebView2) que já vem instalado.

Uso: python main_app.py
Antes, uma vez só: pip install pywebview
"""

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
        "interfaces.web:app", host="127.0.0.1", port=8000, log_level="warning"
    )
    servidor = uvicorn.Server(config)
    fio = threading.Thread(target=servidor.run, daemon=True)
    fio.start()

    # Espera o servidor aceitar conexões antes de abrir a janela.
    for _ in range(50):
        if servidor.started:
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

    webview.create_window(
        "ENDRE",
        ENDERECO,
        width=1200,
        height=800,
        min_size=(760, 520),
        background_color="#101318",  # mesmo fundo escuro da interface
    )
    webview.start()


if __name__ == "__main__":
    main()
