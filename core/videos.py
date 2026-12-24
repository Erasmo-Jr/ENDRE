"""Agente de Vídeos: LTX-Video local na GPU, processo separado."""

import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from datetime import datetime

from .caminhos import RAIZ

MODELO = "Lightricks/LTX-Video"

_SCRIPT = """
import os, sys, warnings
warnings.filterwarnings("ignore")
os.environ.pop("HF_HUB_OFFLINE", None)
import av
import numpy as np
import torch
from diffusers import BitsAndBytesConfig as DiffusersBitsAndBytesConfig
from diffusers import LTXPipeline, LTXVideoTransformer3DModel
from transformers import BitsAndBytesConfig as TransformersBitsAndBytesConfig
from transformers import T5EncoderModel

# O LTX inteiro não cabe junto dos modelos de conversa: o codificador
# de texto T5-XXL sozinho tem 4,7B de parâmetros. Em 4 bits, ele e o
# transformer ficam leves o bastante para a RTX 5080 de 16 GB.
quant_texto = TransformersBitsAndBytesConfig(
    load_in_4bit=True, bnb_4bit_quant_type="nf4",
    bnb_4bit_compute_dtype=torch.bfloat16)
text_encoder = T5EncoderModel.from_pretrained(
    sys.argv[3], subfolder="text_encoder",
    quantization_config=quant_texto, torch_dtype=torch.bfloat16,
    low_cpu_mem_usage=True)
quant_transformer = DiffusersBitsAndBytesConfig(
    load_in_4bit=True, bnb_4bit_quant_type="nf4",
    bnb_4bit_compute_dtype=torch.bfloat16)
transformer = LTXVideoTransformer3DModel.from_pretrained(
    sys.argv[3], subfolder="transformer",
    quantization_config=quant_transformer, torch_dtype=torch.bfloat16)
pipe = LTXPipeline.from_pretrained(
    sys.argv[3], text_encoder=text_encoder, transformer=transformer,
    torch_dtype=torch.bfloat16)
pipe.enable_model_cpu_offload()
if hasattr(pipe.vae, "enable_slicing"):
    pipe.vae.enable_slicing()
if hasattr(pipe.vae, "enable_tiling"):
    pipe.vae.enable_tiling()
pipe.set_progress_bar_config(disable=True)
video = pipe(
    prompt=sys.argv[1],
    negative_prompt=(
        "worst quality, low quality, blurry, jittery, distorted anatomy, "
        "deformed body, extra legs, missing legs, merged animals, "
        "duplicate subject, inconsistent motion, watermark, text"
    ),
    width=704, height=480, num_frames=97,
    decode_timestep=0.03, decode_noise_scale=0.025,
    num_inference_steps=40, guidance_scale=5.0,
).frames[0]
# Salva o MP4 com o PyAV, que já faz parte do projeto e do .exe.
# O export_to_video do diffusers pediria o imageio, que não está instalado.
with av.open(sys.argv[2], mode="w") as container:
    stream = container.add_stream("libx264", rate=24)
    stream.width, stream.height = video[0].size
    stream.pix_fmt = "yuv420p"
    for quadro in video:
        frame = av.VideoFrame.from_ndarray(
            np.asarray(quadro.convert("RGB")), format="rgb24"
        )
        for pacote in stream.encode(frame):
            container.mux(pacote)
    for pacote in stream.encode():
        container.mux(pacote)
"""


def _preparar_prompt(descricao):
    """Traduz e detalha o pedido: o LTX entende inglês bem melhor.

    O pedido cru em português ("Cria um vídeo de...") fez o modelo
    misturar corpos e esquecer as botas. O modelo leve do próprio
    ENDRE reescreve como um prompt visual detalhado em inglês.
    """
    limpa = re.sub(
        r"^\s*(cria|criar|gera|gerar|faz|fazer|quero)\s+"
        r"(um|uma|o|a)\s+(vídeo|video|clipe|animação|animacao)\s+de\s+",
        "",
        descricao.strip(),
        flags=re.IGNORECASE,
    )
    try:
        pedido = urllib.request.Request(
            "http://127.0.0.1:11434/api/chat",
            data=json.dumps(
                {
                    "model": "qwen2.5:3b",
                    "stream": False,
                    "keep_alive": 0,
                    "options": {"temperature": 0.2, "num_predict": 140},
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "Rewrite the user's video request as ONE detailed "
                                "visual prompt in English for a text-to-video model. "
                                "Preserve exactly the subject, count, clothing, action "
                                "and setting requested. Describe the full subject clearly, "
                                "correct anatomy, natural coherent motion, camera framing "
                                "and lighting. Do not add new characters or objects. "
                                "Reply with the prompt only, no quotes, no explanation."
                            ),
                        },
                        {"role": "user", "content": limpa},
                    ],
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(pedido, timeout=60) as resposta:
            dados = json.loads(resposta.read().decode("utf-8"))
        prompt = (dados.get("message", {}).get("content") or "").strip().strip('"')
        if len(prompt) >= 20:
            return prompt
    except Exception:
        pass
    return (
        f"{limpa}, one clear subject, full body visible, correct anatomy, "
        "natural coherent motion, cinematic lighting, detailed, sharp focus"
    )


def _liberar_modelos_ollama():
    """Descarrega os modelos de conversa para o vídeo ter VRAM.

    Eles voltam sozinhos na próxima conversa; só a primeira resposta
    depois do vídeo pode demorar um pouco mais para recarregar.
    """
    try:
        with urllib.request.urlopen(
            "http://127.0.0.1:11434/api/ps", timeout=3
        ) as resposta:
            dados = json.loads(resposta.read().decode("utf-8"))
        modelos = [
            modelo.get("name") or modelo.get("model")
            for modelo in dados.get("models", [])
        ]
        for modelo in [m for m in modelos if m]:
            pedido = urllib.request.Request(
                "http://127.0.0.1:11434/api/generate",
                data=json.dumps({"model": modelo, "keep_alive": 0}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(pedido, timeout=10) as resposta:
                resposta.read()
        if modelos:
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
        if not re.search(r"warnings\.warn\(|Warning:|FutureWarning|UserWarning", linha)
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
        (pasta / "video-ultimo.log").write_text(
            f"codigo={resultado.returncode}\n\n[stdout]\n{resultado.stdout or ''}\n"
            f"\n[stderr]\n{resultado.stderr or ''}\n",
            encoding="utf-8",
        )
    except Exception:
        pass


def gerar_video(descricao: str) -> str:
    """Gera um vídeo curto a partir da descrição e guarda na biblioteca."""
    destino = RAIZ / "data" / "anexos"
    destino.mkdir(parents=True, exist_ok=True)
    nome = f"video-{datetime.now():%Y%m%d-%H%M%S}.mp4"
    caminho = destino / nome
    ambiente = dict(os.environ)
    ambiente.pop("HF_HUB_OFFLINE", None)
    ambiente["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
    ambiente["TQDM_DISABLE"] = "1"
    ambiente["TRANSFORMERS_NO_TQDM"] = "1"
    ambiente["PYTHONWARNINGS"] = "ignore"
    prompt = _preparar_prompt(descricao)
    _liberar_modelos_ollama()
    try:
        resultado = subprocess.run(
            [sys.executable, "-c", _SCRIPT, prompt, str(caminho), MODELO],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=1800, env=ambiente,
        )
    except subprocess.TimeoutExpired:
        return "A geração demorou demais e eu parei. Tenta de novo."
    _registrar_log(resultado)
    if resultado.returncode != 0 or not caminho.exists():
        motivo = _resumo_erro(resultado)
        return (
            f"Não consegui gerar o vídeo: {motivo} "
            "(detalhes em logs/video-ultimo.log)"
        )
    return f"Vídeo gerado e salvo na biblioteca: {nome} Veja em Sua biblioteca."
