from core.engine import Engine


def run():
    engine = Engine()
    print("Aquecendo o modelo leve...", end=" ", flush=True)
    print(f"pronto em {engine.warm_up()}s.")
    print("ENDRE online. Digite 'sair' para encerrar.\n")

    while True:
        prompt = input("Você: ").strip()
        if not prompt:
            continue
        if prompt.lower() in ("sair", "exit"):
            print("ENDRE offline.")
            break

        model, stream = engine.ask(prompt)
        print(f"ENDRE [{model}]: ", end="", flush=True)

        for piece in stream:
            print(piece, end="", flush=True)

        s = engine.last_stats
        print(
            f"\n[{s['total_s']}s total | 1º token {s['first_token_s']}s | "
            f"carga {s['load_s']}s | prompt {s['prompt_tokens']} tok em {s['prompt_eval_s']}s | "
            f"{s['tokens_per_s']} tok/s | contexto {s['context_tokens']} | "
            f"rota {s['route_method']} {s['route_s']}s]\n"
        )