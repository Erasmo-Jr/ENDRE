import os
import time

import sounddevice as sd

os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
from faster_whisper import WhisperModel

SAMPLE_RATE = 16000
SEGUNDOS = 5
MODELO_WHISPER = "small"

PROMPT = "ENDRE é o nome do assistente. Oi, ENDRE."
PROMPT_TECNICO = "ENDRE é o nome do assistente. Oi, ENDRE. Perguntas sobre tecnologia: API, Python, KPI, SQL."

CONFIGURACOES = {
    "A) sem prompt, sem filtro": {},
    "B) só prompt": {"initial_prompt": PROMPT},
    "C) só filtro de voz": {"vad_filter": True},
    "D) prompt + filtro": {"initial_prompt": PROMPT, "vad_filter": True},
    "E) prompt técnico + filtro": {"initial_prompt": PROMPT_TECNICO, "vad_filter": True},
}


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


def transcrever(modelo, audio, extras):
    inicio = time.perf_counter()
    segmentos, _ = modelo.transcribe(audio, language="pt", beam_size=5, **extras)
    texto = " ".join(segmento.text.strip() for segmento in segmentos)
    return texto, time.perf_counter() - inicio


def main():
    print(f"Carregando o Whisper '{MODELO_WHISPER}'...")
    inicio = time.perf_counter()
    modelo = WhisperModel(MODELO_WHISPER, device="cpu", compute_type="int8")
    print(f"Modelo pronto em {time.perf_counter() - inicio:.1f}s\n")

    audio = gravar()

    print("\nMesmo áudio, todas as configurações:\n")
    for nome, extras in CONFIGURACOES.items():
        texto, segundos = transcrever(modelo, audio, extras)
        print(f"{nome}: {texto!r}  ({segundos:.2f}s)")


if __name__ == "__main__":
    main()