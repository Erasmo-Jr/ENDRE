"""Memória de erros do ENDRE: ele aprende com o que deu errado.

Cada falha de ferramenta fica guardada em data/erros.json (fora do Git).
Antes de agir, o Engine injeta os erros recentes no prompt, para o
modelo não repetir o mesmo caminho quebrado, a mesma sintaxe, etc.
"""

import json
from datetime import datetime

from core.caminhos import RAIZ

ARQUIVO = RAIZ / "data" / "erros.json"
MAXIMO = 30


def _ler():
    try:
        return json.loads(ARQUIVO.read_text(encoding="utf-8"))
    except Exception:
        return []


def registrar(ferramenta, resultado):
    """Guarda uma falha, se o resultado for de erro."""
    texto = str(resultado)
    if not any(marca in texto for marca in ("Erro", "Não escrevi", "recusada", "não encontrado")):
        return
    erros = _ler()
    erros.append({
        "quando": datetime.now().isoformat(timespec="seconds"),
        "ferramenta": ferramenta,
        "resultado": texto[:300],
    })
    ARQUIVO.parent.mkdir(parents=True, exist_ok=True)
    ARQUIVO.write_text(
        json.dumps(erros[-MAXIMO:], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def contexto():
    """Texto curto com os erros recentes, para entrar no prompt."""
    erros = _ler()[-5:]
    if not erros:
        return ""
    linhas = "\n".join(f"- {e['ferramenta']}: {e['resultado']}" for e in erros)
    return (
        "\n\nErros recentes seus (não repita):\n" + linhas
    )
