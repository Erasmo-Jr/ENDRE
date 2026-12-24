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
from diffusers import LTXImageToVideoPipeline, LTXPipeline, LTXVideoTransformer3DModel
from PIL import Image, ImageOps
from transformers import BitsAndBytesConfig as TransformersBitsAndBytesConfig
from transformers import T5EncoderModel

# O LTX inteiro não cabe junto dos modelos de conversa: o codificador
# de texto T5-XXL sozinho tem 4,7B de parâmetros. Em 4 bits, ele e o
# transformer ficam leves o bastante para a RTX 5080 de 16 GB.
print("ENDRE_ETAPA=carregando codificador de texto", flush=True)
quant_texto = TransformersBitsAndBytesConfig(
    load_in_4bit=True, bnb_4bit_quant_type="nf4",
    bnb_4bit_compute_dtype=torch.bfloat16)
text_encoder = T5EncoderModel.from_pretrained(
    sys.argv[3], subfolder="text_encoder",
    quantization_config=quant_texto, torch_dtype=torch.bfloat16,
    low_cpu_mem_usage=True)
print("ENDRE_ETAPA=carregando transformer", flush=True)
quant_transformer = DiffusersBitsAndBytesConfig(
    load_in_4bit=True, bnb_4bit_quant_type="nf4",
    bnb_4bit_compute_dtype=torch.bfloat16)
transformer = LTXVideoTransformer3DModel.from_pretrained(
    sys.argv[3], subfolder="transformer",
    quantization_config=quant_transformer, torch_dtype=torch.bfloat16)
print("ENDRE_ETAPA=montando pipeline", flush=True)
ClassePipe = LTXImageToVideoPipeline if len(sys.argv) > 10 and sys.argv[10] else LTXPipeline
pipe = ClassePipe.from_pretrained(
    sys.argv[3], text_encoder=text_encoder, transformer=transformer,
    torch_dtype=torch.bfloat16)
pipe.enable_model_cpu_offload()
if hasattr(pipe.vae, "enable_slicing"):
    pipe.vae.enable_slicing()
if hasattr(pipe.vae, "enable_tiling"):
    pipe.vae.enable_tiling()
pipe.set_progress_bar_config(disable=True)
print("ENDRE_ETAPA=gerando quadros", flush=True)
extras = {}
if len(sys.argv) > 10 and sys.argv[10]:
    base = Image.open(sys.argv[10]).convert("RGB")
    extras["image"] = ImageOps.fit(
        base, (int(sys.argv[4]), int(sys.argv[5])), method=Image.LANCZOS
    )
video = pipe(
    **extras,
    prompt=sys.argv[1],
    negative_prompt=sys.argv[9],
    width=int(sys.argv[4]), height=int(sys.argv[5]),
    num_frames=int(sys.argv[6]),
    decode_timestep=0.03, decode_noise_scale=0.025,
    num_inference_steps=int(sys.argv[7]),
    guidance_scale=float(sys.argv[8]),
).frames[0]
# Salva o MP4 com o PyAV, que já faz parte do projeto e do .exe.
# O export_to_video do diffusers pediria o imageio, que não está instalado.
print("ENDRE_ETAPA=salvando mp4", flush=True)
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
                    "model": "qwen2.5:14b",
                    "stream": False,
                    "keep_alive": 0,
                    "options": {"temperature": 0, "num_predict": 100},
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "Translate the user's video request LITERALLY into ONE "
                                "short visual prompt in English for a text-to-video model. "
                                "Start with the exact main subject. Never change an animal "
                                "into a person or a person into an animal. Add no people, "
                                "characters, objects, night scene or story that was not "
                                "requested. If clothing is requested on an animal, say the "
                                "animal itself is wearing it on its body or feet. Use bright "
                                "daylight unless another setting was requested. Mention the "
                                "exact subject again at the end. Reply with the prompt only, "
                                "no quotes, no explanation."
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


def _modelos_carregados():
    with urllib.request.urlopen(
        "http://127.0.0.1:11434/api/ps", timeout=3
    ) as resposta:
        dados = json.loads(resposta.read().decode("utf-8"))
    return [
        modelo.get("name") or modelo.get("model")
        for modelo in dados.get("models", [])
        if modelo.get("name") or modelo.get("model")
    ]


def _liberar_modelos_ollama():
    """Descarrega os modelos de conversa e espera a VRAM liberar.

    Preparar o prompt carrega o modelo leve; começar o LTX antes de ele
    sair da placa pode derrubar o processo sem traceback. Espera o
    Ollama confirmar que não restou modelo carregado.
    """
    try:
        for modelo in _modelos_carregados():
            pedido = urllib.request.Request(
                "http://127.0.0.1:11434/api/generate",
                data=json.dumps({"model": modelo, "keep_alive": 0}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(pedido, timeout=10) as resposta:
                resposta.read()
        for _ in range(30):
            if not _modelos_carregados():
                break
            time.sleep(1)
        time.sleep(2)
    except Exception:
        pass

def _resumo_erro(resultado):
    """Pega o erro de verdade, não aviso nem barrinha de progresso."""
    texto = "\n".join(
        parte for parte in (resultado.stderr or "", resultado.stdout or "") if parte
    )
    linhas = [linha.strip() for linha in re.split(r"[\r\n]+", texto) if linha.strip()]
    etapas = [
        linha.split("=", 1)[1] for linha in linhas
        if linha.startswith("ENDRE_ETAPA=")
    ]
    uteis = [
        linha for linha in linhas
        if not linha.startswith("ENDRE_ETAPA=")
        and not re.search(
            r"Loading pipeline components|Downloading|Fetching|%\||it/s|s/it|"
            r"warnings\.warn\(|Warning:|FutureWarning|UserWarning|"
            r"triton not found|flop counting",
            linha,
            re.IGNORECASE,
        )
        and not re.match(r"^[WIEF]\d{4} ", linha)
        and not linha.startswith('File "')
    ]
    excecoes = [
        linha for linha in uteis
        if re.match(r"^[A-Za-z_][\w.]*(Error|Exception)(:|$)", linha)
    ]
    if excecoes:
        return excecoes[-1]
    etapa = f" na etapa {etapas[-1]}" if etapas else ""
    detalhe = f": {uteis[-1]}" if uteis else ""
    return (
        f"o processo de geração terminou com código "
        f"{resultado.returncode}{etapa}{detalhe}"
    )


def _registrar_log(resultados, prompt=""):
    try:
        pasta = RAIZ / "logs"
        pasta.mkdir(parents=True, exist_ok=True)
        partes = [f"prompt={prompt}\n"] if prompt else []
        for numero, resultado in enumerate(resultados, start=1):
            partes.append(
                f"[tentativa {numero}] codigo={resultado.returncode}\n\n"
                f"[stdout]\n{resultado.stdout or ''}\n"
                f"\n[stderr]\n{resultado.stderr or ''}\n"
            )
        (pasta / "video-ultimo.log").write_text(
            "\n".join(partes), encoding="utf-8"
        )
    except Exception:
        pass

def _gerar_imagem_base(prompt):
    """Gera a cena com o FLUX e devolve o caminho para animar.

    O LTX só a partir de texto cortava o corpo e esquecia o detalhe
    pedido. Com uma imagem boa de partida, ele só precisa animar.
    Se o FLUX falhar, devolve None e o vídeo volta ao texto puro.
    """
    try:
        from . import imagens

        _liberar_modelos_ollama()
        resultado = imagens.gerar_imagem(prompt, largura=768, altura=512)
        achado = re.search(r"(imagem-\d+-\d+\.png)", resultado)
        if not achado:
            return None
        caminho = RAIZ / "data" / "anexos" / achado.group(1)
        return caminho if caminho.is_file() else None
    except Exception:
        return None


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
    # Enquadramento primeiro: no fim de prompt longo ele se perde e a
    # imagem base nasce cortada, só com a traseira e as patas.
    prompt = (
        "Wide shot, full body side view with generous margins around the "
        "subject, the entire subject fits inside the frame, head, tail, "
        "whole body and all feet visible, nothing cropped, not a "
        "close-up. " + _preparar_prompt(descricao)
    )
    negativo = (
        "worst quality, low quality, blurry, jittery, distorted anatomy, "
        "deformed body, extra legs, missing legs, merged animals, "
        "duplicate subject, inconsistent motion, dark scene, night, "
        "watermark, text"
    )
    if not re.search(
        r"\b(pessoa|homem|mulher|menino|menina|cowboy|vaqueiro)\b",
        descricao,
        re.IGNORECASE,
    ):
        negativo += ", person, man, woman, human, cowboy, human face, human hands"
    negativo += ", distant subject, tiny subject, empty landscape, extreme close-up, cropped body, partial body, legs only"
    if not re.search(
        r"\b(praia|mar|oceano|água|agua|rio|lago)\b", descricao, re.IGNORECASE
    ):
        negativo += ", beach, ocean, sea, water, waves"
    if re.search(r"\bbotas?\b", descricao, re.IGNORECASE):
        # Sem detalhar, o modelo faz faixa/meia na pata em vez de bota.
        prompt += (
            ", wearing oversized brown leather cowboy boots with pointed "
            "toes and heels on all four hooves, boots clearly visible"
        )
        negativo += ", leg wraps, socks, bandages, painted legs"
    prompt += ", walking slowly with natural movement, tail swaying"
    imagem_base = _gerar_imagem_base(prompt)
    # Primeira tentativa com qualidade; se o processo cair, tenta de
    # novo sozinho numa configuração leve antes de desistir.
    tentativas = [
        (640, 448, 97, 40, 5.0),
        (640, 448, 73, 30, 3.5),
    ]
    resultados = []
    for largura, altura, quadros, passos, guidance in tentativas:
        _liberar_modelos_ollama()
        try:
            resultado = subprocess.run(
                [
                    sys.executable, "-c", _SCRIPT, prompt, str(caminho), MODELO,
                    str(largura), str(altura), str(quadros), str(passos),
                    str(guidance), negativo,
                    str(imagem_base) if imagem_base else "",
                ],
                capture_output=True, text=True, encoding="utf-8",
                errors="replace", timeout=1800, env=ambiente,
            )
        except subprocess.TimeoutExpired:
            return "A geração demorou demais e eu parei. Tenta de novo."
        resultados.append(resultado)
        if resultado.returncode == 0 and caminho.exists():
            _registrar_log(resultados, prompt + (f"\nimagem_base={imagem_base}" if imagem_base else ""))
            break
    else:
        _registrar_log(resultados, prompt + (f"\nimagem_base={imagem_base}" if imagem_base else ""))
        motivo = _resumo_erro(resultados[-1])
        return (
            f"Não consegui gerar o vídeo nem na tentativa leve: {motivo} "
            "(detalhes em logs/video-ultimo.log)"
        )
    return f"Vídeo gerado e salvo na biblioteca: {nome} Veja em Sua biblioteca."
