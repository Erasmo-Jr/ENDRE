import time

import sounddevice as sd
import os

os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
from faster_whisper import WhisperModel

SAMPLE_RATE = 16000
SEGUNDOS = 5
MODELO_WHISPER = "small"


def gravar():
    print(f"Fale algo por {SEGUNDOS} segundos...")
    audio = sd.rec(
        int(SEGUNDOS * SAMPLE_RATE),
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="float32",
    )
    sd.wait()
    return audio.flatten()


def main():
    print(f"Carregando o Whisper '{MODELO_WHISPER}' (na primeira vez ele baixa o modelo)...")
    inicio = time.perf_counter()
    modelo = WhisperModel(MODELO_WHISPER, device="cpu", compute_type="int8")
    print(f"Modelo pronto em {time.perf_counter() - inicio:.1f}s\n")

    audio = gravar()

    inicio = time.perf_counter()
    segmentos, _ = modelo.transcribe(
        audio,
        language="pt",
        beam_size=5,
        initial_prompt="ENDRE é o nome do assistente. Oi, ENDRE.",
        vad_filter=True,
    )
    texto = " ".join(segmento.text.strip() for segmento in segmentos)
    segundos = time.perf_counter() - inicio

    print(f"\nVocê disse: {texto}")
    print(f"Transcrição em {segundos:.2f}s")


if __name__ == "__main__":
    main()