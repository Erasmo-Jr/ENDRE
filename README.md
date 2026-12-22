# ENDRE

![Python](https://img.shields.io/badge/Python-3.12-blue)
![Runtime](https://img.shields.io/badge/runtime-Ollama-black)
![Status](https://img.shields.io/badge/status-em%20desenvolvimento-yellow)

**ENDRE** (*Enhanced Neural Digital Reasoning Engine*) é um assistente pessoal de IA **local**, estilo Jarvis, feito em Python. A conversa, a voz e os dados ficam no computador; a internet só entra quando a pergunta pede informação atual (ver [Privacidade](#privacidade)).

A ideia central é a **otimização**: em vez de usar um modelo grande para tudo, o ENDRE mantém um modelo leve sempre pronto para conversar e só carrega um modelo mais pesado quando o pedido realmente exige, liberando a VRAM depois de um tempo sem uso.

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
- **Boca:** fala as respostas com o Piper, voz local em português brasileiro (`pt_BR-faber-medium`, baixada uma vez para `modelos/vozes/`, fora do Git). O texto é limpo antes de falar: Markdown sai e bloco de código vira um aviso curto.
- **Internet:** o prompt do sistema leva a data de hoje e a cidade atual (aproximada pelo IP, com cache de um dia), então ele não acha que está em 2023. Perguntas atuais (clima, preço, notícias, lançamentos) disparam uma busca no DuckDuckGo — Brave como plano B — e a resposta cita as fontes. A busca usa o contexto da conversa: "contagem MG" depois de "como está o clima?" também busca.
- **Ferramentas:** o modelo pode agir no PC por ferramentas (`core/ferramentas.py`). Leitura é livre: listar pastas, ler arquivos, `git status`/`git log`. Escrita — escrever arquivo, commit e push — só executa depois da minha confirmação num cartão na tela, e tudo fica registrado em `logs/acoes.log`. Arquivos de credencial são recusados até em leitura, e a escrita fica dentro da pasta do projeto. Como o modelo local às vezes *narra* a ação em vez de chamar a ferramenta, o Engine insiste e, se precisar, monta a ação pedindo os argumentos em JSON — a confirmação continua sendo minha.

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
- [x] Ferramentas de escrita com confirmação: escrever arquivo, commit e push, com log de ações — no primeiro teste completo, ele criou o `ideias.txt`, commitou e deu push neste repositório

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

## Como rodar

Requisitos: Python 3.12 e [Ollama](https://ollama.com) instalado.

```bash
git clone https://github.com/Erasmo-Jr/ENDRE.git
cd ENDRE
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

ollama pull qwen2.5:3b
ollama pull qwen2.5:14b

python main.py
```

Para conversar por voz (precisa de microfone), rode `python main_voz.py` em vez do `main.py`.

Para usar a interface web, rode `python main_web.py` e abra http://127.0.0.1:8000 no navegador. As conversas ficam salvas em `data/endre.db`, só neste computador.

Para usar como aplicativo, numa janela própria, em cinza escuro, com detalhes azuis (sem navegador), rode `python main_app.py`. Por dentro é a mesma interface web, então as melhorias valem para os dois.

O modelo pesado precisa de cerca de 10 GB de VRAM. Em placas menores, troque os modelos em `core/config.py`. A transcrição de voz usa a GPU NVIDIA quando disponível (as bibliotecas CUDA já vêm no `requirements.txt` no Windows); sem GPU, ela volta para a CPU automaticamente.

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
- Ferramentas de escrita nunca executam sem confirmação na tela, e cada ação confirmada vai para `logs/acoes.log`.

## Próximos passos

- [ ] Contas: Gmail e Google Agenda pelas APIs oficiais, leitura livre e envio/criação com confirmação
- [ ] Voz: palavra de ativação; falar frase por frase durante a geração
- [ ] "ENDRE vê minha tela" para ajudar a entender código e erros
- [ ] Abrir programas e sites a pedido
- [ ] API local (FastAPI) para outros clientes
- [ ] App Android como cliente do núcleo no PC
- [ ] Interface visual ("a cara do ENDRE"): roda em segundo plano, com aparência robótica e ondas sonoras animadas quando ele responde falando

## Sobre

Projeto pessoal de **Erasmo**, em desenvolvimento ativo.
