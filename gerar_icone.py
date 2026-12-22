"""Gera o ícone do ENDRE: a bola azul com ondas, em endre.ico."""

import math
from pathlib import Path

from PIL import Image, ImageDraw


def gerar(destino="endre.ico"):
    tamanho = 256
    imagem = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    desenho = ImageDraw.Draw(imagem)
    centro = tamanho / 2
    base = centro * 0.52
    for anel in (3, 2, 1):
        pontos = []
        for i in range(91):
            angulo = i / 90 * math.pi * 2
            onda = math.sin(angulo * 3 + anel) * 0.07
            raio = base * (0.72 + anel * 0.16) * (1 + onda)
            pontos.append((centro + math.cos(angulo) * raio,
                           centro + math.sin(angulo) * raio))
        desenho.line(pontos + [pontos[0]], fill=(47, 111, 214, 90 + anel * 45), width=7)
    desenho.ellipse([centro - base, centro - base, centro + base, centro + base],
                    fill=(47, 111, 214, 255))
    desenho.ellipse([centro - base * 0.55, centro - base * 0.55,
                      centro + base * 0.55, centro + base * 0.55],
                    fill=(125, 180, 255, 255))
    imagem.save(destino, sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    return Path(destino)


if __name__ == "__main__":
    print("Ícone gerado:", gerar())
