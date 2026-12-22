// Lógica da página: lista de conversas, envio com streaming e botão de falar.
// Sem bibliotecas externas: só o fetch e o DOM do navegador.

const listaEl = document.getElementById("lista-conversas");
const mensagensEl = document.getElementById("mensagens");
const entradaEl = document.getElementById("entrada");
const enviarEl = document.getElementById("enviar");
const falarEl = document.getElementById("falar");
const tituloEl = document.getElementById("titulo-atual");
const vozEl = document.getElementById("voz");

let conversaAtual = null; // id da conversa aberta, ou null numa conversa nova
let respondendo = false;
let vozLigada = localStorage.getItem("endre-voz") === "ligada";
let falando = false;

function atualizarBotaoVoz() {
  vozEl.textContent = falando
    ? "⏹ Parar fala"
    : vozLigada
      ? "🔊 Voz ligada"
      : "🔇 Voz desligada";
  vozEl.classList.toggle("ligada", vozLigada);
}

async function falarResposta(texto) {
  if (!vozLigada || !texto.trim()) return;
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

// ---------- Utilidades ----------

async function pedirJson(url, opcoes) {
  const resposta = await fetch(url, opcoes);
  if (!resposta.ok) throw new Error(`Erro ${resposta.status} em ${url}`);
  return resposta.json();
}

function rolarParaBaixo() {
  mensagensEl.scrollTop = mensagensEl.scrollHeight;
}

// Transforma blocos ```codigo``` em <pre> e o resto em texto comum.
// Usa textContent para o texto, então nada do modelo vira HTML de verdade.
function preencherTexto(elemento, texto) {
  elemento.textContent = "";
  const partes = texto.split("```");
  partes.forEach((parte, indice) => {
    if (indice % 2 === 1) {
      const pre = document.createElement("pre");
      const codigo = parte.replace(/^[a-zA-Z]+\n/, ""); // tira o nome da linguagem
      pre.textContent = codigo.replace(/\n$/, "");
      elemento.appendChild(pre);
    } else if (parte) {
      elemento.appendChild(document.createTextNode(parte));
    }
  });
}

// ---------- Desenho das mensagens ----------

function esconderBoasVindas() {
  const boasVindas = document.getElementById("boas-vindas");
  if (boasVindas) boasVindas.remove();
}

function desenharMensagemUsuario(texto) {
  esconderBoasVindas();
  const caixa = document.createElement("div");
  caixa.className = "mensagem usuario";
  const balao = document.createElement("div");
  balao.className = "balao";
  balao.textContent = texto;
  caixa.appendChild(balao);
  mensagensEl.appendChild(caixa);
  rolarParaBaixo();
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
  preencherTexto(corpo, texto);
  caixa.appendChild(corpo);

  if (metricas && metricas.total_s != null) {
    const linha = document.createElement("div");
    linha.className = "metricas";
    linha.textContent =
      `${metricas.total_s}s total · 1º token ${metricas.first_token_s}s · ` +
      `${metricas.tokens_per_s} tok/s · contexto ${metricas.context_tokens}` +
      (metricas.fontes ? ` · 🌐 ${metricas.fontes} fontes da internet` : "") +
      (metricas.ferramentas && metricas.ferramentas.length
        ? ` · 🛠️ ${metricas.ferramentas.join(", ")}`
        : "");
    caixa.appendChild(linha);
  }

  mensagensEl.appendChild(caixa);
  rolarParaBaixo();
  return corpo; // para ir preenchendo durante o streaming
}

// ---------- Barra lateral ----------

async function carregarLista() {
  const conversas = await pedirJson("/api/conversas");
  listaEl.textContent = "";
  for (const conversa of conversas) {
    const item = document.createElement("div");
    item.className = "conversa" + (conversa.id === conversaAtual ? " ativa" : "");

    const titulo = document.createElement("span");
    titulo.className = "titulo";
    titulo.textContent = conversa.titulo;
    titulo.title = conversa.titulo;
    item.appendChild(titulo);

    const apagar = document.createElement("button");
    apagar.className = "apagar";
    apagar.textContent = "🗑";
    apagar.title = "Apagar conversa";
    apagar.addEventListener("click", async (evento) => {
      evento.stopPropagation();
      if (!confirm(`Apagar a conversa "${conversa.titulo}"?`)) return;
      await pedirJson(`/api/conversas/${conversa.id}`, { method: "DELETE" });
      if (conversa.id === conversaAtual) novaConversa();
      carregarLista();
    });
    item.appendChild(apagar);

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
    if (mensagem.papel === "user") desenharMensagemUsuario(mensagem.conteudo);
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

async function enviar(texto) {
  if (respondendo || !texto.trim()) return;
  respondendo = true;
  enviarEl.disabled = true;

  try {
    if (conversaAtual === null) {
      const conversa = await pedirJson("/api/conversas", { method: "POST" });
      conversaAtual = conversa.id;
    }

    desenharMensagemUsuario(texto);
    const corpo = desenharMensagemEndre("", null, null);
    let respostaCompleta = "";
    let modelo = null;
    let metricas = null;

    const resposta = await fetch(`/api/conversas/${conversaAtual}/mensagens`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ texto }),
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
        }
        if (evento.tipo === "fim") metricas = evento.metricas;
      }
    }

    // Redesenha a mensagem final com modelo e métricas.
    corpo.parentElement.remove();
    desenharMensagemEndre(respostaCompleta, modelo, metricas);
    const conversa = await pedirJson(`/api/conversas/${conversaAtual}`);
    tituloEl.textContent = conversa.titulo;
    carregarLista();
    falarResposta(respostaCompleta);
  } catch (erro) {
    desenharMensagemEndre(`Ops, deu um erro: ${erro.message}. O Ollama está rodando?`, null, null);
  } finally {
    respondendo = false;
    enviarEl.disabled = false;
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

// Botão de falar: o servidor escuta no microfone e devolve o texto,
// que entra na caixa para você conferir antes de enviar.
falarEl.addEventListener("click", async () => {
  falarEl.disabled = true;
  falarEl.classList.add("ouvindo");
  falarEl.textContent = "🎙 Ouvindo… fale agora";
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
    falarEl.textContent = "🎙 Falar";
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
  atualizarBotaoVoz();
});
atualizarBotaoVoz();

// ---------- Início ----------

pedirJson("/api/status")
  .then((status) => {
    document.getElementById("status-modelos").textContent =
      `Leve: ${status.modelo_leve} · Pesado: ${status.modelo_pesado}`;
  })
  .catch(() => {
    document.getElementById("status-modelos").textContent = "servidor local";
  });

carregarLista();
