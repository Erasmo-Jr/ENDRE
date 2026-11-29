# ENDRE

![Python](https://img.shields.io/badge/Python-3.12-blue)
![Runtime](https://img.shields.io/badge/runtime-Ollama-black)
![Status](https://img.shields.io/badge/status-em%20desenvolvimento-yellow)

**ENDRE** (*Enhanced Neural Digital Reasoning Engine*) é um assistente pessoal de IA **100% local**, estilo Jarvis, feito em Python. Nenhum dado sai do computador.

A ideia central é a **otimização**: em vez de usar um modelo grande para tudo, o ENDRE mantém um modelo leve sempre pronto para conversar e só carrega um modelo mais pesado quando o pedido realmente exige, liberando a VRAM depois de um tempo sem uso.

## Como funciona

```mermaid
flowchart LR
    U[Você] --> CLI[Interface CLI]
    CLI --> E[Engine]
    E --> R{Roteador}
    R -->|pedido simples| L["qwen2.5:3b<br/>sempre na VRAM"]
    R -->|pedido difícil| H["qwen2.5:14b<br/>sob demanda"]
    E --> LOG[("logs/endre.jsonl")]
```

- **Roteador:** o modelo leve classifica o pedido como simples ou complexa. Pedidos muito longos vão direto ao modelo pesado e, se a classificação falhar, entram as palavras-chave como plano B.
- **Engine:** mantém o histórico da conversa, responde em streaming e mede o tempo de cada resposta.
- **Interface:** separada do núcleo, para que voz, API e app Android sejam apenas novas interfaces usando o mesmo `core`.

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

O modelo pesado precisa de cerca de 10 GB de VRAM. Em placas menores, troque os modelos em `core/config.py`.

## Estrutura do projeto

```
ENDRE/
├── core/
│   ├── config.py    # modelos, keep_alive, contexto, prompt do sistema
│   ├── router.py    # escolhe o modelo leve ou o pesado
│   ├── engine.py    # histórico, chamada ao Ollama e métricas
│   └── logger.py    # grava o log local
├── interfaces/
│   └── cli.py       # interface de texto no terminal
├── main.py
├── avaliar_roteador.py  # mede o acerto do roteador contra um gabarito
├── comparar_modelos.py  # mostra as respostas dos dois modelos lado a lado
└── requirements.txt
```

## Próximos passos

- [ ] Voz: palavra de ativação, fala para texto e resposta falada
- [ ] "ENDRE vê minha tela" para ajudar a entender código e erros
- [ ] Ferramentas para controlar o PC, sempre com confirmação e log
- [ ] API local (FastAPI) para outros clientes
- [ ] App Android como cliente do núcleo no PC
- [ ] Interface visual ("a cara do ENDRE"): roda em segundo plano, com aparência robótica e ondas sonoras animadas quando ele responde falando

## Sobre

Projeto pessoal de **Erasmo**, em desenvolvimento ativo.