# ENDRE Android

App do celular: janela para a interface do ENDRE que roda no PC, pela rede
privada do Tailscale, com token. Nada fica exposto à internet.

## Preparar o PC
1. Instale o Tailscale no PC e no celular, na mesma conta.
2. Em `core/config.py`: `ACESSO_REMOTO = True` e `TOKEN_REMOTO = "uma-senha-longa"`.
3. Reinicie o ENDRE no PC.

## Gerar o APK
1. Abra a pasta `android/` no Android Studio.
2. Build → Build APK(s). O arquivo sai em `app/build/outputs/apk/debug/`.
3. Instale no celular (permita instalar de fontes desconhecidas).
4. Na primeira abertura, informe `http://IP-DO-PC-NO-TAILSCALE:8000` e o token.
