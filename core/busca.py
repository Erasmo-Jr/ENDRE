"""Busca na internet para o ENDRE responder com informação atual.

O modelo local tem conhecimento até certa data (ele acha que estamos em
2023). Quando a pergunta pede algo atual, buscamos no DuckDuckGo — sem
chave de API e sem conta — e entregamos os resultados ao modelo como
contexto, com as fontes, para ele responder citando de onde tirou.

Privacidade: só a consulta de busca sai do computador, e só quando a
pergunta parece pedir informação atual. Conversa comum continua 100% local.
"""

import html
import re
import urllib.parse
import urllib.request

from . import config

# Palavras que indicam que a resposta pode ter mudado com o tempo.
_PISTAS = (
    "hoje", "agora", "atualmente", "atual", "atuais", "notícia", "noticia",
    "notícias", "noticias", "preço", "preco", "cotação", "cotacao",
    "clima", "previsão do tempo", "previsao do tempo", "resultado do jogo",
    "quem ganhou", "lançamento", "lancamento", "lançou", "lancou",
    "mais recente", "última versão", "ultima versao", "eleição", "eleicao",
    "pesquisa na internet", "pesquise", "procura na internet", "busca na internet",
    "no google", "na internet",
)


def precisa_buscar(texto):
    """True se a pergunta provavelmente pede informação atual."""
    limpo = texto.lower()
    if any(pista in limpo for pista in _PISTAS):
        return True
    # Anos a partir de 2024 estão além do conhecimento do modelo.
    return any(int(ano) >= 2024 for ano in re.findall(r"\b(20\d{2})\b", limpo))


def _limpar_html(trecho):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", trecho)).split())


def buscar(consulta, max_resultados=5):
    """Busca no DuckDuckGo e devolve [{titulo, url, trecho}]. Falha = []."""
    dados = urllib.parse.urlencode({"q": consulta, "kl": "br-pt"}).encode()
    pedido = urllib.request.Request(
        "https://lite.duckduckgo.com/lite/",
        data=dados,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
    )
    try:
        with urllib.request.urlopen(pedido, timeout=config.BUSCA_TIMEOUT_S) as resposta:
            pagina = resposta.read().decode("utf-8", "ignore")
    except Exception:
        return []

    links = re.findall(
        r"""<a[^>]+href=["']([^"']+)["'][^>]*class=['"]result-link['"]>(.*?)</a>""",
        pagina,
        re.DOTALL,
    )
    trechos = re.findall(
        r"""class=['"]result-snippet['"]>(.*?)</td>""", pagina, re.DOTALL
    )

    resultados = []
    for (url, titulo), trecho in zip(links, trechos):
        resultados.append(
            {
                "titulo": _limpar_html(titulo),
                "url": html.unescape(url),
                "trecho": _limpar_html(trecho),
            }
        )
        if len(resultados) >= max_resultados:
            break
    return resultados


def formatar_contexto(resultados):
    """Monta o texto de contexto com as fontes, para o modelo responder."""
    linhas = [
        "Resultados de uma busca na internet feita agora. Use-os para "
        "responder com informação atual, citando as fontes no formato [1], "
        "[2] etc. Se os resultados não responderem à pergunta, diga isso "
        "em vez de inventar.",
        "",
    ]
    for i, r in enumerate(resultados, start=1):
        linhas.append(f"[{i}] {r['titulo']}")
        linhas.append(f"    {r['trecho']}")
        linhas.append(f"    Fonte: {r['url']}")
    return "\n".join(linhas)
