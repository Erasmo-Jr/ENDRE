"""Permissões permanentes: ações que o Erasmo liberou de uma vez.

Por padrão toda ação que muda algo pede confirmação na tela. Quando ele
clica "Permitir sempre", aquela ferramenta entra nesta lista (guardada em
data/permissoes.json, fora do Git) e passa a executar direto, ainda com
log. Nas configurações ele pode tirar a permissão quando quiser.
"""

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ARQUIVO = RAIZ / "data" / "permissoes.json"


def _ler():
    if not ARQUIVO.exists():
        return []
    try:
        return json.loads(ARQUIVO.read_text(encoding="utf-8"))
    except Exception:
        return []


def _gravar(permissoes):
    ARQUIVO.parent.mkdir(parents=True, exist_ok=True)
    ARQUIVO.write_text(json.dumps(permissoes, ensure_ascii=False), encoding="utf-8")


def permitida(nome):
    return nome in _ler()


def permitir(nome):
    permissoes = _ler()
    if nome not in permissoes:
        permissoes.append(nome)
        _gravar(permissoes)
    return permissoes


def revogar(nome):
    permissoes = [p for p in _ler() if p != nome]
    _gravar(permissoes)
    return permissoes


def listar():
    return _ler()


def revogar_todas():
    _gravar([])
    return []
