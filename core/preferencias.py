"""Preferências da interface, salvas no disco (o pywebview não guarda localStorage)."""

import json
from pathlib import Path

from .caminhos import RAIZ
ARQUIVO = RAIZ / "data" / "preferencias.json"
PADRAO = {"chamar_por_voz": False, "respostas_faladas": False, "iniciar_minimizado": True, "iniciar_com_windows": True}


def ler():
    try:
        dados = json.loads(ARQUIVO.read_text(encoding="utf-8"))
        return {**PADRAO, **dados}
    except Exception:
        return dict(PADRAO)


def salvar(**mudancas):
    dados = ler()
    for chave, valor in mudancas.items():
        if chave in PADRAO and valor is not None:
            dados[chave] = bool(valor)
    ARQUIVO.parent.mkdir(exist_ok=True)
    ARQUIVO.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    return dados
