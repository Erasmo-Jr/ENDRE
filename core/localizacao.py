"""Localização aproximada do Erasmo, pela internet (IP), com cache de 1 dia.

Não é GPS: nenhum dado preciso sai do computador. O serviço de
geolocalização vê o IP da conexão — o mesmo que qualquer site vê — e
devolve só a cidade aproximada. O resultado fica guardado em
data/localizacao.json (fora do Git) e só é consultado de novo no dia
seguinte. Se falhar ou estiver desligado, vale a cidade do config.
"""

import json
import urllib.request
from datetime import date
from pathlib import Path

from . import config

_CACHE = Path(__file__).resolve().parent.parent / "data" / "localizacao.json"


def obter_cidade():
    """Cidade atual aproximada, ex.: 'Contagem, MG'. Fallback: config.CIDADE."""
    if not config.LOCALIZACAO_ATIVA:
        return config.CIDADE

    hoje = date.today().isoformat()
    try:
        guardado = json.loads(_CACHE.read_text(encoding="utf-8"))
        if guardado.get("data") == hoje and guardado.get("cidade"):
            return guardado["cidade"]
    except Exception:
        pass

    try:
        pedido = urllib.request.Request(
            "https://ipapi.co/json/", headers={"User-Agent": "ENDRE/1.0"}
        )
        with urllib.request.urlopen(pedido, timeout=5) as resposta:
            dados = json.load(resposta)
        cidade = dados.get("city")
        uf = dados.get("region_code")
        if not cidade:
            return config.CIDADE
        completa = f"{cidade}, {uf}" if uf else cidade
        _CACHE.parent.mkdir(parents=True, exist_ok=True)
        _CACHE.write_text(
            json.dumps({"data": hoje, "cidade": completa}, ensure_ascii=False),
            encoding="utf-8",
        )
        return completa
    except Exception:
        return config.CIDADE
