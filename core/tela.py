"""Visão da tela: captura só quando o Erasmo pede, sem guardar a imagem."""

import re
from pathlib import Path

PASTA = Path(__file__).resolve().parent.parent / "data"
ARQUIVO = PASTA / "tela-atual.png"

_PADRAO = re.compile(
    r"(olha|olhe|vê|ve|veja|mostra|mostre|enxerga|descreve|descreva)"
    r"[^.?!]{0,20}\b(tela|monitor)\b"
    r"|o que (tem|está|esta|há) (na|no) (tela|monitor)"
    r"|o que você (está|esta) vendo|o que voce (está|esta) vendo"
)


def pediu_tela(texto):
    return bool(_PADRAO.search(texto.lower()))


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
