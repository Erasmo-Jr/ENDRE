"""ENDRE cliente: janela para o ENDRE que roda no PC principal.

Para PCs fracos: nada roda aqui, só a janela. Na primeira abertura pede
o endereço (http://100.x.y.z:8000) e o token, e guarda em
~/.endre-cliente.json. Depois abre direto.
"""

import json
import sys
from pathlib import Path

import webview

CONFIG = Path.home() / ".endre-cliente.json"


def carregar():
    try:
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    except Exception:
        return {}


def main():
    dados = carregar()
    endereco = dados.get("endereco", "")
    token = dados.get("token", "")
    if not endereco:
        endereco = input("Endereço do ENDRE (ex.: http://100.x.y.z:8000): ").strip()
        token = input("Token remoto: ").strip()
        CONFIG.write_text(json.dumps({"endereco": endereco, "token": token}), encoding="utf-8")
    janela = webview.create_window("ENDRE", endereco, width=1100, height=760)

    def autenticar():
        janela.evaluate_js(
            "document.cookie = 'endre_token=" + token + "; path=/; max-age=31536000';"
            "if (!location.search.includes('ok')) location.reload();"
        )

    janela.events.loaded += autenticar
    webview.start(private_mode=True)


if __name__ == "__main__":
    main()
