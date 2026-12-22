"""Gmail e Agenda do Erasmo, com login direto no aplicativo.

Ele conecta uma vez na tela do ENDRE com o e-mail e uma SENHA DE APP do
Google (não é a senha principal: é uma senha separada, só para este app,
que ele pode revogar quando quiser em myaccount.google.com/apppasswords).
Fica guardada em data/google_conta.json, fora do Git, só neste PC.

- E-mails: leitura por IMAP e envio por SMTP (servidores do Gmail).
- Agenda: pelo endereço secreto iCal da Google Agenda (opcional),
  colado na mesma tela de conexão. Leitura dos próximos eventos.
"""

import email
import imaplib
import json
import re
import smtplib
import urllib.request
from datetime import datetime, timedelta
from email.header import decode_header
from email.message import EmailMessage
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CONTA = RAIZ / "data" / "google_conta.json"
CREDENCIAIS = RAIZ / "credentials.json"
TOKEN = RAIZ / "data" / "google_token.json"
ESCOPOS = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/calendar.events",
]


def _conta():
    if not CONTA.exists():
        raise RuntimeError(
            "Google ainda não conectado. Clique em 📧 Google no topo do aplicativo."
        )
    return json.loads(CONTA.read_text(encoding="utf-8"))


def conectado():
    return CONTA.exists() or TOKEN.exists()


def conectar_pelo_navegador():
    """Login pelo navegador (OAuth), igual aos outros assistentes.

    Precisa do credentials.json do projeto ENDRE no Google Cloud uma
    única vez: é o registro do aplicativo perante o Google. Depois disso,
    o botão abre o navegador, ele entra na conta e autoriza.
    """
    if not CREDENCIAIS.exists():
        raise RuntimeError(
            "Falta o credentials.json (registro do ENDRE no Google Cloud). "
            "Sem ele, use a senha de app aqui embaixo."
        )
    from google_auth_oauthlib.flow import InstalledAppFlow

    fluxo = InstalledAppFlow.from_client_secrets_file(str(CREDENCIAIS), ESCOPOS)
    credenciais = fluxo.run_local_server(port=0)
    TOKEN.parent.mkdir(parents=True, exist_ok=True)
    TOKEN.write_text(credenciais.to_json(), encoding="utf-8")
    return "Google conectado pelo navegador!"


def _servico_api(nome, versao):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    credenciais = Credentials.from_authorized_user_file(str(TOKEN), ESCOPOS)
    if credenciais.expired and credenciais.refresh_token:
        credenciais.refresh(Request())
        TOKEN.write_text(credenciais.to_json(), encoding="utf-8")
    return build(nome, versao, credentials=credenciais, cache_discovery=False)


def conectar(endereco_email, senha_app, url_agenda=""):
    """Testa o login no Gmail e guarda a conta localmente."""
    senha_app = senha_app.replace(" ", "")
    with imaplib.IMAP4_SSL("imap.gmail.com") as caixa:
        caixa.login(endereco_email, senha_app)
    CONTA.parent.mkdir(parents=True, exist_ok=True)
    CONTA.write_text(
        json.dumps(
            {"email": endereco_email, "senha_app": senha_app, "url_agenda": url_agenda},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return "Gmail conectado!" + (" Agenda também." if url_agenda else "")


def _decodificar(texto):
    if not texto:
        return ""
    partes = []
    for trecho, codificacao in decode_header(texto):
        if isinstance(trecho, bytes):
            partes.append(trecho.decode(codificacao or "utf-8", errors="ignore"))
        else:
            partes.append(trecho)
    return "".join(partes)


def ler_emails(quantidade=5, busca=""):
    """E-mails recentes da caixa de entrada: remetente, assunto e prévia."""
    if TOKEN.exists():
        return _ler_emails_api(quantidade, busca)
    conta = _conta()
    linhas = []
    with imaplib.IMAP4_SSL("imap.gmail.com") as caixa:
        caixa.login(conta["email"], conta["senha_app"])
        caixa.select("INBOX", readonly=True)
        criterio = f'(TEXT "{busca}")' if busca else "ALL"
        _, dados = caixa.search(None, criterio)
        ids = dados[0].split()[-max(1, min(int(quantidade or 5), 20)):]
        for numero in reversed(ids):
            _, partes = caixa.fetch(numero, "(RFC822)")
            mensagem = email.message_from_bytes(partes[0][1])
            previa = ""
            for parte in mensagem.walk():
                if parte.get_content_type() == "text/plain":
                    corpo = parte.get_payload(decode=True) or b""
                    previa = corpo.decode(
                        parte.get_content_charset() or "utf-8", errors="ignore"
                    )
                    break
            previa = " ".join(previa.split())[:300]
            linhas.append(
                f"De: {_decodificar(mensagem.get('From'))}\n"
                f"Assunto: {_decodificar(mensagem.get('Subject')) or '(sem assunto)'}\n"
                f"Data: {mensagem.get('Date', '')}\n"
                f"Prévia: {previa}"
            )
    return "\n\n".join(linhas) or "Nenhum e-mail encontrado."


def enviar_email(para, assunto, texto):
    """Envia um e-mail. Ferramenta de escrita: só com confirmação."""
    if TOKEN.exists():
        import base64

        mensagem = EmailMessage()
        mensagem["To"] = para
        mensagem["Subject"] = assunto
        mensagem.set_content(texto)
        bruto = base64.urlsafe_b64encode(mensagem.as_bytes()).decode()
        gmail = _servico_api("gmail", "v1")
        gmail.users().messages().send(userId="me", body={"raw": bruto}).execute()
        return f"E-mail enviado para {para}: {assunto}"
    conta = _conta()
    mensagem = EmailMessage()
    mensagem["From"] = conta["email"]
    mensagem["To"] = para
    mensagem["Subject"] = assunto
    mensagem.set_content(texto)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as servidor:
        servidor.login(conta["email"], conta["senha_app"])
        servidor.send_message(mensagem)
    return f"E-mail enviado para {para}: {assunto}"


def proximos_eventos(dias=7):
    """Eventos da agenda: API oficial (login pelo navegador) ou iCal."""
    if TOKEN.exists():
        from datetime import timezone

        agenda = _servico_api("calendar", "v3")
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
    conta = _conta()
    url = conta.get("url_agenda")
    if not url:
        return (
            "Agenda não conectada. Cole o endereço secreto iCal na tela "
            "📧 Google do aplicativo (Google Agenda > Configurações > "
            "sua agenda > Endereço secreto no formato iCal)."
        )
    with urllib.request.urlopen(url, timeout=15) as resposta:
        ical = resposta.read().decode("utf-8", errors="ignore")

    agora = datetime.now()
    limite = agora + timedelta(days=max(1, min(int(dias or 7), 60)))
    eventos = []
    for bloco in ical.split("BEGIN:VEVENT")[1:]:
        titulo = re.search(r"^SUMMARY:(.*)$", bloco, re.M)
        inicio = re.search(r"^DTSTART[^:]*:(\d{8}(?:T\d{6})?)", bloco, re.M)
        if not inicio:
            continue
        bruto = inicio.group(1)
        formato = "%Y%m%dT%H%M%S" if "T" in bruto else "%Y%m%d"
        try:
            quando = datetime.strptime(bruto, formato)
        except ValueError:
            continue
        if agora - timedelta(hours=12) <= quando <= limite:
            eventos.append((quando, titulo.group(1).strip() if titulo else "(sem título)"))
    eventos.sort()
    linhas = [f"- {quando:%d/%m/%Y %H:%M}: {titulo}" for quando, titulo in eventos]
    return "\n".join(linhas) or "Nenhum evento no período."


def criar_evento(titulo, inicio, fim=None, descricao=""):
    """Cria evento pela API oficial (login pelo navegador)."""
    if TOKEN.exists():
        if not fim:
            fim = (datetime.fromisoformat(inicio) + timedelta(hours=1)).isoformat()
        agenda = _servico_api("calendar", "v3")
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
    return (
        "Ainda não consigo criar evento: a agenda conectada por iCal é só "
        "leitura. Posso te lembrar do compromisso por aqui, ou criamos a "
        "conexão oficial do Google depois."
    )


def _ler_emails_api(quantidade=5, busca=""):
    gmail = _servico_api("gmail", "v1")
    lista = (
        gmail.users()
        .messages()
        .list(userId="me", q=busca or "in:inbox",
              maxResults=max(1, min(int(quantidade or 5), 20)))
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
