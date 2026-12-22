"""Liga o acesso remoto do ENDRE com um token gerado na hora.

Uso: python ativar_remoto.py
Grava ACESSO_REMOTO e TOKEN_REMOTO em data/remoto.json (fora do Git)
e mostra o token para você colar no app do celular.
"""
import json
import secrets

from core.caminhos import RAIZ

token = secrets.token_urlsafe(24)
pasta = RAIZ / "data"
pasta.mkdir(exist_ok=True)
(pasta / "remoto.json").write_text(
    json.dumps({"ativo": True, "token": token}, indent=2), encoding="utf-8"
)
print("Acesso remoto ligado. Reinicie o ENDRE.")
print("Seu token (cole no app do celular):")
print(token)
