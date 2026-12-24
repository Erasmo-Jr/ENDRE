"""ENDRE cliente: janela para o ENDRE que roda no PC principal.

Para PCs fracos: nada roda aqui, só a janela. Na primeira abertura pede
o endereço (http://100.x.y.z:8000) e o token, e guarda em
~/.endre-cliente.json. Depois abre direto.

O microfone é o DESTE PC: a página pede para gravar aqui (ponte abaixo)
e manda o áudio para o Whisper do PC principal transcrever, igual ao
app Android. Sem isso, o botão de falar faria o PC principal escutar
no microfone dele.

Uso: python cliente.py [--minimizado]
Antes, uma vez só: pip install pywebview sounddevice
"""

import base64
import io
import json
import sys
import wave
from pathlib import Path

import webview

CONFIG = Path.home() / ".endre-cliente.json"

# Guarda o handle do mutex enquanto o processo viver (ver _ja_esta_aberto).
_mutex = None


def _ja_esta_aberto():
    """Trava de instância única, igual à do aplicativo principal.

    Se já existe um cliente aberto (ex.: o que abriu com o Windows),
    traz a janela dele para frente em vez de abrir uma segunda.
    Fora do Windows não trava nada e devolve False.
    """
    global _mutex
    if sys.platform != "win32":
        return False
    import ctypes

    kernel32 = ctypes.windll.kernel32
    _mutex = kernel32.CreateMutexW(None, False, "ENDRE-cliente-instancia-unica")
    if kernel32.GetLastError() != 183:  # 183 = ERROR_ALREADY_EXISTS
        return False

    user32 = ctypes.windll.user32
    janela = user32.FindWindowW(None, "ENDRE")
    if janela:
        user32.ShowWindow(janela, 9)  # 9 = SW_RESTORE (desminimiza)
        user32.SetForegroundWindow(janela)
    return True


class PonteMicrofone:
    """Grava no microfone deste PC para a página mandar transcrever.

    A página chama iniciar_gravacao() no primeiro toque e
    parar_gravacao() no segundo; parar devolve o áudio em WAV
    (base64), que a página envia para /api/voz-audio no PC principal.
    Nada fica guardado neste PC.
    """

    TAXA = 16000  # o Whisper trabalha a 16 kHz
    MAX_SEGUNDOS = 120

    def __init__(self):
        self._fluxo = None
        self._pedacos = []

    def iniciar_gravacao(self):
        import sounddevice as sd

        self._pedacos = []

        def guardar(dados, quadros, tempo, estado):
            # Teto de segurança: para de guardar depois do limite.
            if len(self._pedacos) * quadros < self.TAXA * self.MAX_SEGUNDOS:
                self._pedacos.append(bytes(dados))

        self._fluxo = sd.RawInputStream(
            samplerate=self.TAXA, channels=1, dtype="int16", callback=guardar
        )
        self._fluxo.start()
        return True

    def parar_gravacao(self):
        if self._fluxo is not None:
            self._fluxo.stop()
            self._fluxo.close()
            self._fluxo = None
        audio = b"".join(self._pedacos)
        self._pedacos = []
        if not audio:
            return ""
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)  # int16 = 2 bytes por amostra
            wav.setframerate(self.TAXA)
            wav.writeframes(audio)
        return base64.b64encode(buffer.getvalue()).decode("ascii")


def carregar():
    try:
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    except Exception:
        return {}


def main():
    if _ja_esta_aberto():
        return
    dados = carregar()
    endereco = dados.get("endereco", "")
    token = dados.get("token", "")
    if not endereco:
        endereco = input("Endereço do ENDRE (ex.: http://100.x.y.z:8000): ").strip()
        token = input("Token remoto: ").strip()
        CONFIG.write_text(json.dumps({"endereco": endereco, "token": token}), encoding="utf-8")
    # Token no cabeçalho da primeira abertura; o servidor devolve cookie
    # e o resto passa sozinho (igual ao app Android).
    separador = "&" if "?" in endereco else "?"
    webview.settings["ALLOW_DOWNLOADS"] = True
    janela = webview.create_window(
        "ENDRE", f"{endereco}{separador}token={token}", width=1100, height=760,
        background_color="#202329",  # mesmo fundo escuro da interface
        minimized="--minimizado" in sys.argv,
        js_api=PonteMicrofone(),
    )
    webview.start(private_mode=True)


if __name__ == "__main__":
    main()
