const form = document.getElementById("formulario");
const caixa = document.getElementById("urls");
const botao = document.getElementById("botao");
const estado = document.getElementById("estado");
const resultado = document.getElementById("resultado");

const ETADOS = {
  presente: "Presente",
  pouco_claro: "Pouco claro",
  ausente: "Ausente",
  nao_visivel: "Não visível",
  quebrado: "Quebrado",
  em_falta: "Em falta",
  fuga: "Fuga",
};

function urlsDoTexto(texto) {
  return texto
    .split(/[\s,;]+/)
    .map((item) => item.trim())
    .filter(Boolean)
    .slice(0, 5);
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function marca(tipo) {
  const etiqueta = ETADOS[tipo] || tipo;
  return `<span class="marca ${tipo}">${escapeHtml(etiqueta)}</span>`;
}

function ligacao(url) {
  if (!url) return "—";
  return `<a href="${escapeHtml(url)}" target="_blank" rel="noreferrer">${escapeHtml(url)}</a>`;
}

function render(analise) {
  const mapa = analise.mapa
    .map(
      (passo) => `
      <article class="passo ${passo.visivel ? "" : "off"}">
        <small>${passo.visivel ? "Visível" : "Não visível"}</small>
        <strong>${escapeHtml(passo.etiqueta)}</strong>
        <p>${ligacao(passo.url)}</p>
        <p>${escapeHtml(passo.nota)}</p>
      </article>`,
    )
    .join("");

  const pilares = analise.existe
    .map(
      (pilar) => `
      <article class="pilar">
        <div>${marca(pilar.estado)} <strong>${escapeHtml(pilar.etiqueta)}</strong></div>
        <p>${escapeHtml(pilar.resumo)}</p>
        <ul class="evidencia">${pilar.evidencia.map((ev) => `<li>${escapeHtml(ev)}</li>`).join("")}</ul>
      </article>`,
    )
    .join("");

  const lacunas = analise.lacunas.length
    ? analise.lacunas
        .map((item) => `<article class="item">${marca(item.tipo)} <p>${escapeHtml(item.texto)}</p></article>`)
        .join("")
    : `<article class="item"><p>Nada de óbvio para além do que o HTML permite ver.</p></article>`;

  const paginas = analise.paginas
    .map(
      (pagina) => `
      <tr>
        <td>${escapeHtml(pagina.papel_etiqueta)}</td>
        <td>${ligacao(pagina.url_final || pagina.url)}</td>
        <td>${pagina.estado_http ?? "—"}</td>
        <td>${escapeHtml(pagina.erro || pagina.titulo || "")}</td>
      </tr>`,
    )
    .join("");

  resultado.innerHTML = `
    <section class="bloco">
      <h2>Mapa do funil</h2>
      <div class="mapa">${mapa}</div>
    </section>
    <section class="bloco">
      <h2>O que existe</h2>
      <div class="pilares">${pilares}</div>
    </section>
    <section class="bloco">
      <h2>O que falta ou está quebrado</h2>
      <div class="lista">${lacunas}</div>
    </section>
    <section class="bloco card potencial">
      <h2>Potencial (apenas qualitativo)</h2>
      <p>${escapeHtml(analise.potencial)}</p>
    </section>
    <section class="bloco">
      <h2>Páginas lidas</h2>
      <table class="paginas">
        <thead><tr><th>Papel</th><th>URL</th><th>HTTP</th><th>Nota</th></tr></thead>
        <tbody>${paginas}</tbody>
      </table>
    </section>
    <section class="bloco">
      <h2>Avisos</h2>
      <ul>${analise.avisos.map((aviso) => `<li>${escapeHtml(aviso)}</li>`).join("")}</ul>
    </section>
  `;
  resultado.hidden = false;
}

form.addEventListener("submit", async (evento) => {
  evento.preventDefault();
  const urls = urlsDoTexto(caixa.value);
  if (!urls.length) {
    estado.hidden = false;
    estado.textContent = "Indica pelo menos um URL.";
    return;
  }

  botao.disabled = true;
  estado.hidden = false;
  estado.textContent = "A ler as páginas…";
  resultado.hidden = true;

  try {
    const resposta = await fetch("/api/analisar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ urls }),
    });
    if (!resposta.ok) {
      const detalhe = await resposta.json().catch(() => ({}));
      throw new Error(detalhe.detail || `Erro HTTP ${resposta.status}`);
    }
    const analise = await resposta.json();
    render(analise);
    estado.hidden = true;
  } catch (erro) {
    estado.hidden = false;
    estado.textContent = `Não foi possível analisar. ${erro.message}`;
  } finally {
    botao.disabled = false;
  }
});
