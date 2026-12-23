"""Vagas para o Erasmo: lê os alertas que chegam no Gmail dele.

Só leitura. O ENDRE junta os alertas de vaga (LinkedIn, Indeed, Gupy
e afins) e devolve uma lista limpa para ele decidir onde se candidatar.
Enviar candidatura é outro passo, sempre com confirmação dele.
"""

from . import google_contas

# Remetentes e termos que indicam alerta de vaga no Gmail.
BUSCA_VAGAS = (
    "(from:jobalerts-noreply@linkedin.com OR from:indeed.com OR "
    "from:gupy.io OR from:vagas.com.br OR subject:vaga OR subject:vagas)"
)


def buscar_vagas(quantidade=10):
    """Alertas de vaga recentes do Gmail, prontos para o ENDRE resumir."""
    resultado = google_contas.ler_emails(
        quantidade=max(1, min(int(quantidade or 10), 20)), busca=BUSCA_VAGAS
    )
    if not resultado or resultado.startswith("Nenhum"):
        return "Nenhum alerta de vaga recente no Gmail."
    prefs = ler_prefs()
    return (
        "Alertas de vaga recentes do Gmail do Erasmo. Mostre SOMENTE as "
        f"vagas dos tipos {prefs['tipos']} e modalidades {prefs['modalidades']}; "
        f"remoto vale de qualquer lugar, presencial/híbrido só perto de {prefs['cidade']}. "
        "Resuma cargo, empresa, cidade e link quando houver:\n\n" + resultado
    )


# Escolhas do Erasmo na tela Ferramentas > Candidaturas, salvas no disco.
import json

from .caminhos import RAIZ

ARQUIVO_PREFS = RAIZ / "data" / "candidaturas.json"
PADRAO_PREFS = {
    "tipos": ["Suporte TI", "Programador"],
    "modalidades": ["Remoto", "Presencial", "Híbrido"],
    "cidade": "Contagem, MG",
}


def ler_prefs():
    try:
        dados = json.loads(ARQUIVO_PREFS.read_text(encoding="utf-8"))
        return {**PADRAO_PREFS, **dados}
    except Exception:
        return dict(PADRAO_PREFS)


def salvar_prefs(entrada):
    dados = ler_prefs()
    for chave in PADRAO_PREFS:
        if chave in (entrada or {}) and entrada[chave] is not None:
            dados[chave] = entrada[chave]
    ARQUIVO_PREFS.parent.mkdir(exist_ok=True)
    ARQUIVO_PREFS.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    return dados


def buscar_linkedin():
    """Vagas públicas do LinkedIn (sem login), pelas escolhas da tela.

    Usa a página pública de vagas do LinkedIn: só a consulta sai do PC,
    nenhuma credencial é usada. Remoto busca no Brasil inteiro; presencial
    e híbrido buscam perto da cidade escolhida.
    """
    import re
    import urllib.parse
    import urllib.request

    prefs = ler_prefs()
    tipos = prefs.get("tipos") or ["Suporte TI"]
    modalidades = prefs.get("modalidades") or ["Remoto"]
    achadas = []
    for tipo in tipos:
        for modalidade in modalidades:
            local = "Brazil" if modalidade == "Remoto" else (prefs.get("cidade") or "Contagem, MG")
            parametros = {
                "keywords": tipo,
                "location": local,
                "f_WT": {"Remoto": "2", "Presencial": "1", "Híbrido": "3"}.get(modalidade, "2"),
                "f_AL": "true",  # só candidatura simplificada
                "geoId": "106057199",  # Brasil, para não vir vaga dos EUA
            }
            url = (
                "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?"
                + urllib.parse.urlencode(parametros)
            )
            pedido = urllib.request.Request(
                url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
            )
            try:
                with urllib.request.urlopen(pedido, timeout=10) as resposta:
                    pagina = resposta.read().decode("utf-8", "ignore")
            except Exception as erro:
                achadas.append(f"ERRO: LinkedIn limitou as buscas agora ({erro}). Avise o Erasmo para tentar daqui a alguns minutos. NÃO invente vagas.")
                continue
            for bloco in re.findall(r"<li>(.*?)</li>", pagina, re.S)[:25]:
                titulo = re.search(r"base-search-card__title[^>]*>([^<]+)", bloco)
                empresa = re.search(r"base-search-card__subtitle[^>]*>.*?<a[^>]*>([^<]+)", bloco, re.S)
                lugar = re.search(r"job-search-card__location[^>]*>([^<]+)", bloco)
                link = re.search(r'href="(https://[^"]+/jobs/view/[^"?]+)', bloco)
                lugar_texto = lugar.group(1).strip() if lugar else local
                # Só Brasil: fora daqui a vaga não serve para o Erasmo.
                if modalidade == "Remoto" and not any(
                    marca in lugar_texto for marca in ("Brazil", "Brasil", ", MG", ", SP", ", RJ", ", PR", ", SC", ", RS", ", BA", ", GO", ", DF", ", PE", ", CE")
                ):
                    continue
                if titulo:
                    achadas.append(
                        f"- {titulo.group(1).strip()} | "
                        f"{empresa.group(1).strip() if empresa else '?'} | "
                        f"{lugar_texto} | {modalidade} | "
                        f"{link.group(1) if link else ''}"
                    )
    achadas = achadas[:10]
    if not achadas:
        return "Nenhuma vaga de candidatura simplificada no Brasil encontrada no LinkedIn agora para essas escolhas."
    return (
        "Vagas de candidatura simplificada do LinkedIn para o Erasmo "
        f"(tipos {tipos}, modalidades {modalidades}). Liste cargo, empresa, "
        "cidade e o link de cada uma, copiando o link EXATAMENTE como está, "
        "sem comentar a URL:\n" + "\n".join(achadas)
    )


def preparar_candidatura(cargo, empresa, link):
    """Prepara a candidatura: texto pronto + abre a vaga no navegador.

    Escrita: só executa com a confirmação do Erasmo na tela. O clique
    final em "Candidatura simplificada" no LinkedIn é dele.
    """
    import webbrowser

    texto = (
        f"Olá! Tenho interesse na vaga de {cargo} na {empresa}. "
        "Sou engenheiro de software (UNOPAR), com experiência em suporte "
        "técnico de TI, infraestrutura e atendimento a usuários, e "
        "desenvolvo em Python — meu projeto principal é o ENDRE, um "
        "assistente de IA local (github.com/Erasmo-Jr/ENDRE). "
        "Fico à disposição para uma conversa. Obrigado!"
    )
    if link and link.startswith("http"):
        webbrowser.open(link)
    return (
        "Candidatura preparada e vaga aberta no navegador. "
        "Texto para colar se pedirem carta de apresentação:\n\n" + texto +
        "\n\nAgora é só clicar em Candidatura simplificada e enviar."
    )
