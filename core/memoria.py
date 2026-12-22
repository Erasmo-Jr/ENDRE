"""Conhecimento salvo sobre o Erasmo, fora do Git (data/memoria.json).

Instruções permanentes + fatos que ele pede para lembrar ("lembra que...").
Tudo entra no prompt do sistema, então vale em qualquer conversa.
"""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ARQUIVO = RAIZ / "data" / "memoria.json"
PADRAO = {"instrucoes": "", "gerar": True, "fatos": []}


def ler():
    try:
        dados = json.loads(ARQUIVO.read_text(encoding="utf-8"))
        return {**PADRAO, **dados}
    except Exception:
        return dict(PADRAO)


def _gravar(dados):
    ARQUIVO.parent.mkdir(parents=True, exist_ok=True)
    ARQUIVO.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    return dados


def salvar(instrucoes=None, gerar=None):
    dados = ler()
    if instrucoes is not None:
        dados["instrucoes"] = instrucoes.strip()
    if gerar is not None:
        dados["gerar"] = bool(gerar)
    return _gravar(dados)


def adicionar_fato(fato):
    dados = ler()
    fato = fato.strip().rstrip(".")
    if fato and fato not in dados["fatos"]:
        dados["fatos"].append(fato)
        _gravar(dados)
    return dados


def remover_fato(indice):
    dados = ler()
    if 0 <= indice < len(dados["fatos"]):
        dados["fatos"].pop(indice)
        _gravar(dados)
    return dados


def capturar_da_frase(texto):
    """Se ele pedir para lembrar, guarda. Devolve o fato ou None."""
    dados = ler()
    if not dados["gerar"]:
        return None
    limpo = texto.strip()
    baixo = limpo.lower()
    for gatilho in ("lembra que ", "lembre que ", "guarda que ", "anota que "):
        if gatilho in baixo:
            fato = limpo[baixo.index(gatilho) + len(gatilho):].strip()
            if fato:
                adicionar_fato(fato)
                return fato
    return None


def contexto():
    dados = ler()
    partes = []
    if dados["instrucoes"]:
        partes.append("Instruções permanentes do Erasmo: " + dados["instrucoes"])
    if dados["fatos"]:
        partes.append(
            "O que você sabe sobre o Erasmo (conhecimento salvo):\n"
            + "\n".join("- " + fato for fato in dados["fatos"])
        )
    return "\n\n".join(partes)


def exportar_markdown():
    dados = ler()
    linhas = ["# Memória do ENDRE sobre o Erasmo", ""]
    if dados["instrucoes"]:
        linhas += ["## Instruções", dados["instrucoes"], ""]
    linhas.append("## Fatos salvos")
    linhas += ["- " + fato for fato in dados["fatos"]] or ["(nenhum)"]
    return "\n".join(linhas) + "\n"
