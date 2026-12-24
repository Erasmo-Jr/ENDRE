"""Arquivos que o Erasmo anexa na conversa: prints, textos, código, PDF.

Os arquivos ficam em data/anexos/ (fora do Git). Imagens vão para o
modelo de visão; arquivos de texto têm o conteúdo extraído e entram na
conversa como contexto. PDF e DOCX são lidos com a biblioteca padrão /
pypdf quando disponível.
"""

import base64
import os
import io
import re
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree

from .caminhos import RAIZ
PASTA_ANEXOS = RAIZ / "data" / "anexos"
EXTENSOES_IMAGEM = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}
EXTENSOES_TEXTO = {
    ".txt", ".md", ".py", ".js", ".html", ".css", ".json", ".csv", ".log",
    ".xml", ".yaml", ".yml", ".toml", ".ini", ".sql", ".java", ".c", ".cpp",
}


def salvar(nome, dados_base64):
    """Guarda o anexo e devolve {nome, caminho, eh_imagem}."""
    nome_limpo = re.sub(r"[^\w.\- ]", "_", Path(nome or "anexo").name)
    PASTA_ANEXOS.mkdir(parents=True, exist_ok=True)
    carimbo = datetime.now().strftime("%Y%m%d-%H%M%S")
    caminho = PASTA_ANEXOS / f"{carimbo}-{nome_limpo}"
    caminho.write_bytes(base64.b64decode(dados_base64))
    return {
        "nome": nome_limpo,
        "caminho": str(caminho),
        "eh_imagem": caminho.suffix.lower() in EXTENSOES_IMAGEM,
    }


def extrair_texto(caminho):
    """Texto de um anexo não-imagem, ou aviso quando não dá para ler."""
    alvo = Path(caminho)
    extensao = alvo.suffix.lower()
    try:
        if extensao in EXTENSOES_TEXTO:
            texto = alvo.read_text(encoding="utf-8", errors="ignore")
        elif extensao == ".pdf":
            from pypdf import PdfReader

            leitor = PdfReader(str(alvo))
            texto = "\n".join(pagina.extract_text() or "" for pagina in leitor.pages)
        elif extensao == ".docx":
            with zipfile.ZipFile(alvo) as pacote:
                xml = pacote.read("word/document.xml")
            raiz = ElementTree.fromstring(xml)
            ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
            texto = "\n".join(
                "".join(no.text or "" for no in paragrafo.findall(".//w:t", ns))
                for paragrafo in raiz.findall(".//w:p", ns)
            )
        else:
            return f"(arquivo {alvo.name}: formato {extensao} ainda não sei ler o conteúdo)"
    except Exception as erro:
        return f"(não consegui ler {alvo.name}: {erro})"
    if len(texto) > 12000:
        texto = texto[:12000] + "\n... (cortado em 12000 caracteres)"
    return texto


def salvar_em_downloads(nome):
    """Copia um anexo para a pasta Downloads com o nome/extensão certos.

    O diálogo de download do pywebview abre como "All files" e tira a
    extensão do nome sugerido; copiar direto evita esse caminho.
    """
    origem = PASTA_ANEXOS / Path(nome).name
    if not origem.is_file():
        raise FileNotFoundError(origem.name)
    downloads = Path.home() / "Downloads"
    downloads.mkdir(parents=True, exist_ok=True)
    destino = downloads / origem.name
    contador = 1
    while destino.exists():
        destino = downloads / f"{origem.stem} ({contador}){origem.suffix}"
        contador += 1
    shutil.copy2(origem, destino)
    return {"nome": destino.name, "caminho": str(destino)}


def abrir_downloads():
    """Abre a pasta Downloads no explorador de arquivos."""
    downloads = Path.home() / "Downloads"
    downloads.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        os.startfile(downloads)  # noqa: S606 - pasta conhecida do usuário
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(downloads)])
    else:
        subprocess.Popen(["xdg-open", str(downloads)])
    return {"caminho": str(downloads)}
