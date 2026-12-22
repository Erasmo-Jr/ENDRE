"""Conecta o Gmail e a Agenda do Erasmo ao ENDRE (uma vez só).

Antes, no Google Cloud (console.cloud.google.com):
1. Crie um projeto (ex.: ENDRE).
2. Em "APIs e serviços > Biblioteca", ative a Gmail API e a Google Calendar API.
3. Em "APIs e serviços > Tela de consentimento OAuth", configure como
   Externo e adicione seu próprio e-mail como usuário de teste.
4. Em "APIs e serviços > Credenciais", crie um ID do cliente OAuth do
   tipo "Aplicativo para computador" e baixe o JSON.
5. Salve o arquivo baixado como credentials.json na pasta do projeto.

Depois rode: python conectar_google.py
O navegador abre para você entrar na sua conta e autorizar. O token fica
em data/google_token.json, fora do Git. Nenhuma senha passa pelo ENDRE.
"""

from core import google_contas


def main():
    if not google_contas.CREDENCIAIS.exists():
        print(__doc__)
        print("Falta o credentials.json na pasta do projeto.")
        return

    from google_auth_oauthlib.flow import InstalledAppFlow

    fluxo = InstalledAppFlow.from_client_secrets_file(
        str(google_contas.CREDENCIAIS), google_contas.ESCOPOS
    )
    credenciais = fluxo.run_local_server(port=0)
    google_contas.TOKEN.parent.mkdir(parents=True, exist_ok=True)
    google_contas.TOKEN.write_text(credenciais.to_json(), encoding="utf-8")
    print("Google conectado! Agora o ENDRE lê seu Gmail e sua Agenda.")
    print("Teste no aplicativo: 'quais são meus últimos e-mails?' ou")
    print("'o que tenho na agenda essa semana?'")


if __name__ == "__main__":
    main()
