"""Plugins do ENDRE: grupos de ferramentas ligáveis/desligáveis.

Guardado em data/plugins.json, fora do Git. Desligar um grupo tira as
ferramentas dele da mão do modelo.
"""
import json
from pathlib import Path

from .caminhos import RAIZ
ARQUIVO = RAIZ / "data" / "plugins.json"
GRUPOS = {
    "arquivos": ["listar_pasta", "ler_arquivo", "escrever_arquivo", "abrir_pasta", "criar_pasta", "mover_arquivo"],
    "git": ["git_status", "git_log", "git_commit", "git_push", "listar_repositorios", "ler_repositorio"],
    "google": ["ler_emails", "proximos_eventos", "enviar_email", "criar_evento"],
    "abrir": ["abrir_programa", "abrir_site", "controlar_pc", "status_pc"],
}
PADRAO = {grupo: True for grupo in GRUPOS}


def ler():
    try:
        return {**PADRAO, **json.loads(ARQUIVO.read_text(encoding="utf-8"))}
    except Exception:
        return dict(PADRAO)


def definir(grupo, ativo):
    dados = ler()
    if grupo in GRUPOS:
        dados[grupo] = bool(ativo)
        ARQUIVO.parent.mkdir(parents=True, exist_ok=True)
        ARQUIVO.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    return dados


def ferramenta_ativa(nome):
    dados = ler()
    return all(dados[grupo] for grupo, nomes in GRUPOS.items() if nome in nomes)
