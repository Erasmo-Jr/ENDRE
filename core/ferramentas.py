"""Ferramentas do ENDRE: o que ele pode fazer no PC, além de conversar.

Leitura é livre: listar pastas, ler arquivos, olhar o Git. Escrita
(escrever arquivo, commit, push) só executa com a confirmação do Erasmo
na tela — o Engine segura essas ações como pendentes — e toda ação
confirmada fica registrada em logs/acoes.log.

Segurança: caminhos ficam dentro da pasta do usuário, e arquivos de
credencial (.env, chaves, senhas) são recusados mesmo em leitura.
"""

import json
import subprocess
from datetime import datetime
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
    {
        "type": "function",
        "function": {
            "name": "escrever_arquivo",
            "description": "Cria ou sobrescreve um arquivo de texto dentro da pasta do projeto ENDRE. Exige confirmação do Erasmo.",
            "parameters": {
                "type": "object",
                "properties": {
                    "caminho": {"type": "string", "description": "Caminho relativo ao projeto, ex.: notas.txt"},
                    "conteudo": {"type": "string", "description": "Conteúdo completo do arquivo."},
                },
                "required": ["caminho", "conteudo"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_commit",
            "description": "Faz commit de todas as alterações do projeto ENDRE. Exige confirmação do Erasmo.",
            "parameters": {
                "type": "object",
                "properties": {
                    "mensagem": {"type": "string", "description": "Mensagem do commit."}
                },
                "required": ["mensagem"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_push",
            "description": "Envia os commits do projeto ENDRE para o GitHub. Exige confirmação do Erasmo.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]

# Ferramentas que mudam alguma coisa: nunca executam sem confirmação.
ESCRITA = {"escrever_arquivo", "git_commit", "git_push"}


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


def _git(*args, timeout=15):
    resultado = subprocess.run(
        ["git", *args],
        cwd=RAIZ_PROJETO,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    return (resultado.stdout or resultado.stderr).strip() or "(sem saída)"


def git_status():
    return _git("status", "--short", "--branch")


def git_log(quantidade=5):
    return _git("log", "--oneline", f"-{max(1, min(int(quantidade or 5), 20))}")


def escrever_arquivo(caminho, conteudo):
    alvo = _caminho_seguro(caminho)
    if RAIZ_PROJETO.resolve() not in alvo.parents:
        return "Escrita permitida só dentro da pasta do projeto ENDRE."
    if any(parte in alvo.parts for parte in (".git", "data", "logs", "modelos")):
        return "Essa pasta é protegida e não pode ser escrita pelo ENDRE."
    alvo.parent.mkdir(parents=True, exist_ok=True)
    alvo.write_text(conteudo, encoding="utf-8")
    return f"Arquivo escrito: {alvo.relative_to(RAIZ_PROJETO)} ({len(conteudo)} caracteres)"


def git_commit(mensagem):
    _git("add", "-A")
    return _git("commit", "-m", mensagem)


def git_push():
    # Push pode abrir a tela de login do GitHub na primeira vez: espera mais.
    return _git("push", timeout=180)


def descrever_acao(nome, argumentos):
    """Texto curto da ação pendente, para o Erasmo confirmar na tela."""
    argumentos = argumentos or {}
    if nome == "escrever_arquivo":
        previa = (argumentos.get("conteudo") or "")[:300]
        return f"Escrever o arquivo {argumentos.get('caminho')}:\n{previa}"
    if nome == "git_commit":
        return f"Fazer commit de tudo com a mensagem: {argumentos.get('mensagem')}"
    if nome == "git_push":
        return "Enviar os commits para o GitHub (git push)"
    return nome


def registrar_log(nome, argumentos, resultado):
    pasta = RAIZ_PROJETO / "logs"
    pasta.mkdir(exist_ok=True)
    linha = {
        "quando": datetime.now().isoformat(timespec="seconds"),
        "ferramenta": nome,
        "argumentos": argumentos,
        "resultado": str(resultado)[:500],
    }
    with open(pasta / "acoes.log", "a", encoding="utf-8") as arquivo:
        arquivo.write(json.dumps(linha, ensure_ascii=False) + "\n")


_FUNCOES = {
    "listar_pasta": listar_pasta,
    "ler_arquivo": ler_arquivo,
    "git_status": git_status,
    "git_log": git_log,
    "escrever_arquivo": escrever_arquivo,
    "git_commit": git_commit,
    "git_push": git_push,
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
    "o que tem na", "status do", "cria", "escreve", "salva", "edita",
    "push", "github", "manda pro", "anota",
)


def parece_precisar_ferramenta(texto):
    limpo = texto.lower()
    return any(pista in limpo for pista in _PISTAS)


_VERBOS_ESCRITA = ("cria", "escreve", "salva", "edita", "commit", "push", "anota")


def intencao_de_escrita(texto):
    """Pedido claro de ação: criar/escrever arquivo, commit ou push."""
    limpo = texto.lower()
    escrever = any(v in limpo for v in ("cria", "escreve", "salva", "edita", "anota")) and any(
        alvo in limpo for alvo in ("arquivo", ".txt", ".md", ".py")
    )
    git = ("commit" in limpo or "push" in limpo) and any(
        v in limpo for v in ("faz", "manda", "envia", "sobe", "commita")
    )
    return escrever or git


def ferramenta_esperada(texto):
    """Qual ferramenta de escrita o pedido pede, para não trocar as bolas."""
    limpo = texto.lower()
    if any(v in limpo for v in ("cria", "escreve", "salva", "edita", "anota")) and any(
        alvo in limpo for alvo in ("arquivo", ".txt", ".md", ".py")
    ):
        return "escrever_arquivo"
    if "push" in limpo or "github" in limpo:
        return "git_push"
    if "commit" in limpo:
        return "git_commit"
    return None
