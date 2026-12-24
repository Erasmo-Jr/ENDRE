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

from .caminhos import RAIZ
PASTA_VOZES = RAIZ / "modelos" / "vozes"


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


class BocaKokoro:
    """Voz natural com Kokoro (GPU). Se algo faltar, cai para o Piper."""

    def __init__(self):
        import os
        import warnings

        os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
        # Modelo já baixado: trabalha offline, sem falar com o HF Hub.
        # Sem HF_HUB_OFFLINE: o agente de Imagens precisa baixar o modelo.
        os.environ.pop("HF_HUB_OFFLINE", None)
        os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
        os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
        try:
            from huggingface_hub.utils import disable_progress_bars

            disable_progress_bars()
        except Exception:
            pass
        warnings.filterwarnings("ignore", category=UserWarning)
        warnings.filterwarnings("ignore", category=FutureWarning)
        from kokoro import KPipeline

        self.pipeline = KPipeline(
            lang_code="p", repo_id="hexgrad/Kokoro-82M"
        )  # português brasileiro
        self.taxa = 24000

    def falar(self, texto):
        limpo = limpar_texto(texto)
        if not limpo:
            return
        for _, _, audio in self.pipeline(limpo, voice=config.KOKORO_VOZ):
            if audio is None:
                continue
            amostras = audio.detach().cpu().numpy() if hasattr(audio, "detach") else audio
            sd.play(np.asarray(amostras, dtype=np.float32), self.taxa)
            sd.wait()

    def parar(self):
        sd.stop()


class Boca:
    def __init__(self, voz=None):
        # Motor natural primeiro; Piper continua como plano B.
        self._kokoro = None
        if getattr(config, "TTS_MOTOR", "piper") == "kokoro":
            try:
                self._kokoro = BocaKokoro()
                self.taxa = self._kokoro.taxa
                return
            except Exception as erro:
                print(f"Kokoro indisponível ({erro}); usando Piper.")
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
        if self._kokoro is not None:
            return self._kokoro.falar(texto)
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
