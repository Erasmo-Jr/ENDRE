from core import config
from core.router import choose_model

# (pedido, esperado): "S" = o 3b basta | "C" = precisa do 14b
CASOS = [
    ("oi, tudo bem?", "S"),
    ("bom dia", "S"),
    ("qual a capital da França?", "S"),
    ("me conta uma piada curta", "S"),
    ("me dá uma ideia de nome para um gato", "S"),
    ("traduza 'good morning' para português", "S"),
    ("o que significa a sigla CPU?", "S"),
    ("qual a diferença entre 'mas' e 'mais'?", "S"),
    ("quanto é 15% de 200?", "S"),
    ("me dá 3 dicas para estudar melhor", "S"),
    ("escreva uma função em python que soma uma lista", "S"),
    ("explique o que é uma API", "S"),
    ("por que meu código dá erro de índice?", "C"),
    ("compare REST e GraphQL com prós e contras", "C"),
    ("escreva uma classe em Python com herança e polimorfismo para um sistema de pagamentos", "C"),
    ("analise a complexidade: for i in range(n): for j in range(i, n): print(i, j)", "C"),
    ("planeje um cronograma de estudos de 3 meses para virar desenvolvedor full stack", "C"),
    ("resuma as diferenças entre programação orientada a objetos e funcional, com exemplos", "C"),
    ("como otimizar uma consulta SQL lenta com vários JOINs?", "C"),
    ("me ajude a depurar: TypeError: 'NoneType' object is not subscriptable", "C"),
    ("explique como funciona o garbage collector do Python", "C"),
    ("escreva um script que leia um CSV e gere um gráfico de barras com a média por categoria", "C"),
    ("qual a melhor arquitetura para um app Android que consome uma API local?", "C"),
    ("revise e melhore: def f(l): r=[]; for i in l: r.append(i*2); return r", "C"),
    ("explique a diferença entre processo e thread", "C"),
]

NOMES = {config.LIGHT_MODEL: "3b", config.HEAVY_MODEL: "14b"}


def modelo_esperado(letra):
    return config.LIGHT_MODEL if letra == "S" else config.HEAVY_MODEL


def avaliar():
    acertos_llm = 0
    acertos_kw = 0
    divergencias = []

    for pedido, letra in CASOS:
        esperado = modelo_esperado(letra)
        escolhido, info = choose_model(pedido)
        palavras = info["keyword_model"]

        acertos_llm += escolhido == esperado
        acertos_kw += palavras == esperado

        if escolhido != esperado or palavras != esperado:
            divergencias.append((pedido, esperado, escolhido, palavras, info["route_method"]))

    total = len(CASOS)
    print(f"Roteador inteligente: {acertos_llm}/{total} acertos")
    print(f"Só palavras-chave:    {acertos_kw}/{total} acertos\n")

    for pedido, esperado, escolhido, palavras, metodo in divergencias:
        print(f"- {pedido[:70]}")
        print(
            f"    esperado {NOMES[esperado]} | inteligente {NOMES[escolhido]} ({metodo})"
            f" | palavras-chave {NOMES[palavras]}"
        )


if __name__ == "__main__":
    avaliar()