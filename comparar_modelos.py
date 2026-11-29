import time

import ollama

from core import config

PEDIDOS = [
    "qual a diferença entre 'mas' e 'mais'?",
    "me dá 3 dicas para estudar melhor",
    "explique o que é uma API",
]


def responder(modelo, pedido):
    keep_alive = (
        config.LIGHT_KEEP_ALIVE if modelo == config.LIGHT_MODEL else config.HEAVY_KEEP_ALIVE
    )
    start = time.perf_counter()
    resposta = ollama.chat(
        model=modelo,
        messages=[
            {"role": "system", "content": config.SYSTEM_PROMPT},
            {"role": "user", "content": pedido},
        ],
        keep_alive=keep_alive,
        options={"num_ctx": config.NUM_CTX},
    )
    segundos = round(time.perf_counter() - start, 2)
    return resposta["message"]["content"], segundos


def comparar():
    for pedido in PEDIDOS:
        print("=" * 70)
        print(f"PEDIDO: {pedido}\n")
        for modelo in (config.LIGHT_MODEL, config.HEAVY_MODEL):
            texto, segundos = responder(modelo, pedido)
            print(f"--- {modelo} ({segundos}s) ---")
            print(texto)
            print()


if __name__ == "__main__":
    comparar()