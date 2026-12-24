"""Cria o atalho do ENDRE na área de trabalho, com a bola azul.

Uso: python criar_atalho.py
Aponta para dist/ENDRE/ENDRE.exe se ele existir; senão, para o main_app.py
sem console. Rodar de novo só atualiza o atalho.
"""

import os
import subprocess
import sys
from pathlib import Path

from core.caminhos import RAIZ


def main():
    if sys.platform != "win32":
        print("Atalho na área de trabalho é coisa do Windows.")
        return
    exe = RAIZ / "dist" / "ENDRE" / "ENDRE.exe"
    if exe.exists():
        alvo, argumentos = str(exe), ""
    else:
        alvo = str(Path(sys.executable).with_name("pythonw.exe"))
        argumentos = '"main_app.py"'
    area = Path(os.path.expanduser("~")) / "Desktop"
    atalho = area / "ENDRE.lnk"
    script = (
        "$s = (New-Object -ComObject WScript.Shell).CreateShortcut('{atalho}');"
        "$s.TargetPath = '{alvo}';"
        "$s.Arguments = '{argumentos}';"
        "$s.WorkingDirectory = '{raiz}';"
        "$s.IconLocation = '{icone}';"
        "$s.Save()"
    ).format(atalho=atalho, alvo=alvo, argumentos=argumentos, raiz=RAIZ, icone=RAIZ / "endre.ico")
    subprocess.run(["powershell", "-NoProfile", "-Command", script], check=True)
    print(f"Pronto: atalho do ENDRE criado em {atalho}")


if __name__ == "__main__":
    main()
