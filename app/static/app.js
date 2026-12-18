const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
let moedaGrafico = "USD", diasGrafico = 30;

const fmtPct = (v) => `<span class="${v >= 0 ? "alta" : "baixa"}">${v >= 0 ? "▲" : "▼"} ${Math.abs(v).toFixed(2).replace(".", ",")}%</span>`;
const fmtNum = (v) => v.toLocaleString("pt-BR", { minimumFractionDigits: v < 1 ? 4 : 2, maximumFractionDigits: v < 1 ? 6 : 4 });

async function api(path) {
  const r = await fetch(path);
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.detail || `Erro ${r.status}`);
  return data;
}

async function carregarQuadro() {
  const [{ cotacoes }, resumo] = await Promise.all([api("/api/cotacoes"), api("/api/resumo")]);
  $("#linha-data").textContent = `São Paulo · ${new Date(resumo.data + "T12:00").toLocaleDateString("pt-BR", { weekday: "long", day: "numeric", month: "long", year: "numeric" })} · mesa de câmbio`;
  $("#resumo").textContent = `${resumo.moedas_acompanhadas} moedas acompanhadas · ${resumo.em_alta_hoje} em alta · ${resumo.em_baixa_hoje} em baixa · maior alta: ${resumo.maior_alta} · maior baixa: ${resumo.maior_baixa}`;
  $("#quadro tbody").innerHTML = cotacoes.map((c) => `<tr data-codigo="${c.codigo}" class="${c.codigo === moedaGrafico ? "selecionada" : ""}">
    <td class="moeda"><b>${c.codigo}</b> ${esc(c.simbolo)}<small>${esc(c.nome)}</small></td>
    <td>${fmtNum(c.compra)}</td><td>${fmtNum(c.venda)}</td>
    <td>${fmtPct(c.variacao_dia_pct)}</td><td>${fmtPct(c.variacao_30d_pct)}</td>
    <td>${fmtNum(c.minima_30d)} – ${fmtNum(c.maxima_30d)}</td></tr>`).join("");
}

async function carregarRanking(dias) {
  const { ranking } = await api(`/api/ranking?dias=${dias}`);
  $("#ranking").innerHTML = ranking.map((r) =>
    `<li><span class="cod">${r.codigo}</span> ${esc(r.nome)} — ${fmtPct(r.variacao_pct)}</li>`).join("");
}

function desenharGrafico(serie) {
  const cv = $("#grafico"), ctx = cv.getContext("2d");
  const W = cv.width, H = cv.height, pad = 34;
  ctx.clearRect(0, 0, W, H);
  const valores = serie.map((p) => p.media);
  const min = Math.min(...valores), max = Math.max(...valores), faixa = (max - min) || 1;
  ctx.strokeStyle = "#b9ae94"; ctx.lineWidth = 1;
  for (let i = 0; i <= 3; i++) {
    const y = pad + ((H - 2 * pad) * i) / 3;
    ctx.beginPath(); ctx.moveTo(pad, y); ctx.lineTo(W - 10, y); ctx.stroke();
  }
  ctx.beginPath(); ctx.strokeStyle = "#14532d"; ctx.lineWidth = 2.5;
  serie.forEach((p, i) => {
    const x = pad + ((W - pad - 14) * i) / (serie.length - 1);
    const y = pad + (H - 2 * pad) * (1 - (p.media - min) / faixa);
    i ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
  });
  ctx.stroke();
  ctx.fillStyle = "#1c1a15"; ctx.font = "12px Courier New";
  ctx.fillText(fmtNum(max), 2, pad - 6);
  ctx.fillText(fmtNum(min), 2, H - pad + 16);
  ctx.fillText(serie[0].data.slice(5), pad, H - 8);
  ctx.fillText(serie[serie.length - 1].data.slice(5), W - 52, H - 8);
}

async function carregarGrafico() {
  const h = await api(`/api/historico/${moedaGrafico}?dias=${diasGrafico}`);
  $("#grafico-titulo").textContent = `Histórico — ${moedaGrafico}/BRL (${diasGrafico} dias)`;
  desenharGrafico(h.serie);
  $("#grafico-nota").innerHTML = `Variação no período: ${fmtPct(h.variacao_periodo_pct)} · mínima ${fmtNum(h.minima)} · máxima ${fmtNum(h.maxima)}`;
}

async function converter() {
  const valor = $("#conv-valor").value, de = $("#conv-de").value, para = $("#conv-para").value;
  try {
    const r = await api(`/api/converter?de=${de}&para=${para}&valor=${encodeURIComponent(valor)}`);
    $("#conv-resultado").textContent = r.resultado_formatado;
    $("#conv-taxa").textContent = `1 ${de} = ${r.taxa.toLocaleString("pt-BR", { maximumFractionDigits: 6 })} ${para} · ${r.valor_formatado} → ${r.resultado_formatado}`;
  } catch (e) { $("#conv-resultado").textContent = "—"; $("#conv-taxa").textContent = e.message; }
}

async function iniciar() {
  const { moedas } = await api("/api/moedas");
  const opcoes = moedas.map((m) => `<option value="${m.codigo}">${m.codigo} — ${esc(m.nome)}</option>`).join("");
  $("#conv-de").innerHTML = opcoes; $("#conv-para").innerHTML = opcoes;
  $("#conv-de").value = "USD"; $("#conv-para").value = "BRL";
  await Promise.all([carregarQuadro(), carregarRanking(30), carregarGrafico(), converter()]);
}

$("#quadro tbody").addEventListener("click", (e) => {
  const tr = e.target.closest("tr[data-codigo]"); if (!tr) return;
  moedaGrafico = tr.dataset.codigo;
  document.querySelectorAll("#quadro tr").forEach((t) => t.classList.toggle("selecionada", t === tr));
  carregarGrafico().catch(console.error);
});
document.querySelectorAll("[data-dias]").forEach((b) => b.addEventListener("click", () => {
  document.querySelectorAll("[data-dias]").forEach((x) => x.classList.toggle("ativo", x === b));
  carregarRanking(Number(b.dataset.dias)).catch(console.error);
}));
document.querySelectorAll("[data-gdias]").forEach((b) => b.addEventListener("click", () => {
  document.querySelectorAll("[data-gdias]").forEach((x) => x.classList.toggle("ativo", x === b));
  diasGrafico = Number(b.dataset.gdias);
  carregarGrafico().catch(console.error);
}));
$("#conv-btn").addEventListener("click", converter);
$("#conv-inverter").addEventListener("click", () => {
  [$("#conv-de").value, $("#conv-para").value] = [$("#conv-para").value, $("#conv-de").value];
  converter();
});
["conv-valor", "conv-de", "conv-para"].forEach((id) => $("#" + id).addEventListener("change", converter));

iniciar().catch((e) => { $("#resumo").textContent = "Erro ao apurar: " + e.message; });
