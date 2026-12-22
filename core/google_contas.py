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


def _conta():
    if not CONTA.exists():
        raise RuntimeError(
            "Google ainda não conectado. Clique em 📧 Google no topo do aplicativo."
        )
    return json.loads(CONTA.read_text(encoding="utf-8"))


def conectado():
    return CONTA.exists()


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
    """Eventos da agenda pelo endereço secreto iCal, se conectado."""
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
    """Criar evento exige a API oficial; por iCal a agenda é só leitura."""
    return (
        "Ainda não consigo criar evento: a agenda conectada por iCal é só "
        "leitura. Posso te lembrar do compromisso por aqui, ou criamos a "
        "conexão oficial do Google depois."
    )
