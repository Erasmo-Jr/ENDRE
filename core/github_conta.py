"""Leitura dos repositórios públicos do Erasmo no GitHub, sem token.

API pública do GitHub: lista repositórios, arquivos e conteúdo.
Privado não aparece — para esses, o ENDRE lê a cópia local clonada.
"""
import base64
import json
import urllib.error
import urllib.error
import urllib.request

USUARIO = "Erasmo-Jr"
API = "https://api.github.com"


def _get(caminho):
    pedido = urllib.request.Request(
        API + caminho,
        headers={"User-Agent": "ENDRE/1.0", "Accept": "application/vnd.github+json"},
    )
    try:
        with urllib.request.urlopen(pedido, timeout=15) as resposta:
            return json.loads(resposta.read().decode("utf-8"))
    except urllib.error.HTTPError as erro:
        if erro.code == 403:
            raise ValueError(
                "GitHub limitou as consultas sem login por agora (60 por hora). "
                "Tente mais tarde ou leia a cópia local do projeto."
            ) from erro
        if erro.code == 404:
            raise ValueError("Repositório não encontrado (ou é privado).") from erro
        raise


def listar_repositorios():
    repos = _get(f"/users/{USUARIO}/repos?per_page=100&sort=updated")
    linhas = [
        f"- {repo['name']} ({repo.get('language') or 'sem linguagem'}, "
        f"atualizado em {repo['updated_at'][:10]})"
        + (f": {repo['description']}" if repo.get("description") else "")
        for repo in repos
    ]
    return f"Repositórios públicos de {USUARIO} no GitHub:\n" + "\n".join(linhas)


def ler_repositorio(nome, caminho=""):
    nome = (nome or "").strip().strip("/")
    if not nome:
        return listar_repositorios()
    if caminho:
        dados = _get(f"/repos/{USUARIO}/{nome}/contents/{caminho}")
        if isinstance(dados, list):
            itens = [
                f"[{'pasta' if item['type'] == 'dir' else 'arquivo'}] {item['name']}"
                for item in dados
            ]
            return f"Conteúdo de {nome}/{caminho}:\n" + "\n".join(itens)
        texto = base64.b64decode(dados.get("content", "")).decode("utf-8", "ignore")
        return texto[:8000]
    repo = _get(f"/repos/{USUARIO}/{nome}")
    arvore = _get(f"/repos/{USUARIO}/{nome}/git/trees/{repo['default_branch']}?recursive=1")
    arquivos = [
        item["path"] for item in arvore.get("tree", []) if item["type"] == "blob"
    ][:80]
    return (
        f"Repositório {nome}: {repo.get('description') or 'sem descrição'}\n"
        f"Linguagem: {repo.get('language') or '—'} · branch {repo['default_branch']}\n"
        "Arquivos:\n" + "\n".join("- " + arquivo for arquivo in arquivos)
    )
