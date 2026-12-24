"""Os agentes do ENDRE: cada um especialista numa área.

O ENDRE principal conversa com o Erasmo e distribui o trabalho.
Cada agente só conhece as ferramentas da área dele — assim ele erra
menos (nada de abrir LinkedIn quando era para programar) e pode
trabalhar em segundo plano sem travar a conversa.
"""

AGENTES = {
    "candidaturas": {
        "nome": "Agente de Candidaturas",
        "descricao": "Vagas no LinkedIn, preparar candidatura e registrar enviadas.",
        "ferramentas": ["buscar_vagas", "preparar_candidatura"],
        "palavras": ("vaga", "vagas", "candidatura", "currículo", "curriculo", "emprego", "linkedin"),
    },
    "programacao": {
        "nome": "Agente de Programação",
        "descricao": "Projetos, código e Git, explicando passo a passo.",
        "ferramentas": [
            "listar_pasta", "ler_arquivo", "git_status", "git_log",
            "escrever_arquivo", "git_commit", "git_push",
        ],
        "palavras": ("código", "codigo", "programa", "função", "funcao", "projeto", "commit", "push", "erro no", "bug"),
    },
    "email_agenda": {
        "nome": "Agente de E-mail e Agenda",
        "descricao": "Gmail, compromissos e lembretes.",
        "ferramentas": ["ler_emails", "proximos_eventos", "enviar_email", "criar_evento"],
        "palavras": ("e-mail", "email", "gmail", "agenda", "compromisso", "reunião", "reuniao", "lembrete"),
    },
    "videos": {
        "nome": "Agente de Vídeos",
        "descricao": "Criar vídeos curtos localmente na GPU e guardar na biblioteca",
        "ferramentas": ["gerar_video"],
        "palavras": ["vídeo", "video", "clipe", "animação"],
    },
    "imagens": {
        "nome": "Agente de Imagens",
        "descricao": "Criar imagens localmente na GPU e guardar na biblioteca.",
        "ferramentas": ["gerar_imagem"],
        "palavras": ("imagem", "desenha", "desenhar", "foto de", "ilustra"),
    },
    "pc_arquivos": {
        "nome": "Agente de PC e Arquivos",
        "descricao": "Abrir programas e pastas, status do PC e tela.",
        "ferramentas": [
            "abrir_programa", "abrir_site", "controlar_pc", "abrir_pasta",
            "criar_pasta", "mover_arquivo", "status_pc",
        ],
        "palavras": ("abre", "abrir", "pasta", "arquivo", "volume", "tela", "status do pc", "programa"),
    },
}


def agente_do_pedido(texto):
    """Qual agente cuida deste pedido? None = conversa comum."""
    limpo = texto.lower()
    melhor, pontos = None, 0
    for chave, agente in AGENTES.items():
        acertos = sum(1 for palavra in agente["palavras"] if palavra in limpo)
        if acertos > pontos:
            melhor, pontos = chave, acertos
    return melhor


def contexto_do_agente(chave):
    """Instrução de sistema para o agente trabalhar só na área dele."""
    agente = AGENTES.get(chave)
    if not agente:
        return ""
    return (
        f"Você está trabalhando como {agente['nome']} do ENDRE. "
        f"Sua área: {agente['descricao']} "
        "Use só as ferramentas da sua área e responda em português do Brasil."
    )
