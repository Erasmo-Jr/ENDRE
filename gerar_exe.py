"""Gera o ENDRE.exe com PyInstaller (janela própria, ícone da bola azul).

Uso: pip install pyinstaller && python gerar_exe.py
O executável sai em dist/ENDRE.exe. Os dados (data/, logs/, modelos/)
continuam na pasta do projeto, fora do .exe.
"""

import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent


def main():
    from gerar_icone import gerar

    icone = gerar(RAIZ / "endre.ico")
    comando = [
        sys.executable, "-m", "PyInstaller",
        "--onedir", "--windowed", "--name", "ENDRE",
        "--icon", str(icone),
        "--collect-all", "webview",
        "--collect-all", "piper_tts",
        "--collect-all", "kokoro",  # voz natural (modelo baixa no 1o uso)
        # Agentes de Imagens e Vídeos (modelos baixam no 1o uso)
        "--collect-all", "torch",
        "--collect-all", "diffusers",
        "--collect-all", "transformers",
        "--collect-all", "accelerate",
        "--collect-all", "bitsandbytes",
        "--collect-all", "gguf",  # lê o transformer FLUX em arquivo único
        "--collect-all", "sentencepiece",
        "--collect-all", "sounddevice",
        "--collect-all", "av",  # decodifica o áudio do celular (m4a) para o Whisper
        "--collect-all", "faster_whisper",
        "--collect-all", "nvidia.cublas",
        "--collect-all", "nvidia.cudnn",
        "--hidden-import", "clr",
        "--hidden-import", "pystray._win32",
        "--add-data", f"interfaces/web_static{';' if sys.platform == 'win32' else ':'}interfaces/web_static",
        "main_app.py",
    ]
    subprocess.run(comando, cwd=RAIZ, check=True)
    print("Pronto: dist/ENDRE/ENDRE.exe")


if __name__ == "__main__":
    main()
