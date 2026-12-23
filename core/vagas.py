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
