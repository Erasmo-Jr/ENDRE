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