"""Agente de Vídeos: LTX-Video local na GPU, processo separado."""

import os
import subprocess
import sys
from datetime import datetime

from .caminhos import RAIZ

MODELO = "Lightricks/LTX-Video"

_SCRIPT = """
import os, sys
os.environ.pop("HF_HUB_OFFLINE", None)
import torch
from diffusers import LTXPipeline
from diffusers.utils import export_to_video
pipe = LTXPipeline.from_pretrained(sys.argv[3], torch_dtype=torch.bfloat16)
pipe.enable_model_cpu_offload()
video = pipe(
    prompt=sys.argv[1],
    negative_prompt="worst quality, inconsistent motion, blurry, jittery, distorted",
    width=768, height=512, num_frames=97,
    decode_timestep=0.03, decode_noise_scale=0.025,
    num_inference_steps=30,
).frames[0]
export_to_video(video, sys.argv[2], fps=24)
"""


def gerar_video(descricao: str) -> str:
    """Gera um vídeo curto a partir da descrição e guarda na biblioteca."""
    destino = RAIZ / "data" / "anexos"
    destino.mkdir(parents=True, exist_ok=True)
    nome = f"video-{datetime.now():%Y%m%d-%H%M%S}.mp4"
    caminho = destino / nome
    ambiente = dict(os.environ)
    ambiente.pop("HF_HUB_OFFLINE", None)
    try:
        resultado = subprocess.run(
            [sys.executable, "-c", _SCRIPT, descricao, str(caminho), MODELO],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=1800, env=ambiente,
        )
    except subprocess.TimeoutExpired:
        return "A geração demorou demais e eu parei. Tenta de novo."
    if resultado.returncode != 0 or not caminho.exists():
        detalhe = (resultado.stderr or "").strip().splitlines()
        motivo = detalhe[-1] if detalhe else "erro desconhecido"
        return f"Não consegui gerar o vídeo: {motivo}"
    return f"Vídeo gerado e salvo na biblioteca: {nome} Veja em Sua biblioteca."
