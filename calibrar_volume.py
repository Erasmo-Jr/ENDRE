import numpy as np
import sounddevice as sd

SAMPLE_RATE = 16000
BLOCO_MS = 30
BLOCO = int(SAMPLE_RATE * BLOCO_MS / 1000)  # 480 amostras por bloco


def medir(segundos):
    """Grava e devolve o volume (RMS) de cada bloco de 30 ms."""
    audio = sd.rec(
        int(segundos * SAMPLE_RATE),
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="float32",
    )
    sd.wait()
    audio = audio.flatten()

    quantidade = len(audio) // BLOCO
    blocos = audio[: quantidade * BLOCO].reshape(quantidade, BLOCO)
    return np.sqrt(np.mean(blocos**2, axis=1))


def main():
    print("Fase 1: fique em SILÊNCIO por 4 segundos...")
    silencio = medir(4)

    print("Fase 2: FALE normalmente por 6 segundos (uma frase longa, com pausas)...")
    fala = medir(6)

    ruido = float(np.percentile(silencio, 95))
    fala_tipica = float(np.percentile(fala, 75))
    limite = (ruido * fala_tipica) ** 0.5

    print(f"\nRuído de fundo (percentil 95): {ruido:.4f}")
    print(f"Volume da fala (percentil 75): {fala_tipica:.4f}")
    print(f"Limite sugerido: {limite:.4f}")

    print(f"\nBlocos do silêncio acima do limite: {np.mean(silencio > limite) * 100:.0f}%")
    print(f"Blocos da fala acima do limite: {np.mean(fala > limite) * 100:.0f}%")

    if limite < ruido * 1.5:
        print("\nAviso: a fala ficou muito perto do ruído. Fale mais alto ou chegue mais perto do microfone.")


if __name__ == "__main__":
    main()