"""Visão da tela: captura só quando o Erasmo pede, sem guardar a imagem."""

import re
from pathlib import Path

PASTA = Path(__file__).resolve().parent.parent / "data"
ARQUIVO = PASTA / "tela-atual.png"

_PEDIDOS = (
    "vê minha tela", "ve minha tela", "olha minha tela", "olha a tela",
    "o que tem na tela", "o que está na tela", "o que esta na tela",
    "o que você está vendo", "o que voce esta vendo", "vê a tela",
    "ve a tela", "olha meu monitor", "o que tem no monitor",
)


def pediu_tela(texto):
    minusculo = texto.lower()
    return any(pedido in minusculo for pedido in _PEDIDOS)


def capturar():
    """Captura a tela agora e devolve o caminho (apagar depois de usar)."""
    from PIL import ImageGrab

    PASTA.mkdir(exist_ok=True)
    imagem = ImageGrab.grab()
    # Reduz telas muito grandes para o modelo de visão não engasgar.
    if imagem.width > 1920:
        altura = int(imagem.height * 1920 / imagem.width)
        imagem = imagem.resize((1920, altura))
    imagem.save(ARQUIVO)
    return str(ARQUIVO)


def apagar():
    try:
        ARQUIVO.unlink()
    except OSError:
        pass
