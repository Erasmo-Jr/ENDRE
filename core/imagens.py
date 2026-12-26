"""Agente de Imagens: FLUX.1 schnell local na GPU.

Roda em processo separado: o FLUX é grande e, se faltar VRAM, quem
cai é o processo dele, nunca o ENDRE.
"""

import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from datetime import datetime

from .caminhos import RAIZ

MODELO = "unsloth/FLUX.1-schnell"  # espelho público, sem login

_SCRIPT = """
import faulthandler, gc, os, sys, warnings
faulthandler.enable()
warnings.filterwarnings("ignore")
os.environ.pop("HF_HUB_OFFLINE", None)
print("ENDRE_ETAPA=inicio", flush=True)
import torch
from diffusers import AutoPipelineForText2Image
from diffusers import FluxTransformer2DModel, GGUFQuantizationConfig
from transformers import AutoTokenizer, CLIPTextModel, T5EncoderModel

# Primeiro só os encoders de texto: eles leem o pedido e viram números
# (embeddings). Depois são descarregados, e só então o transformer entra.
# Carregar tudo junto estourava a memória virtual do Windows (erro 1455).
print("ENDRE_ETAPA=text_encoder", flush=True)
tokenizer = AutoTokenizer.from_pretrained(sys.argv[3], subfolder="tokenizer")
clip = CLIPTextModel.from_pretrained(
    sys.argv[3], subfolder="text_encoder",
    torch_dtype=torch.bfloat16, low_cpu_mem_usage=True).to("cuda")
tokenizer_2 = AutoTokenizer.from_pretrained(sys.argv[3], subfolder="tokenizer_2")
t5 = T5EncoderModel.from_pretrained(
    sys.argv[3], subfolder="text_encoder_2",
    torch_dtype=torch.bfloat16, low_cpu_mem_usage=True,
    device_map="cuda")
with torch.no_grad():
    entrada_clip = tokenizer(
        sys.argv[1], padding="max_length", max_length=77,
        truncation=True, return_tensors="pt").to("cuda")
    pooled = clip(**entrada_clip).pooler_output.to(torch.bfloat16)
    entrada_t5 = tokenizer_2(
        sys.argv[1], padding="max_length", max_length=256,
        truncation=True, return_tensors="pt").to("cuda")
    embeds = t5(**entrada_t5)[0].to(torch.bfloat16)
del clip, t5, tokenizer, tokenizer_2, entrada_clip, entrada_t5
gc.collect()
torch.cuda.empty_cache()

print("ENDRE_ETAPA=transformer", flush=True)
transformer = FluxTransformer2DModel.from_single_file(
    "https://huggingface.co/city96/FLUX.1-schnell-gguf/blob/main/flux1-schnell-Q5_1.gguf",
    quantization_config=GGUFQuantizationConfig(compute_dtype=torch.bfloat16),
    torch_dtype=torch.bfloat16, config=sys.argv[3], subfolder="transformer")
print("ENDRE_ETAPA=pipeline", flush=True)
pipe = AutoPipelineForText2Image.from_pretrained(
    sys.argv[3], transformer=transformer,
    text_encoder=None, text_encoder_2=None,
    tokenizer=None, tokenizer_2=None,
    torch_dtype=torch.bfloat16, low_cpu_mem_usage=True)
pipe.enable_model_cpu_offload()
print("ENDRE_ETAPA=gerando", flush=True)
pipe.set_progress_bar_config(disable=True)
imagem = pipe(
    prompt_embeds=embeds, pooled_prompt_embeds=pooled,
    width=int(sys.argv[4]) if len(sys.argv) > 4 else 1024,
    height=int(sys.argv[5]) if len(sys.argv) > 5 else 1024,
    num_inference_steps=4, guidance_scale=0.0,
    max_sequence_length=256,
).images[0]
imagem.save(sys.argv[2])
"""


def _liberar_modelos_ollama():
    """Descarrega os modelos de conversa antes de carregar o FLUX.

    Com o modelo pesado e o leve residentes, somados ao FLUX carregando
    na CPU, o Windows estourou a memória virtual (erro 1455, arquivo de
    paginação pequeno) e o processo de imagem caiu. O agente de vídeos
    já fazia isso; o de imagens não.
    """
    try:
        with urllib.request.urlopen(
            "http://127.0.0.1:11434/api/ps", timeout=3
        ) as resposta:
            dados = json.loads(resposta.read().decode("utf-8"))
        modelos = [
            modelo.get("name") or modelo.get("model")
            for modelo in dados.get("models", [])
            if modelo.get("name") or modelo.get("model")
        ]
        for modelo in modelos:
            pedido = urllib.request.Request(
                "http://127.0.0.1:11434/api/generate",
                data=json.dumps({"model": modelo, "keep_alive": 0}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(pedido, timeout=10) as resposta:
                resposta.read()
        for _ in range(30):
            with urllib.request.urlopen(
                "http://127.0.0.1:11434/api/ps", timeout=3
            ) as resposta:
                dados = json.loads(resposta.read().decode("utf-8"))
            if not dados.get("models"):
                break
            time.sleep(1)
        time.sleep(2)
    except Exception:
        pass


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
    _liberar_modelos_ollama()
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
