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

from . import config, localizacao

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


def _buscar_brave(consulta, max_resultados):
    """Plano B: Brave Search, quando o DuckDuckGo limita as buscas."""
    url = "https://search.brave.com/search?q=" + urllib.parse.quote(consulta)
    pedido = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
            "Accept-Language": "pt-BR",
        },
    )
    try:
        with urllib.request.urlopen(pedido, timeout=config.BUSCA_TIMEOUT_S) as resposta:
            pagina = resposta.read().decode("utf-8", "ignore")
    except Exception:
        return []

    titulos = re.findall(
        r'class="title search-snippet-title[^"]*"[^>]*>(.*?)</div>', pagina, re.DOTALL
    )
    trechos = re.findall(
        r'class="generic-snippet[^"]*"><div class="content[^"]*">.*?<span[^>]*>(.*?)</span>',
        pagina,
        re.DOTALL,
    )
    sites = re.findall(
        r'class="site-name-content[^"]*"><div[^>]*>(.*?)</div>', pagina, re.DOTALL
    )
    resultados = []
    for titulo, trecho, site in zip(titulos, trechos, sites):
        resultados.append(
            {
                "titulo": _limpar_html(titulo),
                "url": _limpar_html(site),
                "trecho": _limpar_html(trecho),
            }
        )
        if len(resultados) >= max_resultados:
            break
    return resultados


def buscar(consulta, max_resultados=5):
    """Busca no DuckDuckGo (plano B: Brave) e devolve [{titulo, url, trecho}]."""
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
    if not resultados:
        resultados = _buscar_brave(consulta, max_resultados)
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


def montar_consulta(texto, anteriores=()):
    """Monta a consulta de busca, aproveitando o contexto da conversa.

    "contagem MG" sozinho não diz nada; junto da pergunta anterior
    ("como está o clima?") vira uma busca de verdade. Pergunta de clima
    sem cidade usa a cidade do Erasmo.
    """
    limpo = texto.lower()
    consulta = texto
    if len(texto.split()) <= 4 and anteriores:
        consulta = f"{anteriores[-1]} {texto}"
    cidade = localizacao.obter_cidade()
    if ("clima" in limpo or "previsão do tempo" in limpo or "previsao do tempo" in limpo) \
            and cidade.split(",")[0].lower() not in limpo:
        consulta = f"previsão do tempo {cidade.replace(',', '')} hoje temperatura agora"
    return consulta


def precisa_buscar_contexto(texto, anteriores=()):
    """Como precisa_buscar, mas uma resposta curta a uma pergunta atual
    também busca (ex.: 'contagem MG' depois de 'como está o clima?')."""
    if precisa_buscar(texto):
        return True
    return len(texto.split()) <= 4 and bool(anteriores) and precisa_buscar(anteriores[-1])
