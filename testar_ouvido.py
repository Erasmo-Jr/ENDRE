import time

from core import config
from core.ouvido import Ouvido


def main():
    print("Carregando o Whisper...")
    ouvido = Ouvido()
    print("Pronto. Fale quando quiser (use o botão Stop para sair).\n")

    while True:
        print("Ouvindo...")
        audio = ouvido.escutar()
        duracao = len(audio) / config.AUDIO_SAMPLE_RATE

        inicio = time.perf_counter()
        texto = ouvido.transcrever(audio)
        segundos = time.perf_counter() - inicio

        print(f"  gravado: {duracao:.1f}s | transcrição: {segundos:.2f}s")
        print(f"  Você disse: {texto!r}")
        print(f"  métricas: {ouvido.ultimo}\n")


if __name__ == "__main__":
    main()