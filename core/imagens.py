"""Agente de Imagens: FLUX.1 schnell local na GPU.

Roda em processo separado: o FLUX é grande e, se faltar VRAM, quem
cai é o processo dele, nunca o ENDRE.
"""

import os
import subprocess
import sys
from datetime import datetime

from .caminhos import RAIZ

MODELO = "nunchaku-ai/nunchaku-flux.1-schnell"  # 4 bits, cabe na placa

_SCRIPT = """
import os, sys
os.environ.pop("HF_HUB_OFFLINE", None)
import torch
from diffusers import AutoPipelineForText2Image
pipe = AutoPipelineForText2Image.from_pretrained(
    sys.argv[3], torch_dtype=torch.bfloat16)
pipe.enable_model_cpu_offload()
imagem = pipe(
    sys.argv[1], width=1024, height=1024,
    num_inference_steps=4, guidance_scale=0.0,
    max_sequence_length=256,
).images[0]
imagem.save(sys.argv[2])
"""


def gerar_imagem(descricao: str) -> str:
    """Gera uma imagem a partir da descrição e guarda na biblioteca."""
    destino = RAIZ / "data" / "anexos"
    destino.mkdir(parents=True, exist_ok=True)
    nome = f"imagem-{datetime.now():%Y%m%d-%H%M%S}.png"
    caminho = destino / nome
    ambiente = dict(os.environ)
    ambiente.pop("HF_HUB_OFFLINE", None)
    try:
        resultado = subprocess.run(
            [sys.executable, "-c", _SCRIPT, descricao, str(caminho), MODELO],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=900, env=ambiente,
        )
    except subprocess.TimeoutExpired:
        return "A geração demorou demais e eu parei. Tenta de novo."
    if resultado.returncode != 0 or not caminho.exists():
        detalhe = (resultado.stderr or "").strip().splitlines()
        motivo = detalhe[-1] if detalhe else "erro desconhecido"
        return f"Não consegui gerar a imagem: {motivo}"
    return f"Imagem gerada e salva na biblioteca: {nome} Veja em Sua biblioteca."
