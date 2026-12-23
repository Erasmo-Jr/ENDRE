import time

import ollama

from . import config

# Palavras que indicam um pedido mais difícil (plano B)
HEAVY_KEYWORDS = (
    "código", "codigo", "programa", "função", "funcao", "classe",
    "erro", "bug", "debug", "explique", "analise", "analisar",
    "resuma", "compare", "planeje", "algoritmo", "meu pc", "cpu", "gpu", "ram",
    "vaga", "vagas", "candidatura", "emprego",
)


def keyword_choice(prompt: str) -> str:
    """Método antigo: decide por tamanho e palavras-chave."""
    text = prompt.lower()
    if len(text) > config.LONG_PROMPT_CHARS or any(w in text for w in HEAVY_KEYWORDS):
        return config.HEAVY_MODEL
    return config.LIGHT_MODEL


def classify_with_llm(prompt: str):
    """Pede ao modelo leve para classificar. Devolve um modelo ou None."""
    try:
        response = ollama.chat(
            model=config.LIGHT_MODEL,
            messages=[
                {"role": "system", "content": config.ROUTER_PROMPT},
                {"role": "user", "content": prompt},
            ],
            keep_alive=config.LIGHT_KEEP_ALIVE,
            options={"num_ctx": config.NUM_CTX, "temperature": 0, "num_predict": 6},
        )
    except Exception:
        return None

    answer = response["message"]["content"].upper()
    if "COMPLEX" in answer:
        return config.HEAVY_MODEL
    if "SIMPLES" in answer:
        return config.LIGHT_MODEL
    return None


def choose_model(prompt: str):
    """Devolve (modelo, informações_da_rota)."""
    start = time.perf_counter()
    keyword_model = keyword_choice(prompt)

    if keyword_model == config.HEAVY_MODEL:
        # Pedido de código/análise vai direto ao pesado; o leve erra aqui.
        model, method = config.HEAVY_MODEL, "palavras-chave"
    else:
        model = classify_with_llm(prompt) if config.ROUTER_USE_LLM else None
        method = "llm"
        if model is None:
            model, method = keyword_model, "palavras-chave"

    info = {
        "route_method": method,
        "route_s": round(time.perf_counter() - start, 2),
        "keyword_model": keyword_model,
    }
    return model, info