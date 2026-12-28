"""Interface web do ENDRE, no estilo ChatGPT/Claude, rodando 100% local.

Um servidor FastAPI na sua máquina serve a página (HTML/CSS/JS em
web_static/) e conversa com o mesmo núcleo das outras interfaces:
Engine para responder, Ouvido para o botão de falar, Boca para falar as
respostas e Conversas para
guardar o histórico em SQLite.

Rode com: python main_web.py  ->  http://127.0.0.1:8000
"""

import asyncio
import json
import mimetypes
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from core import anexos as modulo_anexos
from core import google_contas
from core import config
from core.conversas import Conversas

PASTA_STATIC = Path(__file__).resolve().parent / "web_static"


class MensagemEntrada(BaseModel):
    texto: str
    anexos: list = []  # [{nome, caminho, eh_imagem}] vindos de /api/anexos


class GoogleEntrada(BaseModel):
    email: str
    senha_app: str
    url_agenda: str = ""


class AnexoEntrada(BaseModel):
    nome: str
    dados_base64: str


class AudioEntrada(BaseModel):
    dados_base64: str  # gravação do microfone do celular (m4a)


class TituloEntrada(BaseModel):
    titulo: str


def create_app(engine=None, ouvido=None, conversas=None, boca=None):
    """Cria o app. Os parâmetros são para teste, com objetos falsos.

    Sem passar nada, o Engine só é criado no primeiro uso e o modelo leve
    aquece em segundo plano. O Ouvido também carrega em segundo plano já na
    abertura: na GPU, a primeira transcrição paga ~8s de aquecimento do
    CUDA, e é melhor pagar isso enquanto a página abre do que na primeira
    vez que o Erasmo clicar em Falar.
    """
    app = FastAPI(title="ENDRE")

    @app.middleware("http")
    async def _token_remoto(pedido, chamar):
        # Do próprio PC entra direto; de outro aparelho, só com o token.
        from fastapi.responses import JSONResponse

        cliente = pedido.client.host if pedido.client else ""
        if cliente in ("127.0.0.1", "::1", "testclient"):
            return await chamar(pedido)
        token = (pedido.headers.get("x-endre-token") or pedido.cookies.get("endre_token")
                 or pedido.query_params.get("token"))
        if not config.TOKEN_REMOTO or token != config.TOKEN_REMOTO:
            return JSONResponse({"detail": "Token inválido"}, status_code=401)
        resposta = await chamar(pedido)
        # Cookie para CSS, JS e chamadas seguintes também passarem.
        resposta.set_cookie("endre_token", token, httponly=True, samesite="lax")
        return resposta
    def _migalha(texto):
        from datetime import datetime

        from core.caminhos import RAIZ

        (RAIZ / "logs").mkdir(exist_ok=True)
        with open(RAIZ / "logs" / "app.log", "a", encoding="utf-8") as arquivo:
            arquivo.write(f"{datetime.now():%H:%M:%S} {texto}\n")

    banco = conversas or Conversas()
    estado = {"engine": engine, "ouvido": ouvido, "boca": boca}
    trava = threading.Lock()  # uma resposta por vez, como nas outras interfaces
    trava_ouvido = threading.Lock()  # o pré-carregamento e o clique não criam dois

    def pegar_engine():
        if estado["engine"] is None:
            from core.engine import Engine

            estado["engine"] = Engine()
            threading.Thread(target=estado["engine"].warm_up, daemon=True).start()
        return estado["engine"]

    def pegar_ouvido():
        _migalha("pegar_ouvido")
        with trava_ouvido:
            if estado["ouvido"] is None:
                from core.ouvido import Ouvido

                estado["ouvido"] = Ouvido()
        return estado["ouvido"]

    import sys

    # No .exe, pré-carregar Whisper/Piper (bibliotecas nativas) derruba o
    # processo; lá eles só carregam quando a voz é usada de verdade.
    if ouvido is None and not getattr(sys, "frozen", False):
        threading.Thread(target=pegar_ouvido, daemon=True).start()

    trava_boca = threading.Lock()

    def pegar_boca():
        _migalha("pegar_boca")
        with trava_boca:
            if estado["boca"] is None:
                from core.boca import Boca

                estado["boca"] = Boca()
        return estado["boca"]

    if boca is None and config.TTS_ATIVO and not getattr(sys, "frozen", False):
        threading.Thread(target=pegar_boca, daemon=True).start()

    @app.get("/")
    def pagina():
        return FileResponse(PASTA_STATIC / "index.html")

    @app.get("/api/candidaturas")
    def ler_candidaturas():
        from core import vagas
        return vagas.ler_prefs()

    @app.post("/api/candidaturas")
    def salvar_candidaturas(entrada: dict):
        from core import vagas
        return vagas.salvar_prefs(entrada)

    @app.get("/api/preferencias")
    def ler_preferencias():
        from core import preferencias

        return preferencias.ler()

    @app.post("/api/preferencias")
    def salvar_preferencias(entrada: dict):
        from core import preferencias

        resultado = preferencias.salvar(
            chamar_por_voz=entrada.get("chamar_por_voz"),
            respostas_faladas=entrada.get("respostas_faladas"),
            iniciar_minimizado=entrada.get("iniciar_minimizado"),
            iniciar_com_windows=entrada.get("iniciar_com_windows"),
        )
        if entrada.get("iniciar_com_windows") is not None:
            from core import autostart

            autostart.definir(bool(entrada["iniciar_com_windows"]))
        return resultado

    @app.get("/api/status")
    def status():
        return {
            "modelo_leve": config.LIGHT_MODEL,
            "modelo_pesado": config.HEAVY_MODEL,
        }

    @app.get("/api/projetos")
    def listar_projetos():
        from core.caminhos import RAIZ
        pai = RAIZ.parent
        projetos = []
        for pasta in sorted(pai.iterdir(), key=lambda p: p.name.lower()):
            if pasta.is_dir() and not pasta.name.startswith("."):
                # Ligado ao GitHub? Tem .git e remote do github.com.
                github = False
                config_git = pasta / ".git" / "config"
                if config_git.is_file():
                    github = "github.com" in config_git.read_text(
                        encoding="utf-8", errors="ignore"
                    )
                projetos.append({
                    "nome": pasta.name, "caminho": str(pasta), "github": github,
                })
        return {"projetos": projetos}

    @app.post("/api/projetos")
    def criar_projeto(entrada: dict):
        from core.caminhos import RAIZ
        nome = "".join(c for c in str(entrada.get("nome") or "") if c.isalnum() or c in "-_ ").strip()
        if not nome:
            raise HTTPException(status_code=422, detail="Nome do projeto vazio")
        pasta = RAIZ.parent / nome
        pasta.mkdir(exist_ok=True)
        (pasta / "README.md").write_text(f"# {nome}\n", encoding="utf-8") if not (pasta / "README.md").exists() else None
        return {"nome": nome, "caminho": str(pasta)}

    @app.get("/api/github/repositorios")
    def repositorios_github():
        from core import github_conta
        from core.caminhos import RAIZ
        import json
        cache = RAIZ / "data" / "github_repos.json"
        try:
            repos = github_conta._get(
                f"/users/{github_conta.USUARIO}/repos?per_page=100&sort=updated"
            )
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps(repos), encoding="utf-8")
        except Exception:
            # GitHub limitou (60/hora sem login): usa a última lista
            # guardada, sem despejar erro no console.
            repos = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else []
        locais = {p.name.lower() for p in RAIZ.parent.iterdir() if p.is_dir()}
        return {"repositorios": [
            {"nome": r["name"], "descricao": r.get("description") or "",
             "local": r["name"].lower() in locais}
            for r in repos
        ]}

    @app.post("/api/github/importar")
    def importar_repositorio(entrada: dict):
        import subprocess
        from core import github_conta
        from core.caminhos import RAIZ
        nome = "".join(
            c for c in str(entrada.get("nome") or "") if c.isalnum() or c in "-_."
        )
        if not nome:
            raise HTTPException(status_code=422, detail="Nome vazio")
        destino = RAIZ.parent / nome
        if destino.exists():
            return {"nome": nome, "caminho": str(destino), "ja_existia": True}
        url = f"https://github.com/{github_conta.USUARIO}/{nome}.git"
        resultado = subprocess.run(
            ["git", "clone", url, str(destino)],
            capture_output=True, text=True, timeout=180,
        )
        if resultado.returncode != 0:
            raise HTTPException(
                status_code=400,
                detail=(resultado.stderr or "git clone falhou")[-300:],
            )
        return {"nome": nome, "caminho": str(destino)}

    @app.post("/api/imagens/gerar")
    async def gerar_imagem_rota(entrada: dict):
        # Em thread separada: baixar modelo/gerar não trava o ENDRE.
        import asyncio
        from core import imagens
        resultado = await asyncio.to_thread(
            imagens.gerar_imagem,
            entrada.get("descricao") or "",
            entrada.get("largura") or 1024,
            entrada.get("altura") or 1024,
        )
        return {"resultado": resultado}

    @app.post("/api/conversas/projeto")
    def conversa_do_projeto(entrada: dict):
        nome = str(entrada.get("nome") or "").strip()
        if not entrada.get("nova"):
            for conversa in banco.listar():
                if conversa.get("projeto") == nome:
                    return conversa
        return banco.criar(titulo=f"Projeto: {nome}", projeto=nome)

    @app.get("/api/conversas")
    def listar_conversas():
        return banco.listar()

    @app.post("/api/conversas")
    def criar_conversa():
        return banco.criar()

    @app.get("/api/conversas/{conversa_id}")
    def obter_conversa(conversa_id: int):
        conversa = banco.obter(conversa_id)
        if conversa is None:
            raise HTTPException(status_code=404, detail="Conversa não encontrada")
        return conversa

    @app.patch("/api/conversas/{conversa_id}")
    def renomear_conversa(conversa_id: int, entrada: TituloEntrada):
        if banco.obter(conversa_id) is None:
            raise HTTPException(status_code=404, detail="Conversa não encontrada")
        return banco.renomear(conversa_id, entrada.titulo)

    @app.delete("/api/conversas/{conversa_id}")
    def apagar_conversa(conversa_id: int):
        banco.apagar(conversa_id)
        return {"ok": True}

    @app.post("/api/conversas/{conversa_id}/mensagens")
    def enviar_mensagem(conversa_id: int, entrada: MensagemEntrada):
        """Responde em streaming: uma linha JSON por pedaço da resposta.

        Linhas: {"tipo": "modelo", ...}, depois vários {"tipo": "trecho", ...}
        e no fim {"tipo": "fim", "metricas": {...}}. A página vai montando
        o texto conforme os pedaços chegam, igual ao ChatGPT.
        """
        conversa = banco.obter(conversa_id)
        if conversa is None:
            raise HTTPException(status_code=404, detail="Conversa não encontrada")
        texto = entrada.texto.strip()
        if not texto and not entrada.anexos:
            raise HTTPException(status_code=422, detail="Mensagem vazia")
        if not texto:
            texto = "O que tem neste anexo?"

        # Imagens vão para o modelo de visão; textos entram como contexto.
        imagens = []
        partes_anexo = []
        for anexo in entrada.anexos:
            if anexo.get("eh_imagem"):
                imagens.append(anexo["caminho"])
                partes_anexo.append(f"📎 {anexo['nome']} (imagem) [arquivo:{Path(anexo['caminho']).name}]")
            else:
                conteudo = modulo_anexos.extrair_texto(anexo["caminho"])
                partes_anexo.append(f"📎 {anexo['nome']}:\n{conteudo}")
        texto_completo = texto
        if partes_anexo:
            texto_completo = texto + "\n\n" + "\n\n".join(partes_anexo)

        def gerar():
            with trava:
                motor = pegar_engine()
                # Recarrega o histórico desta conversa no Engine, para ele
                # lembrar do que já foi falado aqui (e só aqui).
                motor.history = [{"role": "system", "content": config.SYSTEM_PROMPT}]
                # Chat de projeto: agente de programação fixo, modelo pesado.
                motor.agente_fixo = "programacao" if conversa.get("projeto") else None
                motor.projeto_atual = conversa.get("projeto")
                if conversa.get("projeto"):
                    from core.caminhos import RAIZ

                    pasta = RAIZ.parent / conversa["projeto"]
                    arquivos = []
                    if pasta.is_dir():
                        arquivos = sorted(
                            p.name for p in pasta.iterdir()
                            if not p.name.startswith(".")
                        )[:40]
                    readme = ""
                    if (pasta / "README.md").is_file():
                        readme = (pasta / "README.md").read_text(
                            encoding="utf-8", errors="ignore"
                        )[:1500]
                    motor.history.append({
                        "role": "system",
                        "content": (
                            f"Esta conversa é sobre o projeto '{conversa['projeto']}' "
                            f"do Erasmo, na pasta {pasta}. Arquivos dele: "
                            + (", ".join(arquivos) or "(pasta vazia)")
                            + (f"\nREADME:\n{readme}" if readme else "")
                            + "\nAo programar aqui, explique passo a passo o que faz e por quê."
                        ),
                    })
                # Imagem antiga so volta nas 2 mensagens seguintes: depois
                # disso fica a descricao ja dada, e a conversa volta aos
                # modelos de texto (com ferramentas e busca).
                ultimas_do_usuario = {
                    id(m)
                    for m in [m for m in conversa["mensagens"] if m["papel"] == "user"][-2:]
                }
                for mensagem in conversa["mensagens"]:
                    item = {"role": mensagem["papel"], "content": mensagem["conteudo"]}
                    # Imagens anexadas antes voltam ao histórico, senão o
                    # ENDRE "esquece" o print na mensagem seguinte.
                    import re as _re

                    nomes = (
                        _re.findall(r"\[arquivo:([^\]]+)\]", mensagem["conteudo"])
                        if id(mensagem) in ultimas_do_usuario
                        else []
                    )
                    caminhos = [
                        str(modulo_anexos.PASTA_ANEXOS / nome)
                        for nome in nomes
                        if (modulo_anexos.PASTA_ANEXOS / nome).exists()
                    ]
                    if caminhos:
                        item["images"] = caminhos
                    motor.history.append(item)
                banco.adicionar_mensagem(conversa_id, "user", texto_completo)

                from core import tela as modulo_tela

                viu_tela = False
                imagens_finais = imagens
                if not imagens_finais and modulo_tela.pediu_tela(texto):
                    try:
                        imagens_finais = [modulo_tela.capturar()]
                        viu_tela = True
                    except Exception:
                        pass
                _migalha("pergunta: " + texto[:60])
                modelo, stream = motor.ask(texto_completo, imagens=imagens_finais or None)
                _migalha(f"modelo: {modelo} imagens={len(imagens_finais or [])} anexos={len(entrada.anexos)}")
                yield json.dumps({"tipo": "modelo", "modelo": modelo}) + "\n"

                resposta = ""
                for pedaco in stream:
                    resposta += pedaco
                    yield json.dumps({"tipo": "trecho", "texto": pedaco}) + "\n"

                _migalha("resposta completa: " + str(len(resposta)) + " caracteres")
                if viu_tela:
                    modulo_tela.apagar()
                banco.adicionar_mensagem(conversa_id, "assistant", resposta, modelo=modelo)
                yield json.dumps(
                    {"tipo": "fim", "metricas": motor.last_stats}
                ) + "\n"
                if not conversa["mensagens"]:
                    titulo = motor.gerar_titulo(texto)
                    if titulo:
                        banco.renomear(conversa_id, titulo)
                _migalha("extras (titulo, sugestoes, reacao)")
                yield json.dumps({
                    "tipo": "extras",
                    "sugestoes": motor.sugerir_proximos_passos(texto, resposta),
                    "reacao": motor.reagir(texto),
                }) + "\n"

        return StreamingResponse(gerar(), media_type="application/x-ndjson")

    @app.post("/api/anexos")
    def receber_anexo(entrada: AnexoEntrada):
        """Recebe um arquivo (print colado ou escolhido) e guarda em data/anexos."""
        if len(entrada.dados_base64) > 28_000_000:  # ~20 MB de arquivo
            raise HTTPException(status_code=413, detail="Arquivo maior que 20 MB")
        return modulo_anexos.salvar(entrada.nome, entrada.dados_base64)

    @app.get("/api/anexos/arquivo/{nome}")
    def servir_anexo(nome: str, download: int = 0):
        """Serve um anexo salvo; com download=1, força salvar o arquivo."""
        caminho = modulo_anexos.PASTA_ANEXOS / Path(nome).name
        if not caminho.is_file():
            raise HTTPException(status_code=404, detail="Anexo não encontrado")
        if download:
            return FileResponse(
                caminho,
                filename=caminho.name,
                media_type=mimetypes.guess_type(caminho.name)[0]
                or "application/octet-stream",
            )
        return FileResponse(caminho)

    @app.post("/api/anexos/salvar-downloads/{nome}")
    def salvar_anexo_em_downloads(nome: str):
        """Copia o anexo para Downloads sem passar pelo download do WebView."""
        try:
            return modulo_anexos.salvar_em_downloads(nome)
        except FileNotFoundError:
            raise HTTPException(status_code=404, detail="Anexo não encontrado")

    @app.post("/api/anexos/abrir-downloads")
    def abrir_pasta_downloads():
        """Abre a pasta Downloads no explorador de arquivos."""
        return modulo_anexos.abrir_downloads()

    @app.get("/api/google/status")
    def google_status():
        return {"conectado": google_contas.conectado()}

    @app.post("/api/google/conectar")
    def google_conectar(entrada: GoogleEntrada):
        """Login direto no app: e-mail + senha de app do Google, guardados localmente."""
        try:
            mensagem = google_contas.conectar(
                entrada.email.strip(), entrada.senha_app, entrada.url_agenda.strip()
            )
        except Exception as erro:
            raise HTTPException(status_code=401, detail=f"Não consegui entrar: {erro}")
        return {"mensagem": mensagem}

    @app.post("/api/google/oauth")
    async def google_oauth():
        """Login pelo navegador: abre a tela do Google para autorizar."""
        try:
            mensagem = await asyncio.to_thread(google_contas.conectar_pelo_navegador)
        except Exception as erro:
            raise HTTPException(status_code=400, detail=str(erro))
        return {"mensagem": mensagem}

    @app.post("/api/voz")
    async def ouvir_uma_fala():
        """Botão de falar: escuta uma fala no microfone e devolve o texto."""
        def escutar_e_transcrever():
            ouvido_local = pegar_ouvido()
            audio = ouvido_local.escutar()
            return ouvido_local.transcrever(audio)

        texto = await asyncio.to_thread(escutar_e_transcrever)
        return {"texto": texto}

    @app.post("/api/voz-audio")
    async def transcrever_audio_do_celular(entrada: AudioEntrada):
        """Microfone do celular: recebe a gravação e transcreve no Whisper local.

        O botão de falar da página (/api/voz) escuta no microfone do PC.
        No app Android quem grava é o celular; o áudio vem para cá, é
        transcrito e apagado — nada fica guardado.
        """
        import base64
        import tempfile

        try:
            dados = base64.b64decode(entrada.dados_base64, validate=True)
        except Exception:
            raise HTTPException(status_code=400, detail="Áudio inválido.")
        if not dados or len(dados) > 25 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="Áudio vazio ou grande demais.")

        def transcrever():
            with tempfile.NamedTemporaryFile(suffix=".m4a", delete=False) as arquivo:
                arquivo.write(dados)
                caminho = arquivo.name
            try:
                return pegar_ouvido().transcrever(caminho)
            finally:
                Path(caminho).unlink(missing_ok=True)

        try:
            texto = await asyncio.to_thread(transcrever)
        except Exception as erro:
            _migalha(f"voz-audio falhou: {erro!r}")
            raise HTTPException(status_code=500, detail=f"Não consegui transcrever: {erro}")
        return {"texto": texto}

    @app.post("/api/falar")
    async def falar_resposta(entrada: MensagemEntrada):
        """Fala um texto nos alto-falantes. Só responde quando a fala termina,
        para a página saber quando ele parou de falar."""
        _migalha("falar: " + entrada.texto[:80])
        await asyncio.to_thread(lambda: pegar_boca().falar(entrada.texto))
        _migalha("falou")
        return {"ok": True}

    @app.get("/api/acoes-pendentes")
    def acoes_pendentes():
        motor = estado["engine"]
        if motor is None:
            return {"acoes": []}
        return {
            "acoes": [
                {"id": a["id"], "nome": a["nome"], "descricao": a["descricao"]}
                for a in motor.acoes_pendentes
            ]
        }

    @app.post("/api/acoes/{acao_id}/confirmar")
    def confirmar_acao(acao_id: str, sempre: bool = False):
        resultado = pegar_engine().confirmar_acao(acao_id, sempre=sempre)
        if resultado is None:
            raise HTTPException(status_code=404, detail="Ação não encontrada")
        return {"resultado": resultado}

    @app.post("/api/acoes/{acao_id}/recusar")
    def recusar_acao(acao_id: str):
        if not pegar_engine().recusar_acao(acao_id):
            raise HTTPException(status_code=404, detail="Ação não encontrada")
        return {"ok": True}

    @app.get("/api/permissoes")
    def listar_permissoes():
        from core import permissoes

        return {"permissoes": permissoes.listar()}

    @app.delete("/api/permissoes")
    def redefinir_permissoes():
        from core import permissoes

        return {"permissoes": permissoes.revogar_todas()}

    @app.delete("/api/permissoes/{nome}")
    def revogar_permissao(nome: str):
        from core import permissoes

        return {"permissoes": permissoes.revogar(nome)}

    @app.get("/api/memoria")
    def obter_memoria():
        from core import memoria

        return memoria.ler()

    @app.post("/api/memoria")
    def salvar_memoria(dados: dict):
        from core import memoria

        return memoria.salvar(
            instrucoes=dados.get("instrucoes"), gerar=dados.get("gerar")
        )

    @app.post("/api/memoria/fatos")
    def adicionar_fato(dados: dict):
        from core import memoria

        return memoria.adicionar_fato(dados.get("fato", ""))

    @app.delete("/api/memoria/fatos/{indice}")
    def remover_fato(indice: int):
        from core import memoria

        return memoria.remover_fato(indice)

    @app.get("/api/memoria/exportar")
    def exportar_memoria():
        from fastapi.responses import PlainTextResponse

        from core import memoria

        return PlainTextResponse(
            memoria.exportar_markdown(),
            media_type="text/markdown",
            headers={"Content-Disposition": "attachment; filename=memoria-endre.md"},
        )

    @app.get("/api/acesso")
    def obter_acesso():
        from core import acesso

        return acesso.ler()

    @app.post("/api/acesso")
    def salvar_acesso(dados: dict):
        from core import acesso

        if "ativo" in dados:
            return acesso.definir_ativo(dados["ativo"])
        if dados.get("pasta"):
            return acesso.adicionar_pasta(dados["pasta"])
        return acesso.ler()

    @app.delete("/api/acesso/pastas/{indice}")
    def remover_pasta(indice: int):
        from core import acesso

        return acesso.remover_pasta(indice)

    @app.get("/api/plugins")
    def obter_plugins():
        from core import plugins

        return plugins.ler()

    @app.post("/api/plugins")
    def salvar_plugin(dados: dict):
        from core import plugins

        return plugins.definir(dados.get("grupo", ""), dados.get("ativo", True))

    @app.get("/api/biblioteca")
    def biblioteca():
        from core import anexos

        pasta = anexos.PASTA_ANEXOS
        itens = []
        if pasta and pasta.exists():
            for arquivo in sorted(pasta.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
                if arquivo.is_file():
                    itens.append({"nome": arquivo.name, "tamanho": arquivo.stat().st_size})
        return {"itens": itens[:100]}

    @app.delete("/api/biblioteca/{nome}")
    def apagar_da_biblioteca(nome: str):
        from core import anexos

        caminho = anexos.PASTA_ANEXOS / Path(nome).name
        if caminho.is_file():
            caminho.unlink()
        return {"ok": True}

    @app.post("/api/biblioteca/{nome}/abrir-local")
    def abrir_local(nome: str):
        import subprocess

        from core import anexos

        caminho = anexos.PASTA_ANEXOS / Path(nome).name
        if caminho.is_file():
            subprocess.Popen(["explorer", "/select,", str(caminho)])
        return {"ok": True}

    @app.post("/api/parar-fala")
    async def parar_fala():
        if estado["boca"] is not None:
            estado["boca"].parar()
        return {"ok": True}

    # Palavra de ativação: ouvir "ENDRE" sem clicar. Desligado por padrão.
    comandos_ativacao = []

    def _chamado():
        try:
            pegar_boca().falar("Pois não?")
        except Exception:
            pass

    from core.ativacao import Ativacao

    ativacao = Ativacao(pegar_ouvido, comandos_ativacao.append, _chamado)

    @app.post("/api/ativacao/ligar")
    def ativacao_ligar():
        ativacao.ligar()
        return {"ligado": True}

    @app.post("/api/ativacao/desligar")
    def ativacao_desligar():
        ativacao.desligar()
        return {"ligado": False}

    @app.get("/api/ativacao/comando")
    def ativacao_comando():
        comando = comandos_ativacao.pop(0) if comandos_ativacao else None
        return {"comando": comando, "ligado": ativacao.ligado}

    app.mount("/static", StaticFiles(directory=PASTA_STATIC), name="static")
    return app


app = create_app()
