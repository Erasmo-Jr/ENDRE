// Lógica da página: lista de conversas, envio com streaming e botão de falar.
// Sem bibliotecas externas: só o fetch e o DOM do navegador.

const listaEl = document.getElementById("lista-conversas");
const mensagensEl = document.getElementById("mensagens");
const entradaEl = document.getElementById("entrada");
const enviarEl = document.getElementById("enviar");
const falarEl = document.getElementById("falar");
const tituloEl = document.getElementById("titulo-atual");
const vozEl = document.getElementById("voz");
const anexarEl = document.getElementById("anexar");
const arquivoEl = document.getElementById("arquivo");
const anexosEl = document.getElementById("anexos");
let anexosPendentes = []; // arquivos já enviados ao servidor, aguardando a mensagem

let conversaAtual = null; // id da conversa aberta, ou null numa conversa nova
let respondendo = false;
let controleResposta = null;
let vozLigada = localStorage.getItem("endre-voz") === "ligada";
let falando = false;

function atualizarBotaoVoz() {
  vozEl.textContent = falando ? "⏹ Parar" : vozLigada ? "Ligado" : "Desligado";
  vozEl.classList.toggle("ligado", vozLigada || falando);
  vozEl.title = falando
    ? "Parar fala"
    : vozLigada
      ? "Voz ligada: ele fala as respostas (clique para desligar)"
      : "Voz desligada (clique para ele falar as respostas)";
  vozEl.classList.toggle("ligada", vozLigada);
}

const noCelular = !["127.0.0.1", "localhost"].includes(location.hostname);

async function falarResposta(texto, forcar = false) {
  if ((!vozLigada && !forcar) || !texto.trim()) return;
  if (noCelular && window.EndreAndroid) {
    falando = true;
    atualizarBotaoVoz();
    window.EndreAndroid.falar(texto.replace(/ENDRE/g, "Endre"));
    falando = false;
    atualizarBotaoVoz();
    return;
  }
  if (noCelular && "speechSynthesis" in window) {
    // No celular, quem fala é o próprio celular.
    falando = true;
    atualizarBotaoVoz();
    const fala = new SpeechSynthesisUtterance(texto.replace(/ENDRE/g, "Endre"));
    fala.lang = "pt-BR";
    const vozPt = speechSynthesis.getVoices().find((v) => v.lang.startsWith("pt"));
    if (vozPt) fala.voice = vozPt;
    await new Promise((pronto) => {
      fala.onend = pronto;
      fala.onerror = pronto;
      speechSynthesis.speak(fala);
    });
    falando = false;
    atualizarBotaoVoz();
    return;
  }
  falando = true;
  atualizarBotaoVoz();
  try {
    await pedirJson("/api/falar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ texto }),
    });
  } catch (erro) {
    // Sem voz, a conversa continua em texto.
  } finally {
    falando = false;
    atualizarBotaoVoz();
  }
}

let filaFala = Promise.resolve();
let geracaoFala = 0;
function falarFrase(frase) {
  if (!frase.trim()) return;
  const geracao = geracaoFala;
  filaFala = filaFala.then(() => {
    if (geracao === geracaoFala) return falarResposta(frase, true);
  });
}
function calar() {
  geracaoFala += 1;
  if (window.EndreAndroid) window.EndreAndroid.calar();
  if ("speechSynthesis" in window) speechSynthesis.cancel();
  pedirJson("/api/parar-fala", { method: "POST" }).catch(() => {});
}

// ---------- Utilidades ----------

async function pedirJson(url, opcoes) {
  const resposta = await fetch(url, opcoes);
  if (!resposta.ok) {
    let detalhe = "";
    try {
      detalhe = (await resposta.json()).detail || "";
    } catch (erro) {}
    throw new Error(detalhe || `Erro ${resposta.status} em ${url}`);
  }
  return resposta.json();
}

function rolarParaBaixo() {
  mensagensEl.scrollTop = mensagensEl.scrollHeight;
}

// Renderiza Markdown básico: títulos, negrito, itálico, código, listas,
// tabelas, citações e links. Tudo é criado com createElement/textContent,
// então nada do texto do modelo vira HTML de verdade (sem injeção).

function acrescentarInline(elemento, texto) {
  const padrao =
    /(\*\*([^*]+)\*\*)|(\*([^*]+)\*)|(`([^`]+)`)|(\[([^\]]+)\]\((https?:\/\/[^)\s]+)\))/g;
  let ultimo = 0;
  let achado;
  while ((achado = padrao.exec(texto)) !== null) {
    if (achado.index > ultimo) {
      elemento.appendChild(document.createTextNode(texto.slice(ultimo, achado.index)));
    }
    if (achado[2]) {
      const forte = document.createElement("strong");
      acrescentarInline(forte, achado[2]);
      elemento.appendChild(forte);
    } else if (achado[4]) {
      const italico = document.createElement("em");
      acrescentarInline(italico, achado[4]);
      elemento.appendChild(italico);
    } else if (achado[6]) {
      const codigo = document.createElement("code");
      codigo.className = "inline";
      codigo.textContent = achado[6];
      elemento.appendChild(codigo);
    } else if (achado[8]) {
      const link = document.createElement("a");
      link.href = achado[9];
      link.target = "_blank";
      link.rel = "noopener";
      link.textContent = achado[8];
      elemento.appendChild(link);
    }
    ultimo = padrao.lastIndex;
  }
  if (ultimo < texto.length) {
    elemento.appendChild(document.createTextNode(texto.slice(ultimo)));
  }
}

function blocoComInline(tag, texto) {
  const elemento = document.createElement(tag);
  acrescentarInline(elemento, texto);
  return elemento;
}

function abrirVisorImagem(url) {
  const corpo = abrirPainelAbas("Imagem");
  corpo.textContent = "";
  let zoom = 1;
  const img = document.createElement("img");
  img.src = url;
  img.style.cssText = "max-width:100%;border-radius:10px;display:block;margin:auto;cursor:zoom-in";
  img.addEventListener("click", () => {
    zoom = zoom === 1 ? 2 : 1;
    img.style.maxWidth = zoom === 1 ? "100%" : "none";
    img.style.width = zoom === 1 ? "" : "200%";
  });
  const barra = document.createElement("div");
  barra.className = "acao-botoes";
  barra.style.cssText = "display:flex;gap:8px;margin-top:10px;flex-wrap:wrap";
  const salvar = document.createElement("a");
  salvar.className = "confirmar"; salvar.textContent = "Salvar";
  salvar.href = url; salvar.download = "endre-imagem.png";
  const compartilhar = document.createElement("button");
  compartilhar.className = "recusar"; compartilhar.textContent = "Compartilhar";
  compartilhar.addEventListener("click", async () => {
    if (navigator.share) { try { await navigator.share({ url }); } catch (e) {} }
    else { await navigator.clipboard.writeText(location.origin + url); compartilhar.textContent = "Link copiado"; }
  });
  const novaAba = document.createElement("button");
  novaAba.className = "recusar"; novaAba.textContent = "Abrir em nova aba";
  novaAba.addEventListener("click", () => window.open(url, "_blank"));
  barra.append(salvar, compartilhar, novaAba);
  corpo.append(img, barra);
}
function preencherVideo(elemento, url) {
  const video = document.createElement("video");
  video.src = url;
  video.controls = true;
  video.preload = "metadata";
  video.playsInline = true;
  video.style.cssText =
    "width:100%;max-height:70vh;background:#000;border-radius:12px;display:block;margin:8px 0";
  const barra = document.createElement("div");
  barra.className = "acao-botoes";
  barra.style.cssText = "display:flex;gap:8px;margin:6px 0 10px;flex-wrap:wrap";
  const salvar = document.createElement("button");
  salvar.className = "confirmar";
  salvar.textContent = "Salvar vídeo";
  salvar.addEventListener("click", async () => {
    const nome = decodeURIComponent(url.split("/").pop() || "endre-video.mp4");
    salvar.disabled = true;
    salvar.textContent = "Salvando...";
    try {
      const resposta = await fetch(
        "/api/anexos/salvar-downloads/" + encodeURIComponent(nome),
        { method: "POST" }
      );
      if (!resposta.ok) throw new Error("falhou");
      const dados = await resposta.json();
      salvar.textContent = "Salvo em Downloads: " + dados.nome;
    } catch (e) {
      salvar.disabled = false;
      salvar.textContent = "Não consegui salvar, tenta de novo";
    }
  });
  const abrirPasta = document.createElement("button");
  abrirPasta.className = "recusar";
  abrirPasta.textContent = "Abrir pasta Downloads";
  abrirPasta.addEventListener("click", async () => {
    abrirPasta.disabled = true;
    try {
      await fetch("/api/anexos/abrir-downloads", { method: "POST" });
    } finally {
      abrirPasta.disabled = false;
    }
  });
  const novaAba = document.createElement("button");
  novaAba.className = "recusar";
  novaAba.textContent = "Abrir em nova aba";
  novaAba.addEventListener("click", () => window.open(url, "_blank"));
  barra.append(salvar, abrirPasta, novaAba);
  elemento.append(video, barra);
}
function preencherTexto(elemento, texto) {
  elemento.textContent = "";
  // Limpa asterisco solto que o modelo deixa (linha só com **, ** grudado).
  texto = texto
    .replace(/^\s*\*\*\s*$/gm, "")
    .replace(/^(Pergunta \d+):\*\*/gm, "**$1:**")
    // Pergunta sem rotulo depois de uma Explicacao ganha o rotulo.
    .replace(/(\*\*Explicação:\*\*[^\n]*(?:\n(?!\*\*)[^\n]*)*)\n+([^\n*][^\n]*\?)\n(\*\*Resposta:)/g,
      (m, expl, pergunta, resp) => {
        window.__contadorPergunta = (window.__contadorPergunta || 1) + 1;
        return expl + "\n\n**Pergunta " + window.__contadorPergunta + ":** " + pergunta + "\n" + resp;
      });
  const partes = texto.split("```");
  partes.forEach((parte, indice) => {
    if (indice % 2 === 1) {
      const pre = document.createElement("pre");
      const linguagem = (parte.match(/^([a-zA-Z]+)\n/) || [])[1] || "";
      const codigo = parte.replace(/^[a-zA-Z]+\n/, "").replace(/\n$/, "");
      if (linguagem) {
        const rotulo = document.createElement("div");
        rotulo.className = "linguagem-codigo";
        rotulo.textContent = linguagem;
        pre.appendChild(rotulo);
      }
      colorirCodigo(pre, codigo);
      const copiar = document.createElement("button");
      copiar.className = "copiar";
      copiar.textContent = "Copiar";
      copiar.addEventListener("click", () => {
        navigator.clipboard.writeText(codigo);
        copiar.textContent = "Copiado!";
        setTimeout(() => (copiar.textContent = "Copiar"), 1500);
      });
      const caixaCodigo = document.createElement("div");
      caixaCodigo.className = "caixa-codigo";
      caixaCodigo.appendChild(copiar);
      caixaCodigo.appendChild(pre);
      elemento.appendChild(caixaCodigo);
      return;
    }

    const linhas = parte.split("\n");
    let lista = null;
    let numeroOl = 0; // continua mesmo com marcadores no meio
    let paragrafo = [];
    const fecharParagrafo = () => {
      if (paragrafo.length) {
        elemento.appendChild(blocoComInline("p", paragrafo.join(" ")));
        paragrafo = [];
      }
    };
    const fecharLista = () => {
      lista = null;
    };

    for (let i = 0; i < linhas.length; i++) {
      const linha = linhas[i];
      const titulo = linha.match(/^(#{1,4})\s+(.*)$/);
      const imagemMd = linha.trim().match(/^!\[([^\]]*)\]\(([^)]+)\)$/);
      const videoMd = linha.trim().match(
        /^\[video\]\((\/api\/anexos\/arquivo\/[^\s)]+\.mp4)\)$/i
      );
      if (videoMd) {
        fecharParagrafo(); fecharLista();
        preencherVideo(elemento, videoMd[1]);
        continue;
      }
      if (imagemMd) {
        fecharParagrafo(); fecharLista();
        const img = document.createElement("img");
        img.alt = imagemMd[1]; img.src = imagemMd[2];
        img.style.cssText = "max-width:100%;border-radius:12px;display:block;margin:8px 0;cursor:zoom-in";
        img.title = "Clique para ampliar";
        img.addEventListener("click", () => abrirVisorImagem(img.src));
        elemento.appendChild(img);
        continue;
      }
      const itemUl = linha.match(/^\s*[-*]\s+(.*)$/);
      const itemOl = linha.match(/^\s*\d+[.)]\s+(.*)$/);
      const citacao = linha.match(/^>\s?(.*)$/);
      const ehTabela =
        linha.trim().startsWith("|") &&
        i + 1 < linhas.length &&
        /^\|[\s:|-]+\|$/.test(linhas[i + 1].trim());

      if (ehTabela) {
        fecharParagrafo();
        fecharLista();
        const tabela = document.createElement("table");
        const celulas = (l) =>
          l.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
        const cabecalho = document.createElement("tr");
        celulas(linha).forEach((c) => cabecalho.appendChild(blocoComInline("th", c)));
        tabela.appendChild(cabecalho);
        i += 2;
        while (i < linhas.length && linhas[i].trim().startsWith("|")) {
          const tr = document.createElement("tr");
          celulas(linhas[i]).forEach((c) => tr.appendChild(blocoComInline("td", c)));
          tabela.appendChild(tr);
          i++;
        }
        i--;
        elemento.appendChild(tabela);
      } else if (titulo) {
        fecharParagrafo();
        fecharLista();
        numeroOl = 0;
        elemento.appendChild(
          blocoComInline("h" + Math.min(titulo[1].length + 2, 6), titulo[2])
        );
      } else if (itemUl || itemOl) {
        fecharParagrafo();
        const tipo = itemUl ? "ul" : "ol";
        if (!lista || lista.tagName.toLowerCase() !== tipo) {
          lista = document.createElement(tipo);
          elemento.appendChild(lista);
        }
        const item = blocoComInline("li", (itemUl || itemOl)[1]);
        if (tipo === "ol") item.value = ++numeroOl;
        lista.appendChild(item);
      } else if (citacao) {
        fecharParagrafo();
        fecharLista();
        elemento.appendChild(blocoComInline("blockquote", citacao[1]));
      } else if (/^\s*---\s*$/.test(linha)) {
        fecharParagrafo();
        fecharLista();
        elemento.appendChild(document.createElement("hr"));
      } else if (!linha.trim()) {
        fecharParagrafo();
        // Linha em branco entre itens não fecha a lista (senão numerada vira tudo 1).
      } else {
        fecharLista();
        // Linha que começa com rótulo em negrito (**Pergunta**, **Resposta**,
        // **Explicação**) abre parágrafo próprio, nunca gruda na anterior.
        if (/^\*\*[^*]+\*\*/.test(linha.trim())) fecharParagrafo();
        paragrafo.push(linha.trim());
        if (/^\*\*Pergunta \d+:/.test(linha.trim())) {
          fecharParagrafo();
          elemento.lastElementChild.classList.add("bloco-pergunta");
        }
      }
    }
    fecharParagrafo();
  });
}

// ---------- Desenho das mensagens ----------

function esconderBoasVindas() {
  const boasVindas = document.getElementById("boas-vindas");
  if (boasVindas) boasVindas.remove();
}

function botaoCopiar(pegarTexto) {
  const botao = document.createElement("button");
  botao.type = "button";
  botao.className = "botao-copiar";
  botao.textContent = "Copiar";
  botao.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(pegarTexto());
      botao.textContent = "Copiado ✓";
    } catch (e) {
      botao.textContent = "Não consegui copiar";
    }
    setTimeout(() => { botao.textContent = "Copiar"; }, 1600);
  });
  return botao;
}


// Visor de imagem: clique amplia, clique de novo aproxima no ponto,
// rolagem do mouse dá zoom suave, Esc ou clique no fundo fecha.
function abrirVisorImagem(src) {
  const fundo = document.createElement("div");
  fundo.className = "visor-imagem";
  const grande = document.createElement("img");
  grande.src = src;
  fundo.appendChild(grande);
  let zoom = 1;
  const aplicar = () => { grande.style.transform = `scale(${zoom})`; };
  grande.addEventListener("click", (e) => {
    e.stopPropagation();
    zoom = zoom === 1 ? 2.2 : 1;
    const r = grande.getBoundingClientRect();
    grande.style.transformOrigin =
      ((e.clientX - r.left) / r.width * 100) + "% " +
      ((e.clientY - r.top) / r.height * 100) + "%";
    aplicar();
  });
  fundo.addEventListener("wheel", (e) => {
    e.preventDefault();
    zoom = Math.min(5, Math.max(1, zoom - Math.sign(e.deltaY) * 0.25));
    aplicar();
  }, { passive: false });
  fundo.addEventListener("click", () => fundo.remove());
  document.addEventListener("keydown", function fechar(e) {
    if (e.key === "Escape") { fundo.remove(); document.removeEventListener("keydown", fechar); }
  });
  document.body.appendChild(fundo);
}


// Ações da mensagem, igual ao Muse: ... (Salvar/Excluir), copiar, responder.
function acoesMensagem(caixa, pegarTexto) {
  const linha = document.createElement("div");
  linha.className = "acoes-mensagem";
  const menu = document.createElement("button");
  menu.type = "button"; menu.textContent = "···"; menu.title = "Mais opções";
  menu.addEventListener("click", (e) => {
    e.stopPropagation();
    document.querySelectorAll(".menu-mensagem").forEach((m) => m.remove());
    const caixaMenu = document.createElement("div");
    caixaMenu.className = "menu-mensagem";
    const salvar = document.createElement("button");
    salvar.textContent = "⬇ Salvar";
    salvar.addEventListener("click", () => {
      const blob = new Blob([pegarTexto()], { type: "text/plain;charset=utf-8" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob); a.download = "mensagem.txt"; a.click();
      caixaMenu.remove();
    });
    const excluir = document.createElement("button");
    excluir.textContent = "🗑 Excluir"; excluir.className = "perigo";
    excluir.addEventListener("click", () => { caixa.remove(); caixaMenu.remove(); });
    caixaMenu.append(salvar, excluir);
    linha.appendChild(caixaMenu);
    document.addEventListener("click", () => caixaMenu.remove(), { once: true });
  });
  const copiar = document.createElement("button");
  copiar.type = "button"; copiar.textContent = "⧉"; copiar.title = "Copiar";
  copiar.addEventListener("click", async () => {
    await navigator.clipboard.writeText(pegarTexto());
    copiar.textContent = "✓";
    setTimeout(() => { copiar.textContent = "⧉"; }, 1500);
  });
  const responder = document.createElement("button");
  responder.type = "button"; responder.textContent = "↩"; responder.title = "Responder";
  responder.addEventListener("click", () => {
    const campo = document.getElementById("campo");
    const trecho = pegarTexto().replace(/\s+/g, " ").slice(0, 80);
    campo.value = `Sobre "${trecho}": `;
    campo.focus();
  });
  linha.append(menu, copiar, responder);
  return linha;
}

function desenharMensagemUsuario(texto, anexos = []) {
  esconderBoasVindas();
  const caixa = document.createElement("div");
  caixa.className = "mensagem usuario";
  const balao = document.createElement("div");
  balao.className = "balao";

  // Miniatura solta, sem balão e sem nome do arquivo, igual ao Muse.
  for (const anexo of anexos) {
    if (anexo.eh_imagem) {
      const img = document.createElement("img");
      img.className = "miniatura-anexo";
      img.src = anexo.previa || `/api/anexos/arquivo/${encodeURIComponent(anexo.arquivo)}`;
      img.title = anexo.nome;
      img.addEventListener("click", () => abrirVisorImagem(img.src));
      caixa.appendChild(img);
    }
  }
  const textoLimpo = texto
    .replace(/📎[^\n]*/g, "")
    .replace(/\[arquivo:[^\]]+\]/g, "")
    .trim();
  if (textoLimpo) {
    balao.appendChild(document.createTextNode(textoLimpo));
    caixa.appendChild(balao);
  }
  caixa.appendChild(acoesMensagem(caixa, () => textoLimpo));
  mensagensEl.appendChild(caixa);
  rolarParaBaixo();
  return balao;
}

// No histórico, os anexos vêm anotados no texto: 📎 nome (imagem) [arquivo:...]
function anexosDoHistorico(conteudo) {
  const anexos = [];
  const padrao = /📎 (.+?) \(imagem\) \[arquivo:([^\]]+)\]/g;
  let achado;
  while ((achado = padrao.exec(conteudo)) !== null) {
    anexos.push({ nome: achado[1], arquivo: achado[2], eh_imagem: true });
  }
  return anexos;
}

function desenharMensagemEndre(texto, modelo, metricas) {
  esconderBoasVindas();
  const caixa = document.createElement("div");
  caixa.className = "mensagem endre";

  const rotulo = document.createElement("div");
  rotulo.className = "modelo";
  rotulo.textContent = modelo ? `ENDRE · ${modelo}` : "ENDRE";
  caixa.appendChild(rotulo);

  const corpo = document.createElement("div");
  corpo.className = "corpo";
  preencherTexto(corpo, texto);
  caixa.appendChild(corpo);

  const extras = [];
  if (metricas && metricas.fontes) extras.push(`${metricas.fontes} fontes da internet`);
  if (metricas && metricas.ferramentas && metricas.ferramentas.length) {
    extras.push(metricas.ferramentas.join(", "));
  }
  if (extras.length) {
    const linha = document.createElement("div");
    linha.className = "metricas";
    linha.textContent = extras.join(" · ");
    caixa.appendChild(linha);
  }

  caixa.appendChild(acoesMensagem(caixa, () => corpo.innerText));
  mensagensEl.appendChild(caixa);
  rolarParaBaixo();
  return corpo; // para ir preenchendo durante o streaming
}

// ---------- Barra lateral ----------

let termoBusca = "";
const fixadas = new Set(JSON.parse(localStorage.getItem("endre-fixadas") || "[]"));
async function carregarLista() {
  let conversas = await pedirJson("/api/conversas");
  if (termoBusca) {
    conversas = conversas.filter((c) =>
      c.titulo.toLowerCase().includes(termoBusca.toLowerCase()));
  }
  conversas.sort((a, b) => (fixadas.has(b.id) ? 1 : 0) - (fixadas.has(a.id) ? 1 : 0));
  listaEl.textContent = "";
  let cabecalhoFixadas = false;
  let cabecalhoConversas = false;
  for (const conversa of conversas) {
    if (fixadas.has(conversa.id) && !cabecalhoFixadas) {
      const rotulo = document.createElement("div");
      rotulo.className = "rotulo-lista";
      rotulo.textContent = "Fixados";
      listaEl.appendChild(rotulo);
      cabecalhoFixadas = true;
    }
    if (!fixadas.has(conversa.id) && cabecalhoFixadas && !cabecalhoConversas) {
      const rotulo = document.createElement("div");
      rotulo.className = "rotulo-lista";
      rotulo.textContent = "Conversas";
      listaEl.appendChild(rotulo);
      cabecalhoConversas = true;
    }
    const item = document.createElement("div");
    item.className = "conversa" + (conversa.id === conversaAtual ? " ativa" : "");

    const titulo = document.createElement("span");
    titulo.className = "titulo";
    titulo.textContent = conversa.titulo;
    titulo.title = conversa.titulo;
    item.appendChild(titulo);

    const apagar = document.createElement("button");
    apagar.className = "apagar";
    apagar.textContent = "✕";
    apagar.title = "Apagar conversa";
    apagar.addEventListener("click", async (evento) => {
      evento.stopPropagation();
      if (!confirm(`Apagar a conversa "${conversa.titulo}"?`)) return;
      await pedirJson(`/api/conversas/${conversa.id}`, { method: "DELETE" });
      if (conversa.id === conversaAtual) novaConversa();
      carregarLista();
mostrarAcoesPendentes();
    });
    item.appendChild(apagar);

    const fixar = document.createElement("button");
    fixar.className = "apagar fixar";
    fixar.textContent = fixadas.has(conversa.id) ? "●" : "○";
    fixar.title = fixadas.has(conversa.id) ? "Desfixar" : "Fixar no topo";
    fixar.addEventListener("click", (evento) => {
      evento.stopPropagation();
      if (fixadas.has(conversa.id)) fixadas.delete(conversa.id);
      else fixadas.add(conversa.id);
      localStorage.setItem("endre-fixadas", JSON.stringify([...fixadas]));
      carregarLista();
    });
    item.appendChild(fixar);

    item.addEventListener("click", () => abrirConversa(conversa.id));
    listaEl.appendChild(item);
  }
}

async function abrirConversa(id) {
  const conversa = await pedirJson(`/api/conversas/${id}`);
  conversaAtual = conversa.id;
  tituloEl.textContent = conversa.titulo;
  mensagensEl.textContent = "";
  for (const mensagem of conversa.mensagens) {
    if (mensagem.papel === "user")
      desenharMensagemUsuario(mensagem.conteudo, anexosDoHistorico(mensagem.conteudo));
    else desenharMensagemEndre(mensagem.conteudo, mensagem.modelo, null);
  }
  document.getElementById("barra-lateral").classList.remove("aberta");
  carregarLista();
  entradaEl.focus();
}

function novaConversa() {
  conversaAtual = null;
  tituloEl.textContent = "Nova conversa";
  mensagensEl.innerHTML = `
    <div id="boas-vindas">
      <h1>Como posso ajudar?</h1>
      <p>Conversa local, sem sair do seu computador.</p>
    </div>`;
  carregarLista();
  entradaEl.focus();
}

// ---------- Enviar mensagem (com streaming) ----------

async function enviar(texto, porVoz = false) {
  if (respondendo || (!texto.trim() && !anexosPendentes.length)) return;
  calar(); // mensagem nova cala a fala anterior
  const anexosDaMensagem = anexosPendentes;
  anexosPendentes = [];
  desenharAnexos();
  respondendo = true;
  controleResposta = new AbortController();
  enviarEl.textContent = "■";
  enviarEl.title = "Parar a resposta";

  try {
    if (conversaAtual === null) {
      const conversa = await pedirJson("/api/conversas", { method: "POST" });
      conversaAtual = conversa.id;
    }

    const balaoUsuario = desenharMensagemUsuario(
      texto + (anexosDaMensagem.length
        ? "\n📎 " + anexosDaMensagem.map((a) => a.nome).join(", ")
        : ""),
      anexosDaMensagem
    );
    const corpo = desenharMensagemEndre("", null, null);
    let respostaCompleta = "";
    let modelo = null;
    let metricas = null;
    let sugestoes = [];
    let reacao = null;
    let restoFala = "";
    const querFala = vozLigada || porVoz;

    const resposta = await fetch(`/api/conversas/${conversaAtual}/mensagens`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ texto, anexos: anexosDaMensagem }),
    });
    if (!resposta.ok) throw new Error(`Erro ${resposta.status} ao enviar`);

    // A resposta chega em linhas JSON, um pedaço de cada vez.
    const leitor = resposta.body.getReader();
    const decodificador = new TextDecoder();
    let resto = "";
    while (true) {
      const { done, value } = await leitor.read();
      if (done) break;
      resto += decodificador.decode(value, { stream: true });
      const linhas = resto.split("\n");
      resto = linhas.pop();
      for (const linha of linhas) {
        if (!linha.trim()) continue;
        const evento = JSON.parse(linha);
        if (evento.tipo === "modelo") modelo = evento.modelo;
        if (evento.tipo === "trecho") {
          respostaCompleta += evento.texto;
          preencherTexto(corpo, respostaCompleta);
          rolarParaBaixo();
          if (querFala) {
            restoFala += evento.texto;
            let corte;
            while ((corte = restoFala.search(/[.!?…]\s/)) >= 0) {
              falarFrase(restoFala.slice(0, corte + 1));
              restoFala = restoFala.slice(corte + 2);
            }
          }
        }
        if (evento.tipo === "fim") {
          metricas = evento.metricas;
          if (querFala) falarFrase(restoFala);
        }
        if (evento.tipo === "extras") { sugestoes = evento.sugestoes || []; reacao = evento.reacao; }
      }
    }

    // Redesenha a mensagem final com modelo e métricas.
    corpo.parentElement.remove();
    if (reacao && balaoUsuario) {
      const selo = document.createElement("span");
      selo.className = "reacao";
      selo.textContent = reacao;
      balaoUsuario.appendChild(selo);
    }
    const corpoFinal = desenharMensagemEndre(respostaCompleta, modelo, metricas);
    if (sugestoes.length) {
      const baloes = document.createElement("div");
      baloes.className = "baloes-sugestao";
      for (const sugestao of sugestoes) {
        const botao = document.createElement("button");
        botao.type = "button";
        botao.textContent = sugestao;
        botao.addEventListener("click", () => {
          baloes.remove();
          enviar(sugestao);
        });
        baloes.appendChild(botao);
      }
      corpoFinal.parentElement.appendChild(baloes);
      rolarParaBaixo();
    }
    const conversa = await pedirJson(`/api/conversas/${conversaAtual}`);
    tituloEl.textContent = conversa.titulo;
    carregarLista();
    // (a fala já começou no evento fim)
    mostrarAcoesPendentes();
  } catch (erro) {
    if (erro.name !== "AbortError") {
      desenharMensagemEndre(`Ops, deu um erro: ${erro.message}. O Ollama está rodando?`, null, null);
    }
  } finally {
    respondendo = false;
    controleResposta = null;
    enviarEl.textContent = "↑";
    enviarEl.title = "Enviar";
    entradaEl.focus();
  }
}

// ---------- Eventos da página ----------

document.getElementById("formulario").addEventListener("submit", (evento) => {
  evento.preventDefault();
  const texto = entradaEl.value;
  entradaEl.value = "";
  entradaEl.style.height = "auto";
  enviar(texto);
});

entradaEl.addEventListener("keydown", (evento) => {
  if (evento.key === "Enter" && !evento.shiftKey) {
    evento.preventDefault();
    document.getElementById("formulario").requestSubmit();
  }
});

entradaEl.addEventListener("input", () => {
  entradaEl.style.height = "auto";
  entradaEl.style.height = Math.min(entradaEl.scrollHeight, 160) + "px";
});

document.getElementById("nova-conversa").addEventListener("click", novaConversa);
document.getElementById("abrir-menu").addEventListener("click", () => {
  document.getElementById("barra-lateral").classList.toggle("aberta");
});

document.querySelectorAll(".sugestoes button").forEach((botao) => {
  botao.addEventListener("click", () => enviar(botao.textContent));
});

// Botão de falar: no PC, o servidor escuta no microfone do PC. No app
// Android e no cliente de outro PC, quem grava é o aparelho onde você
// está (toque para começar, toque de novo para parar) e o áudio vai
// para o Whisper do PC transcrever. O texto entra na caixa para você
// conferir antes de enviar.
let gravandoCelular = false;
let gravandoCliente = false;
window.__endreAudio = async (dadosBase64) => {
  entradaEl.placeholder = "Transcrevendo…";
  try {
    const resultado = await pedirJson("/api/voz-audio", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ dados_base64: dadosBase64 }),
    });
    if (resultado.texto) {
      entradaEl.value = resultado.texto;
      entradaEl.dispatchEvent(new Event("input"));
    } else {
      entradaEl.placeholder = "Não entendi nada, tenta de novo…";
    }
  } catch (erro) {
    entradaEl.placeholder = `Erro no microfone: ${erro.message}`;
  } finally {
    falarEl.classList.remove("ouvindo");
    falarEl.textContent = "◉";
    if (entradaEl.placeholder === "Transcrevendo…") entradaEl.placeholder = "Mensagem";
    entradaEl.focus();
  }
};
window.__endreAudioErro = (mensagem) => {
  gravandoCelular = false;
  falarEl.classList.remove("ouvindo");
  falarEl.textContent = "◉";
  entradaEl.placeholder = `Erro no microfone: ${mensagem}`;
};

falarEl.addEventListener("click", async () => {
  // Cliente de outro PC (cliente.py): grava no microfone de lá, nunca
  // no do PC principal. A ponte devolve o áudio em base64 ao parar.
  if (window.pywebview && window.pywebview.api && window.pywebview.api.iniciar_gravacao) {
    try {
      if (!gravandoCliente) {
        await window.pywebview.api.iniciar_gravacao();
        gravandoCliente = true;
        falarEl.classList.add("ouvindo");
        falarEl.textContent = "●";
        entradaEl.placeholder = "Gravando… toque de novo para parar";
      } else {
        gravandoCliente = false;
        const dados = await window.pywebview.api.parar_gravacao();
        if (dados) {
          await window.__endreAudio(dados);
        } else {
          falarEl.classList.remove("ouvindo");
          falarEl.textContent = "◉";
          entradaEl.placeholder = "Não entendi nada, tenta de novo…";
        }
      }
    } catch (erro) {
      gravandoCliente = false;
      falarEl.classList.remove("ouvindo");
      falarEl.textContent = "◉";
      entradaEl.placeholder = `Erro no microfone: ${erro.message || erro}`;
    }
    return;
  }
  if (noCelular && window.EndreAndroid && window.EndreAndroid.iniciarGravacao) {
    if (!gravandoCelular) {
      gravandoCelular = true;
      falarEl.classList.add("ouvindo");
      falarEl.textContent = "●";
      entradaEl.placeholder = "Gravando… toque de novo para parar";
      window.EndreAndroid.iniciarGravacao();
    } else {
      gravandoCelular = false;
      window.EndreAndroid.pararGravacao(); // chama __endreAudio com a gravação
    }
    return;
  }
  falarEl.disabled = true;
  falarEl.classList.add("ouvindo");
  falarEl.textContent = "●";
  entradaEl.placeholder = "Ouvindo… fale agora";
  try {
    const resultado = await pedirJson("/api/voz", { method: "POST" });
    if (resultado.texto) {
      entradaEl.value = resultado.texto;
      entradaEl.dispatchEvent(new Event("input"));
    } else {
      entradaEl.placeholder = "Não entendi nada, tenta de novo…";
    }
  } catch (erro) {
    entradaEl.placeholder = `Erro no microfone: ${erro.message}`;
  } finally {
    falarEl.disabled = false;
    falarEl.classList.remove("ouvindo");
    falarEl.textContent = "◉";
    entradaEl.placeholder = "Mensagem";
    entradaEl.focus();
  }
});

vozEl.addEventListener("click", async () => {
  if (falando) {
    await pedirJson("/api/parar-fala", { method: "POST" });
    return;
  }
  vozLigada = !vozLigada;
  localStorage.setItem("endre-voz", vozLigada ? "ligada" : "desligada");
  pedirJson("/api/preferencias", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ respostas_faladas: vozLigada }) }).catch(() => {});
  atualizarBotaoVoz();
});
atualizarBotaoVoz();

// ---------- Início ----------

pedirJson("/api/status")
  .then((status) => {
  })
  .catch(() => {
  });

carregarLista();


// ---------- Ações aguardando confirmação ----------

async function mostrarAcoesPendentes() {
  let dados;
  try {
    dados = await pedirJson("/api/acoes-pendentes");
  } catch (erro) {
    return;
  }
  for (const acao of dados.acoes) {
    const caixa = document.createElement("div");
    caixa.className = "mensagem endre";
    const cartao = document.createElement("div");
    cartao.className = "cartao-acao";

    const cabecalho = {
      git_commit: ["◉", "Permitir que o ENDRE faça commit?"],
      git_push: ["◉", "Permitir que o ENDRE envie para o GitHub?"],
      escrever_arquivo: ["▤", "Permitir que o ENDRE escreva este arquivo?"],
      enviar_email: ["◎", "Permitir que o ENDRE envie este e-mail?"],
      criar_evento: ["▦", "Permitir que o ENDRE crie este evento?"],
      abrir_programa: ["◇", "Permitir que o ENDRE abra este programa?"],
      abrir_site: ["◇", "Permitir que o ENDRE abra este site?"],
    }[acao.nome] || ["◇", "Permitir que o ENDRE execute esta ação?"];
    const titulo = document.createElement("div");
    titulo.className = "acao-titulo";
    const icone = document.createElement("span");
    icone.className = "acao-icone";
    icone.textContent = cabecalho[0];
    titulo.append(icone, document.createTextNode(cabecalho[1]));
    cartao.appendChild(titulo);

    const descricao = document.createElement("pre");
    descricao.className = "acao-descricao";
    descricao.textContent = acao.descricao;
    cartao.appendChild(descricao);

    const botoes = document.createElement("div");
    botoes.className = "acao-botoes";
    const confirmar = document.createElement("button");
    confirmar.className = "confirmar";
    confirmar.textContent = "Permitir";
    const recusar = document.createElement("button");
    recusar.className = "recusar";
    recusar.textContent = "Recusar";
    const sempre = document.createElement("button");
    sempre.className = "sempre";
    sempre.textContent = "Permitir sempre";
    botoes.appendChild(confirmar);
    botoes.appendChild(sempre);
    botoes.appendChild(recusar);
    cartao.appendChild(botoes);

    confirmar.addEventListener("click", async () => {
      confirmar.disabled = recusar.disabled = true;
      try {
        const resposta = await pedirJson(`/api/acoes/${acao.id}/confirmar`, {
          method: "POST",
        });
        descricao.textContent = "Feito: " + resposta.resultado;
        // Pode ter nascido outro cartão (ex.: commit após escrever).
        setTimeout(mostrarAcoesPendentes, 300);
      } catch (erro) {
        descricao.textContent = "Erro ao executar a ação.";
      }
      botoes.remove();
    });
    sempre.addEventListener("click", async () => {
      confirmar.disabled = recusar.disabled = sempre.disabled = true;
      try {
        const resposta = await pedirJson(`/api/acoes/${acao.id}/confirmar?sempre=true`, {
          method: "POST",
        });
        descricao.textContent =
          "Feito: " + resposta.resultado +
          "\nPermissão permanente ligada para esta ação (dá para tirar nas configurações).";
      } catch (erro) {
        descricao.textContent = "Erro ao executar a ação.";
      }
      botoes.remove();
    });
    recusar.addEventListener("click", async () => {
      confirmar.disabled = recusar.disabled = true;
      try {
        await pedirJson(`/api/acoes/${acao.id}/recusar`, { method: "POST" });
      } catch (erro) {}
      descricao.textContent = "Ação recusada. Nada foi feito.";
      botoes.remove();
    });

    caixa.appendChild(cartao);
    mensagensEl.appendChild(caixa);
  }
  if (dados.acoes.length) rolarParaBaixo();
}


// ---------- Anexos: botão, colar print e arrastar ----------

function desenharAnexos() {
  anexosEl.textContent = "";
  anexosPendentes.forEach((anexo, indice) => {
    const chip = document.createElement("span");
    chip.className = "chip-anexo";
    if (anexo.previa) {
      const img = document.createElement("img");
      img.src = anexo.previa;
      chip.appendChild(img);
    }
    chip.appendChild(document.createTextNode(anexo.nome));
    const tirar = document.createElement("button");
    tirar.type = "button";
    tirar.textContent = "✕";
    tirar.title = "Tirar anexo";
    tirar.addEventListener("click", () => {
      anexosPendentes.splice(indice, 1);
      desenharAnexos();
    });
    chip.appendChild(tirar);
    anexosEl.appendChild(chip);
  });
}

async function anexarArquivo(arquivo) {
  const dados = await arquivo.arrayBuffer();
  let binario = "";
  const bytes = new Uint8Array(dados);
  for (let i = 0; i < bytes.length; i += 32768) {
    binario += String.fromCharCode.apply(null, bytes.subarray(i, i + 32768));
  }
  const salvo = await pedirJson("/api/anexos", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ nome: arquivo.name, dados_base64: btoa(binario) }),
  });
  if (arquivo.type.startsWith("image/")) {
    salvo.previa = URL.createObjectURL(arquivo);
  }
  anexosPendentes.push(salvo);
  desenharAnexos();
  entradaEl.focus();
}

anexarEl.addEventListener("click", () => arquivoEl.click());
arquivoEl.addEventListener("change", () => {
  for (const arquivo of arquivoEl.files) anexarArquivo(arquivo);
  arquivoEl.value = "";
});

// Colar um print (Ctrl+V) direto na caixa de mensagem.
entradaEl.addEventListener("paste", (evento) => {
  for (const item of evento.clipboardData.items) {
    if (item.kind === "file") {
      evento.preventDefault();
      anexarArquivo(item.getAsFile());
    }
  }
});

// Arrastar arquivos para a janela.
document.addEventListener("dragover", (evento) => evento.preventDefault());
document.addEventListener("drop", (evento) => {
  evento.preventDefault();
  for (const arquivo of evento.dataTransfer.files) anexarArquivo(arquivo);
});


// ---------- Conectar Gmail e Agenda ----------

const painelGoogle = document.getElementById("painel-google");
document.getElementById("google").addEventListener("click", () => {
  document.getElementById("painel-config").hidden = true;
  painelGoogle.hidden = false;
});
document.getElementById("google-fechar").addEventListener("click", () => {
  painelGoogle.hidden = true;
});
document.getElementById("google-conectar").addEventListener("click", async () => {
  const resultado = document.getElementById("google-resultado");
  resultado.textContent = "Conectando…";
  try {
    const resposta = await pedirJson("/api/google/conectar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        email: document.getElementById("google-email").value,
        senha_app: document.getElementById("google-senha").value,
        url_agenda: document.getElementById("google-agenda").value,
      }),
    });
    resultado.textContent = "✅ " + resposta.mensagem;
    document.getElementById("google").textContent = "Conectado";
    document.getElementById("google").classList.add("ligado");
    document.getElementById("google").title = "Google conectado";
    setTimeout(() => (painelGoogle.hidden = true), 1500);
  } catch (erro) {
    resultado.textContent =
      "❌ Não consegui entrar. Confira o e-mail e a senha de app (não é a senha principal).";
  }
});
pedirJson("/api/google/status")
  .then((status) => {
    if (status.conectado) {
      document.getElementById("google").textContent = "Conectado";
    document.getElementById("google").classList.add("ligado");
    document.getElementById("google").title = "Google conectado";
    }
  })
  .catch(() => {});

document.getElementById("google-oauth").addEventListener("click", async () => {
  const resultado = document.getElementById("google-resultado");
  resultado.textContent = "Abrindo o navegador para você entrar na sua conta…";
  try {
    const resposta = await pedirJson("/api/google/oauth", { method: "POST" });
    resultado.textContent = "✅ " + resposta.mensagem;
    document.getElementById("google").textContent = "Conectado";
    document.getElementById("google").classList.add("ligado");
    document.getElementById("google").title = "Google conectado";
    setTimeout(() => (painelGoogle.hidden = true), 1500);
  } catch (erro) {
    resultado.textContent =
      "❌ " + erro.message + " Ou conecte com a senha de app aqui embaixo.";
  }
});


// ---------- Palavra de ativação: chamar "ENDRE" ----------
const botaoAtivacao = document.getElementById("ativacao");
let escutaLigada = localStorage.getItem("endre-escuta") === "1";

function mostrarEscuta() {
  botaoAtivacao.textContent = escutaLigada ? "Ligado" : "Desligado";
  botaoAtivacao.classList.toggle("ligado", escutaLigada);
  botaoAtivacao.title = escutaLigada
    ? "Ouvindo: chame ENDRE por voz (clique para desligar)"
    : "Escuta desligada (clique para chamar ENDRE por voz)";
  botaoAtivacao.classList.toggle("ligado", escutaLigada);
}
async function definirEscuta(ligar) {
  escutaLigada = ligar;
  localStorage.setItem("endre-escuta", ligar ? "1" : "0");
  pedirJson("/api/preferencias", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ chamar_por_voz: ligar }) }).catch(() => {});
  mostrarEscuta();
  try {
    await pedirJson(`/api/ativacao/${ligar ? "ligar" : "desligar"}`, { method: "POST" });
  } catch (erro) {}
}
botaoAtivacao.addEventListener("click", () => definirEscuta(!escutaLigada));
mostrarEscuta();
// Preferências salvas no disco mandam (pywebview não guarda localStorage).
pedirJson("/api/preferencias").then((prefs) => {
  vozLigada = !!prefs.respostas_faladas;
  atualizarBotaoVoz();
  if (prefs.chamar_por_voz && !escutaLigada) definirEscuta(true);
  else { escutaLigada = !!prefs.chamar_por_voz; botaoAtivacao.textContent = escutaLigada ? "Ligado" : "Desligado"; botaoAtivacao.classList.toggle("ligado", escutaLigada); }
}).catch(() => { if (escutaLigada) definirEscuta(true); });
setInterval(async () => {
  if (!escutaLigada) return;
  try {
    const resposta = await pedirJson("/api/ativacao/comando");
    if (resposta.comando) enviar(resposta.comando, true);
  } catch (erro) {}
}, 1500);


// ---------- Configurações: permissões permanentes ----------
const painelConfig = document.getElementById("painel-config");
document.getElementById("config").addEventListener("click", async () => {
  painelConfig.hidden = false;
  const lista = document.getElementById("lista-permissoes");
  lista.textContent = "Carregando…";
  try {
    const dados = await pedirJson("/api/permissoes");
    lista.textContent = "";
    if (!dados.permissoes.length) {
      lista.textContent = "Nenhuma permissão permanente. Toda ação pede confirmação.";
    }
    for (const nome of dados.permissoes) {
      const linha = document.createElement("div");
      linha.className = "linha-permissao";
      const rotulo = document.createElement("span");
      rotulo.textContent = "♾️ " + nome;
      const tirar = document.createElement("button");
      tirar.className = "recusar";
      tirar.textContent = "Tirar permissão";
      tirar.addEventListener("click", async () => {
        await pedirJson(`/api/permissoes/${nome}`, { method: "DELETE" });
        linha.remove();
      });
      linha.appendChild(rotulo);
      linha.appendChild(tirar);
      lista.appendChild(linha);
    }
  } catch (erro) {
    lista.textContent = "Erro ao carregar permissões.";
  }
});
document.getElementById("config-fechar").addEventListener("click", () => {
  painelConfig.hidden = true;
});


document.getElementById("permissoes-redefinir").addEventListener("click", () => {
  document.getElementById("permissoes-confirmar").hidden = false;
});
document.getElementById("permissoes-nao").addEventListener("click", () => {
  document.getElementById("permissoes-confirmar").hidden = true;
});
document.getElementById("permissoes-sim").addEventListener("click", async () => {
  await pedirJson("/api/permissoes", { method: "DELETE" });
  document.getElementById("permissoes-confirmar").hidden = true;
  document.getElementById("lista-permissoes").textContent =
    "Nenhuma permissão permanente. Toda ação pede confirmação.";
});


// Abas das configurações, estilo Muse.
for (const aba of document.querySelectorAll(".aba-config")) {
  aba.addEventListener("click", () => {
    for (const outra of document.querySelectorAll(".aba-config")) {
      outra.classList.toggle("ativa", outra === aba);
    }
    for (const pagina of document.querySelectorAll(".pagina-config")) {
      pagina.hidden = pagina.dataset.pagina !== aba.dataset.aba;
    }
  });
}
pedirJson("/api/status").then((status) => {
  const configModelos = document.getElementById("config-modelos");
  if (configModelos) {
    configModelos.textContent =
      `Leve: ${status.modelo_leve} · Pesado: ${status.modelo_pesado}`;
  }
}).catch(() => {});


// ---------- Acesso ao sistema + Memória ----------
function interruptor(el, ligado) {
  el.textContent = ligado ? "Ligado" : "Desligado";
  el.classList.toggle("ligado", ligado);
}
async function carregarAcessoMemoria() {
  try {
    const acesso = await pedirJson("/api/acesso");
    interruptor(document.getElementById("acesso-ativo"), acesso.ativo);
    const lista = document.getElementById("lista-pastas");
    lista.textContent = "";
    acesso.pastas_bloqueadas.forEach((pasta, indice) => {
      const linha = document.createElement("div");
      linha.className = "linha-permissao";
      const rotulo = document.createElement("span");
      rotulo.textContent = pasta;
      const tirar = document.createElement("button");
      tirar.className = "recusar";
      tirar.textContent = "Remover";
      tirar.addEventListener("click", async () => {
        await pedirJson(`/api/acesso/pastas/${indice}`, { method: "DELETE" });
        carregarAcessoMemoria();
      });
      linha.append(rotulo, tirar);
      lista.appendChild(linha);
    });
  } catch (erro) {}
  try {
    const memoria = await pedirJson("/api/memoria");
    document.getElementById("memoria-instrucoes").value = memoria.instrucoes || "";
    interruptor(document.getElementById("memoria-gerar"), memoria.gerar);
    const lista = document.getElementById("lista-fatos");
    lista.textContent = memoria.fatos.length ? "" : "Nada salvo ainda. Diga \"lembra que...\" numa conversa.";
    memoria.fatos.forEach((fato, indice) => {
      const linha = document.createElement("div");
      linha.className = "linha-permissao";
      const rotulo = document.createElement("span");
      rotulo.textContent = fato;
      const tirar = document.createElement("button");
      tirar.className = "recusar";
      tirar.textContent = "Excluir";
      tirar.addEventListener("click", async () => {
        await pedirJson(`/api/memoria/fatos/${indice}`, { method: "DELETE" });
        carregarAcessoMemoria();
      });
      linha.append(rotulo, tirar);
      lista.appendChild(linha);
    });
  } catch (erro) {}
}
document.getElementById("config").addEventListener("click", carregarAcessoMemoria);
document.getElementById("acesso-ativo").addEventListener("click", async (evento) => {
  const ligado = evento.currentTarget.textContent !== "Ligado";
  await pedirJson("/api/acesso", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ativo: ligado }),
  });
  carregarAcessoMemoria();
});
document.getElementById("adicionar-pasta").addEventListener("click", async () => {
  const campo = document.getElementById("nova-pasta");
  if (!campo.value.trim()) return;
  await pedirJson("/api/acesso", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pasta: campo.value.trim() }),
  });
  campo.value = "";
  carregarAcessoMemoria();
});
document.getElementById("memoria-gerar").addEventListener("click", async (evento) => {
  const ligado = evento.currentTarget.textContent !== "Ligado";
  await pedirJson("/api/memoria", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ gerar: ligado }),
  });
  carregarAcessoMemoria();
});
document.getElementById("memoria-instrucoes").addEventListener("change", async (evento) => {
  await pedirJson("/api/memoria", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ instrucoes: evento.currentTarget.value }),
  });
});
document.getElementById("adicionar-fato").addEventListener("click", async () => {
  const campo = document.getElementById("novo-fato");
  if (!campo.value.trim()) return;
  await pedirJson("/api/memoria/fatos", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ fato: campo.value.trim() }),
  });
  campo.value = "";
  carregarAcessoMemoria();
});


// ---------- Abas da lateral, estilo Claude ----------
const buscaEl = document.getElementById("busca-conversas");
document.getElementById("menu-procurar").addEventListener("click", () => {
  buscaEl.hidden = !buscaEl.hidden;
  if (!buscaEl.hidden) buscaEl.focus();
  else { termoBusca = ""; carregarLista(); }
});
buscaEl.addEventListener("input", () => { termoBusca = buscaEl.value; carregarLista(); });

const projetosEl = document.getElementById("projetos-lista");
function desenharProjetos() {
  const projetos = JSON.parse(localStorage.getItem("endre-projetos") || "[]");
  projetosEl.textContent = "";
  for (const nome of projetos) {
    const linha = document.createElement("div");
    linha.className = "conversa";
    linha.textContent = "▤ " + nome;
    linha.title = "Projeto: conversas novas começam com este contexto no título";
    linha.addEventListener("click", () => {
      novaConversa();
      tituloEl.textContent = nome;
    });
    projetosEl.appendChild(linha);
  }
  const novo = document.createElement("button");
  novo.className = "menu-novo-projeto";
  novo.textContent = "＋ Novo projeto";
  novo.addEventListener("click", () => {
    const nome = prompt("Nome do projeto:");
    if (!nome) return;
    projetos.push(nome);
    localStorage.setItem("endre-projetos", JSON.stringify(projetos));
    desenharProjetos();
  });
  projetosEl.appendChild(novo);
}
document.getElementById("menu-projetos").addEventListener("click", () => {
  projetosEl.hidden = !projetosEl.hidden;
  if (!projetosEl.hidden) desenharProjetos();
});

const painelAbas = document.getElementById("painel-abas");
document.getElementById("abas-fechar").addEventListener("click", () => {
  painelAbas.hidden = true;
});
function abrirPainelAbas(titulo) {
  document.getElementById("abas-titulo").textContent = titulo;
  const corpo = document.getElementById("abas-corpo");
  corpo.textContent = "Carregando…";
  painelAbas.hidden = false;
  return corpo;
}
document.getElementById("menu-biblioteca").addEventListener("click", async () => {
  const corpo = abrirPainelAbas("Sua biblioteca");
  const dados = await pedirJson("/api/biblioteca");
  corpo.textContent = dados.itens.length ? "" : "Nenhum arquivo ainda. Anexe um print ou arquivo numa conversa.";
  const grade = document.createElement("div");
  grade.style.cssText = "display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px";
  corpo.appendChild(grade);
  for (const item of dados.itens) {
    const linha = document.createElement("div");
    linha.className = "linha-permissao";
    linha.style.cssText = "flex-direction:column;align-items:stretch;gap:6px;padding:8px";
    const ehImagem = /\.(png|jpe?g|webp|gif|bmp)$/i.test(item.nome);
    const ehVideo = /\.mp4$/i.test(item.nome);
    if (ehImagem) {
      const mini = document.createElement("img");
      mini.src = "/api/anexos/arquivo/" + encodeURIComponent(item.nome);
      mini.style.cssText = "width:100%;height:110px;object-fit:cover;border-radius:8px;flex:none";
      linha.appendChild(mini);
    } else if (ehVideo) {
      const mini = document.createElement("video");
      mini.src = "/api/anexos/arquivo/" + encodeURIComponent(item.nome);
      mini.muted = true;
      mini.playsInline = true;
      mini.preload = "metadata";
      mini.style.cssText =
        "width:100%;height:110px;object-fit:cover;border-radius:8px;flex:none;background:#000;pointer-events:none";
      linha.appendChild(mini);
    } else {
      const icone = document.createElement("div");
      icone.textContent = "▤";
      icone.style.cssText = "height:110px;display:flex;align-items:center;justify-content:center;font-size:40px;border-radius:8px;background:rgba(255,255,255,.04)";
      linha.appendChild(icone);
    }
    const nome = document.createElement("span");
    nome.textContent = item.nome.replace(/^\d{8}-\d{6}-/, "");
    const tamanho = document.createElement("small");
    tamanho.textContent = Math.max(1, Math.round(item.tamanho / 1024)) + " KB";
    linha.append(nome, tamanho);
    linha.style.cursor = "pointer";
    linha.title = "Abrir";
    linha.addEventListener("click", () => {
      const url = "/api/anexos/arquivo/" + encodeURIComponent(item.nome);
      if (ehVideo) {
        const corpoVisor = abrirPainelAbas(item.nome.replace(/^\d{8}-\d{6}-/, ""));
        corpoVisor.textContent = "";
        preencherVideo(corpoVisor, url);
        const local = document.createElement("button");
        local.className = "recusar";
        local.textContent = "Abrir local do arquivo";
        local.addEventListener("click", () =>
          pedirJson("/api/biblioteca/" + encodeURIComponent(item.nome) + "/abrir-local", { method: "POST" }));
        corpoVisor.appendChild(local);
        return;
      }
      if (!ehImagem) {
        window.open(url, "_blank");
        return;
      }
      const corpoVisor = abrirPainelAbas(item.nome.replace(/^\d{8}-\d{6}-/, ""));
      corpoVisor.textContent = "";
      let zoom = 1;
      const img = document.createElement("img");
      img.src = url;
      img.style.cssText = "max-width:100%;border-radius:10px;display:block;margin:auto;cursor:zoom-in";
      img.title = "Clique para ampliar";
      img.addEventListener("click", () => {
        zoom = zoom === 1 ? 2 : 1;
        img.style.maxWidth = zoom === 1 ? "100%" : "none";
        img.style.width = zoom === 1 ? "" : "200%";
        img.style.cursor = zoom === 1 ? "zoom-in" : "zoom-out";
      });
      const barra = document.createElement("div");
      barra.className = "acao-botoes";
      barra.style.cssText = "display:flex;gap:8px;margin-top:10px;flex-wrap:wrap";
      const menos = document.createElement("button"); menos.className = "recusar"; menos.textContent = "Zoom −";
      const mais = document.createElement("button"); mais.className = "recusar"; mais.textContent = "Zoom +";
      const novaAba = document.createElement("button"); novaAba.className = "recusar"; novaAba.textContent = "Abrir em nova aba";
      const local = document.createElement("button"); local.className = "recusar"; local.textContent = "Abrir local do arquivo";
      const aplicar = () => { img.style.width = Math.round(zoom * 100) + "%"; img.style.maxWidth = "none"; };
      menos.addEventListener("click", () => { zoom = Math.max(0.5, zoom - 0.5); aplicar(); });
      mais.addEventListener("click", () => { zoom = Math.min(4, zoom + 0.5); aplicar(); });
      novaAba.addEventListener("click", () => window.open(url, "_blank"));
      local.addEventListener("click", () =>
        pedirJson("/api/biblioteca/" + encodeURIComponent(item.nome) + "/abrir-local", { method: "POST" }));
      barra.append(menos, mais, novaAba, local);
      corpoVisor.append(img, barra);
    });
    linha.addEventListener("contextmenu", (evento) => {
      evento.preventDefault();
      window.open("/api/anexos/arquivo/" + encodeURIComponent(item.nome), "_blank");
    });
    const usar = document.createElement("button");
    usar.className = "confirmar";
    usar.textContent = "Usar no chat";
    usar.addEventListener("click", async (evento) => {
      evento.stopPropagation();
      anexosPendentes.push({
        nome: item.nome.replace(/^\d{8}-\d{6}-/, ""),
        caminho: item.nome,
        eh_imagem: /\.(png|jpe?g|webp|gif|bmp)$/i.test(item.nome),
        arquivo: item.nome,
      });
      desenharAnexos();
      document.getElementById("painel-abas").hidden = true;
    });
    const apagar = document.createElement("button");
    apagar.className = "recusar";
    apagar.textContent = "Apagar";
    apagar.addEventListener("click", async (evento) => {
      evento.stopPropagation();
      if (!confirm("Apagar este arquivo da biblioteca?")) return;
      await pedirJson("/api/biblioteca/" + encodeURIComponent(item.nome), { method: "DELETE" });
      linha.remove();
    });
    linha.append(usar, apagar);
    grade.appendChild(linha);
  }
});
document.getElementById("menu-programacao").addEventListener("click", async () => {
  const corpo = abrirPainelAbas("Programação");
  const dados = await pedirJson("/api/projetos");
  corpo.textContent = "";
  const abrirChat = async (nome, nova = false) => {
    const conversa = await pedirJson("/api/conversas/projeto", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ nome, nova }),
    });
    document.getElementById("painel-abas").hidden = true;
    await abrirConversa(conversa.id);
  };
  for (const projeto of dados.projetos) {
    const linha = document.createElement("div"); linha.className = "opcao-linha";
    const rotulo = document.createElement("span");
    rotulo.textContent = projeto.nome;
    if (projeto.github) {
      const icone = document.createElement("span");
      icone.textContent = " ⎇ GitHub";
      icone.title = "Ligado ao GitHub";
      icone.style.cssText = "color:#8ab4f8;font-size:12px";
      rotulo.appendChild(icone);
    }
    const botao = document.createElement("button"); botao.className = "confirmar";
    botao.textContent = "Abrir chat";
    botao.addEventListener("click", () => abrirChat(projeto.nome));
    const novo = document.createElement("button"); novo.className = "confirmar";
    novo.textContent = "Novo chat";
    novo.addEventListener("click", () => abrirChat(projeto.nome, true));
    linha.append(rotulo, botao, novo); corpo.appendChild(linha);
  }
  const cab = document.createElement("h3"); cab.textContent = "Novo projeto"; corpo.appendChild(cab);
  const campo = document.createElement("input");
  campo.type = "text"; campo.placeholder = "Nome do projeto";
  const criar = document.createElement("button"); criar.className = "confirmar";
  criar.textContent = "+ Criar projeto";
  criar.addEventListener("click", async () => {
    if (!campo.value.trim()) return;
    const projeto = await pedirJson("/api/projetos", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ nome: campo.value.trim() }),
    });
    abrirChat(projeto.nome);
  });
  const botoes = document.createElement("div"); botoes.className = "acao-botoes";
  botoes.append(criar);
  corpo.append(campo, botoes);
  // Importar repositório do GitHub (clona ao lado do ENDRE).
  const cab2 = document.createElement("h3");
  cab2.textContent = "Importar do GitHub"; corpo.appendChild(cab2);
  const lista = document.createElement("div");
  lista.textContent = "Carregando repositórios...";
  corpo.appendChild(lista);
  try {
    const dados = await pedirJson("/api/github/repositorios");
    lista.textContent = "";
    for (const repo of dados.repositorios) {
      const linha = document.createElement("div"); linha.className = "opcao-linha";
      const rotulo = document.createElement("span");
      rotulo.textContent = repo.nome + (repo.descricao ? " — " + repo.descricao : "");
      const botao = document.createElement("button"); botao.className = "confirmar";
      botao.textContent = repo.local ? "Já está aqui" : "Importar";
      botao.disabled = repo.local;
      botao.addEventListener("click", async () => {
        botao.disabled = true; botao.textContent = "Clonando...";
        try {
          const projeto = await pedirJson("/api/github/importar", {
            method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ nome: repo.nome }),
          });
          abrirChat(projeto.nome);
        } catch (erro) {
          botao.disabled = false; botao.textContent = "Tentar de novo";
        }
      });
      linha.append(rotulo, botao); lista.appendChild(linha);
    }
  } catch (erro) {
    lista.textContent = "Não consegui listar os repositórios agora.";
  }
});
document.getElementById("menu-videos").addEventListener("click", () => {
  novaConversa();
  entradaEl.value = "Cria um vídeo de ";
  entradaEl.focus();
});
document.getElementById("menu-imagens").addEventListener("click", async () => {
  novaConversa();
  entradaEl.value = "Cria uma imagem de ";
  entradaEl.focus();
});
document.getElementById("menu-candidaturas").addEventListener("click", async () => {
  const corpo = abrirPainelAbas("Candidaturas");
  const prefs = await pedirJson("/api/candidaturas");
  corpo.textContent = "";
  const grupos = [
    ["Tipos de vaga", "tipos", ["Suporte TI", "Programador", "Analista de TI", "Help Desk", "Desenvolvedor Júnior"]],
    ["Modalidade", "modalidades", ["Remoto", "Presencial", "Híbrido"]],
  ];
  for (const [titulo, chave, opcoes] of grupos) {
    const cab = document.createElement("h3"); cab.textContent = titulo; corpo.appendChild(cab);
    for (const opcao of opcoes) {
      const linha = document.createElement("div"); linha.className = "opcao-linha";
      const rotulo = document.createElement("span"); rotulo.textContent = opcao;
      const botao = document.createElement("button"); botao.className = "interruptor";
      interruptor(botao, (prefs[chave] || []).includes(opcao));
      botao.addEventListener("click", async () => {
        const ligado = botao.textContent !== "Ligado";
        const atuais = new Set(prefs[chave] || []);
        ligado ? atuais.add(opcao) : atuais.delete(opcao);
        prefs[chave] = [...atuais];
        await pedirJson("/api/candidaturas", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify(prefs),
        });
        interruptor(botao, ligado);
      });
      linha.append(rotulo, botao); corpo.appendChild(linha);
    }
  }
  const cab = document.createElement("h3"); cab.textContent = "Cidade"; corpo.appendChild(cab);
  const campo = document.createElement("input");
  campo.type = "text"; campo.value = prefs.cidade || ""; campo.placeholder = "Contagem, MG";
  campo.addEventListener("change", async () => {
    prefs.cidade = campo.value;
    await pedirJson("/api/candidaturas", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(prefs),
    });
  });
  corpo.appendChild(campo);
  const nota = document.createElement("p"); nota.className = "ajuda";
  nota.textContent = "Remoto vale de qualquer lugar: a cidade só filtra presencial e híbrido. Candidatura simplificada do LinkedIn: ele prepara e abre a vaga; o clique final é seu.";
  corpo.appendChild(nota);
  const buscar = document.createElement("button");
  buscar.className = "confirmar";
  buscar.textContent = "Buscar vagas com estas escolhas";
  buscar.addEventListener("click", () => {
    document.getElementById("painel-abas").hidden = true;
    novaConversa();
    enviar("Tem vaga nova pra mim? Usa minhas escolhas da tela de Candidaturas.");
  });
  const botoes = document.createElement("div"); botoes.className = "acao-botoes";
  botoes.appendChild(buscar); corpo.appendChild(botoes);
});
document.getElementById("menu-plugins").addEventListener("click", async () => {
  const corpo = abrirPainelAbas("Plugins");
  const plugins = await pedirJson("/api/plugins");
  const nomes = {
    arquivos: ["Arquivos", "Listar, ler e escrever arquivos"],
    git: ["Git", "Status, log, commit e push"],
    google: ["Google", "Gmail e Agenda"],
    abrir: ["Abrir programas e sites", "Programas e sites conhecidos"],
  };
  corpo.textContent = "";
  for (const [grupo, ligado] of Object.entries(plugins)) {
    const linha = document.createElement("div");
    linha.className = "opcao-linha";
    const rotulo = document.createElement("span");
    rotulo.innerHTML = "";
    rotulo.textContent = nomes[grupo][0];
    const detalhe = document.createElement("small");
    detalhe.textContent = nomes[grupo][1];
    rotulo.append(document.createElement("br"), detalhe);
    const botao = document.createElement("button");
    botao.className = "interruptor";
    interruptor(botao, ligado);
    botao.addEventListener("click", async () => {
      const novoEstado = botao.textContent !== "Ligado";
      await pedirJson("/api/plugins", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ grupo, ativo: novoEstado }),
      });
      interruptor(botao, novoEstado);
    });
    linha.append(rotulo, botao);
    corpo.appendChild(linha);
  }
});


// Colore código como no Claude: verde para strings, azul/roxo para
// palavras-chave, cinza para comentários, laranja para números.
function colorirCodigo(pre, codigo) {
  const padrao = /(#[^\n]*|\/\/[^\n]*)|("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')|\b(def|class|return|if|elif|else|for|while|import|from|as|with|try|except|finally|raise|pass|break|continue|and|or|not|in|is|None|True|False|lambda|yield|async|await|function|const|let|var|new|typeof|print|self)\b|\b(\d+(?:\.\d+)?)\b/g;
  let ultimo = 0;
  let achado;
  const trecho = (texto, classe) => {
    if (!texto) return;
    if (!classe) { pre.appendChild(document.createTextNode(texto)); return; }
    const span = document.createElement("span");
    span.className = classe;
    span.textContent = texto;
    pre.appendChild(span);
  };
  while ((achado = padrao.exec(codigo)) !== null) {
    trecho(codigo.slice(ultimo, achado.index), null);
    trecho(achado[0], achado[1] ? "tok-comentario" : achado[2] ? "tok-string" : achado[3] ? "tok-chave" : "tok-numero");
    ultimo = achado.index + achado[0].length;
  }
  trecho(codigo.slice(ultimo), null);
}


// ---------- Avatar do ENDRE ----------
// A caricatura se mexe conforme o estado, com o nome do que está fazendo.
setInterval(() => {
  const estado = falando ? ["falando", "Falando"]
    : respondendo ? ["programando", "Programando"]
    : escutaLigada ? ["ouvindo", "Ouvindo"]
    : ["ocioso", "Ocioso"];
  for (const [id, rotulo] of [["avatar-grande", "estado-grande"]]) {
    const caixa = document.getElementById(id);
    if (!caixa) continue;
    caixa.className = "avatar-" + estado[0];
    const texto = document.getElementById(rotulo);
    if (texto) texto.textContent = estado[1];
  }
}, 400);


// Bolinha do topo: orbe com ondas conforme o estado.
function desenharBolinha(tempo) {
  for (const canvas of [document.getElementById("cara"), document.getElementById("cara-grande")]) {
  if (canvas) {
    const ctx = canvas.getContext("2d");
    const centro = canvas.width / 2;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    const velocidade = falando ? 0.01 : respondendo ? 0.006 : escutaLigada ? 0.004 : 0.0012;
    const forca = falando ? 0.16 : respondendo ? 0.07 : escutaLigada ? 0.1 : 0.04;
    const base = centro * 0.52;
    for (let anel = 3; anel >= 1; anel--) {
      ctx.beginPath();
      for (let i = 0; i <= 60; i++) {
        const angulo = (i / 60) * Math.PI * 2;
        const onda = Math.sin(angulo * 3 + tempo * velocidade * 3 + anel) * forca;
        const raio = base * (0.72 + anel * 0.16) * (1 + onda);
        const x = centro + Math.cos(angulo) * raio;
        const y = centro + Math.sin(angulo) * raio;
        i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      }
      ctx.closePath();
      ctx.strokeStyle = `rgba(47, 111, 214, ${0.16 + anel * 0.14})`;
      ctx.lineWidth = 1.2;
      ctx.stroke();
    }
    const gradiente = ctx.createRadialGradient(centro, centro, 2, centro, centro, base);
    gradiente.addColorStop(0, "#7db4ff");
    gradiente.addColorStop(1, "rgba(47, 111, 214, 0.05)");
    ctx.beginPath();
    ctx.arc(centro, centro, base, 0, Math.PI * 2);
    ctx.fillStyle = gradiente;
    ctx.fill();
  }
  }
  requestAnimationFrame(desenharBolinha);
}
requestAnimationFrame(desenharBolinha);


// Interruptor: iniciar minimizado (salvo no disco).
const botaoMinimizado = document.getElementById("iniciar-minimizado");
let iniciarMinimizado = true;
function mostrarMinimizado() {
  if (!botaoMinimizado) return;
  botaoMinimizado.textContent = iniciarMinimizado ? "Ligado" : "Desligado";
  botaoMinimizado.classList.toggle("ligado", iniciarMinimizado);
}
if (botaoMinimizado) {
  botaoMinimizado.addEventListener("click", () => {
    iniciarMinimizado = !iniciarMinimizado;
    mostrarMinimizado();
    pedirJson("/api/preferencias", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ iniciar_minimizado: iniciarMinimizado }) }).catch(() => {});
  });
  pedirJson("/api/preferencias").then((prefs) => {
    iniciarMinimizado = prefs.iniciar_minimizado !== false;
    mostrarMinimizado();
  }).catch(() => {});
}


// Botão enviar vira parar durante a resposta.
enviarEl.addEventListener("click", () => {
  if (respondendo && controleResposta) controleResposta.abort();
});

// Interruptor: iniciar com o Windows.
const botaoWindows = document.getElementById("iniciar-windows");
let iniciarWindows = true;
function mostrarWindows() {
  if (!botaoWindows) return;
  botaoWindows.textContent = iniciarWindows ? "Ligado" : "Desligado";
  botaoWindows.classList.toggle("ligado", iniciarWindows);
}
if (botaoWindows) {
  botaoWindows.addEventListener("click", () => {
    iniciarWindows = !iniciarWindows;
    mostrarWindows();
    pedirJson("/api/preferencias", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ iniciar_com_windows: iniciarWindows }) }).catch(() => {});
  });
  pedirJson("/api/preferencias").then((prefs) => {
    iniciarWindows = prefs.iniciar_com_windows !== false;
    mostrarWindows();
  }).catch(() => {});
}

// ---------- Menu do aplicativo (Arquivo, Editar, Visualizar, Ir, Ajuda) ----------
(function menuApp() {
  const botao = document.getElementById("menu-app");
  const lista = document.getElementById("menu-app-lista");
  if (!botao || !lista) return;
  let zoomPagina = 1;
  const fechar = () => { lista.hidden = true; lista.textContent = ""; };
  const item = (rotulo, acao) => {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = rotulo;
    b.addEventListener("click", () => { fechar(); acao(); });
    return b;
  };
  const grupo = (rotulo, itens) => {
    const cabeca = document.createElement("button");
    cabeca.type = "button";
    cabeca.innerHTML = "";
    cabeca.append(document.createTextNode(rotulo));
    const seta = document.createElement("span"); seta.textContent = "›";
    cabeca.appendChild(seta);
    const sub = document.createElement("div");
    sub.className = "submenu"; sub.hidden = true;
    for (const [nome, acao] of itens) sub.appendChild(item(nome, acao));
    const caixa = document.createElement("div");
    caixa.className = "grupo-menu";
    caixa.append(cabeca, sub);
    const mostrar = () => {
      lista.querySelectorAll(".submenu").forEach((outro) => { outro.hidden = outro !== sub; });
    };
    caixa.addEventListener("mouseenter", mostrar);
    cabeca.addEventListener("click", mostrar);
    lista.appendChild(caixa);
  };
  const exportarConversa = () => {
    const texto = [...mensagensEl.querySelectorAll(".mensagem, .balao, div")]
      .map((el) => el.innerText).filter(Boolean).join("\n\n");
    const blob = new Blob([texto || mensagensEl.innerText], { type: "text/plain" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = (tituloEl.textContent || "conversa") + ".txt";
    a.click();
    URL.revokeObjectURL(a.href);
  };
  const aplicarZoom = () => { document.body.style.zoom = zoomPagina; };
  botao.addEventListener("click", () => {
    if (!lista.hidden) { fechar(); return; }
    lista.textContent = "";
    grupo("Arquivo", [
      ["Nova conversa", () => novaConversa()],
      ["Anexar arquivo ou print", () => arquivoEl.click()],
      ["Exportar conversa (.txt)", exportarConversa],
      ["Sua biblioteca", () => document.getElementById("menu-biblioteca").click()],
      ["Configurações", () => document.getElementById("config").click()],
    ]);
    grupo("Editar", [
      ["Recortar", () => document.execCommand("cut")],
      ["Copiar", () => document.execCommand("copy")],
      ["Colar", async () => {
        try { entradaEl.value += await navigator.clipboard.readText(); } catch (e) {}
        entradaEl.focus();
      }],
      ["Selecionar tudo", () => { entradaEl.focus(); entradaEl.select(); }],
      ["Limpar mensagem", () => { entradaEl.value = ""; entradaEl.focus(); }],
    ]);
    grupo("Visualizar", [
      ["Aumentar zoom", () => { zoomPagina = Math.min(2, zoomPagina + 0.1); aplicarZoom(); }],
      ["Diminuir zoom", () => { zoomPagina = Math.max(0.6, zoomPagina - 0.1); aplicarZoom(); }],
      ["Zoom normal", () => { zoomPagina = 1; aplicarZoom(); }],
      ["Tema claro/escuro", () => document.body.classList.toggle("claro")],
      ["Recarregar", () => location.reload()],
    ]);
    grupo("Ir", [
      ["Procurar conversa", () => document.getElementById("menu-procurar").click()],
      ["Projetos", () => document.getElementById("menu-projetos").click()],
      ["Plugins", () => document.getElementById("menu-plugins").click()],
      ["Candidaturas", () => document.getElementById("menu-candidaturas").click()],
      ["Programação", () => document.getElementById("menu-programacao").click()],
      ["Caixa de mensagem", () => entradaEl.focus()],
    ]);
    const configItem = item("Configurações", () => document.getElementById("config").click());
    lista.appendChild(configItem);
    grupo("Ajuda", [
      ["Sobre o ENDRE", () => {
        const corpo = abrirPainelAbas("Sobre o ENDRE");
        corpo.textContent = "ENDRE — assistente de IA local do Erasmo. Roda 100% neste computador, com modelos locais (Ollama), voz, visão de prints, ferramentas com confirmação e acesso pelo celular e notebook via Tailscale.";
      }],
      ["Atalhos", () => {
        const corpo = abrirPainelAbas("Atalhos");
        corpo.textContent = "Enter envia · Shift+Enter quebra a linha · Colar (Ctrl+V) anexa print · Botão direito num arquivo da biblioteca abre em nova aba.";
      }],
      ["Repositório no GitHub", () => window.open("https://github.com/Erasmo-Jr/ENDRE", "_blank")],
    ]);
    lista.hidden = false;
  });
  document.addEventListener("click", (evento) => {
    if (!lista.hidden && !lista.contains(evento.target) && evento.target !== botao) fechar();
  });
})();

// Botão direito numa caixa de texto: Colar, Copiar, Cortar e Selecionar
// tudo. A janela do app não mostra o menu do navegador, então é nosso.
document.addEventListener("contextmenu", (evento) => {
  const campo = evento.target.closest("textarea, input[type='text'], input[type='search'], input:not([type])");
  if (!campo || campo.readOnly || campo.disabled) return;
  evento.preventDefault();
  document.getElementById("menu-mensagem")?.remove();
  const inicio = campo.selectionStart ?? campo.value.length;
  const fim = campo.selectionEnd ?? campo.value.length;
  const selecionado = campo.value.slice(inicio, fim);
  const menu = document.createElement("div");
  menu.id = "menu-mensagem";
  const esquerda = Math.min(evento.clientX, window.innerWidth - 230);
  const topo = Math.min(evento.clientY, window.innerHeight - 270);
  menu.style.cssText = `position:fixed;left:${Math.max(8, esquerda)}px;top:${Math.max(8, topo)}px;z-index:90;background:#262a31;border:1px solid #3a414d;border-radius:14px;padding:6px;min-width:210px;box-shadow:0 12px 32px rgba(0,0,0,.5)`;
  const inserir = (texto) => {
    campo.focus();
    campo.setRangeText(texto, inicio, fim, "end");
    campo.dispatchEvent(new Event("input", { bubbles: true }));
  };
  const opcao = (rotulo, atalho, acao, desligada = false) => {
    const botao = document.createElement("button");
    botao.type = "button";
    botao.disabled = desligada;
    botao.style.cssText = `display:flex;justify-content:space-between;gap:24px;width:100%;text-align:left;background:none;border:none;color:${desligada ? "#6b7280" : "#e9ebee"};padding:9px 12px;border-radius:9px;cursor:${desligada ? "default" : "pointer"};font:inherit`;
    const nome = document.createElement("span"); nome.textContent = rotulo;
    const tecla = document.createElement("span"); tecla.textContent = atalho;
    tecla.style.cssText = "color:#9aa3ad;font-size:12.5px";
    botao.append(nome, tecla);
    if (!desligada) {
      botao.addEventListener("mouseenter", () => { botao.style.background = "#333943"; });
      botao.addEventListener("mouseleave", () => { botao.style.background = "none"; });
      botao.addEventListener("click", async () => { await acao(); menu.remove(); });
    }
    menu.appendChild(botao);
  };
  opcao("Desfazer", "Ctrl+Z", async () => {
    campo.focus(); document.execCommand("undo");
  });
  opcao("Cortar", "Ctrl+X", async () => {
    try { await navigator.clipboard.writeText(selecionado); } catch (e) {}
    inserir("");
  }, !selecionado);
  opcao("Copiar", "Ctrl+C", async () => {
    try { await navigator.clipboard.writeText(selecionado); } catch (e) {}
    campo.focus(); campo.setSelectionRange(inicio, fim);
  }, !selecionado);
  const colar = async () => {
    // Print copiado vira anexo; texto entra na caixa.
    if (campo === entradaEl && navigator.clipboard.read) {
      try {
        for (const item of await navigator.clipboard.read()) {
          const tipo = item.types.find((t) => t.startsWith("image/"));
          if (tipo) {
            const blob = await item.getType(tipo);
            await anexarArquivo(new File([blob], "print-colado.png", { type: tipo }));
            return;
          }
        }
      } catch (e) {}
    }
    try { inserir(await navigator.clipboard.readText()); } catch (e) { campo.focus(); }
  };
  opcao("Colar", "Ctrl+V", colar);
  opcao("Colar como texto sem formatação", "Ctrl+Shift+V", colar);
  opcao("Selecionar tudo", "Ctrl+A", async () => {
    campo.focus(); campo.select();
  }, !campo.value);
  document.body.appendChild(menu);
  setTimeout(() => document.addEventListener("click", () => menu.remove(), { once: true }), 0);
});

// Botão direito numa mensagem: menu Copiar/Compartilhar, igual ao Muse
document.addEventListener("contextmenu", (evento) => {
  const mensagem = evento.target.closest(".mensagem");
  if (!mensagem) return;
  evento.preventDefault();
  document.getElementById("menu-mensagem")?.remove();
  const selecao = window.getSelection().toString();
  const texto = selecao || mensagem.innerText.replace(/\nCopiar$/, "").trim();
  const menu = document.createElement("div");
  menu.id = "menu-mensagem";
  menu.style.cssText = `position:fixed;left:${evento.clientX}px;top:${evento.clientY}px;z-index:90;background:#262a31;border:1px solid #3a414d;border-radius:14px;padding:6px;min-width:190px;box-shadow:0 12px 32px rgba(0,0,0,.5)`;
  const agora = new Date();
  const hora = document.createElement("div");
  hora.textContent = "Hoje às " + agora.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  hora.style.cssText = "color:#9aa3ad;font-size:12.5px;padding:6px 12px 8px";
  menu.appendChild(hora);
  const reacoes = document.createElement("div");
  reacoes.style.cssText = "display:flex;gap:2px;padding:2px 8px 8px";
  for (const emoji of ["👍", "❤️", "😂", "😮", "😳", "🙏"]) {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = emoji;
    b.style.cssText = "background:none;border:none;font-size:19px;cursor:pointer;padding:4px;border-radius:50%";
    b.addEventListener("mouseenter", () => { b.style.background = "#333943"; });
    b.addEventListener("mouseleave", () => { b.style.background = "none"; });
    b.addEventListener("click", () => {
      mensagem.querySelector(".reacao")?.remove();
      const selo = document.createElement("span");
      selo.className = "reacao";
      selo.textContent = emoji;
      mensagem.appendChild(selo);
      menu.remove();
    });
    reacoes.appendChild(b);
  }
  menu.appendChild(reacoes);
  const opcao = (rotulo, acao) => {
    const botao = document.createElement("button");
    botao.type = "button";
    botao.textContent = rotulo;
    botao.style.cssText = "display:block;width:100%;text-align:left;background:none;border:none;color:#e9ebee;padding:9px 12px;border-radius:9px;cursor:pointer;font:inherit";
    botao.addEventListener("mouseenter", () => { botao.style.background = "#333943"; });
    botao.addEventListener("mouseleave", () => { botao.style.background = "none"; });
    botao.addEventListener("click", async () => { await acao(); menu.remove(); });
    menu.appendChild(botao);
  };
  opcao("↩  Responder", async () => {
    const trecho = texto.split("\n")[0].slice(0, 120);
    entradaEl.value = "> " + trecho + "\n" + entradaEl.value;
    entradaEl.focus();
  });
  opcao("⧉  Copiar", async () => { try { await navigator.clipboard.writeText(texto); } catch (e) {} });
  opcao("⇪  Compartilhar", async () => {
    if (navigator.share) { try { await navigator.share({ text: texto }); } catch (e) {} }
    else { try { await navigator.clipboard.writeText(texto); } catch (e) {} }
  });
  document.body.appendChild(menu);
  setTimeout(() => document.addEventListener("click", () => menu.remove(), { once: true }), 0);
});

// Selecionar texto com o botão esquerdo: Responder / Ler em voz alta
document.addEventListener("mouseup", (evento) => {
  setTimeout(() => {
    document.getElementById("barra-selecao")?.remove();
    const selecao = window.getSelection();
    const texto = selecao.toString().trim();
    if (!texto || !evento.target.closest(".mensagem")) return;
    const retangulo = selecao.getRangeAt(0).getBoundingClientRect();
    const barra = document.createElement("div");
    barra.id = "barra-selecao";
    barra.style.cssText = `position:fixed;left:${Math.max(8, retangulo.left + retangulo.width / 2 - 130)}px;top:${Math.max(8, retangulo.top - 46)}px;z-index:90;display:flex;gap:2px;background:#262a31;border:1px solid #3a414d;border-radius:12px;padding:4px;box-shadow:0 12px 32px rgba(0,0,0,.5)`;
    const opcao = (rotulo, acao) => {
      const botao = document.createElement("button");
      botao.type = "button";
      botao.textContent = rotulo;
      botao.style.cssText = "background:none;border:none;color:#e9ebee;padding:7px 12px;border-radius:8px;cursor:pointer;font:inherit;white-space:nowrap";
      botao.addEventListener("mouseenter", () => { botao.style.background = "#333943"; });
      botao.addEventListener("mouseleave", () => { botao.style.background = "none"; });
      botao.addEventListener("mousedown", (e) => e.preventDefault());
      botao.addEventListener("click", () => { acao(); barra.remove(); });
      barra.appendChild(botao);
    };
    opcao("↩ Responder", () => {
      entradaEl.value = "> " + texto.split("\n")[0].slice(0, 160) + "\n" + entradaEl.value;
      entradaEl.focus();
    });
    opcao("🔊 Ler em voz alta", () => falarResposta(texto, true));
    document.body.appendChild(barra);
  }, 10);
});
document.addEventListener("mousedown", (evento) => {
  if (!evento.target.closest("#barra-selecao")) {
    document.getElementById("barra-selecao")?.remove();
  }
});
