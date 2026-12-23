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
    return (
        "Alertas de vaga recentes do Gmail do Erasmo "
        "(resuma cargo, empresa, cidade e link quando houver):\n\n" + resultado
    )
