"""Gmail e Google Agenda do Erasmo, pelas APIs oficiais do Google.

A conexão é feita uma vez pelo conectar_google.py: ele entra com a conta
dele no navegador e o Google devolve um token, guardado em
data/google_token.json (fora do Git). Nenhuma senha passa pelo ENDRE.

Leitura (e-mails e agenda) é livre. Enviar e-mail e criar evento são
ferramentas de escrita: só executam com a confirmação dele na tela.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CREDENCIAIS = RAIZ / "credentials.json"
TOKEN = RAIZ / "data" / "google_token.json"
ESCOPOS = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/calendar.events",
]


def _servico(nome, versao):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    if not TOKEN.exists():
        raise RuntimeError(
            "Google ainda não conectado. Rode: python conectar_google.py"
        )
    credenciais = Credentials.from_authorized_user_file(str(TOKEN), ESCOPOS)
    if credenciais.expired and credenciais.refresh_token:
        credenciais.refresh(Request())
        TOKEN.write_text(credenciais.to_json(), encoding="utf-8")
    return build(nome, versao, credentials=credenciais, cache_discovery=False)


def ler_emails(quantidade=5, busca=""):
    """E-mails recentes da caixa de entrada: remetente, assunto e prévia."""
    gmail = _servico("gmail", "v1")
    consulta = busca or "in:inbox"
    lista = (
        gmail.users()
        .messages()
        .list(userId="me", q=consulta, maxResults=max(1, min(int(quantidade or 5), 20)))
        .execute()
    )
    linhas = []
    for item in lista.get("messages", []):
        mensagem = (
            gmail.users()
            .messages()
            .get(userId="me", id=item["id"], format="metadata",
                 metadataHeaders=["From", "Subject", "Date"])
            .execute()
        )
        cabecalhos = {
            h["name"]: h["value"]
            for h in mensagem.get("payload", {}).get("headers", [])
        }
        linhas.append(
            f"De: {cabecalhos.get('From', '?')}\n"
            f"Assunto: {cabecalhos.get('Subject', '(sem assunto)')}\n"
            f"Data: {cabecalhos.get('Date', '')}\n"
            f"Prévia: {mensagem.get('snippet', '')}"
        )
    return "\n\n".join(linhas) or "Nenhum e-mail encontrado."


def proximos_eventos(dias=7):
    """Eventos da agenda principal nos próximos dias."""
    agenda = _servico("calendar", "v3")
    agora = datetime.now(timezone.utc)
    eventos = (
        agenda.events()
        .list(
            calendarId="primary",
            timeMin=agora.isoformat(),
            timeMax=(agora + timedelta(days=max(1, min(int(dias or 7), 60)))).isoformat(),
            singleEvents=True,
            orderBy="startTime",
        )
        .execute()
        .get("items", [])
    )
    linhas = []
    for evento in eventos:
        inicio = evento["start"].get("dateTime") or evento["start"].get("date")
        linhas.append(f"- {inicio}: {evento.get('summary', '(sem título)')}")
    return "\n".join(linhas) or "Nenhum evento no período."


def enviar_email(para, assunto, texto):
    """Envia um e-mail. Ferramenta de escrita: só com confirmação."""
    import base64
    from email.message import EmailMessage

    mensagem = EmailMessage()
    mensagem["To"] = para
    mensagem["Subject"] = assunto
    mensagem.set_content(texto)
    bruto = base64.urlsafe_b64encode(mensagem.as_bytes()).decode()
    gmail = _servico("gmail", "v1")
    gmail.users().messages().send(userId="me", body={"raw": bruto}).execute()
    return f"E-mail enviado para {para}: {assunto}"


def criar_evento(titulo, inicio, fim=None, descricao=""):
    """Cria um evento na agenda. Ferramenta de escrita: só com confirmação.

    inicio/fim em ISO, ex.: 2026-12-23T14:00:00-03:00. Sem fim, dura 1 hora.
    """
    if not fim:
        fim = (datetime.fromisoformat(inicio) + timedelta(hours=1)).isoformat()
    agenda = _servico("calendar", "v3")
    evento = (
        agenda.events()
        .insert(
            calendarId="primary",
            body={
                "summary": titulo,
                "description": descricao,
                "start": {"dateTime": inicio, "timeZone": "America/Sao_Paulo"},
                "end": {"dateTime": fim, "timeZone": "America/Sao_Paulo"},
            },
        )
        .execute()
    )
    return f"Evento criado: {titulo} em {inicio} ({evento.get('htmlLink', '')})"
