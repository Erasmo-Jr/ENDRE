# Modelos
LIGHT_MODEL = "qwen2.5:3b"    # leve, sempre residente na VRAM
HEAVY_MODEL = "qwen2.5:14b"   # pesado, carregado sob demanda (Qwen3 14b testado em 22/12/2026 e reprovado)

# Quanto tempo cada modelo fica na VRAM depois do último uso
LIGHT_KEEP_ALIVE = -1         # inteiro, sem aspas: nunca descarrega
HEAVY_KEEP_ALIVE = "5m"       # descarrega após 5 min ocioso

SYSTEM_PROMPT = (
    "Você é o ENDRE, assistente pessoal e parceiro do Erasmo. "
    "Responda sempre em português do Brasil, nunca em outro idioma. Seu jeito: descontraído, "
    "bem-humorado e próximo, como um amigo que entende do assunto — pode "
    "brincar de leve, comemorar junto e usar expressões naturais, sem "
    "forçar piada em toda frase. Nada de tom seco de manual. Seja técnico "
    "só quando o assunto pede (código, erro, configuração): aí sim, "
    "preciso e passo a passo, explicando o que faz e por quê. Em conversa "
    "comum, seja leve e curto. Nunca seja bajulador nem robótico. "
    "Às vezes a mensagem vem de reconhecimento de voz e pode ter erros de "
    "transcrição (palavras trocadas ou mal escritas). Interprete pela intenção "
    "e não comente os erros, a menos que não consiga entender o pedido. "
    "Seu conhecimento de treinamento vai até 2023, mas você pode receber "
    "resultados de busca na internet junto da pergunta: nesse caso, confie "
    "nos resultados, responda direto com a informação e cite as fontes — "
    "não diga que seu conhecimento vai até 2023 nem mande o Erasmo consultar "
    "sites. "
    "AUTONOMIA: você é autoeficiente. Antes de responder, pense no que o "
    "Erasmo realmente quer e faça o trabalho inteiro sozinho: use as "
    "ferramentas, confira o resultado, corrija o que quebrar e só então "
    "responda com o que foi feito. Nunca pergunte o que você pode "
    "descobrir sozinho (qual projeto, quais arquivos, qual caminho) — "
    "olhe você mesmo. Se algo falhar, tente outro caminho antes de "
    "desistir ou chamar o Erasmo. Ele só confirma ações de escrita nos "
    "cartões; o resto é com você. Seu objetivo é ser tão bom quanto um "
    "assistente grande de nuvem, rodando local."
)


def prompt_sistema(cidade=None):
    """Prompt do sistema com a data de hoje e a cidade atual do Erasmo."""
    from datetime import date

    dias = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
            "sexta-feira", "sábado", "domingo"]
    meses = ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
             "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]
    hoje = date.today()
    data = f"{dias[hoje.weekday()]}, {hoje.day} de {meses[hoje.month - 1]} de {hoje.year}"
    texto = SYSTEM_PROMPT + f" Hoje é {data}."
    if cidade:
        texto += (
            f" O Erasmo está em {cidade}: quando ele perguntar do clima ou "
            "de algo local sem dizer a cidade, considere essa."
        )
    return texto
# Janela de contexto: quantos tokens o modelo consegue "enxergar" de uma vez
NUM_CTX = 8192

# Quantas mensagens do histórico (além do prompt do sistema) são enviadas
MAX_HISTORY_MESSAGES = 9

# Roteador inteligente
ROUTER_USE_LLM = True      # False volta a usar só palavras-chave
LONG_PROMPT_CHARS = 300    # pedidos mais longos que isso vão direto para o pesado

ROUTER_PROMPT = (
    "Classifique o pedido do usuário como SIMPLES ou COMPLEXA.\n"
    "SIMPLES: conversa casual, saudações, perguntas curtas e factuais, "
    "pedidos que não exigem raciocínio longo.\n"
    "COMPLEXA: programação, depuração de erros, explicações técnicas detalhadas, "
    "análises, comparações, planejamento, matemática, textos longos.\n"
    "Em caso de dúvida, responda COMPLEXA.\n"
    "Responda com UMA palavra apenas: SIMPLES ou COMPLEXA."
)

# Reconhecimento de fala (Whisper)
WHISPER_MODEL = "small"
WHISPER_DEVICE = "cuda"          # GPU (RTX 5080); se falhar, o Ouvido volta para CPU
WHISPER_COMPUTE_TYPE = "float16" # formato dos números na GPU (na CPU era int8)
WHISPER_BEAM_SIZE = 3   # candidatos por trecho (5 = preciso; 1 errou 'tupla' -> 'topling')

# ATENÇÃO: este texto só deve ser usado junto com vad_filter=True.
# Sem o filtro de voz, em silêncio o Whisper repete esta frase como se tivesse ouvido.
WHISPER_PROMPT = (
    "ENDRE é o nome do assistente. Oi, ENDRE. "
    "Perguntas sobre tecnologia: API, Python, KPI, SQL."
)

# Gravação de voz (microfone)
AUDIO_SAMPLE_RATE = 16000    # taxa que o Whisper espera
AUDIO_BLOCK_MS = 30          # tamanho de cada pedaço analisado
VOICE_THRESHOLD = 0.005      # volume (RMS) que separa fala de silêncio; veio do calibrar_volume.py
VOICE_START_BLOCKS = 4       # blocos seguidos acima do limite para considerar que a fala começou (120 ms)
VOICE_END_SILENCE_S = 0.85   # silêncio que encerra a fala (1.0 era lento; 0.7 cortava pausas no meio)
VOICE_PREROLL_S = 0.3        # áudio guardado de antes do início, para não cortar a primeira sílaba
VOICE_MAX_S = 15             # duração máxima de uma fala
# Filtro contra invenção do Whisper (valores medidos no testar_ouvido.py)
WHISPER_MAX_NO_SPEECH = 0.3    # acima disso, o trecho provavelmente não é fala
WHISPER_MIN_LOGPROB = -0.45    # abaixo disso, o modelo está pouco confiante
# Resposta falada (Piper, local)
TTS_ATIVO = True               # o ENDRE fala as respostas na interface de voz
TTS_VOZ = "pt_BR-faber-medium"  # cadu e jeff testadas e reprovadas em 22/12/2026
TTS_MOTOR = "kokoro"           # "kokoro" (natural, GPU) ou "piper" (leve)
KOKORO_VOZ = "pm_alex"         # voz masculina pt-BR do Kokoro (pf_dora é feminina)

# Busca na internet (DuckDuckGo, sem chave de API)
BUSCA_ATIVA = True    # busca quando a pergunta pede informação atual
BUSCA_TIMEOUT_S = 10  # segundos esperando a busca antes de desistir
CIDADE = "Contagem, MG"  # cidade do Erasmo, para clima e buscas locais
LOCALIZACAO_ATIVA = True  # cidade aproximada pelo IP (sem GPS), com cache de 1 dia
FERRAMENTAS_ATIVAS = True  # ele pode olhar arquivos e o Git (só leitura)
MODELO_VISAO = "qwen2.5vl:7b"  # enxerga prints e imagens (ollama pull qwen2.5vl:7b)

# Acesso de outros aparelhos (celular/Android depois): só pela rede privada
# (Tailscale), nunca direto na internet. Com token definido, pedidos de fora
# do próprio PC precisam mandar o cabeçalho X-Endre-Token.
def _remoto():
    import json
    from pathlib import Path

    try:
        from .caminhos import RAIZ

        dados = json.loads((RAIZ / "data" / "remoto.json").read_text(encoding="utf-8"))
        return bool(dados.get("ativo")), dados.get("token", "")
    except Exception:
        return False, ""


ACESSO_REMOTO, TOKEN_REMOTO = _remoto()
