"""Agente de Imagens: FLUX.1 schnell local na GPU.

Roda em processo separado: o FLUX é grande e, se faltar VRAM, quem
cai é o processo dele, nunca o ENDRE.
"""

import os
import re
import subprocess
import sys
from datetime import datetime

from .caminhos import RAIZ

MODELO = "unsloth/FLUX.1-schnell"  # espelho público, sem login

_SCRIPT = """
import os, sys, warnings
warnings.filterwarnings("ignore")
os.environ.pop("HF_HUB_OFFLINE", None)
import torch
from diffusers import AutoPipelineForText2Image
from diffusers import BitsAndBytesConfig, FluxTransformer2DModel
quant = BitsAndBytesConfig(load_in_4bit=True,
                           bnb_4bit_quant_type="nf4",
                           bnb_4bit_compute_dtype=torch.bfloat16)
transformer = FluxTransformer2DModel.from_pretrained(
    sys.argv[3], subfolder="transformer",
    quantization_config=quant, torch_dtype=torch.bfloat16)
pipe = AutoPipelineForText2Image.from_pretrained(
    sys.argv[3], transformer=transformer, torch_dtype=torch.bfloat16)
pipe.enable_model_cpu_offload()
pipe.set_progress_bar_config(disable=True)
imagem = pipe(
    sys.argv[1],
    width=int(sys.argv[4]) if len(sys.argv) > 4 else 1024,
    height=int(sys.argv[5]) if len(sys.argv) > 5 else 1024,
    num_inference_steps=4, guidance_scale=0.0,
    max_sequence_length=256,
).images[0]
imagem.save(sys.argv[2])
"""


def _resumo_erro(resultado):
    """Pega o erro de verdade, não a última barrinha de progresso."""
    texto = "\n".join(
        parte for parte in (resultado.stderr or "", resultado.stdout or "") if parte
    )
    linhas = [linha.strip() for linha in re.split(r"[\r\n]+", texto) if linha.strip()]
    uteis = [
        linha for linha in linhas
        if not re.search(
            r"Loading pipeline components|Downloading|Fetching|%\||it/s|s/it",
            linha,
        )
    ]
    # Aviso não é erro: a linha "warnings.warn(" já apareceu como se fosse.
    uteis = [
        linha for linha in uteis
        if not re.search(r"warnings\.warn\(|Warning:|FutureWarning|UserWarning|triton not found|flop counting", linha, re.IGNORECASE)
        and not re.match(r"^[WIEF]\d{4} ", linha)
        and not linha.startswith("File \"")
    ]
    excecoes = [
        linha for linha in uteis
        if re.match(r"^[A-Za-z_][\w.]*(Error|Exception)(:|$)", linha)
    ]
    if excecoes:
        return excecoes[-1]
    erros = [
        linha for linha in uteis
        if re.search(r"(CUDA|memory|Memory|out of memory)", linha, re.IGNORECASE)
    ]
    if erros:
        return erros[-1]
    if uteis:
        return uteis[-1]
    return f"o processo de geração terminou com código {resultado.returncode}"


def _registrar_log(resultado):
    try:
        pasta = RAIZ / "logs"
        pasta.mkdir(parents=True, exist_ok=True)
        (pasta / "imagem-ultima.log").write_text(
            f"codigo={resultado.returncode}\n\n[stdout]\n{resultado.stdout or ''}\n"
            f"\n[stderr]\n{resultado.stderr or ''}\n",
            encoding="utf-8",
        )
    except Exception:
        pass


def gerar_imagem(descricao: str, largura=1024, altura=1024) -> str:
    """Gera uma imagem a partir da descrição e guarda na biblioteca."""
    destino = RAIZ / "data" / "anexos"
    destino.mkdir(parents=True, exist_ok=True)
    nome = f"imagem-{datetime.now():%Y%m%d-%H%M%S}.png"
    caminho = destino / nome
    ambiente = dict(os.environ)
    ambiente.pop("HF_HUB_OFFLINE", None)
    ambiente["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
    ambiente["TQDM_DISABLE"] = "1"
    ambiente["TRANSFORMERS_NO_TQDM"] = "1"
    ambiente["PYTHONWARNINGS"] = "ignore"
    try:
        resultado = subprocess.run(
            [sys.executable, "-c", _SCRIPT, descricao, str(caminho), MODELO, str(largura), str(altura)],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=900, env=ambiente,
        )
    except subprocess.TimeoutExpired:
        return "A geração demorou demais e eu parei. Tenta de novo."
    _registrar_log(resultado)
    if resultado.returncode != 0 or not caminho.exists():
        motivo = _resumo_erro(resultado)
        return (
            f"Não consegui gerar a imagem: {motivo} "
            "(detalhes em logs/imagem-ultima.log)"
        )
    return f"Imagem gerada e salva na biblioteca: {nome} Veja em Sua biblioteca."
