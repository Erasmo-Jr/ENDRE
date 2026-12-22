"""Palavra de ativação: chamar "ENDRE" sem clicar em nada.

Quando ligado na interface, fica ouvindo o microfone e transcrevendo
localmente com o Whisper (nada sai do computador). Só reage quando a fala
começa com o nome dele — "ENDRE, abre o YouTube" — ou quando ele é chamado
sozinho e o pedido vem na fala seguinte.

Desligado por padrão: microfone sempre aberto é escolha do Erasmo.
"""

import re
import threading

# Jeitos que o Whisper costuma ouvir o nome.
VARIANTES = ("endre", "andre", "andré", "endrei", "henry", "endri")


def extrair_comando(texto):
    """Se a fala chama o ENDRE, devolve o pedido (pode ser vazio). Senão, None."""
    limpo = texto.strip().lower().strip(".,!?")
    for variante in VARIANTES:
        if limpo == variante:
            return ""
        if limpo.startswith(variante + " ") or limpo.startswith(variante + ","):
            resto = texto.strip()[len(variante):].lstrip(" ,.!?")
            return resto
    return None


class Ativacao:
    """Loop de escuta em segundo plano, ligável e desligável."""

    def __init__(self, pegar_ouvido, ao_ouvir_comando, ao_ser_chamado=None):
        self._pegar_ouvido = pegar_ouvido
        self._ao_ouvir_comando = ao_ouvir_comando
        self._ao_ser_chamado = ao_ser_chamado
        self.ligado = False
        self._thread = None
        self._esperando_pedido = False

    def ligar(self):
        if self.ligado:
            return
        self.ligado = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def desligar(self):
        self.ligado = False
        self._esperando_pedido = False

    def _loop(self):
        ouvido = self._pegar_ouvido()
        while self.ligado:
            try:
                audio = ouvido.escutar()
                if not self.ligado:
                    break
                texto, _tempo = ouvido.transcrever(audio)
            except Exception:
                continue
            if not texto:
                continue
            if self._esperando_pedido:
                self._esperando_pedido = False
                self._ao_ouvir_comando(texto)
                continue
            comando = extrair_comando(texto)
            if comando is None:
                continue
            if comando:
                self._ao_ouvir_comando(comando)
            else:
                self._esperando_pedido = True
                if self._ao_ser_chamado:
                    self._ao_ser_chamado()
