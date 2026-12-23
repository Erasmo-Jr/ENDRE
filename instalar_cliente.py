"""Cria atalho do ENDRE cliente na área de trabalho e na inicialização.

O atalho da inicialização abre minimizado, igual ao aplicativo do PC
principal; o da área de trabalho abre na tela. Também instala o que o
cliente precisa (janela e microfone) se ainda faltar.
"""

import os
import sys
from pathlib import Path

for modulo, pacote in [("webview", "pywebview"), ("sounddevice", "sounddevice")]:
    try:
        __import__(modulo)
    except ImportError:
        os.system(f"{sys.executable} -m pip install {pacote}")

try:
    import win32com.client
except ImportError:
    os.system(f"{sys.executable} -m pip install pywin32")
    os.system(f"{sys.executable} -m pywin32_postinstall -install")
    import win32com.client

raiz = Path(__file__).resolve().parent
pythonw = Path(sys.executable).with_name("pythonw.exe")
shell = win32com.client.Dispatch("WScript.Shell")

atalhos = [
    (Path.home() / "Desktop", ""),
    (Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Startup",
     " --minimizado"),
]
for pasta, extra in atalhos:
    atalho = shell.CreateShortcut(str(pasta / "ENDRE.lnk"))
    atalho.TargetPath = str(pythonw)
    atalho.Arguments = f'"{raiz / "cliente.py"}"{extra}'
    atalho.WorkingDirectory = str(raiz)
    icone = raiz / "endre.ico"
    if icone.exists():
        atalho.IconLocation = str(icone)
    atalho.save()
    print("Atalho criado em", pasta)
