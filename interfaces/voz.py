import time

from core import config
from core.engine import Engine
from core.ouvido import Ouvido


def _eh_saida(texto):
    """True se a fala foi só um comando para encerrar (ex.: 'Sair.').

    'sai' entra na lista porque o Whisper costuma comer o 'r' final e
    transcrever 'sair' como 'Sai.' — visto no teste real de 22/12/2026.
    """
    limpo = "".join(c for c in texto.lower() if c.isalnum() or c.isspace())
    return " ".join(limpo.split()) in ("sair", "sai", "exit")


def _imprimir_metricas(engine):
    """Imprime as métricas da última resposta, no mesmo formato da CLI."""
    s = engine.last_stats
    print(
        f"\n[{s['total_s']}s total | 1º token {s['first_token_s']}s | "
        f"carga {s['load_s']}s | prompt {s['prompt_tokens']} tok em {s['prompt_eval_s']}s | "
        f"{s['tokens_per_s']} tok/s | contexto {s['context_tokens']} | "
        f"rota {s['route_method']} {s['route_s']}s]\n"
    )


def run(engine=None, ouvido=None, boca=None):
    """Laço de voz: escuta, transcreve, pergunta ao Engine e fala a resposta.

    engine, ouvido e boca são opcionais: sem eles, cria os de verdade
    (Ollama, microfone/Whisper e Piper). Passar objetos falsos permite
    testar o laço sem hardware, como num teste automatizado.
    """
    if engine is None:
        engine = Engine()
    print("Aquecendo o modelo leve...", end=" ", flush=True)
    print(f"pronto em {engine.warm_up()}s.")

    if ouvido is None:
        print("Carregando o Whisper...")
        ouvido = Ouvido()

    if boca is None and config.TTS_ATIVO:
        try:
            from core.boca import Boca

            print("Carregando a voz...")
            boca = Boca()
        except Exception as erro:
            # Sem voz, o ENDRE continua respondendo em texto.
            print(f"Voz indisponível ({erro}); respondendo só em texto.")
            boca = None

    print("ENDRE online por voz. Fale 'sair' ou aperte Ctrl+C para encerrar.\n")

    try:
        while True:
            print("Ouvindo...")
            audio = ouvido.escutar()

            inicio = time.perf_counter()
            texto = ouvido.transcrever(audio)
            transcricao_s = time.perf_counter() - inicio

            # Ruído ou invenção do Whisper viram texto vazio: ignora e
            # volta a ouvir, sem gastar uma chamada ao modelo.
            if not texto:
                print("  (nada entendido, ignorando)\n")
                continue

            print(f"Você: {texto}  [transcrição {transcricao_s:.2f}s]")

            if _eh_saida(texto):
                print("ENDRE offline.")
                break

            model, stream = engine.ask(texto)
            print(f"ENDRE [{model}]: ", end="", flush=True)

            partes = []
            for piece in stream:
                print(piece, end="", flush=True)
                partes.append(piece)

            _imprimir_metricas(engine)

            if boca is not None:
                boca.falar("".join(partes))
    except KeyboardInterrupt:
        print("\nENDRE offline.")
