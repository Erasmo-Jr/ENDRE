"""Agente de Imagens: gera imagem local com diffusers (SDXL Turbo).

Modelo leve e rápido (poucos passos), roda na RTX do Erasmo e baixa
uma vez para o cache local. A imagem gerada vai para data/anexos/,
então aparece na Biblioteca do ENDRE.
"""

from datetime import datetime

from core.caminhos import RAIZ

MODELO = "unsloth/FLUX.1-schnell"  # espelho público, sem login
_pipeline = None


def _pegar_pipeline():
    global _pipeline
    if _pipeline is None:
        # O Kokoro ligou o modo offline do Hugging Face; para baixar o
        # modelo de imagem, precisa estar online nesta primeira vez.
        import os
        os.environ.pop("HF_HUB_OFFLINE", None)
        import torch
        from diffusers import AutoPipelineForText2Image

        _pipeline = AutoPipelineForText2Image.from_pretrained(
            MODELO,
            torch_dtype=torch.bfloat16,
        )
        # FLUX é grande: offload mantém na VRAM só o que está usando,
        # dividindo a placa com os modelos do Ollama sem estourar.
        _pipeline.enable_model_cpu_offload()
    return _pipeline


def gerar_imagem(descricao, largura=1024, altura=1024):
    """Gera a imagem e devolve o caminho do arquivo salvo."""
    descricao = (descricao or "").strip()
    if not descricao:
        return "Descreva a imagem que você quer."
    try:
        pipeline = _pegar_pipeline()
        imagem = pipeline(
            prompt=descricao,
            num_inference_steps=4,
            guidance_scale=0.0,
            max_sequence_length=256,
            width=int(largura),
            height=int(altura),
        ).images[0]
    except Exception as erro:
        return f"Não consegui gerar a imagem: {erro}"
    pasta = RAIZ / "data" / "anexos"
    pasta.mkdir(parents=True, exist_ok=True)
    nome = "imagem-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".png"
    caminho = pasta / nome
    imagem.save(caminho)
    return f"Imagem gerada e salva na biblioteca: {nome}"
