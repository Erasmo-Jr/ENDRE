"""Faz o ENDRE iniciar com o Windows, minimizado.

Cria um atalho na pasta Inicializar do Windows apontando para o
main_app.py com --minimizado, usando o pythonw (sem janela de console).
Rodar de novo atualiza o atalho. Para desfazer: apagar o atalho.
"""

import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent


def main():
    if sys.platform != "win32":
        print("Autostart é só para Windows.")
        return
    from gerar_icone import gerar

    icone = gerar(RAIZ / "endre.ico")
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    inicializar = (
        Path.home() / "AppData" / "Roaming" / "Microsoft" / "Windows"
        / "Start Menu" / "Programs" / "Startup"
    )
    atalho = inicializar / "ENDRE.lnk"
    alvo = RAIZ / "main_app.py"
    aspas = chr(34)
    script = ";".join([
        "$s = (New-Object -ComObject WScript.Shell).CreateShortcut('" + str(atalho) + "')",
        "$s.TargetPath = '" + str(pythonw) + "'",
        "$s.Arguments = '" + aspas + str(alvo) + aspas + " --minimizado'",
        "$s.WorkingDirectory = '" + str(RAIZ) + "'",
        "$s.IconLocation = '" + str(icone) + "'",
        "$s.Save()",
    ])
    subprocess.run(["powershell", "-Command", script], check=True)
    print("Pronto: o ENDRE vai iniciar com o Windows, minimizado.")
    print("Atalho em:", atalho)


if __name__ == "__main__":
    main()
