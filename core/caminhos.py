"""Onde fica a raiz do projeto — a pasta que guarda data/, logs/ e modelos/.

Rodando pelo Python normal, a raiz é a pasta acima de core/ (onde fica o
main_app.py). Rodando pelo ENDRE.exe (PyInstaller), o código é extraído
para uma pasta temporária do Windows que some ao fechar: se os caminhos
fossem calculados a partir do código, as conversas, a memória, as
permissões e a conta do Google pareceriam vazias no .exe — e o que fosse
salvo lá dentro seria apagado ao fechar. Por isso, no .exe a raiz é
descoberta a partir do próprio executável: ele fica em dist/, dentro da
pasta do projeto, então a raiz é a pasta acima de dist/ (se um dia o .exe
for copiado para outro lugar, a raiz passa a ser a pasta dele).
"""

import sys
from pathlib import Path


def raiz_projeto():
    if getattr(sys, "frozen", False):  # True quando roda pelo .exe
        pasta_exe = Path(sys.executable).resolve().parent
        if (pasta_exe.parent / "main_app.py").exists():
            return pasta_exe.parent
        return pasta_exe
    return Path(__file__).resolve().parent.parent


RAIZ = raiz_projeto()
