"""Sobe a interface web do ENDRE e abre o navegador nela.

Uso: python main_web.py  ->  http://127.0.0.1:8000
Para encerrar, aperte Ctrl+C neste terminal.
"""

import threading
import webbrowser

import uvicorn

if __name__ == "__main__":
    # Abre o navegador depois de 1 segundo, tempo de o servidor subir.
    threading.Timer(1.0, webbrowser.open, args=("http://127.0.0.1:8000",)).start()
    uvicorn.run("interfaces.web:app", host="127.0.0.1", port=8000)
