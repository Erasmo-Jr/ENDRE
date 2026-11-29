import numpy as np
import sounddevice as sd

SAMPLE_RATE = 16000  # o Whisper espera áudio em 16 kHz
SEGUNDOS = 4


def listar_entradas():
    print("Dispositivos de ENTRADA de áudio:\n")
    for indice, dispositivo in enumerate(sd.query_devices()):
        if dispositivo["max_input_channels"] > 0:
            print(f"[{indice}] {dispositivo['name']}")
    print(f"\nEntrada padrão do Windows: {sd.default.device[0]}\n")


def gravar():
    print(f"Fale algo por {SEGUNDOS} segundos...")
    audio = sd.rec(
        int(SEGUNDOS * SAMPLE_RATE),
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="float32",
    )
    sd.wait()

    pico = float(np.max(np.abs(audio)))
    print(f"Pico do volume: {pico:.3f}")

    if pico < 0.01:
        print("Quase silêncio: o microfone pode estar mudo ou ser o dispositivo errado.")
    elif pico > 0.99:
        print("Som estourando (clipping): diminua o ganho do microfone.")
    else:
        print("Áudio captado com volume razoável.")


if __name__ == "__main__":
    listar_entradas()
    gravar()