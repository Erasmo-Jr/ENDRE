# Modelos
LIGHT_MODEL = "qwen2.5:3b"    # leve, sempre residente na VRAM
HEAVY_MODEL = "qwen2.5:14b"   # pesado, carregado sob demanda

# Quanto tempo cada modelo fica na VRAM depois do último uso
LIGHT_KEEP_ALIVE = -1         # inteiro, sem aspas: nunca descarrega
HEAVY_KEEP_ALIVE = "5m"       # descarrega após 5 min ocioso

SYSTEM_PROMPT = (
    "Você é o ENDRE, assistente pessoal do Erasmo. "
    "Responda sempre em português do Brasil, de forma direta e útil."
)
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

# ATENÇÃO: este texto só deve ser usado junto com vad_filter=True.
# Sem o filtro de voz, em silêncio o Whisper repete esta frase como se tivesse ouvido.
WHISPER_PROMPT = (
    "ENDRE é o nome do assistente. Oi, ENDRE. "
    "Perguntas sobre tecnologia: API, Python, KPI, SQL."
)