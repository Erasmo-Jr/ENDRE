"""Ferramentas do ENDRE: o que ele pode fazer no PC, além de conversar.

Leitura é livre: listar pastas, ler arquivos, olhar o Git. Escrita
(escrever arquivo, commit, push) só executa com a confirmação do Erasmo
na tela — o Engine segura essas ações como pendentes — e toda ação
confirmada fica registrada em logs/acoes.log.

Segurança: caminhos ficam dentro da pasta do usuário, e arquivos de
credencial (.env, chaves, senhas) são recusados mesmo em leitura.
"""

import json
import re
import subprocess
from datetime import datetime
from pathlib import Path

from . import acesso, github_conta, imagens, plugins, vagas, videos

from . import google_contas

from .caminhos import RAIZ
RAIZ_PROJETO = RAIZ
PASTA_USUARIO = Path.home()

_BLOQUEADOS = (".ssh", ".env", "credential", "senha", "password", "token", ".pem", ".key")

DEFINICOES = [
    {
        "type": "function",
        "function": {
            "name": "listar_pasta",
            "description": "Lista os arquivos e pastas de um caminho no computador do Erasmo. Os projetos dele ficam ao lado do ENDRE: use .. para ver todos, ou ../nome-do-projeto para um específico.",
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
            "description": "Mostra o estado do Git de um projeto (branch e arquivos alterados). Sem caminho, é o ENDRE; com caminho, outro projeto do Erasmo, ex.: ../cadastro-fullstack.",
            "parameters": {"type": "object", "properties": {"caminho": {"type": "string", "description": "Pasta do projeto, relativa ao ENDRE ou absoluta. Opcional."}}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_log",
            "description": "Mostra os commits mais recentes de um projeto. Sem caminho, é o ENDRE; com caminho, outro projeto do Erasmo.",
            "parameters": {
                "type": "object",
                "properties": {
                    "quantidade": {
                        "type": "integer",
                        "description": "Quantos commits mostrar (padrão 5).",
                    },
                    "caminho": {"type": "string", "description": "Pasta do projeto. Opcional."}
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "escrever_arquivo",
            "description": "Cria ou sobrescreve um arquivo de texto num projeto do Erasmo (ENDRE ou vizinho, ex.: ../cadastro-fullstack/main.py). Exige confirmação dele.",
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
            "description": "Faz commit de todas as alterações de um projeto (ENDRE ou vizinho via caminho, ex.: ../cadastro-fullstack). Exige confirmação do Erasmo.",
            "parameters": {
                "type": "object",
                "properties": {
                    "mensagem": {"type": "string", "description": "Mensagem do commit."},
                    "caminho": {"type": "string", "description": "Pasta do projeto. Opcional."}
                },
                "required": ["mensagem"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_push",
            "description": "Envia os commits de um projeto para o GitHub. Exige confirmação do Erasmo.",
            "parameters": {"type": "object", "properties": {"caminho": {"type": "string", "description": "Pasta do projeto. Opcional."}}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ler_emails",
            "description": "Lê os e-mails recentes do Gmail do Erasmo.",
            "parameters": {
                "type": "object",
                "properties": {
                    "quantidade": {"type": "integer", "description": "Quantos e-mails (padrão 5)."},
                    "busca": {"type": "string", "description": "Busca opcional, ex.: from:empresa."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "proximos_eventos",
            "description": "Mostra os próximos eventos da Google Agenda do Erasmo.",
            "parameters": {
                "type": "object",
                "properties": {
                    "dias": {"type": "integer", "description": "Quantos dias à frente (padrão 7)."}
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "enviar_email",
            "description": "Envia um e-mail pelo Gmail do Erasmo. Exige confirmação dele.",
            "parameters": {
                "type": "object",
                "properties": {
                    "para": {"type": "string", "description": "E-mail do destinatário."},
                    "assunto": {"type": "string"},
                    "texto": {"type": "string", "description": "Corpo do e-mail."},
                },
                "required": ["para", "assunto", "texto"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "criar_evento",
            "description": "Cria um evento na Google Agenda do Erasmo. Exige confirmação dele.",
            "parameters": {
                "type": "object",
                "properties": {
                    "titulo": {"type": "string"},
                    "inicio": {"type": "string", "description": "Início em ISO, ex.: 2026-12-23T14:00:00-03:00"},
                    "fim": {"type": "string", "description": "Fim em ISO (opcional, padrão 1 hora)."},
                    "descricao": {"type": "string"},
                },
                "required": ["titulo", "inicio"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "listar_repositorios",
            "description": "Lista todos os repositórios públicos do Erasmo no GitHub (Erasmo-Jr).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ler_repositorio",
            "description": "Lê um repositório público do Erasmo no GitHub: sem caminho mostra descrição e arquivos; com caminho lê uma pasta ou arquivo, ex.: nome=cadastro-fullstack, caminho=main.py.",
            "parameters": {
                "type": "object",
                "properties": {
                    "nome": {"type": "string", "description": "Nome do repositório."},
                    "caminho": {"type": "string", "description": "Arquivo ou pasta dentro dele. Opcional."},
                },
                "required": ["nome"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "abrir_programa",
            "description": "Abre um programa conhecido no computador do Erasmo. Exige confirmação dele.",
            "parameters": {"type": "object", "properties": {"nome": {"type": "string"}}, "required": ["nome"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "status_pc",
            "description": "Mostra CPU, RAM, GPU (uso, VRAM e temperatura) e espaço em disco do PC do Erasmo. Só leitura.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "abrir_pasta",
            "description": "Abre uma pasta conhecida no Explorador: downloads, documentos, area de trabalho, imagens, musicas, videos ou caminho. Exige confirmação.",
            "parameters": {"type": "object", "properties": {"nome": {"type": "string"}}, "required": ["nome"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "criar_pasta",
            "description": "Cria uma pasta no computador do Erasmo, dentro da pasta dele. Exige confirmação.",
            "parameters": {"type": "object", "properties": {"caminho": {"type": "string"}}, "required": ["caminho"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "mover_arquivo",
            "description": "Move ou renomeia um arquivo/pasta dentro da pasta do Erasmo. Exige confirmação.",
            "parameters": {"type": "object", "properties": {"origem": {"type": "string"}, "destino": {"type": "string"}}, "required": ["origem", "destino"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "controlar_pc",
            "description": "Controla volume, mídia e bloqueio do PC do Erasmo. Ações: aumentar_volume, diminuir_volume, mudo, pausar, tocar, proxima, anterior, bloquear. Exige confirmação dele.",
            "parameters": {"type": "object", "properties": {"acao": {"type": "string"}}, "required": ["acao"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "buscar_vagas",
            "description": "Busca vagas de candidatura simplificada no LinkedIn, pelas escolhas da tela de Candidaturas. Só leitura.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "preparar_candidatura",
            "description": "Prepara a candidatura do Erasmo numa vaga do LinkedIn: monta o texto e abre a vaga no navegador para ele clicar em Candidatura simplificada. Exige confirmação dele.",
            "parameters": {
                "type": "object",
                "properties": {
                    "cargo": {"type": "string"},
                    "empresa": {"type": "string"},
                    "link": {"type": "string", "description": "Link da vaga no LinkedIn."},
                },
                "required": ["cargo", "empresa", "link"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "gerar_imagem",
            "description": "Cria uma imagem localmente na GPU do Erasmo a partir da descricao e salva na biblioteca. Use quando ele pedir imagem, desenho ou foto.",
            "parameters": {"type": "object", "properties": {"descricao": {"type": "string"}}, "required": ["descricao"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "gerar_video",
            "description": "Cria um vídeo curto localmente na GPU do Erasmo a partir da descricao e salva na biblioteca. Use quando ele pedir vídeo, clipe ou animação.",
            "parameters": {"type": "object", "properties": {"descricao": {"type": "string"}}, "required": ["descricao"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "abrir_site",
            "description": "Abre um site conhecido ou endereço no navegador do Erasmo. Exige confirmação dele.",
            "parameters": {"type": "object", "properties": {"endereco": {"type": "string"}}, "required": ["endereco"]},
        },
    },
]


# Ferramentas que mudam alguma coisa: nunca executam sem confirmação.
ESCRITA = {"preparar_candidatura", "escrever_arquivo", "git_commit", "git_push", "enviar_email", "criar_evento", "abrir_programa", "abrir_site", "controlar_pc", "abrir_pasta", "criar_pasta", "mover_arquivo"}

# Argumentos sem os quais a ação não faz sentido (modelo às vezes chama vazio).
OBRIGATORIOS = {
    "preparar_candidatura": ["cargo", "empresa", "link"],
    "escrever_arquivo": ["caminho", "conteudo"],
    "git_commit": ["mensagem"],
    "enviar_email": ["para", "assunto", "texto"],
    "criar_evento": ["titulo", "inicio"],
    "abrir_programa": ["nome"],
    "abrir_site": ["endereco"],
    "controlar_pc": ["acao"],
    "abrir_pasta": ["nome"],
    "criar_pasta": ["caminho"],
    "mover_arquivo": ["origem", "destino"],
}


def argumentos_validos(nome, argumentos):
    obrigatorios = OBRIGATORIOS.get(nome, [])
    argumentos = argumentos or {}
    return all(str(argumentos.get(campo) or "").strip() for campo in obrigatorios)


def _caminho_seguro(caminho):
    """Resolve o caminho e garante que fica na pasta do usuário, sem credenciais."""
    bruto = (caminho or ".").strip()
    # "../projeto/arquivo" e "./projeto/arquivo" são o projeto vizinho:
    # tira o prefixo para não subir um nível a mais.
    while bruto.startswith(("../", "./")):
        bruto = bruto[3:] if bruto.startswith("../") else bruto[2:]
    alvo = Path(bruto).expanduser()
    if not alvo.is_absolute():
        # Relativo resolve ao lado do ENDRE (pasta dos projetos), não dentro
        # dele: "cadastro-fullstack/banco.py" é o projeto vizinho.
        alvo = RAIZ_PROJETO.parent / alvo
    alvo = alvo.resolve()
    if PASTA_USUARIO.resolve() not in alvo.parents and alvo != PASTA_USUARIO.resolve():
        raise ValueError("caminho fora da pasta do usuário")
    if acesso.caminho_bloqueado(alvo):
        raise ValueError("acesso ao sistema desligado ou pasta bloqueada nas configurações")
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


def _git(*args, timeout=15, cwd=None):
    resultado = subprocess.run(
        ["git", *args],
        cwd=cwd or RAIZ_PROJETO,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    return (resultado.stdout or resultado.stderr).strip() or "(sem saída)"


def _pasta_projeto(caminho):
    if not caminho:
        return RAIZ_PROJETO
    return _caminho_seguro(caminho)


def git_status(caminho=None):
    return _git("status", "--short", "--branch", cwd=_pasta_projeto(caminho))


def git_log(quantidade=5, caminho=None):
    return _git(
        "log", "--oneline", f"-{max(1, min(int(quantidade or 5), 20))}",
        cwd=_pasta_projeto(caminho),
    )


def escrever_arquivo(caminho, conteudo):
    alvo = _caminho_seguro(caminho)
    pasta_projetos = RAIZ_PROJETO.resolve().parent
    if pasta_projetos not in alvo.parents:
        return "Escrita permitida só dentro dos seus projetos (ao lado do ENDRE)."
    if any(parte in alvo.parts for parte in (".git", "data", "logs", "modelos")):
        return "Essa pasta é protegida e não pode ser escrita pelo ENDRE."
    # Raiz do problema: código Python quebrado não entra no projeto.
    if alvo.suffix == ".py":
        try:
            compile(conteudo, str(alvo), "exec")
        except SyntaxError as erro:
            return (
                f"Não escrevi {alvo.name}: o código tem erro de sintaxe "
                f"(linha {erro.lineno}: {erro.msg}). Corrija e tente de novo."
            )
    alvo.parent.mkdir(parents=True, exist_ok=True)
    alvo.write_text(conteudo, encoding="utf-8")
    return f"Arquivo escrito: {alvo.relative_to(pasta_projetos)} ({len(conteudo)} caracteres)"


def testar_codigo(caminho):
    """Autoteste: compila e importa o módulo para pegar erro de sintaxe
    e de import, sem executar o programa inteiro."""
    alvo = _caminho_seguro(caminho)
    if not alvo.is_file():
        return f"Arquivo não encontrado: {alvo}"
    if alvo.suffix != ".py":
        return f"{alvo.name} não é Python; nada para testar."
    codigo = alvo.read_text(encoding="utf-8", errors="ignore")
    try:
        compile(codigo, str(alvo), "exec")
    except SyntaxError as erro:
        return f"Erro de sintaxe em {alvo.name} (linha {erro.lineno}: {erro.msg})."
    import importlib.util
    import sys
    nome_modulo = f"_teste_endre_{alvo.stem}"
    sys.path.insert(0, str(alvo.parent))
    try:
        spec = importlib.util.spec_from_file_location(nome_modulo, alvo)
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
    except Exception as erro:
        return f"{alvo.name} compila, mas quebra ao importar: {type(erro).__name__}: {erro}"
    finally:
        sys.path.remove(str(alvo.parent))
        sys.modules.pop(nome_modulo, None)
    return f"{alvo.name} passou no autoteste: compila e importa sem erro."


def git_commit(mensagem, caminho=None):
    pasta = _pasta_projeto(caminho)
    _git("add", "-A", cwd=pasta)
    return _git("commit", "-m", mensagem, cwd=pasta)


def git_push(caminho=None):
    # Push pode abrir a tela de login do GitHub na primeira vez: espera mais.
    return _git("push", timeout=180, cwd=_pasta_projeto(caminho))


def descrever_acao(nome, argumentos):
    """Texto curto da ação pendente, para o Erasmo confirmar na tela."""
    argumentos = argumentos or {}
    if nome == "escrever_arquivo":
        previa = (argumentos.get("conteudo") or "")[:300]
        return f"Escrever o arquivo {argumentos.get('caminho')}:\n{previa}"
    if nome == "git_commit":
        return f"Fazer commit em {argumentos.get('caminho') or 'ENDRE'} com a mensagem: {argumentos.get('mensagem')}"
    if nome == "git_push":
        return f"Enviar os commits de {argumentos.get('caminho') or 'ENDRE'} para o GitHub (git push)"
    if nome == "enviar_email":
        return (
            f"Enviar e-mail para {argumentos.get('para')}\n"
            f"Assunto: {argumentos.get('assunto')}\n\n{argumentos.get('texto')}"
        )
    if nome == "abrir_programa":
        return f"Abrir o programa: {argumentos.get('nome', '')}"
    if nome == "preparar_candidatura":
        return f"Preparar candidatura: {argumentos.get('cargo')} na {argumentos.get('empresa')} (abre a vaga no navegador)"
    if nome == "abrir_site":
        return f"Abrir o site: {argumentos.get('endereco', '')}"
    if nome == "controlar_pc":
        return f"Controlar o PC: {argumentos.get('acao', '')}"
    if nome == "abrir_pasta":
        return f"Abrir a pasta: {argumentos.get('nome', '')}"
    if nome == "criar_pasta":
        return f"Criar a pasta: {argumentos.get('caminho', '')}"
    if nome == "mover_arquivo":
        return f"Mover {argumentos.get('origem', '')} para {argumentos.get('destino', '')}"
    if nome == "criar_evento":
        return f"Criar evento na agenda: {argumentos.get('titulo')} em {argumentos.get('inicio')}"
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


PROGRAMAS = {
    "bloco de notas": "notepad",
    "calculadora": "calc",
    "explorador de arquivos": "explorer",
    "explorador": "explorer",
    "chrome": "chrome",
    "navegador": "chrome",
    "navegador_web": "chrome",
    "navegador web": "chrome",
    "google chrome": "chrome",
    "browser": "chrome",
    "spotify": "spotify",
    "discord": "discord",
    "steam": "steam",
    "vs code": "code",
    "vscode": "code",
    "pycharm": "pycharm64",
    "paint": "mspaint",
    "terminal": "wt",
    "prompt de comando": "cmd",
    "powershell": "powershell",
}

SITES = {
    "youtube": "https://www.youtube.com",
    "github": "https://github.com",
    "gmail": "https://mail.google.com",
    "google": "https://www.google.com",
    "google agenda": "https://calendar.google.com",
    "agenda": "https://calendar.google.com",
    "whatsapp": "https://web.whatsapp.com",
    "linkedin": "https://www.linkedin.com",
    "chatgpt": "https://chatgpt.com",
    "claude": "https://claude.ai",
}


def abrir_programa(nome):
    """Abre um programa conhecido pelo nome. Escrita: confirmação antes."""
    import shutil
    import subprocess

    chave = nome.strip().lower()
    comando = PROGRAMAS.get(chave, chave)
    caminho = shutil.which(comando)
    if not caminho and comando not in PROGRAMAS.values():
        return f"Não conheço o programa '{nome}'. Conheço: {', '.join(sorted(PROGRAMAS))}."
    subprocess.Popen([caminho or comando], shell=False)
    return f"Programa aberto: {nome}"


def abrir_site(endereco):
    """Abre um site no navegador padrão. Escrita: confirmação antes."""
    import webbrowser

    chave = endereco.strip().lower()
    url = SITES.get(chave)
    if not url:
        if chave.startswith(("http://", "https://")):
            url = endereco.strip()
        elif "." in chave and " " not in chave:
            url = "https://" + chave
        else:
            return f"Não conheço o site '{endereco}'. Conheço: {', '.join(sorted(SITES))}."
    webbrowser.open(url)
    return f"Site aberto: {url}"


_TECLAS_MIDIA = {
    "aumentar_volume": 0xAF, "diminuir_volume": 0xAE, "mudo": 0xAD,
    "pausar": 0xB3, "tocar": 0xB3, "proxima": 0xB0, "anterior": 0xB1,
}


def controlar_pc(acao):
    """Volume, mídia e bloqueio via teclas do Windows. Escrita: confirmação."""
    import ctypes
    import sys

    if sys.platform != "win32":
        return "Controle do PC só funciona no Windows."
    chave = acao.strip().lower().replace(" ", "_")
    if chave == "bloquear":
        ctypes.windll.user32.LockWorkStation()
        return "PC bloqueado."
    tecla = _TECLAS_MIDIA.get(chave)
    if tecla is None:
        return f"Ação desconhecida: {acao}. Conheço: {', '.join(sorted(_TECLAS_MIDIA))}, bloquear."
    vezes = 5 if "volume" in chave else 1
    for _ in range(vezes):
        ctypes.windll.user32.keybd_event(tecla, 0, 0, 0)
        ctypes.windll.user32.keybd_event(tecla, 0, 2, 0)
    return f"Feito: {chave.replace('_', ' ')}."


PASTAS_CONHECIDAS = {
    "downloads": "Downloads", "documentos": "Documents",
    "area de trabalho": "Desktop", "área de trabalho": "Desktop",
    "imagens": "Pictures", "musicas": "Music", "músicas": "Music",
    "videos": "Videos", "vídeos": "Videos",
}


def abrir_pasta(nome):
    """Abre pasta conhecida no Explorador. Escrita: confirmação antes."""
    import os
    import subprocess
    import sys

    chave = nome.strip().lower()
    if chave in PASTAS_CONHECIDAS:
        alvo = Path.home() / PASTAS_CONHECIDAS[chave]
    else:
        alvo = _caminho_seguro(nome)
    if not alvo.exists():
        return f"Pasta não encontrada: {nome}"
    if sys.platform == "win32":
        os.startfile(alvo)
    else:
        subprocess.Popen(["xdg-open", str(alvo)])
    return f"Pasta aberta: {alvo}"


def criar_pasta(caminho):
    """Cria pasta dentro da pasta do usuário. Escrita: confirmação antes."""
    alvo = _caminho_seguro(caminho)
    alvo.mkdir(parents=True, exist_ok=True)
    return f"Pasta criada: {alvo}"


def mover_arquivo(origem, destino):
    """Move/renomeia dentro da pasta do usuário. Escrita: confirmação antes."""
    import shutil

    de = _caminho_seguro(origem)
    para = _caminho_seguro(destino)
    if not de.exists():
        return f"Não achei: {origem}"
    if para.exists():
        return f"Já existe algo em {destino}; não sobrescrevi."
    para.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(de), str(para))
    return f"Movido: {de} -> {para}"


def status_pc():
    """CPU, RAM, GPU e disco, sem biblioteca nova. Só leitura."""
    import os
    import shutil
    import subprocess
    import time

    linhas = []
    try:
        import ctypes

        class Memoria(ctypes.Structure):
            _fields_ = [("tamanho", ctypes.c_ulong), ("uso", ctypes.c_ulong),
                        ("total_fisica", ctypes.c_ulonglong), ("livre_fisica", ctypes.c_ulonglong),
                        ("total_pagina", ctypes.c_ulonglong), ("livre_pagina", ctypes.c_ulonglong),
                        ("total_virtual", ctypes.c_ulonglong), ("livre_virtual", ctypes.c_ulonglong),
                        ("livre_virtual_estendida", ctypes.c_ulonglong)]

        m = Memoria()
        m.tamanho = ctypes.sizeof(Memoria)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        gb = 1024 ** 3
        linhas.append(f"RAM: {m.uso}% em uso ({(m.total_fisica - m.livre_fisica) / gb:.1f} de {m.total_fisica / gb:.1f} GB)")
    except Exception:
        pass
    try:
        inicio = time.process_time()
        time.sleep(0.3)
        linhas.append(f"Núcleos de CPU: {os.cpu_count()}")
    except Exception:
        pass
    try:
        saida = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu",
             "--format=csv,noheader"],
            capture_output=True, text=True, timeout=10,
        ).stdout.strip()
        if saida:
            nome, uso, usada, total, temp = [p.strip() for p in saida.split(",")]
            linhas.append(f"GPU {nome}: {uso} de uso, VRAM {usada} de {total}, {temp}°C")
    except Exception:
        pass
    try:
        disco = shutil.disk_usage(Path.home().anchor or "/")
        gb = 1024 ** 3
        linhas.append(f"Disco do sistema: {disco.free / gb:.0f} GB livres de {disco.total / gb:.0f} GB")
    except Exception:
        pass
    return "\n".join(linhas) or "Não consegui ler o status do PC."


_FUNCOES = {
    "listar_pasta": listar_pasta,
    "ler_arquivo": ler_arquivo,
    "git_status": git_status,
    "git_log": git_log,
    "escrever_arquivo": escrever_arquivo,
    "testar_codigo": testar_codigo,
    "git_commit": git_commit,
    "git_push": git_push,
    "ler_emails": google_contas.ler_emails,
    "proximos_eventos": google_contas.proximos_eventos,
    "enviar_email": google_contas.enviar_email,
    "criar_evento": google_contas.criar_evento,
    "abrir_programa": abrir_programa,
    "abrir_site": abrir_site,
    "controlar_pc": controlar_pc,
    "abrir_pasta": abrir_pasta,
    "criar_pasta": criar_pasta,
    "mover_arquivo": mover_arquivo,
    "status_pc": status_pc,
    "buscar_vagas": vagas.buscar_linkedin,
    "preparar_candidatura": vagas.preparar_candidatura,
    "gerar_imagem": imagens.gerar_imagem,
    "gerar_video": videos.gerar_video,
    "listar_repositorios": github_conta.listar_repositorios,
    "ler_repositorio": github_conta.ler_repositorio,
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
    "push", "github", "manda pro", "anota", "e-mail", "email", "gmail",
    "agenda", "compromisso", "evento", "reunião", "abre", "abra", "abrir", "programa", "site", "youtube", "reuniao", "analise", "analisa", "analisar", "repositório", "repositorio", "cadastro", "cpu", "ram", "gpu", "vaga", "vagas", "candidatura", "currículo", "curriculo", "emprego", "memória ram", "placa de vídeo", "temperatura", "disco", "imagem", "desenha", "desenhar", "vídeo", "video", "clipe", "animação", "animacao",
)


def parece_precisar_ferramenta(texto):
    limpo = texto.lower()
    return any(pista in limpo for pista in _PISTAS) or intencao_de_escrita(texto)


_VERBOS_ESCRITA = ("cria", "escreve", "salva", "edita", "commit", "push", "anota")


def intencao_de_escrita(texto):
    """Pedido claro de ação: criar/escrever arquivo, commit ou push."""
    limpo = texto.lower()
    escrever = (
        any(v in limpo for v in ("cria", "escreve", "salva", "edita", "anota"))
        and any(alvo in limpo for alvo in ("arquivo", ".txt", ".md", ".py"))
    ) or any(
        frase in limpo
        for frase in ("pode fazer", "consegue fazer", "faça você", "faca voce", "faz você", "faz ai", "faz aí", "implementa", "aplica as melhorias", "aplica isso", "faz isso", "consegue aplicar", "aplica ai", "aplica aí")
    )
    git = ("commit" in limpo or "push" in limpo) and any(
        v in limpo for v in ("faz", "manda", "envia", "sobe", "commita")
    )
    email = ("e-mail" in limpo or "email" in limpo) and any(
        v in limpo for v in ("manda", "envia", "escreve")
    )
    evento = any(a in limpo for a in ("agenda", "evento", "compromisso", "reunião")) and any(
        v in limpo for v in ("cria", "marca", "agenda", "adiciona", "coloca")
    )
    abrir = any(v in limpo for v in ("abre", "abra", "abrir", "inicia", "iniciar"))
    pastas = any(a in limpo for a in ("downloads", "documentos", "área de trabalho", "area de trabalho")) or ("pasta" in limpo and any(v in limpo for v in ("abre", "cria", "nova"))) or any(v in limpo for v in ("move o arquivo", "mover o arquivo", "renomeia"))
    pc = any(a in limpo for a in ("volume", "mudo", "pausa", "pausar", "toca a música", "próxima música", "proxima musica", "música anterior", "musica anterior", "bloqueia o pc", "bloquear o pc", "tranca o pc"))
    return escrever or git or email or evento or abrir or pc or pastas


def ferramenta_esperada(texto):
    """Qual ferramenta de escrita o pedido pede, para não trocar as bolas."""
    limpo = texto.lower()
    if any(v in limpo for v in ("cria", "escreve", "salva", "edita", "anota")) and any(
        alvo in limpo for alvo in ("arquivo", ".txt", ".md", ".py")
    ):
        return "escrever_arquivo"
    if ("e-mail" in limpo or "email" in limpo) and any(
        v in limpo for v in ("manda", "envia", "escreve")
    ):
        return "enviar_email"
    if any(a in limpo for a in ("agenda", "evento", "compromisso")) and any(
        v in limpo for v in ("cria", "marca", "agenda", "adiciona", "coloca")
    ):
        return "criar_evento"
    if any(a in limpo for a in ("volume", "mudo", "pausa", "pausar", "música", "musica", "bloqueia", "bloquear", "tranca")):
        return "controlar_pc"
    if any(v in limpo for v in ("move", "mover", "renomeia", "renomear")):
        return "mover_arquivo"
    if "pasta" in limpo and any(v in limpo for v in ("cria", "nova", "criar")):
        return "criar_pasta"
    if any(a in limpo for a in ("downloads", "documentos", "área de trabalho", "area de trabalho", "pasta")):
        return "abrir_pasta"
    if any(v in limpo for v in ("abre", "abra", "abrir", "inicia", "iniciar")):
        if any(s in limpo for s in ("site", "youtube", "gmail", "whatsapp", "linkedin", "http", ".com", ".br")):
            return "abrir_site"
        return "abrir_programa"
    if "push" in limpo or "github" in limpo:
        return "git_push"
    if "commit" in limpo:
        return "git_commit"
    return None


def definicoes_ativas():
    return [d for d in DEFINICOES if plugins.ferramenta_ativa(d["function"]["name"])]


def acoes_esperadas(texto):
    """Todas as ações que o pedido pede, em ordem (ex.: criar + commit + push)."""
    limpo = texto.lower()
    acoes = []
    if intencao_de_escrita(texto) and any(
        frase in limpo
        for frase in ("pode fazer", "consegue fazer", "faça você", "faca voce", "faz você", "faz isso", "consegue aplicar", "implementa", "arquivo", ".py", ".txt", ".md")
    ):
        acoes.append("escrever_arquivo")
    if "commit" in limpo:
        acoes.append("git_commit")
    if "push" in limpo or ("github" in limpo and "commit" in limpo):
        acoes.append("git_push")
    if any(v in limpo for v in ("vaga", "vagas", "candidatura", "emprego")):
        acoes.append("buscar_vagas")
    if re.search(
        r"\b(?:cria|criar|gera|gerar|faz|fazer|quero)\s+(?:um|uma|o|a)\s+"
        r"(?:vídeo|video|clipe|animação|animacao)\s+de\b"
        r"|\banima(?:r)?\s+(?:essa|esta|a)\s+imagem\b",
        limpo,
    ):
        acoes.append("gerar_video")
    elif any(v in limpo for v in ("imagem", "desenha", "desenhar")) and any(
        v in limpo for v in ("cria", "gera", "desenha", "faz", "quero")
    ):
        acoes.append("gerar_imagem")
    if not acoes:
        unica = ferramenta_esperada(texto)
        if unica:
            acoes.append(unica)
    return acoes
