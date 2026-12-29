# ENDRE

![Python](https://img.shields.io/badge/Python-3.12-blue)
![Runtime](https://img.shields.io/badge/runtime-Ollama-black)
![Status](https://img.shields.io/badge/status-em%20desenvolvimento-yellow)

**ENDRE** (*Enhanced Neural Digital Reasoning Engine*) é um assistente pessoal de IA **local**, estilo Jarvis, feito em Python. A conversa, a voz e os dados ficam no computador; a internet só entra quando a pergunta pede informação atual (ver [Privacidade](#privacidade)).

A ideia central é a **otimização**: em vez de usar um modelo grande para tudo, o ENDRE mantém um modelo leve sempre pronto para conversar e só carrega um modelo mais pesado quando o pedido realmente exige, liberando a VRAM depois de um tempo sem uso.

### PC principal
<p align="center"><img src="docs/PC_Principal.png" width="760" alt="ENDRE no PC principal"></p>

### Notebook
<p align="center"><img src="docs/Notebook.png" width="760" alt="ENDRE no notebook"></p>

### Celular Android
<p align="center"><img src="docs/android.jpg" width="300" alt="ENDRE no celular"></p>

## Como funciona

```mermaid
flowchart LR
    U[Você] --> CLI[Interfaces: CLI / Voz / Web / App]
    CLI --> E[Engine]
    CLI --> DB[("data/endre.db<br/>conversas salvas")]
    E --> R{Roteador}
    R -->|pedido simples| L["qwen2.5:3b<br/>sempre na VRAM"]
    R -->|pedido difícil| H["qwen2.5:14b<br/>sob demanda"]
    E --> LOG[("logs/endre.jsonl")]
    E --> B[Busca na internet<br/>DuckDuckGo / Brave]
    E --> F[Ferramentas<br/>arquivos e Git, com confirmação]
```

- **Roteador:** o modelo leve classifica o pedido como simples ou complexa. Pedidos muito longos vão direto ao modelo pesado e, se a classificação falhar, entram as palavras-chave como plano B.
- **Engine:** mantém o histórico da conversa, responde em streaming e mede o tempo de cada resposta.
- **Interface:** separada do núcleo, para que voz, API e app Android sejam apenas novas interfaces usando o mesmo `core`.
- **Ouvido:** escuta o microfone, detecta o início e o fim da fala e transcreve com o Whisper rodando localmente na GPU (com volta automática para a CPU se algo faltar). Um filtro de confiança descarta ruídos e textos inventados pelo reconhecimento de fala.
- **Boca:** fala as respostas com voz natural local (Kokoro, `pm_alex` em português brasileiro, modelo baixado uma vez e depois offline), com o Piper (`pt_BR-faber-medium`) de reserva se algo faltar. O texto é limpo antes de falar: Markdown sai e bloco de código vira um aviso curto. No celular, quem fala é a voz nativa do Android; no notebook cliente, o microfone grava lá e o Whisper do PC transcreve.
- **Internet:** o prompt do sistema leva a data de hoje e a cidade atual (aproximada pelo IP, com cache de um dia), então ele não acha que está em 2023. Perguntas atuais (clima, preço, notícias, lançamentos) disparam uma busca no DuckDuckGo — Brave como plano B — e a resposta cita as fontes. A busca usa o contexto da conversa: "contagem MG" depois de "como está o clima?" também busca.
- **Ferramentas:** o modelo pode agir no PC por ferramentas (`core/ferramentas.py`). Leitura é livre: listar pastas, ler arquivos, `git status`/`git log` de qualquer projeto meu e os repositórios públicos da minha conta no GitHub. Escrita — escrever arquivo em qualquer projeto meu, commit, push, abrir programa/site, enviar e-mail, criar evento, controlar o PC (volume, mídia, bloquear), abrir/criar pastas e mover/renomear arquivos — só executa depois da minha confirmação num cartão na tela (ou com permissão permanente que eu concedo e posso revogar nas configurações), e tudo fica registrado em `logs/acoes.log`. Arquivos de credencial são recusados até em leitura. Como o modelo local às vezes *narra* a ação em vez de chamar a ferramenta, o Engine insiste e, se precisar, monta as ações pedindo os argumentos em JSON — pedido com várias ações (criar + commit + push) gera todos os cartões.
- **Memória:** conhecimento salvo sobre mim (`core/memoria.py`, em `data/memoria.json`, fora do Git): instruções permanentes e fatos que ele guarda quando digo "lembra que...", valendo em todas as conversas. Dá para ver, excluir e exportar nas configurações.
- **Agentes especialistas:** seis agentes dividem o trabalho — Candidaturas, Programação, E-mail e Agenda, PC e Arquivos, Imagens e Vídeos (`core/agentes.py`). O ENDRE principal conversa e distribui; cada agente só conhece as ferramentas da área dele e erra menos. Chat de projeto fica fixo no agente de Programação e no modelo pesado.
- **Autoeficiência:** o ENDRE foi feito para não depender de ninguém. Código Python quebrado não entra no projeto (validação de sintaxe antes de escrever); se vier quebrado, ele reescreve corrigido e tenta de novo sozinho. Escreveu um `.py`, já roda o autoteste (`testar_codigo`: compila e importa sem executar o programa) e manda o relatório "Revisado" com o cartão de commit local — e, depois do commit, o cartão de push. Falhas ficam guardadas (`data/erros.json`, fora do Git) e entram no prompt como "não repita". No chat de projeto, perguntar os arquivos lista direto da ferramenta, sem enrolar.
- **Palavra de ativação: escuta local opcional (`core/ativacao.py`): chamar "ENDRE, ..." por voz executa o pedido e a resposta vem falada, sem clicar em nada.

## O que já funciona

- [x] Núcleo separado da interface (`core/` e `interfaces/`)
- [x] Troca automática entre modelo leve e pesado
- [x] Resposta em streaming no terminal
- [x] Métricas por resposta: tempo total, 1º token, carga do modelo, leitura do prompt e tokens por segundo
- [x] Log local em JSON Lines (fora do Git, pois guarda as conversas)
- [x] Histórico limitado e contexto de 8192 tokens
- [x] Roteador inteligente: o modelo leve classifica a dificuldade do pedido
- [x] Aquecimento do modelo leve ao iniciar
- [x] Scripts para avaliar o roteador e comparar as respostas dos modelos
- [x] Ouvido: fala para texto com Whisper `small` na GPU, com filtro contra ruído e invenção
- [x] Conversa por voz de ponta a ponta (`main_voz.py`): escuta, transcreve, responde em texto e **fala a resposta**; encerra falando "sair" ou com Ctrl+C
- [x] Interface web local estilo ChatGPT/Claude (`main_web.py`): barra lateral com conversas salvas em SQLite (`data/endre.db`, fora do Git), resposta em streaming, métricas por resposta e botão de falar pelo microfone
- [x] Aplicativo em janela própria (`main_app.py`, via pywebview), em cinza escuro com detalhes azuis: a mesma interface web, sem navegador, com botão de voz liga/desliga (ele fala as respostas) e parar fala
- [x] Latência da voz reduzida: transcrição na GPU em 0,08–0,19 s, com aquecimento automático na abertura
- [x] Markdown na interface: títulos, listas, tabelas, links, código com botão de copiar
- [x] Internet: data atual no prompt, busca com fontes para perguntas atuais e localização aproximada por IP
- [x] Ferramentas de leitura: listar pastas, ler arquivos e olhar o Git do projeto
- [x] Anexos: colar print (Ctrl+V), buscar arquivo (📎) ou arrastar para a janela; imagens são transcritas pelo modelo de visão `qwen2.5vl:7b` e respondidas pelo pesado `qwen2.5:14b` e arquivos de texto/PDF/DOCX têm o conteúdo lido na conversa
- [x] Ferramentas de escrita com confirmação: escrever arquivo, commit e push, com log de ações — no primeiro teste completo, ele criou o `ideias.txt`, commitou e deu push neste repositório
- [x] Gmail e Agenda conectados pelo navegador (OAuth), com leitura livre e envio/evento com confirmação
- [x] Abrir programas e sites conhecidos a pedido, com confirmação
- [x] Palavra de ativação: chamar "ENDRE" por voz, sem clicar; pedido por voz é respondido por voz
- [x] Permissões permanentes: confirmar uma vez, permitir sempre ou recusar; revogar e redefinir (com dupla confirmação) nas configurações
- [x] Interface estilo Claude/Muse: lateral com Criar, Procurar, Projetos, Sua biblioteca, Plugins e Fixados; configurações com menu lateral (Geral, Voz, Conta Google, Permissões, Acesso ao sistema, Memória), sem emoji colorido
- [x] Acesso ao sistema configurável: interruptor de acesso a arquivos e pastas bloqueadas que ele nunca vê
- [x] Aplicativo de verdade no Windows: ícone próprio (bola azul), inicia com o Windows minimizado (`instalar_autostart.py`, opção liga/desliga em configurações → Voz), executável `dist/ENDRE.exe` (`gerar_exe.py`), trava de instância única (clicar de novo traz a janela que já está aberta para frente), ícone na bandeja do Windows perto do relógio (fechar no X só esconde; sair é pelo menu da bandeja), interruptores **Iniciar com o Windows** e **Iniciar minimizado** nas configurações e botão ■ para parar uma resposta no meio
- [x] Memória sobre o dono: instruções permanentes, "lembra que...", ver/excluir/exportar
- [x] Plugins: ligar/desligar grupos de ferramentas (Arquivos, Git, Google, Abrir)
- [x] Outros projetos: lê, edita, commita e dá push nos projetos vizinhos e lê os repositórios públicos do GitHub — teste completo no `cadastro-fullstack` (criou `notas.txt`, commit `7473750`, push na `main`)
- [x] Modelo pesado Qwen3 14b testado e reprovado em 22/12/2026; o pesado continua o Qwen2.5 14b
- [x] Personalidade descontraída e bem-humorada; técnico só quando o assunto pede
- [x] Balões de sugestão após cada resposta: próximos passos clicáveis gerados pelo modelo leve
- [x] Título da conversa pelo assunto (ex.: "Dúvidas sobre API"), gerado pelo modelo leve
- [x] Interface minimalista: caixa só com "Mensagem", modelos só nas configurações
- [x] **Ferramentas** na lateral: **Candidaturas**, **Programação**, **Imagens** e **Vídeos**
- [x] Candidaturas: escolhas salvas (tipo de vaga, modalidade, cidade — remoto vale de qualquer lugar), busca no LinkedIn público só com candidatura simplificada, lista direta da ferramenta (sem o modelo reescrever nem inventar vaga) e preparar candidatura (monta o texto e abre a vaga; o clique final é meu)
- [x] Programação: projetos vizinhos com selo ⎇ GitHub, chat exclusivo por projeto (já entra sabendo os arquivos e o README), Novo chat do projeto, criar projeto e **importar repositório do GitHub** (clona ao lado do ENDRE e abre o chat)
- [x] Biblioteca completa em grade de cartões: miniaturas, abrir imagem dentro do app com zoom, abrir em nova aba, abrir local do arquivo, usar no chat e apagar
- [x] Menu do aplicativo (Arquivo, Editar, Visualizar, Ir, Configurações, Ajuda) flutuando sobre a tela, igual ao Claude
- [x] Copiar de verdade: selecionar texto, botão Copiar, botão direito com reações/Responder/Copiar/Compartilhar e barra de seleção com Responder/Ler em voz alta
- [x] Voz natural com Kokoro (`pm_alex`), Piper de reserva, sem avisos no console
- [x] Seis agentes especialistas: Candidaturas, Programação, E-mail e Agenda, PC e Arquivos, Imagens e Vídeos
- [x] Chat longo compacta sozinho: resumo automático do antigo + mensagens recentes, sem perder o contexto do projeto
- [x] Autoeficiência programando: sintaxe validada antes de escrever, autocorreção, autoteste depois de escrever, relatório "Revisado", cartão de commit local e cartão de push — ciclo completo testado no `cadastro-fullstack` (`util.py` e `start.bat` escritos, testados, commitados e publicados por ele)
- [x] Memória de erros: ele aprende com as próprias falhas e não repete
- [x] Print anexado chega de verdade ao modelo de visão (antes o frontend mostrava a miniatura mas não enviava o anexo)
- [x] **Visão em dois passos**: o modelo de visão (`qwen2.5vl:7b`) só lê e transcreve o print; quem responde é o modelo pesado de texto (`qwen2.5:14b`), que raciocina melhor. Questões de múltipla escolha vêm organizadas em **Pergunta / Resposta / Explicação**, com respiro entre os blocos, justificativa de por que as outras alternativas não são e admissão de dúvida em vez de chute — testado estudando pelo freeCodeCamp, acertando as questões do print
- [x] Interface do chat refinada: miniatura do print solta (sem nome do arquivo), balão de texto separado, clique amplia com zoom suave (clique aproxima no ponto, rolagem do mouse ajusta, Esc fecha), ações da mensagem estilo Muse (menu ··· com Salvar/Excluir, copiar, responder com citação) e tela de boas-vindas some ao começar a conversa
- [x] Boot só na bandeja: ao ligar o Windows, o ENDRE nasce escondido, só com o ícone perto do relógio (sem barra de tarefas); abrir é clicando no ícone. **Sair** no menu da bandeja encerra o processo de verdade
- [x] **Agente de Imagens** no chat normal: FLUX.1 schnell local na GPU (transformer em 4 bits para caber na placa junto com os modelos de conversa, processo separado para nunca derrubar o ENDRE), imagem aparece na conversa, clique amplia com zoom/salvar/compartilhar e fica salva na biblioteca
- [x] **Agente de Vídeos** no chat normal: LTX-Video local gerando clipe curto que toca direto na conversa e fica salvo na biblioteca

## Resultados medidos

Medidos na minha máquina (RTX 5080 de 16 GB), com os dois modelos na GPU:

| Modelo | Velocidade | Carga na VRAM | Memória usada |
|---|---|---|---|
| qwen2.5:3b | ~295 tok/s | permanece carregado | ~2,2 GB |
| qwen2.5:14b | ~83-87 tok/s | ~2-5 s na primeira vez | ~10 GB (contexto 8192) |

### Acerto do roteamento

Em 25 pedidos classificados por mim (o gabarito indica se o modelo leve basta ou se o pesado é necessário):

| Método | Acertos |
|---|---|
| Roteador inteligente (o modelo leve classifica) | 22/25 |
| Apenas palavras-chave | 19/25 |

Todos os erros do roteador inteligente mandaram pedidos simples ao modelo pesado (custa tempo, não qualidade). O método de palavras-chave errou nos dois sentidos, e quatro vezes mandou pedidos difíceis ao modelo leve.

### Voz de ponta a ponta (22/12/2026)

Teste com três pedidos falados, um de cada tipo:

| Pedido | Transcrição | Modelo escolhido | Tempo de resposta |
|---|---|---|---|
| Conversa curta ("tudo bem com você hoje?") | 1,61 s, fiel | qwen2.5:3b | 0,13 s |
| Explicação técnica (lista x tupla no Python) | 1,86 s, fiel | qwen2.5:14b | 7,49 s (2,56 s foi a carga do modelo) |
| Pedido de código (função de números pares) | 1,91 s, com um erro ("derrove" em vez de "devolve") | qwen2.5:14b | 1,9 s |

O roteador acertou os três casos. O erro de transcrição não atrapalhou: o prompt do sistema avisa o modelo de que a mensagem pode vir de reconhecimento de voz e pede para interpretar pela intenção. Por isso, por enquanto fica o Whisper `small` — o `medium` transcreveria um pouco melhor, mas deixaria a resposta mais lenta para corrigir erros que não estão atrapalhando. A transcrição levava de 1,6 a 1,9 s na CPU; a redução dessa latência veio logo depois, no mesmo dia (abaixo).

### Latência da voz (22/12/2026)

Três ajustes, medidos um de cada vez:

| Ajuste | Resultado |
|---|---|
| Silêncio de fim de fala: 1,0 s → 0,85 s | 0,7 s cortava pausas no meio da frase; 0,85 s não corta e ainda é mais rápido |
| `beam_size` do Whisper: 5 → 3 | 1 errou "tupla" ("topling") por um ganho pequeno; 3 manteve a precisão |
| Whisper na GPU (CUDA, float16) | transcrição de ~1,5 s para 0,08–0,19 s |

Na GPU, a primeira transcrição pagava ~8 s de aquecimento do CUDA; um aquecimento automático na abertura (áudio sintético de 1 s) paga essa conta antes da primeira fala. Somando tudo, entre terminar de falar e o modelo começar a responder caiu de ~2,7 s para cerca de 1 s — quase tudo é a espera do silêncio de fim de fala.

## Como rodar (passo a passo)

### 1. Pré-requisitos

- **Python 3.12** — baixe em [python.org](https://www.python.org/downloads/) e, na instalação, marque **"Add python.exe to PATH"**.
- **Git** — baixe em [git-scm.com](https://git-scm.com/download/win).
- **Ollama** — baixe em [ollama.com](https://ollama.com) e deixe ele rodando (ícone na bandeja do Windows). É ele que executa os modelos localmente.
- **GPU NVIDIA (recomendado)** — o modelo pesado usa cerca de 10 GB de VRAM e o de visão, cerca de 6 GB. Sem GPU funciona, mas bem mais lento; nesse caso vale trocar os modelos por menores em `core/config.py`.
- **Microfone e alto-falante** — só para a conversa por voz.

### 2. Baixar o projeto

Abra o PowerShell na pasta onde quer guardar o projeto e rode:

```powershell
git clone https://github.com/Erasmo-Jr/ENDRE.git
cd ENDRE
```

### 3. Criar o ambiente virtual e instalar as dependências

Ainda no PowerShell, dentro da pasta do projeto:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Isso instala tudo de uma vez: FastAPI e uvicorn (interface), pywebview (janela do aplicativo), faster-whisper (transcrição de voz), Kokoro e Piper (voz falada), pypdf (leitura de PDF anexado), diffusers/transformers (agentes de imagens e vídeos) e, no Windows, as bibliotecas CUDA para transcrever na GPU. Para imagens e vídeos na GPU, o torch precisa ser a versão CUDA: `pip install torch --index-url https://download.pytorch.org/whl/cu128` (force a troca com `--force-reinstall` se já tiver a versão CPU).

> Se o PowerShell bloquear o `Activate.ps1` ("a execução de scripts foi desabilitada"), rode uma vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, confirme com `S` e tente ativar de novo. Nas próximas vezes, basta ativar o ambiente antes de rodar: `.\.venv\Scripts\Activate.ps1`.

### 4. Baixar os modelos do Ollama

```powershell
ollama pull qwen2.5:3b     # modelo leve, sempre pronto (~2 GB)
ollama pull qwen2.5:14b    # modelo pesado, sob demanda (~9 GB)
ollama pull qwen2.5vl:7b   # modelo de visão, para prints e imagens (~6 GB)
```

A voz falada natural (Kokoro, ~300 MB, baixada uma vez e depois usada offline; Piper `pt_BR-faber-medium`, ~63 MB, de reserva), o modelo de transcrição (Whisper `small`), o FLUX.1 schnell das imagens (~12 GB) e o LTX-Video dos vídeos baixam sozinhos no primeiro uso.

### 5. Rodar — escolha a interface

Com o ambiente virtual ativado, dentro da pasta do projeto:

| Comando | O que abre |
|---|---|
| `python main_app.py` | **Aplicativo em janela própria** (recomendado): chat com conversas salvas, voz, anexos e confirmações |
| `python main_web.py` | A mesma interface no navegador, em http://127.0.0.1:8000 |
| `python main_voz.py` | Conversa só por voz no terminal: escuta, responde e fala; encerra falando "sair" ou com Ctrl+C |
| `python main.py` | Chat de texto simples no terminal |

Na primeira abertura, o modelo leve, o ouvido e a voz aquecem em segundo plano — pode levar alguns segundos até ficar tudo pronto.

No Windows, para ele nascer sozinho minimizado ao ligar o PC: `python instalar_autostart.py` (a opção **Iniciar minimizado** fica em configurações → Voz; clique manual sempre abre a janela na tela). Para gerar o executável: `pip install pyinstaller pystray` e `python gerar_exe.py` — sai em `dist/ENDRE.exe`, com a bola azul de ícone, sem console e com ícone na bandeja. Feche o ENDRE antes de gerar de novo, senão o Windows bloqueia sobrescrever o .exe em uso. O .exe usa a mesma pasta do projeto para `data/`, `logs/` e `modelos/` (`core/caminhos.py`), então conversas, memória, permissões e a conta do Google são as mesmas do modo Python. Para um atalho na área de trabalho com a bola azul: `python criar_atalho.py`.

### 6. Usando no dia a dia

- **Conversar:** digite e aperte Enter (Shift+Enter quebra a linha). As conversas ficam salvas na barra lateral.
- **Falar:** o botão **◉** na caixa transcreve sua fala para a mensagem. Nas **configurações (engrenagem) → Voz** ficam os interruptores de chamar por voz ("ENDRE, ...") e de respostas faladas.
- **Anexar:** botão **＋**, colar um print com **Ctrl+V** ou arrastar o arquivo para a janela. Prints e imagens são lidos pelo modelo de visão e respondidos pelo modelo pesado; textos, código, PDF e DOCX têm o conteúdo lido.
- **Perguntas atuais:** clima, preço, notícias e afins ele busca na internet e cita as fontes.
- **Agir no PC:** peça coisas como "como está o git do projeto?", "lê meu repositório cadastro-fullstack" ou "cria um arquivo notas.txt, depois faz commit e push". Leitura ele faz direto; escrita aparece num cartão para **confirmar, permitir sempre ou recusar** antes de executar.
- **Memória:** diga "lembra que..." e ele guarda; veja e edite em **configurações → Memória**.

### 7. Atualizar para a versão mais nova

Feche o ENDRE e rode, dentro da pasta do projeto:

```powershell
git pull origin master
pip install -r requirements.txt
```

O segundo comando só faz diferença quando entra alguma dependência nova.

### Configuração (`core/config.py`)

| Opção | O que faz |
|---|---|
| `LIGHT_MODEL` / `HEAVY_MODEL` / `MODELO_VISAO` | Troca os modelos do Ollama |
| `BUSCA_ATIVA = False` | Desliga a busca na internet |
| `LOCALIZACAO_ATIVA = False` | Desliga a cidade aproximada pelo IP (usa `CIDADE`) |
| `CIDADE` | Cidade reserva, quando a localização está desligada ou falha |
| `TTS_ATIVO = False` | Desliga a voz falada |
| `FERRAMENTAS_ATIVAS = False` | Desliga as ferramentas de PC/Git |
| `WHISPER_DEVICE = "cpu"` | Força a transcrição na CPU |

### Problemas comuns

- **"O Ollama está rodando?" / erro ao responder:** abra o Ollama pela bandeja do Windows e confirme os modelos com `ollama list`.
- **Resposta muito lenta ou erro de memória na GPU:** a placa pode não ter VRAM para o modelo pesado/visão; troque por modelos menores em `core/config.py`.
- **Push pedindo login:** na primeira vez que ele der `git push`, o Git abre a tela de login do GitHub — é só entrar uma vez que fica salvo.
- **Porta 8000 ocupada:** já existe um ENDRE aberto; feche a outra janela ou use a que já está rodando (o aplicativo reaproveita o servidor). Abrir o aplicativo de novo não duplica: ele traz a janela existente para frente.
- **Não abriu no boot / abriu e sumiu:** o erro de abertura fica gravado em `logs/app.log`. No boot ele nasce só na bandeja perto do relógio, sem barra de tarefas; fechado no X, volta para a bandeja — clique na bolinha para voltar, ou **Sair** no menu dela para encerrar de verdade.

## Estrutura do projeto

```
ENDRE/
├── core/
│   ├── config.py    # modelos, keep_alive, contexto, prompt do sistema
│   ├── router.py    # escolhe o modelo leve ou o pesado
│   ├── engine.py    # histórico, chamada ao Ollama e métricas
│   ├── ouvido.py    # microfone + transcrição com Whisper
│   ├── boca.py      # resposta falada com Piper
│   ├── busca.py     # busca na internet para perguntas atuais
│   ├── localizacao.py # cidade aproximada pelo IP, com cache diário
│   ├── ferramentas.py # ações no PC e no Git, com confirmação
│   ├── anexos.py    # arquivos anexados: prints, textos, PDF e DOCX
│   ├── ativacao.py  # palavra de ativação: chamar ENDRE por voz
│   ├── permissoes.py # permissões permanentes (data/permissoes.json)
│   ├── memoria.py   # conhecimento salvo sobre o dono (data/memoria.json)
│   ├── acesso.py    # acesso a arquivos e pastas bloqueadas
│   ├── plugins.py   # grupos de ferramentas ligáveis/desligáveis
│   ├── github_conta.py # leitura dos repositórios públicos no GitHub
│   ├── google_contas.py # Gmail e Agenda (OAuth pelo navegador)
│   ├── conversas.py # histórico das conversas em SQLite
│   └── logger.py    # grava o log local
├── interfaces/
│   ├── cli.py       # interface de texto no terminal
│   ├── voz.py       # interface de voz (escuta, transcreve, pergunta)
│   ├── web.py       # servidor da interface web (FastAPI)
│   └── web_static/  # página da interface web (HTML, CSS e JS)
├── main.py          # entrada da interface de texto
├── main_voz.py      # entrada da interface de voz
├── main_web.py      # entrada da interface web
├── main_app.py      # entrada do aplicativo (janela própria)
├── avaliar_roteador.py  # mede o acerto do roteador contra um gabarito
├── comparar_modelos.py  # mostra as respostas dos dois modelos lado a lado
├── calibrar_volume.py   # mede o volume do microfone para ajustar o limite de fala
├── testar_microfone.py  # testa se o microfone está captando
├── testar_whisper.py    # testa a transcrição com um áudio gravado
├── testar_ouvido.py     # testa só a escuta e a transcrição
├── ideias.txt           # ideias de melhoria que o próprio ENDRE escreveu e commitou
└── requirements.txt
```

## Privacidade

- Conversas, voz, arquivos e logs ficam só neste computador (`data/`, `logs/` e `modelos/` estão fora do Git).
- A busca na internet só acontece em perguntas atuais, e só a consulta sai do PC. Dá para desligar com `BUSCA_ATIVA = False` em `core/config.py`.
- A localização é só a cidade aproximada do IP — sem GPS, sem endereço, sem histórico — consultada uma vez por dia e guardada em cache local. Dá para desligar com `LOCALIZACAO_ATIVA = False`.
- Ferramentas de escrita nunca executam sem confirmação na tela — salvo permissão permanente concedida pelo dono, revogável nas configurações — e cada ação vai para `logs/acoes.log`.
- Memória, permissões, acesso, plugins e token do Google ficam em `data/`, fora do Git. Pastas bloqueadas nas configurações nunca são lidas nem escritas.
- A escuta da palavra de ativação é 100% local (Whisper) e desligada por padrão; nada é gravado nem enviado.

## Gmail e Agenda

Login pelo navegador, como nos outros assistentes: **engrenagem →
Conta Google → Conectar → Entrar com o Google pelo navegador**. Para isso o
ENDRE precisa estar registrado uma vez no Google Cloud (projeto ENDRE,
Gmail API e Google Calendar API ativadas, tela de consentimento externa com
o dono como usuário de teste, cliente OAuth "Aplicativo para computador"
baixado como `credentials.json` na pasta do projeto — fora do Git).
Alternativa sem registro: e-mail + senha de app do Google, na mesma tela.
Leitura de e-mails e agenda é livre; enviar e-mail e criar evento passam
pelo cartão de confirmação e ficam no log. O token fica em
`data/google_token.json`, só neste computador. Em modo de teste a
autorização expira em 7 dias: é só clicar no botão e autorizar de novo.

## Próximos passos

- [x] ENDRE vê a tela quando pedido ("dá um print aí", "olha a minha tela", "captura a tela"...): captura só na hora, sem guardar a imagem; captura os dois monitores
- [x] Fala frase por frase durante a geração, sem esperar a resposta terminar
- [x] Reações com emoji nas mensagens (só quando cabe) e código colorido estilo Claude
- [x] Cartão de permissão estilo Muse e preferências de voz salvas em disco
- [x] Voz faber definitiva (cadu e jeff testadas e reprovadas em 22/12/2026)
- [x] A cara do ENDRE: orbe azul com ondas que reage ao estado (parado, ouvindo, pensando, falando), no topo e na tela inicial
- [x] Captura de tela pega os dois monitores
- [x] Publicar o app no Google (em produção desde 22/12/2026; autorização não expira mais)
- [x] Tirar as informações de velocidade das respostas (ficaram só fontes da internet e ferramentas usadas)
- [ ] API local (FastAPI) para outros clientes
- [x] App Android como cliente do núcleo no PC, pela rede privada do Tailscale com token (voz sai no celular)
- [x] Cliente leve para outro PC (`cliente.py` + `instalar_cliente.py`): janela, atalho e microfone do aparelho
- [ ] Mini PC sempre ligado

## Sobre

Projeto pessoal de **Erasmo**, em desenvolvimento ativo.

## Outro PC fraco como cliente

`cliente.py` abre só a janela do ENDRE que roda no PC principal (via
Tailscale + token), sem rodar modelo nenhum. Na primeira abertura pede
endereço e token e guarda em `~/.endre-cliente.json`.
