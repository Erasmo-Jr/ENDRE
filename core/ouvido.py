import glob
import os
import site
from collections import deque

import numpy as np
import sounddevice as sd


def _preparar_dlls_cuda():
    """No Windows, mostra ao sistema onde estão as DLLs CUDA instaladas via pip
    (nvidia-cublas-cu12 e nvidia-cudnn-cu12). Sem isso, o Whisper na GPU
    quebra com 'cublas64_12.dll not found', mesmo com tudo instalado."""
    if os.name != "nt":
        return
    import sys

    pastas = list(site.getsitepackages())
    if getattr(sys, "frozen", False):
        # No .exe as DLLs CUDA vão empacotadas junto.
        pastas.append(getattr(sys, "_MEIPASS", ""))
        pastas.append(os.path.dirname(sys.executable))
    for pasta in pastas:
        for binario in glob.glob(os.path.join(pasta, "nvidia", "*", "bin")):
            if binario not in os.environ.get("PATH", ""):
                os.environ["PATH"] = binario + os.pathsep + os.environ.get("PATH", "")


_preparar_dlls_cuda()
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
from faster_whisper import WhisperModel

from . import config


class Ouvido:
    def __init__(self):
        # Tenta a GPU (transcrição em décimos de segundo); se algo faltar,
        # volta para a CPU em vez de quebrar o ENDRE.
        try:
            self.modelo = WhisperModel(
                config.WHISPER_MODEL,
                device=config.WHISPER_DEVICE,
                compute_type=config.WHISPER_COMPUTE_TYPE,
            )
            self.dispositivo = config.WHISPER_DEVICE
        except Exception as erro:
            print(f"Whisper na GPU falhou ({erro}); usando CPU.")
            self.modelo = WhisperModel(config.WHISPER_MODEL, device="cpu", compute_type="int8")
            self.dispositivo = "cpu"
        self.ultimo = {}
        if self.dispositivo == "cuda":
            self._aquecer()

    def _aquecer(self):
        """Primeira transcrição na GPU paga o aquecimento do CUDA (~8s medidos).

        Paga essa conta já na abertura, transcrevendo 1s de áudio sintético,
        para a primeira fala de verdade já sair em décimos de segundo.
        """
        try:
            tempo = np.arange(config.AUDIO_SAMPLE_RATE, dtype=np.float32)
            audio = 0.1 * np.sin(2 * np.pi * 220 * tempo / config.AUDIO_SAMPLE_RATE)
            segmentos, _ = self.modelo.transcribe(
                audio.astype(np.float32),
                language="pt",
                beam_size=config.WHISPER_BEAM_SIZE,
            )
            list(segmentos)  # consome o gerador: é aqui que a GPU trabalha
        except Exception:
            pass  # aquecimento é otimização; se falhar, a primeira fala paga

    def escutar(self):
        """Fica ouvindo até alguém falar e devolve o áudio da fala (array de floats)."""
        bloco_amostras = int(config.AUDIO_SAMPLE_RATE * config.AUDIO_BLOCK_MS / 1000)
        pre_blocos = round(config.VOICE_PREROLL_S * 1000 / config.AUDIO_BLOCK_MS)
        fim_blocos = round(config.VOICE_END_SILENCE_S * 1000 / config.AUDIO_BLOCK_MS)
        max_blocos = round(config.VOICE_MAX_S * 1000 / config.AUDIO_BLOCK_MS)

        recentes = deque(maxlen=config.VOICE_START_BLOCKS + pre_blocos)
        gravado = []
        falando = False
        seguidos_acima = 0
        blocos_silencio = 0

        with sd.InputStream(
            samplerate=config.AUDIO_SAMPLE_RATE,
            channels=1,
            dtype="float32",
            blocksize=bloco_amostras,
        ) as stream:
            while True:
                bloco, _ = stream.read(bloco_amostras)
                bloco = bloco.flatten()
                volume = float(np.sqrt(np.mean(bloco**2)))
                acima = volume > config.VOICE_THRESHOLD

                if not falando:
                    recentes.append(bloco)
                    seguidos_acima = seguidos_acima + 1 if acima else 0
                    if seguidos_acima >= config.VOICE_START_BLOCKS:
                        falando = True
                        gravado = list(recentes)
                        blocos_silencio = 0
                else:
                    gravado.append(bloco)
                    blocos_silencio = 0 if acima else blocos_silencio + 1
                    if blocos_silencio >= fim_blocos or len(gravado) >= max_blocos:
                        break

        return np.concatenate(gravado)

    @staticmethod
    def _normalizar(texto):
        """Minúsculas, sem pontuação e com espaços únicos, para comparar textos."""
        limpo = "".join(c for c in texto.lower() if c.isalnum() or c.isspace())
        return " ".join(limpo.split())

    def _repete_prompt(self, texto):
        """True se o texto é uma cópia (de 4 palavras ou mais) do texto de apoio."""
        limpo = self._normalizar(texto)
        return len(limpo.split()) >= 4 and limpo in self._normalizar(config.WHISPER_PROMPT)

    def transcrever(self, audio):
        """Transforma o áudio em texto. Devolve '' quando é ruído ou invenção."""
        if isinstance(audio, str):
            # Arquivo (gravação do celular): decodifica aqui, sem depender
            # da versão do PyAV que o faster-whisper espera.
            import av
            import numpy as np

            pedacos = []
            with av.open(audio) as conteiner:
                fluxo = conteiner.streams.audio[0]
                reamostrador = av.AudioResampler(format="s16", layout="mono", rate=16000)
                for quadro in conteiner.decode(fluxo):
                    for convertido in reamostrador.resample(quadro):
                        pedacos.append(convertido.to_ndarray().flatten())
            audio = (
                np.concatenate(pedacos).astype(np.float32) / 32768.0
                if pedacos else np.zeros(0, dtype=np.float32)
            )
        segmentos, _ = self.modelo.transcribe(
            audio,
            language="pt",
            beam_size=config.WHISPER_BEAM_SIZE,
            initial_prompt=config.WHISPER_PROMPT,
            vad_filter=True,
        )
        lista = list(segmentos)
        texto = " ".join(segmento.text.strip() for segmento in lista).strip()

        no_speech = max((s.no_speech_prob for s in lista), default=0.0)
        logprob = min((s.avg_logprob for s in lista), default=0.0)
        self.ultimo = {
            "no_speech_prob": round(no_speech, 2),
            "avg_logprob": round(logprob, 2),
            "descartado": None,
        }

        if no_speech > config.WHISPER_MAX_NO_SPEECH and logprob < config.WHISPER_MIN_LOGPROB:
            self.ultimo["descartado"] = "baixa confiança"
            return ""
        if self._repete_prompt(texto):
            self.ultimo["descartado"] = "repete o texto de apoio"
            return ""
        return texto