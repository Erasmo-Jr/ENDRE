"""Cria atalho do ENDRE cliente na área de trabalho e na inicialização."""

import os
import sys
from pathlib import Path

try:
    import win32com.client
except ImportError:
    os.system(f"{sys.executable} -m pip install pywin32")
    os.system(f"{sys.executable} -m pywin32_postinstall -install")
    import win32com.client

raiz = Path(__file__).resolve().parent
pythonw = Path(sys.executable).with_name("pythonw.exe")
shell = win32com.client.Dispatch("WScript.Shell")

for pasta in [Path.home() / "Desktop",
              Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Startup"]:
    atalho = shell.CreateShortcut(str(pasta / "ENDRE.lnk"))
    atalho.TargetPath = str(pythonw)
    atalho.Arguments = f'"{raiz / "cliente.py"}"'
    atalho.WorkingDirectory = str(raiz)
    icone = raiz / "endre.ico"
    if icone.exists():
        atalho.IconLocation = str(icone)
    atalho.save()
    print("Atalho criado em", pasta)
