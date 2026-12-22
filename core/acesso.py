"""Acesso ao sistema de arquivos, fora do Git (data/acesso.json).

Interruptor geral + pastas bloqueadas que o ENDRE nunca vê nem usa.
"""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ARQUIVO = RAIZ / "data" / "acesso.json"
PADRAO = {"ativo": True, "pastas_bloqueadas": []}


def ler():
    try:
        return {**PADRAO, **json.loads(ARQUIVO.read_text(encoding="utf-8"))}
    except Exception:
        return dict(PADRAO)


def _gravar(dados):
    ARQUIVO.parent.mkdir(parents=True, exist_ok=True)
    ARQUIVO.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    return dados


def definir_ativo(ativo):
    dados = ler()
    dados["ativo"] = bool(ativo)
    return _gravar(dados)


def adicionar_pasta(pasta):
    dados = ler()
    pasta = pasta.strip()
    if pasta and pasta not in dados["pastas_bloqueadas"]:
        dados["pastas_bloqueadas"].append(pasta)
        _gravar(dados)
    return dados


def remover_pasta(indice):
    dados = ler()
    if 0 <= indice < len(dados["pastas_bloqueadas"]):
        dados["pastas_bloqueadas"].pop(indice)
        _gravar(dados)
    return dados


def caminho_bloqueado(alvo):
    """True se o acesso está desligado ou o caminho cai numa pasta bloqueada."""
    dados = ler()
    if not dados["ativo"]:
        return True
    alvo = Path(alvo).resolve()
    for pasta in dados["pastas_bloqueadas"]:
        bloqueada = Path(pasta).expanduser()
        if not bloqueada.is_absolute():
            bloqueada = RAIZ / bloqueada
        bloqueada = bloqueada.resolve()
        if alvo == bloqueada or bloqueada in alvo.parents:
            return True
    return False
