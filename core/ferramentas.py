"""Ferramentas do ENDRE: o que ele pode fazer no PC, além de conversar.

Primeiro pacote, só leitura: listar pastas, ler arquivos de texto e olhar
o Git do projeto. Nada aqui altera, apaga ou envia coisa alguma — ações
que mudam o PC ou contas entram depois, sempre com confirmação do Erasmo
e registro em log, como foi planejado desde o começo do projeto.

Segurança: caminhos ficam dentro da pasta do usuário, e arquivos de
credencial (.env, chaves, senhas) são recusados mesmo em leitura.
"""

import subprocess
from pathlib import Path

RAIZ_PROJETO = Path(__file__).resolve().parent.parent
PASTA_USUARIO = Path.home()

_BLOQUEADOS = (".ssh", ".env", "credential", "senha", "password", "token", ".pem", ".key")

DEFINICOES = [
    {
        "type": "function",
        "function": {
            "name": "listar_pasta",
            "description": "Lista os arquivos e pastas de um caminho no computador do Erasmo.",
            "parameters": {
                "type": "object",
                "properties": {
                    "caminho": {
                        "type": "string",
                        "description": "Caminho da pasta. Vazio ou '.' = pasta do projeto ENDRE.",
                    }
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ler_arquivo",
            "description": "Lê o conteúdo de um arquivo de texto do computador do Erasmo.",
            "parameters": {
                "type": "object",
                "properties": {
                    "caminho": {"type": "string", "description": "Caminho do arquivo."}
                },
                "required": ["caminho"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_status",
            "description": "Mostra o estado do Git do projeto ENDRE (branch e arquivos alterados).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_log",
            "description": "Mostra os commits mais recentes do projeto ENDRE.",
            "parameters": {
                "type": "object",
                "properties": {
                    "quantidade": {
                        "type": "integer",
                        "description": "Quantos commits mostrar (padrão 5).",
                    }
                },
            },
        },
    },
]


def _caminho_seguro(caminho):
    """Resolve o caminho e garante que fica na pasta do usuário, sem credenciais."""
    bruto = (caminho or ".").strip()
    alvo = Path(bruto).expanduser()
    if not alvo.is_absolute():
        alvo = RAIZ_PROJETO / alvo
    alvo = alvo.resolve()
    if PASTA_USUARIO.resolve() not in alvo.parents and alvo != PASTA_USUARIO.resolve():
        raise ValueError("caminho fora da pasta do usuário")
    if any(parte in str(alvo).lower() for parte in _BLOQUEADOS):
        raise ValueError("arquivo de credencial: leitura recusada")
    return alvo


def listar_pasta(caminho="."):
    alvo = _caminho_seguro(caminho)
    if not alvo.is_dir():
        return f"Não é uma pasta: {alvo}"
    itens = sorted(alvo.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
    linhas = [f"{'[pasta]' if p.is_dir() else '[arquivo]'} {p.name}" for p in itens[:100]]
    return f"Conteúdo de {alvo}:\n" + "\n".join(linhas)


def ler_arquivo(caminho):
    alvo = _caminho_seguro(caminho)
    if not alvo.is_file():
        return f"Arquivo não encontrado: {alvo}"
    texto = alvo.read_text(encoding="utf-8", errors="ignore")
    if len(texto) > 8000:
        texto = texto[:8000] + "\n... (cortado em 8000 caracteres)"
    return texto


def _git(*args):
    resultado = subprocess.run(
        ["git", *args], cwd=RAIZ_PROJETO, capture_output=True, text=True, timeout=15
    )
    return (resultado.stdout or resultado.stderr).strip() or "(sem saída)"


def git_status():
    return _git("status", "--short", "--branch")


def git_log(quantidade=5):
    return _git("log", "--oneline", f"-{max(1, min(int(quantidade or 5), 20))}")


_FUNCOES = {
    "listar_pasta": listar_pasta,
    "ler_arquivo": ler_arquivo,
    "git_status": git_status,
    "git_log": git_log,
}


def executar(nome, argumentos):
    """Executa uma ferramenta pelo nome e devolve o resultado em texto."""
    funcao = _FUNCOES.get(nome)
    if funcao is None:
        return f"Ferramenta desconhecida: {nome}"
    try:
        return str(funcao(**(argumentos or {})))
    except Exception as erro:
        return f"Erro na ferramenta {nome}: {erro}"


_PISTAS = (
    "git", "commit", "arquivo", "pasta", "projeto", "meu pc", "computador",
    "lista os", "listar", "lê o", "le o", "ler o", "abre o arquivo",
    "o que tem na", "status do",
)


def parece_precisar_ferramenta(texto):
    limpo = texto.lower()
    return any(pista in limpo for pista in _PISTAS)
