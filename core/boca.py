"""A boca do ENDRE: transforma texto em fala, 100% local, com o Piper.

A voz (pt_BR-faber-medium, masculina em português brasileiro) é um arquivo
.onnx de ~63 MB que fica em modelos/vozes/, fora do Git. Na primeira vez,
ela é baixada automaticamente; depois disso, tudo funciona offline.
"""

import re
from pathlib import Path

import numpy as np
import sounddevice as sd

from . import config

PASTA_VOZES = Path(__file__).resolve().parent.parent / "modelos" / "vozes"


def limpar_texto(texto):
    """Prepara a resposta para ser falada: tira Markdown e blocos de código.

    Código não se lê em voz alta — vira um aviso curto. O resto perde os
    símbolos de formatação para a voz não tropeçar neles.
    """
    texto = re.sub(r"```.*?```", " O código está na tela. ", texto, flags=re.DOTALL)
    texto = re.sub(r"`([^`]*)`", r"\1", texto)
    texto = re.sub(r"\*\*([^*]*)\*\*", r"\1", texto)
    texto = re.sub(r"\*([^*]*)\*", r"\1", texto)
    texto = re.sub(r"^#{1,6}\s*", "", texto, flags=re.MULTILINE)
    texto = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", texto)
    # Emoji não se fala: fora pictogramas e símbolos decorativos.
    texto = re.sub(
        "[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]", "", texto
    )
    texto = texto.replace("ENDRE", "Endre")
    return " ".join(texto.split())


class Boca:
    def __init__(self, voz=None):
        nome = voz or config.TTS_VOZ
        caminho = PASTA_VOZES / f"{nome}.onnx"
        if not caminho.exists():
            print(f"Baixando a voz {nome} (só na primeira vez)...")
            PASTA_VOZES.mkdir(parents=True, exist_ok=True)
            from piper.download_voices import download_voice

            download_voice(nome, PASTA_VOZES)

        try:
            from piper_tts import PiperVoice
        except ImportError:  # versões mais antigas do pacote
            from piper import PiperVoice

        self.voz = PiperVoice.load(str(caminho))
        self.taxa = self.voz.config.sample_rate

    def falar(self, texto):
        """Sintetiza e toca o texto nos alto-falantes. Bloqueia até terminar."""
        limpo = limpar_texto(texto)
        if not limpo:
            return
        trechos = [
            trecho.audio_float_array for trecho in self.voz.synthesize(limpo)
        ]
        if not trechos:
            return
        audio = np.concatenate(trechos).astype(np.float32)
        sd.play(audio, self.taxa)
        sd.wait()

    def parar(self):
        sd.stop()
