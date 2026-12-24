"""Iniciar com o Windows: atalho na pasta Inicializar.

Aponta para dist/ENDRE/ENDRE.exe quando ele existe; senão, para o main_app.py
com o pythonw (sem console). Sempre com --minimizado.
"""

import subprocess
import sys
from pathlib import Path

from core.caminhos import RAIZ


def _atalho():
    return (
        Path.home() / "AppData" / "Roaming" / "Microsoft" / "Windows"
        / "Start Menu" / "Programs" / "Startup" / "ENDRE.lnk"
    )


def definir(ligar):
    if sys.platform != "win32":
        return False
    atalho = _atalho()
    if not ligar:
        atalho.unlink(missing_ok=True)
        return True
    exe = RAIZ / "dist" / "ENDRE" / "ENDRE.exe"
    if exe.exists():
        alvo, argumentos = exe, "--minimizado"
    else:
        alvo = Path(sys.executable).with_name("pythonw.exe")
        argumentos = chr(34) + str(RAIZ / "main_app.py") + chr(34) + " --minimizado"
    script = ";".join([
        "$s = (New-Object -ComObject WScript.Shell).CreateShortcut('" + str(atalho) + "')",
        "$s.TargetPath = '" + str(alvo) + "'",
        "$s.Arguments = '" + argumentos + "'",
        "$s.WorkingDirectory = '" + str(RAIZ) + "'",
        "$s.IconLocation = '" + str(RAIZ / "endre.ico") + "'",
        "$s.Save()",
    ])
    subprocess.run(["powershell", "-Command", script], check=True)
    return True
