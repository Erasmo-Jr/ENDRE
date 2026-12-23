"""Visão da tela: captura só quando o Erasmo pede, sem guardar a imagem."""

import re
from pathlib import Path

from .caminhos import RAIZ
PASTA = RAIZ / "data"
ARQUIVO = PASTA / "tela-atual.png"

_PADRAO = re.compile(
    r"(olha|olhe|olhadinha|vê|ve|veja|mostra|mostre|enxerga|descreve|descreva|"
    r"captura|capture|tira|tire|dar|dá|da|faz|faça|pega|pegue|bate)"
    r"[^.?!]{0,25}\b(tela|monitor|print|captura de tela|screenshot)\b"
    r"|\b(print|screenshot)\b[^.?!]{0,20}\b(tela|monitor|aí|ai|disso|nisso)\b"
    r"|dá uma olhadinha|da uma olhadinha"
    r"|o que (tem|está|esta|há) (na|no) (tela|monitor)"
    r"|o que você (está|esta) vendo|o que voce (está|esta) vendo"
)


def pediu_tela(texto):
    limpo = texto.lower()
    if "tela de candidaturas" in limpo or "tela de programação" in limpo:
        return False
    return bool(_PADRAO.search(limpo))


def capturar():
    """Captura a tela agora e devolve o caminho (apagar depois de usar)."""
    from PIL import ImageGrab

    PASTA.mkdir(exist_ok=True)
    try:
        imagem = ImageGrab.grab(all_screens=True)  # os dois monitores
    except TypeError:
        imagem = ImageGrab.grab()
    # Reduz telas muito grandes para o modelo de visão não engasgar.
    if imagem.width > 2560:
        altura = int(imagem.height * 2560 / imagem.width)
        imagem = imagem.resize((2560, altura))
    imagem.save(ARQUIVO)
    return str(ARQUIVO)


def apagar():
    try:
        ARQUIVO.unlink()
    except OSError:
        pass
