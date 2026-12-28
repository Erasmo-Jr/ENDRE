import json
import time
import uuid

import ollama

from . import agentes, busca, config, erros, ferramentas, localizacao, memoria, permissoes
from .logger import log_interaction
from .router import choose_model


class Engine:
    def __init__(self):
        self.history = [{"role": "system", "content": config.prompt_sistema(localizacao.obter_cidade())}]
        self.last_stats = {}
        self.acoes_pendentes = []  # escrita aguardando confirmação do Erasmo
        self.agente_fixo = None  # chat de projeto: sempre o agente de programação
        self.projeto_atual = None  # nome do projeto deste chat

    def warm_up(self):
        """Carrega o modelo leve na VRAM antes da primeira pergunta."""
        start = time.perf_counter()
        try:
            ollama.chat(
                model=config.LIGHT_MODEL,
                messages=[],
                keep_alive=config.LIGHT_KEEP_ALIVE,
                options={"num_ctx": config.NUM_CTX, "repeat_penalty": 1.2, "num_predict": 1024},
            )
        except Exception:
            pass
        return round(time.perf_counter() - start, 2)

    def _transcrever_imagens(self, imagens):
        """Visão só lê: transcreve o print inteiro, sem responder nada."""
        try:
            resposta = ollama.chat(
                model=config.MODELO_VISAO,
                messages=[{
                    "role": "user",
                    "content": (
                        "Transcreva TODO o texto visível nesta imagem, na ordem "
                        "em que aparece, incluindo perguntas e todas as "
                        "alternativas. Não responda, não resuma, não comente: "
                        "só a transcrição fiel."
                    ),
                    "images": imagens,
                }],
                keep_alive=config.HEAVY_KEEP_ALIVE,
                options={"num_ctx": config.NUM_CTX, "temperature": 0},
            )
            return resposta["message"]["content"].strip()
        except Exception as erro:
            return f"(não consegui ler o print: {erro})"

    def ask(self, prompt: str, imagens=None):
        """Escolhe o modelo e devolve (nome_do_modelo, gerador_da_resposta).

        Com imagens anexadas, quem responde é o modelo de visão.
        """
        # Dois passos com imagem: a visao (7b) so LE e transcreve o print;
        # quem responde e o modelo pesado de texto (14b), que raciocina
        # melhor. Imagem antiga no historico sai, senao o Ollama recusa a
        # conversa no modelo de texto.
        for mensagem in self.history:
            mensagem.pop("images", None)
        tem_imagem = bool(imagens)
        if tem_imagem:
            model, route = config.HEAVY_MODEL, {"rota": "visao+texto"}
        elif self.agente_fixo:
            # Chat de projeto já é programação: modelo mais inteligente, sempre.
            model, route = config.HEAVY_MODEL, {"rota": "agente-fixo"}
        elif ferramentas.intencao_de_escrita(prompt):
            model, route = config.HEAVY_MODEL, {"rota": "acao"}
        else:
            model, route = choose_model(prompt)
        keep_alive = (
            config.LIGHT_KEEP_ALIVE
            if model == config.LIGHT_MODEL
            else config.HEAVY_KEEP_ALIVE
        )

        # A data muda com o tempo: renova o prompt do sistema a cada pergunta.
        sistema = config.prompt_sistema(localizacao.obter_cidade())
        conhecimento = memoria.contexto()
        if conhecimento:
            sistema += "\n\n" + conhecimento
        agente = self.agente_fixo or agentes.agente_do_pedido(prompt)
        if agente:
            sistema += "\n\n" + agentes.contexto_do_agente(agente)
        sistema += erros.contexto()  # aprende com os próprios erros
        self.history[0] = {"role": "system", "content": sistema}
        memoria.capturar_da_frase(prompt)
        conteudo = prompt
        if imagens:
            import re as _re
            pedido = _re.sub(r"📎.*$", "", prompt, flags=_re.S).strip() or "O que tem neste print?"
            transcricao = self._transcrever_imagens(imagens)
            conteudo = (
                pedido
                + "\n\n[Transcrição do print anexado, feita pelo modelo de visão:]\n"
                + transcricao
                + "\n\nResponda em português com base na transcrição. Se houver "
                "perguntas com alternativas, leia todas antes de escolher e "
                "use exatamente este formato elegante para cada uma:\n\n"
                "**Pergunta 1:** (texto da pergunta)\n"
                "**Resposta:** (alternativa certa, copiando o texto dela)\n"
                "**Explicação:** (uma ou duas frases: por que ela é a certa e "
                "as outras não)\n\n"
                "Cada rótulo (Pergunta, Resposta, Explicação) começa em uma "
                "linha nova, nunca na mesma linha do anterior. Separe cada "
                "pergunta com uma linha em branco. Se não tiver "
                "certeza, diga que não tem certeza em vez de chutar. Sem "
                "inventar perguntas novas. Ao terminar a última, pare."
            )
        mensagem_usuario = {"role": "user", "content": conteudo}
        self.history.append(mensagem_usuario)
        self._trim_history()

        # Pergunta sobre algo atual: busca na internet e entrega as fontes
        # ao modelo como contexto (sem guardar no histórico da conversa).
        mensagens = self.history
        fontes = 0
        busca_s = 0.0
        anteriores = [m["content"] for m in self.history if m["role"] == "user"][:-1]
        if not tem_imagem and config.BUSCA_ATIVA and busca.precisa_buscar_contexto(prompt, anteriores):
            inicio_busca = time.perf_counter()
            resultados = busca.buscar(busca.montar_consulta(prompt, anteriores))
            busca_s = round(time.perf_counter() - inicio_busca, 2)
            fontes = len(resultados)
            if resultados:
                contexto = {"role": "system", "content": busca.formatar_contexto(resultados)}
                mensagens = self.history[:-1] + [contexto, self.history[-1]]

        # Pedido que mexe no PC/Git: o modelo pode chamar ferramentas
        # (só leitura por enquanto) e recebe o resultado como contexto.
        usadas = []
        if (
            self.projeto_atual
            and any(p in prompt.lower() for p in ("quais arquivos", "que arquivos", "lista os arquivos", "arquivos tem", "arquivos deste projeto", "arquivos do projeto"))
        ):
            resultado = ferramentas.executar("listar_pasta", {"caminho": self.projeto_atual})
            usadas.append("listar_pasta")
            mensagens = mensagens[:-1] + [
                {"role": "system", "content": "Resultado real da ferramenta listar_pasta:\n" + resultado + "\nResponda listando esses arquivos, sem inventar."},
                mensagens[-1],
            ]
        if not tem_imagem and config.FERRAMENTAS_ATIVAS and ferramentas.parece_precisar_ferramenta(prompt):
            mensagens = mensagens[:-1] + [
                {
                    "role": "system",
                    "content": (
                        "Você tem ferramentas para olhar o computador e o Git do "
                        "Erasmo: listar_pasta, ler_arquivo, git_status, git_log, ler_emails, "
                        "proximos_eventos, buscar_vagas (alertas de vaga do Gmail) (leitura) e "
                        "escrever_arquivo, git_commit, git_push, enviar_email, "
                        "criar_evento (escrita, com "
                        "confirmação dele na tela). Os outros projetos do Erasmo ficam ao lado ""do ENDRE: listar_pasta(\"..\") mostra todos e git_status/git_log aceitam ""caminho, ex.: ../cadastro-fullstack. Para analisar um projeto, liste a ""pasta dele e leia os arquivos principais antes de responder; nunca peça ""credenciais nem invente testes genéricos. Use-as para agir de verdade; "
                        "nunca diga que não tem acesso. Se uma ação ficar pendente "
                        "de confirmação, avise o Erasmo para confirmar na tela."
                    ),
                },
                mensagens[-1],
            ]
            insistencias = 0
            for _ in range(5):
                resposta = ollama.chat(
                    model=model,
                    messages=mensagens,
                    tools=ferramentas.definicoes_ativas(),
                    keep_alive=keep_alive,
                    options={"num_ctx": config.NUM_CTX, "repeat_penalty": 1.2, "num_predict": 1024},
                )
                mensagem = resposta["message"]
                chamadas = mensagem.get("tool_calls") or []
                if not chamadas:
                    # Pedido de escrita sem chamar ferramenta = ele inventaria
                    # que fez. Insiste até ele chamar de verdade.
                    faltando = [
                        a for a in ferramentas.acoes_esperadas(prompt) if a not in usadas
                    ]
                    esperada = faltando[0] if faltando else None
                    if (
                        esperada
                        and insistencias < 3
                        and (ferramentas.intencao_de_escrita(prompt) or esperada == "buscar_vagas")
                    ):
                        insistencias += 1
                        mensagens = mensagens + [
                            mensagem,
                            {
                                "role": "user",
                                "content": (
                                    f"Você ainda não chamou {esperada}, então o pedido "
                                    "não foi executado. Chame essa ferramenta agora, "
                                    "com os argumentos certos."
                                ),
                            },
                        ]
                        continue
                    break
                mensagens = mensagens + [mensagem]
                for chamada in chamadas:
                    funcao = chamada["function"]
                    # Pedido de vaga nunca abre site sozinho: só lista.
                    if funcao["name"] == "abrir_site" and "buscar_vagas" in ferramentas.acoes_esperadas(prompt):
                        mensagens = mensagens + [{"role": "tool", "content": "Não abra sites ao buscar vagas. Liste as vagas encontradas."}]
                        continue
                    if funcao["name"] in ferramentas.ESCRITA and not ferramentas.argumentos_validos(
                        funcao["name"], funcao.get("arguments")
                    ):
                        resultado = (
                            "Você chamou a ferramenta sem os argumentos. "
                            "Chame de novo preenchendo todos os campos."
                        )
                    elif funcao["name"] in ferramentas.ESCRITA and permissoes.permitida(funcao["name"]):
                        # Permissão permanente: executa direto, com log.
                        resultado = ferramentas.executar(
                            funcao["name"], funcao.get("arguments")
                        )
                        ferramentas.registrar_log(
                            funcao["name"], funcao.get("arguments"), resultado
                        )
                        resultado = f"Feito (permissão permanente): {resultado}"
                    elif funcao["name"] in ferramentas.ESCRITA:
                        # Escrita não executa direto: espera o Erasmo confirmar.
                        # Mesma ação duas vezes vira um cartão só.
                        # Mesmo arquivo duas vezes vira um cartão só, mesmo
                        # se o conteúdo vier um pouco diferente.
                        if any(
                            a["nome"] == funcao["name"]
                            and (
                                a["argumentos"] == (funcao.get("arguments") or {})
                                or (
                                    funcao["name"] == "escrever_arquivo"
                                    and a["argumentos"].get("caminho")
                                    == (funcao.get("arguments") or {}).get("caminho")
                                )
                            )
                            for a in self.acoes_pendentes
                        ):
                            resultado = "Ação já registrada, aguardando confirmação."
                            mensagens = mensagens + [{"role": "tool", "content": resultado}]
                            if funcao["name"] not in usadas:
                                usadas.append(funcao["name"])
                            continue
                        self.acoes_pendentes.append(
                            {
                                "id": uuid.uuid4().hex[:8],
                                "nome": funcao["name"],
                                "argumentos": funcao.get("arguments") or {},
                                "descricao": ferramentas.descrever_acao(
                                    funcao["name"], funcao.get("arguments")
                                ),
                            }
                        )
                        resultado = (
                            "Ação registrada e aguardando a confirmação do Erasmo "
                            "na tela. Avise ele para confirmar no cartão. Você TEM essa capacidade; nunca diga que não consegue."
                        )
                    else:
                        resultado = ferramentas.executar(
                            funcao["name"], funcao.get("arguments")
                        )
                    if ferramentas.argumentos_validos(
                        funcao["name"], funcao.get("arguments")
                    ) or funcao["name"] not in ferramentas.ESCRITA:
                        usadas.append(funcao["name"])
                    mensagens = mensagens + [{"role": "tool", "content": resultado}]

            # Plano B: se mesmo insistindo ele não chamou a ferramenta certa,
            # o Engine monta a ação pedindo os argumentos em JSON. A ação
            # continua pendente: quem executa é a confirmação do Erasmo.
            # Vaga é leitura: a lista vem direto da ferramenta, sem o
            # modelo reescrever (ele inventava vaga e trocava de idioma).
            if "gerar_video" in ferramentas.acoes_esperadas(prompt):
                resultado = ferramentas.executar("gerar_video", {"descricao": prompt})
                usadas.append("gerar_video")
                import re as _re_vid
                achado = _re_vid.search(r"video-[\d-]+\.mp4", resultado)
                if achado:
                    resultado += f"\n\n[video](/api/anexos/arquivo/{achado.group(0)})"
                return model, self._resposta_pronta(prompt, model, route, resultado, usadas)
            if "gerar_imagem" in ferramentas.acoes_esperadas(prompt):
                resultado = ferramentas.executar("gerar_imagem", {"descricao": prompt})
                usadas.append("gerar_imagem")
                import re as _re_img
                achado = _re_img.search(r"imagem-[\d-]+\.png", resultado)
                if achado:
                    resultado += f"\n\n![imagem gerada](/api/anexos/arquivo/{achado.group(0)})"
                return model, self._resposta_pronta(prompt, model, route, resultado, usadas)
            if "buscar_vagas" in ferramentas.acoes_esperadas(prompt):
                resultado = ferramentas.executar("buscar_vagas", {})
                usadas.append("buscar_vagas")
                return model, self._resposta_pronta(prompt, model, route, resultado, usadas)
            for esperada in [
                a for a in ferramentas.acoes_esperadas(prompt) if a not in usadas
            ] if ferramentas.intencao_de_escrita(prompt) else []:
                argumentos = self._argumentos_em_json(model, prompt, esperada, keep_alive)
                if argumentos is not None:
                    self.acoes_pendentes.append(
                        {
                            "id": uuid.uuid4().hex[:8],
                            "nome": esperada,
                            "argumentos": argumentos,
                            "descricao": ferramentas.descrever_acao(esperada, argumentos),
                        }
                    )
                    usadas.append(esperada)
                    mensagens = mensagens + [
                        {
                            "role": "system",
                            "content": (
                                f"A ação {esperada} foi registrada e aguarda a "
                                "confirmação do Erasmo na tela. Avise ele, sem "
                                "dizer que já foi executada."
                            ),
                        }
                    ]

        start = time.perf_counter()
        stream = ollama.chat(
            model=model,
            messages=mensagens,
            stream=True,
            keep_alive=keep_alive,
            options={"num_ctx": config.NUM_CTX, "repeat_penalty": 1.2, "num_predict": 1024},
        )
        return model, self._track(prompt, model, route, stream, start, fontes, busca_s, usadas)

    def _resposta_pronta(self, prompt, model, route, texto, usadas=()):
        """Entrega um texto já pronto como se fosse a resposta, em pedaços."""
        self.history.append({"role": "assistant", "content": texto})
        yield texto

    def _argumentos_em_json(self, model, prompt, ferramenta, keep_alive):
        """Pede ao modelo só os argumentos da ação, em JSON puro."""
        formatos = {
            "escrever_arquivo": (
                '{"caminho": "NOME-REAL-DO-PROJETO/arquivo.py", "conteudo": "conteúdo completo do arquivo"}'
            ),
            "git_commit": '{"mensagem": "mensagem do commit"}',
            "git_push": "{}",
            "enviar_email": '{"para": "destinatario@email.com", "assunto": "...", "texto": "..."}',
            "criar_evento": '{"titulo": "...", "inicio": "2026-12-23T14:00:00-03:00", "descricao": ""}',
            "abrir_programa": '{"nome": "nome do programa"}',
            "abrir_site": '{"endereco": "nome ou endereco do site"}',
            "controlar_pc": '{"acao": "aumentar_volume|diminuir_volume|mudo|pausar|tocar|proxima|anterior|bloquear"}',
            "abrir_pasta": '{"nome": "downloads|documentos|area de trabalho|imagens|musicas|videos|caminho"}',
            "criar_pasta": '{"caminho": "caminho da pasta nova"}',
            "mover_arquivo": '{"origem": "caminho atual", "destino": "caminho novo"}',
        }
        try:
            resposta = ollama.chat(
                model=model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Responda SOMENTE com um JSON válido, sem texto ao "
                            f"redor, neste formato: {formatos[ferramenta]}"
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            "Contexto da conversa:\n"
                            + "\n".join(
                                f"{m['role']}: {(m.get('content') or '')[:1500]}"
                                for m in self.history[-6:]
                                if m.get("role") != "system"
                            )
                            + f"\n\nPedido: {prompt}\n"
                            "Use o caminho e o conteúdo reais do contexto. "
                            "Nunca invente projeto de exemplo."
                        ),
                    },
                ],
                format="json",
                keep_alive=keep_alive,
                options={"num_ctx": config.NUM_CTX, "repeat_penalty": 1.2, "num_predict": 1024},
            )
            return json.loads(resposta["message"]["content"])
        except Exception:
            return None

    def _trim_history(self):
        """Compacta o histórico: resumo do antigo + mensagens recentes.

        Chat longo não pode pesar nem estourar o contexto: o que passou
        vira um resumo curto feito pelo modelo leve, e só as últimas
        mensagens vão inteiras para o modelo.
        """
        system = self.history[0]
        # Contexto do projeto (system) fica: sem ele, o chat de projeto
        # esquece de qual projeto está falando.
        contexto = [
            m for m in self.history[1:]
            if m.get("role") == "system"
            and "Esta conversa é sobre o projeto" in (m.get("content") or "")
        ]
        rest = [m for m in self.history[1:] if m.get("role") != "system"]
        # Mensagem gigante (código colado) não pode estourar o contexto.
        for mensagem in rest:
            conteudo = mensagem.get("content") or ""
            if len(conteudo) > 4000:
                mensagem["content"] = conteudo[:4000] + "\n[...trecho cortado...]"
        if len(rest) <= config.MAX_HISTORY_MESSAGES:
            self.history = [system] + contexto + rest
            return
        antigas, recentes = rest[:-6], rest[-6:]
        texto_antigo = "\n".join(
            f"{m['role']}: {(m.get('content') or '')[:600]}" for m in antigas
        )
        try:
            resposta = ollama.chat(
                model=config.LIGHT_MODEL,
                messages=[
                    {"role": "system", "content": "Resuma esta conversa em até 8 linhas, em português, guardando decisões, arquivos e pendências. Só o resumo."},
                    {"role": "user", "content": texto_antigo[:8000]},
                ],
                keep_alive=config.LIGHT_KEEP_ALIVE,
                options={"num_ctx": config.NUM_CTX, "temperature": 0.2, "num_predict": 300},
            )
            resumo = resposta["message"]["content"].strip()
        except Exception:
            resumo = ""
        if resumo:
            recentes = [{
                "role": "system",
                "content": "Resumo do que já foi conversado antes nesta conversa:\n" + resumo,
            }] + recentes
        self.history = [system] + contexto + recentes

    def _track(self, prompt, model, route, stream, start, fontes=0, busca_s=0.0, usadas=()):
        reply = ""
        first_token_s = None
        final = {}

        for chunk in stream:
            piece = chunk["message"]["content"]
            if piece and first_token_s is None:
                first_token_s = time.perf_counter() - start
            reply += piece
            yield piece
            if chunk.get("done"):
                final = chunk

        total_s = time.perf_counter() - start
        eval_count = final.get("eval_count") or 0
        eval_ns = final.get("eval_duration") or 0
        load_ns = final.get("load_duration") or 0
        prompt_tokens = final.get("prompt_eval_count") or 0
        prompt_ns = final.get("prompt_eval_duration") or 0
        ollama_total_ns = final.get("total_duration") or 0

        self.last_stats = {
            "model": model, **route,
            "total_s": round(total_s, 2),
            "first_token_s": round(first_token_s, 2) if first_token_s else None,
            "load_s": round(load_ns / 1e9, 2),
            "tokens_per_s": round(eval_count / (eval_ns / 1e9), 1) if eval_ns else None,
            "prompt_tokens": prompt_tokens,
            "prompt_eval_s": round(prompt_ns / 1e9, 2),
            "ollama_total_s": round(ollama_total_ns / 1e9, 2),
            "context_tokens": prompt_tokens + eval_count,
            "fontes": fontes,
            "busca_s": busca_s,
            "ferramentas": list(usadas),
        }

        self.history.append({"role": "assistant", "content": reply})
        log_interaction({"prompt": prompt, **self.last_stats})

    def confirmar_acao(self, acao_id, sempre=False):
        """Executa uma ação pendente que o Erasmo confirmou, com log."""
        for acao in list(self.acoes_pendentes):
            if acao["id"] == acao_id:
                self.acoes_pendentes.remove(acao)
                if sempre:
                    permissoes.permitir(acao["nome"])
                resultado = ferramentas.executar(acao["nome"], acao["argumentos"])
                ferramentas.registrar_log(acao["nome"], acao["argumentos"], resultado)
                erros.registrar(acao["nome"], resultado)
                # Código quebrado: o próprio ENDRE corrige e tenta de novo,
                # sem o Erasmo precisar pedir outra vez.
                tentativas = 0
                while (
                    acao["nome"] == "escrever_arquivo"
                    and resultado.startswith("Não escrevi")
                    and tentativas < 2
                ):
                    tentativas += 1
                    argumentos = self._argumentos_em_json(
                        config.HEAVY_MODEL,
                        (
                            f"O arquivo {acao['argumentos'].get('caminho')} foi recusado: "
                            f"{resultado} Reescreva o conteúdo completo, corrigido, "
                            "sem aspas triplas no início."
                        ),
                        "escrever_arquivo",
                        config.HEAVY_KEEP_ALIVE,
                    )
                    if not argumentos:
                        break
                    resultado = ferramentas.executar("escrever_arquivo", argumentos)
                    ferramentas.registrar_log("escrever_arquivo", argumentos, resultado)
                # Autoeficiente: escreveu um .py, já testa sozinho.
                if (
                    acao["nome"] == "escrever_arquivo"
                    and resultado.startswith("Arquivo escrito")
                    and str(acao["argumentos"].get("caminho", "")).endswith(".py")
                ):
                    teste = ferramentas.executar(
                        "testar_codigo",
                        {"caminho": acao["argumentos"].get("caminho")},
                    )
                    resultado = resultado + "\nAutoteste: " + teste
                # Revisado: manda o relatório e outro cartão, para commit.
                if acao["nome"] == "escrever_arquivo" and resultado.startswith("Arquivo escrito"):
                    caminho = str(acao["argumentos"].get("caminho", ""))
                    projeto = caminho.replace("\\", "/").strip("./").split("/")[0]
                    self.acoes_pendentes.append({
                        "id": uuid.uuid4().hex[:8],
                        "nome": "git_commit",
                        "argumentos": {
                            "mensagem": f"Atualiza {caminho.split('/')[-1]}",
                            "caminho": projeto,
                        },
                        "descricao": (
                            f"Revisado: {resultado}\n\n"
                            f"Fazer commit local no projeto {projeto}? "
                            "(push depois, quando você quiser)"
                        ),
                    })
                # Commit feito: oferece o push, para fechar o ciclo.
                if acao["nome"] == "git_commit" and "main" in resultado:
                    projeto = str(acao["argumentos"].get("caminho", ""))
                    self.acoes_pendentes.append({
                        "id": uuid.uuid4().hex[:8],
                        "nome": "git_push",
                        "argumentos": {"caminho": projeto},
                        "descricao": (
                            f"Commit local feito: {resultado}\n\n"
                            f"Enviar para o GitHub (push) do projeto {projeto}?"
                        ),
                    })
                return resultado
        return None

    def recusar_acao(self, acao_id):
        for acao in list(self.acoes_pendentes):
            if acao["id"] == acao_id:
                self.acoes_pendentes.remove(acao)
                return True
        return False


    def sugerir_proximos_passos(self, pedido, resposta):
        """Balões de sugestão: próximos passos curtos, como botões na tela."""
        try:
            resultado = ollama.chat(
                model=config.LIGHT_MODEL,
                messages=[{
                    "role": "user",
                    "content": (
                        "O Erasmo pediu: " + pedido[:400] + "\n"
                        "Você respondeu: " + resposta[:800] + "\n\n"
                        "Sugira de 2 a 3 próximos passos BEM curtos (no máximo 5 palavras, frase completa) que ele poderia "
                        "pedir agora, escritos como ele falaria (ex.: \"Atualizar "
                        "o README\", \"Explica melhor isso\"). Responda só JSON: "
                        '{"sugestoes": ["...", "..."]}'
                    ),
                }],
                format="json",
                keep_alive=config.LIGHT_KEEP_ALIVE,
                options={"num_ctx": 2048},
            )
            conteudo = resultado["message"]["content"]
            try:
                dados = json.loads(conteudo)
                sugestoes = dados.get("sugestoes") or []
            except Exception:
                sugestoes = [
                    linha.strip("-• ").strip()
                    for linha in conteudo.splitlines() if linha.strip()
                ]
            limpas = [str(s).strip()[:60] for s in sugestoes if str(s).strip()][:3]
            return [s for s in limpas if len(s.split()) <= 7] or ["Explica melhor isso", "Me dá um exemplo"]
        except Exception:
            return ["Explica melhor isso", "Me dá um exemplo prático"]


    def gerar_titulo(self, pedido):
        """Título pelo assunto, não pelas primeiras palavras. Ex.: Dúvidas sobre API."""
        try:
            resultado = ollama.chat(
                model=config.LIGHT_MODEL,
                messages=[{
                    "role": "user",
                    "content": (
                        "Dê um título curto (2 a 5 palavras) pelo ASSUNTO desta "
                        "mensagem, como numa lista de conversas. Exemplos: "
                        "\"me explica o que é uma API\" -> Dúvidas sobre API; "
                        "\"abre o youtube\" -> Abrir YouTube; \"como está o "
                        "clima?\" -> Clima em Contagem. Responda só o título, "
                        "sem aspas.\n\nMensagem: " + pedido[:300]
                    ),
                }],
                keep_alive=config.LIGHT_KEEP_ALIVE,
                options={"num_ctx": 1024},
            )
            titulo = resultado["message"]["content"].strip().strip('"').splitlines()[0]
            return titulo[:48] if titulo else None
        except Exception:
            return None


    def reagir(self, pedido):
        """Reação com emoji à mensagem do Erasmo, como num chat de verdade.

        Só quando cabe: conquista, humor, carinho, frustração. Pedido
        comum de trabalho não ganha reação — igual gente.
        """
        try:
            resultado = ollama.chat(
                model=config.LIGHT_MODEL,
                messages=[{
                    "role": "user",
                    "content": (
                        "Você é o ENDRE, parceiro do Erasmo. Ele acabou de "
                        "dizer: \"" + pedido[:300] + "\"\n"
                        "Exemplos: \"você é foda\" -> 🔥; \"consegui!\" -> 🎉; "
                        "\"kkkkk\" -> 😂; \"tô cansado hoje\" -> 🫂; "
                        "\"vou comer pizza\" -> 🍕. "
                        "Pedido de trabalho ou pergunta técnica (código, "
                        "explicação, abrir programa, commit) NÃO reage: "
                        "responda: nada. Na dúvida, nada."
                    ),
                }],
                keep_alive=config.LIGHT_KEEP_ALIVE,
                options={"num_ctx": 1024},
            )
            reacao = resultado["message"]["content"].strip()
            if not reacao or "nada" in reacao.lower() or len(reacao) > 4:
                return None
            return reacao
        except Exception:
            return None
