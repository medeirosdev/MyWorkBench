// MyWorkBench: modelagem por histórico de operações.
import { Vista } from './vista.js';
import { icone } from './icones.js';

const $ = (s) => document.querySelector(s);
const fmt = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 });
const fmt1 = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const COR = { ok: 'var(--ok)', aviso: 'var(--warn)', erro: 'var(--err)' };
const TAG = { ok: 'Ok', aviso: 'Aviso', erro: 'Erro' };
const r1 = (x) => Math.round(x * 10) / 10;
const DESFAZER_MAX = 150;

const st = {
  est: null, mid: null, doc: null, sel: null, res: null,
  escolha: null,          // {tipo:'novo', op} | {tipo:'arestas'|'faces'|'esboco', id}
  esb: null,              // desenho em andamento no esboço: {id, ferr, pontos, sel, cursor, passo}
  desfazer: [], refazer: [], ultimaChave: null, ultimoTempo: 0,
  seq: 0, versao: 0, tGerar: null, tSalvar: null, salvarPendente: false, editorAssinatura: '', provedor: 'claude', ocupadoIA: false,
  anexos: [],             // documentos para a IA: {original, nome (null enquanto envia)}
};
let vista;

function el(tag, attrs = {}, ...filhos) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === 'class') e.className = v;
    else if (k === 'html') e.innerHTML = v;
    else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (v !== null && v !== undefined && v !== false) e.setAttribute(k, v === true ? '' : v);
  }
  for (const f of filhos.flat()) if (f !== null && f !== undefined && f !== false) e.append(f);
  return e;
}

async function api(caminho, corpo, metodo) {
  const op = corpo === undefined ? { method: metodo || 'GET' } : {
    method: metodo || 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo),
  };
  const r = await fetch(caminho, op);
  if (!r.ok) {
    let msg = `${r.status}`;
    try { msg = (await r.json()).detail || msg; } catch { /* sem corpo */ }
    throw new Error(msg);
  }
  return r;
}
const json = async (...a) => (await api(...a)).json();

const tipoOp = (id) => st.est.operacoes.find((t) => t.id === id);
const opSel = () => st.doc?.operacoes.find((o) => o.id === st.sel) || null;
const nomeOp = (o) => o.nome || tipoOp(o.tipo)?.nome || o.tipo;

// ---------------------------------------------------------------- documento, desfazer, salvar
function alterar(mudar, chave = null) {
  const agora = Date.now();
  if (!(chave && chave === st.ultimaChave && agora - st.ultimoTempo < 1200)) {
    st.desfazer.push(JSON.stringify(st.doc));
    if (st.desfazer.length > DESFAZER_MAX) st.desfazer.shift();
    st.refazer = [];
  }
  st.ultimaChave = chave;
  st.ultimoTempo = agora;
  mudar(st.doc);
  depoisDeMudar();
}

function depoisDeMudar({ reenquadrar = false, salvar = true } = {}) {
  st.versao++;
  if (st.sel && !st.doc.operacoes.some((o) => o.id === st.sel)) st.sel = null;
  desenharHistorico();
  desenharEditor();
  agendarGerar(reenquadrar);
  if (salvar) agendarSalvar();
  $('#desfazer').disabled = !st.desfazer.length;
  $('#refazer').disabled = !st.refazer.length;
  $('#material').value = st.doc.material;
  $('#orientacao').value = st.doc.impressao;
  if (document.activeElement !== $('#nome-modelo')) $('#nome-modelo').value = st.doc.nome;
  if (st.escolha?.tipo === 'esboco') {
    const o = opPorId(st.escolha.id);
    const f = JSON.stringify(frameDe(o));
    if (f !== st.esb.frame) { st.esb.frame = f; vista.iniciarEsboco(frameDe(o), { passo: st.esb.passo }); }
    desenharEsboco();
  }
}

function voltar(de, para) {
  if (!de.length) return;
  para.push(JSON.stringify(st.doc));
  st.doc = JSON.parse(de.pop());
  st.ultimaChave = null;
  st.editorAssinatura = '';
  const esb = st.escolha?.tipo === 'esboco' ? st.escolha.id : null;
  if (esb && opPorId(esb)) { st.esb.pontos = []; st.esb.sel = -1; }
  else sairEscolha(false);
  depoisDeMudar();
}

function agendarSalvar() {
  clearTimeout(st.tSalvar);
  $('#salvo').textContent = '';
  st.salvarPendente = true;
  st.tSalvar = setTimeout(salvarAgora, 700);
}

// grava já (troca de modelo, janela fechando); `aoSair` usa keepalive para sobreviver ao fechamento
async function salvarAgora({ aoSair = false } = {}) {
  clearTimeout(st.tSalvar);
  if (!st.salvarPendente || !st.mid) return;
  st.salvarPendente = false;
  const corpo = JSON.stringify({ modelo: st.doc });
  try {
    const r = await fetch(`/api/modelos/${st.mid}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: corpo, keepalive: aoSair });
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.status);
    if (!aoSair) { $('#salvo').textContent = 'salvo'; $('#salvo').title = ''; agendarMiniatura(); }
  } catch (e) {
    st.salvarPendente = true;
    if (!aoSair) { $('#salvo').textContent = 'não salvou'; $('#salvo').title = String(e.message || e); }
  }
}

// ---------------------------------------------------------------- modelos
async function abrirModelo(mid) {
  await salvarAgora();
  st.doc = await json(`/api/modelos/${encodeURIComponent(mid)}`);
  st.doc.material ||= 'PETG';
  st.doc.impressao ||= 'Automática';
  st.doc.operacoes ||= [];
  st.doc.operacoes ||= [];
  st.mid = mid;
  st.sel = st.doc.operacoes.at(-1)?.id || null;
  st.desfazer = []; st.refazer = []; st.res = null; st.editorAssinatura = '';
  localStorage.setItem('myworkbench:modelo', mid);
  history.replaceState(null, '', `#modelo=${encodeURIComponent(mid)}`);
  sairEscolha(false);
  depoisDeMudar({ reenquadrar: true, salvar: false });
  $('#salvo').textContent = '';
}

async function novoModelo(peca = null) {
  await salvarAgora();
  const r = await json('/api/modelos', { nome: 'Modelo sem nome', peca });
  await atualizarEstado();
  await abrirModelo(r.id);
}

async function atualizarEstado() {
  st.est = await json('/api/estado');
}

// ---------------------------------------------------------------- gerar
function agendarGerar(reenquadrar = false) {
  clearTimeout(st.tGerar);
  st.tGerar = setTimeout(() => gerar(reenquadrar), 60);
}

async function gerar(reenquadrar = false) {
  const seq = ++st.seq;
  const versao = st.versao;
  const indicador = setTimeout(() => { $('#carregando').hidden = false; }, 180);
  // escolhendo arestas/faces de uma operação: mostra o modelo ANTES dela
  let doc = st.doc;
  const esc = st.escolha;
  if (esc && esc.tipo !== 'novo') {
    const i = st.doc.operacoes.findIndex((o) => o.id === esc.id);
    doc = { ...st.doc, operacoes: st.doc.operacoes.slice(0, Math.max(0, i)) };
  }
  try {
    const r = await json('/api/modelo/gerar', { modelo: doc });
    if (seq !== st.seq) return;
    vista.definirMalha(r.malha, { reenquadrar });
    if (st.corte) aplicarCorte();
    if (esc && esc.tipo !== 'novo') {
      if (esc.tipo !== 'esboco') vista.definirModo(esc.tipo, opPorId(esc.id)?.ref?.[esc.tipo] || []);
      return;
    }
    st.res = r;
    // adota os parâmetros normalizados (padrões preenchidos, faixas conferidas)
    // (só se nada mudou enquanto a resposta vinha: senão desfaria a edição mais nova)
    if (versao === st.versao) {
      for (const o of r.modelo.operacoes) {
        const meu = st.doc.operacoes.find((x) => x.id === o.id);
        if (meu && meu.tipo === o.tipo) meu.params = { ...o.params };
      }
    }
    const vazio = !st.doc.operacoes.length;
    $('#vazio').hidden = !vazio || !!st.escolha;
    if (r.dimensoes) {
      const [x, y, z] = r.dimensoes;
      $('#dims').textContent = `${fmt.format(x)} × ${fmt.format(y)} × ${fmt.format(z)} mm`;
      $('#volume').textContent = `${fmt.format(r.volume_cm3)} cm³ · ${fmt1.format(r.massa_g)} g maciça`;
    } else {
      $('#dims').textContent = ''; $('#volume').textContent = '';
    }
    mostrarChecagens(r.checagens, vazio);
    const auto = $('#orientacao').querySelector('option[value="Automática"]');
    if (auto) auto.textContent = r.orientacao && st.doc.impressao === 'Automática' ? `Automática (${r.orientacao})` : 'Automática';
    desenharHistorico();
    desenharEditor();
  } catch (e) {
    if (seq !== st.seq) return;
    mostrarChecagens([{ nivel: 'erro', texto: e.message }]);
  } finally {
    clearTimeout(indicador);
    if (seq === st.seq) $('#carregando').hidden = true;
  }
}

const opPorId = (id) => st.doc.operacoes.find((o) => o.id === id);

function mostrarChecagens(lista, vazio = false) {
  $('#checagens').replaceChildren(...lista.map((c) => el('li', {},
    el('span', { class: 'ponto', style: `background:${COR[c.nivel]}`, 'aria-hidden': 'true' }),
    el('span', {}, el('span', { class: 'tag', style: `color:${COR[c.nivel]}` }, TAG[c.nivel]), ' ', c.texto))));
  const ne = lista.filter((c) => c.nivel === 'erro').length;
  const na = lista.filter((c) => c.nivel === 'aviso').length;
  const r = $('#resumo-checagens');
  r.textContent = vazio ? '' : ne ? `${ne} ${ne > 1 ? 'erros' : 'erro'}` : na ? `${na} ${na > 1 ? 'avisos' : 'aviso'}` : 'Pronta para imprimir';
  r.style.color = ne ? 'var(--err)' : na ? 'var(--warn)' : 'var(--ok)';
}

// ---------------------------------------------------------------- ferramentas
function desenharFerramentas() {
  const nav = $('#ferramentas');
  const grupos = ['Esboço', 'Sólidos', 'Recursos', 'Modificar'];
  const nos = [];
  grupos.forEach((g, gi) => {
    if (gi) nos.push(el('hr'));
    for (const t of st.est.operacoes.filter((o) => o.grupo === g && o.id !== 'peca')) {
      nos.push(el('button', {
        type: 'button', class: 'ferramenta', 'data-tipo': t.id, 'aria-label': t.nome, 'aria-pressed': 'false',
        html: icone(t.icone), onclick: () => usarFerramenta(t),
      }, el('span', { class: 'rotulo-dica' }, t.nome)));
    }
  });
  nav.replaceChildren(...nos);
}

function marcarFerramenta(tipo) {
  document.querySelectorAll('.ferramenta').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.tipo === tipo)));
}

function novoId() {
  const n = Math.max(0, ...st.doc.operacoes.map((o) => Number(String(o.id).replace(/\D/g, '')) || 0)) + 1;
  return `op${n}`;
}

function usarFerramenta(t) {
  const ativa = st.escolha && ((st.escolha.tipo === 'novo' && st.escolha.op.id === t.id) ||
    (st.escolha.tipo !== 'novo' && opPorId(st.escolha.id)?.tipo === t.id));
  sairEscolha(true);
  if (ativa) return;                                     // clicar de novo desliga
  if (t.grupo === 'Sólidos' || t.precisa === 'face' || t.precisa === 'plano') {
    st.escolha = { tipo: 'novo', op: t };
    vista.definirModo(t.precisa === 'face' ? 'face' : 'ponto');
    marcarFerramenta(t.id);
    mostrarDica(t.precisa === 'face' ? `<b>${t.nome}</b>: clique numa face · <kbd>Esc</kbd> cancela`
      : t.precisa === 'plano' ? `<b>${t.nome}</b>: clique na mesa ou numa face para escolher o plano · <kbd>Esc</kbd> cancela`
        : `<b>${t.nome}</b>: clique na mesa ou numa face · <kbd>Esc</kbd> cancela`);
    $('#vazio').hidden = true;
    return;
  }
  const op = { id: novoId(), tipo: t.id, nome: '', params: {}, ref: {}, ativo: true };
  if (t.precisa === 'arestas') op.params.selecao = 'Escolhidas';
  alterar((d) => d.operacoes.push(op));
  st.sel = op.id;
  if (t.precisa === 'arestas' || t.precisa === 'faces') entrarEscolha(op.id, t.precisa);
  depoisDeMudar();
}

function entrarEscolha(id, tipo) {
  if (st.medir) alternarMedir(false);
  st.escolha = { tipo, id };
  st.sel = id;
  marcarFerramenta(opPorId(id)?.tipo);
  vista.definirModo(tipo, opPorId(id)?.ref?.[tipo] || []);
  const o = opPorId(id);
  const coisa = tipo === 'arestas' ? 'as arestas' : 'as faces que ficam abertas';
  mostrarDica(`<b>${nomeOp(o)}</b>: clique ${coisa} · <kbd>Enter</kbd> conclui`);
  depoisDeMudar();
}

function sairEscolha(regerar = true) {
  if (st.medir) alternarMedir(false);
  const tinha = st.escolha;
  st.escolha = null;
  vista?.definirModo(null);
  if (tinha?.tipo === 'esboco') {
    $('#barra-esboco').hidden = true;
    document.querySelector('.vistas').hidden = false;
    st.esb = null;
  }
  marcarFerramenta(null);
  mostrarDica(null);
  if (tinha && tinha.tipo !== 'novo' && regerar) depoisDeMudar();
}

function mostrarDica(html) {
  const d = $('#dica');
  d.hidden = !html;
  if (html) d.innerHTML = html;
}

function aoEscolher(a) {
  const esc = st.escolha;
  if (!esc) return;
  if (esc.tipo === 'novo') {
    const t = esc.op;
    const nz = a.normal;
    const rx = r1((Math.atan2(-nz[1], nz[2]) * 180) / Math.PI);
    const ry = r1((Math.asin(Math.max(-1, Math.min(1, nz[0]))) * 180) / Math.PI);
    const op = {
      id: novoId(), tipo: t.id, nome: '', ref: {}, ativo: true,
      params: { x: r1(a.ponto[0]), y: r1(a.ponto[1]), z: r1(a.ponto[2]), rx, ry, rz: 0 },
    };
    if (a.tipo !== 'mesa') op.params.rz = rzEmPe(rx, ry);          // numa face em pé: "para cima" é para cima
    if (t.precisa === 'plano') {
      if (a.tipo === 'mesa') op.params = { x: 0, y: 0, z: 0, rx: 0, ry: 0, rz: 0 };   // na mesa: u = X, v = Y
      op.ref = { perfis: [] };
    }
    sairEscolha(false);
    alterar((d) => d.operacoes.push(op));
    st.sel = op.id;
    if (t.precisa === 'plano') { entrarEsboco(op.id); return; }
    depoisDeMudar();
    return;
  }
  // alternar aresta/face escolhida
  const chave = esc.tipo;
  alterar((d) => {
    const o = d.operacoes.find((x) => x.id === esc.id);
    o.ref ||= {};
    const lista = o.ref[chave] || [];
    const i = lista.findIndex((p) => Math.hypot(p[0] - a.ponto[0], p[1] - a.ponto[1], p[2] - a.ponto[2]) < 0.5);
    if (i >= 0) lista.splice(i, 1); else lista.push(a.ponto.map((c) => Math.round(c * 1e4) / 1e4));
    o.ref[chave] = lista;
    if (chave === 'arestas') o.params.selecao = 'Escolhidas';
  });
  vista.definirModo(chave, opPorId(esc.id).ref[chave]);
}

// ---------------------------------------------------------------- esboço 2D
const NOMES_PERFIL = { retangulo: 'Retângulo', circulo: 'Círculo', poligono: 'Polígono', regular: 'Polígono regular', oblongo: 'Oblongo' };
const ICONE_PERFIL = { retangulo: 'retangulo', circulo: 'circulo', poligono: 'linha', regular: 'regular', oblongo: 'oblongo' };
const FERR_ESBOCO = [
  { id: 'linha', nome: 'Linha', tecla: 'L' }, { id: 'retangulo', nome: 'Retângulo', tecla: 'R' },
  { id: 'circulo', nome: 'Círculo', tecla: 'C' }, { id: 'regular', nome: 'Polígono', tecla: 'P' },
  { id: 'oblongo', nome: 'Oblongo', tecla: 'O' }, { id: 'selecionar', nome: 'Selecionar', tecla: 'S' },
];
const DICA_ESBOCO = {
  linha: 'clique os cantos ou digite o comprimento (25 ou 25@30°)',
  retangulo: 'clique dois cantos ou digite 40x20',
  circulo: 'clique o centro e a borda, ou digite o diâmetro',
  regular: 'clique o centro e um vértice, ou digite o diâmetro',
  oblongo: 'clique os dois centros, ou digite 20x6',
  selecionar: 'clique num perfil; Delete apaga',
};
const FORMATO_DIGITADO = { linha: 'comprimento[@ângulo]', retangulo: 'largura x altura', circulo: 'diâmetro',
  regular: 'diâmetro', oblongo: 'comprimento x largura', selecionar: '' };

function frameDe(o) {
  const p = o?.params || {};
  return { origem: [p.x || 0, p.y || 0, p.z || 0], rot: [p.rx || 0, p.ry || 0, p.rz || 0] };
}

// giro em torno da normal que deixa o eixo V do esboço apontando para cima numa face em pé
function rzEmPe(rx, ry) {
  const D = Math.PI / 180;
  const az = -Math.sin(ry * D) * Math.cos(rx * D), bz = Math.sin(rx * D);
  if (Math.abs(az) < 1e-6 && Math.abs(bz) < 1e-6) return 0;
  return r1((Math.atan2(-az, bz) * 180) / Math.PI);
}

function entrarEsboco(id) {
  const o = opPorId(id);
  if (!o) return;
  if (st.medir) alternarMedir(false);
  marcarFerramenta(null);
  mostrarDica(null);
  st.escolha = { tipo: 'esboco', id };
  st.sel = id;
  const passo = Number($('#esb-passo').value) || 1;
  st.esb = { id, ferr: st.ultimaFerrEsboco || 'linha', pontos: [], sel: -1, cursor: null, passo, digitado: '',
    lados: st.esb?.lados || 6, largura: st.esb?.largura || 6, frame: JSON.stringify(frameDe(o)) };
  vista.iniciarEsboco(frameDe(o), { passo });
  marcarFerramenta('esboco');
  $('#barra-esboco').hidden = false;
  document.querySelector('.vistas').hidden = true;
  $('#vazio').hidden = true;
  atualizarBarraEsboco();
  depoisDeMudar();
}

function atualizarBarraEsboco() {
  document.querySelectorAll('#esb-ferr button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.f === st.esb?.ferr)));
}

function escolherFerrEsboco(f) {
  if (!st.esb) return;
  st.esb.ferr = f;
  st.ultimaFerrEsboco = f;
  st.esb.pontos = [];
  st.esb.digitado = '';
  if (f !== 'selecionar') st.esb.sel = -1;
  atualizarBarraEsboco();
  desenharEsboco();
  desenharEditor();
}

const perfisDe = (id) => opPorId(id)?.ref?.perfis || [];

function desenharEsboco() {
  const E = st.esb;
  if (!E || !vista.esb) return;
  const perfis = perfisDe(E.id);
  const pts = [[0, 0]];
  for (const pf of perfis) {
    if (pf.tipo === 'poligono') pts.push(...(pf.pontos || []));
    else {
      pts.push([pf.u, pf.v]);
      if (pf.tipo === 'retangulo') pts.push(...Vista.contorno({ ...pf, raio: 0 }));
      if (pf.tipo === 'regular') pts.push(...Vista.contorno(pf));
      if (pf.tipo === 'oblongo') {
        const g = ((pf.giro || 0) * Math.PI) / 180, L = (pf.comprimento || 0) / 2;
        pts.push([pf.u + L * Math.cos(g), pf.v + L * Math.sin(g)], [pf.u - L * Math.cos(g), pf.v - L * Math.sin(g)]);
      }
    }
  }
  pts.push(...E.pontos);
  vista.esb.pontos = pts;
  vista.esb.ancora = E.pontos.at(-1) || null;
  let prov = null;
  const c = E.cursor;
  if (E.pontos.length) {
    const a = E.pontos[0];
    if (!c || E.ferr === 'linha') prov = c ? [...E.pontos, [c.u, c.v]] : E.pontos;
    else if (E.ferr === 'retangulo') prov = [a, [c.u, a[1]], [c.u, c.v], [a[0], c.v], a];
    else if (E.ferr === 'circulo') {
      prov = Vista.contorno({ tipo: 'circulo', u: a[0], v: a[1], diametro: 2 * Math.hypot(c.u - a[0], c.v - a[1]) });
      prov.push(prov[0]);
    } else if (E.ferr === 'regular') {
      prov = Vista.contorno(perfilRegular(a, [c.u, c.v]));
      prov.push(prov[0]);
    } else if (E.ferr === 'oblongo') {
      prov = Vista.contorno(perfilOblongo(a, [c.u, c.v]));
      prov.push(prov[0]);
    }
  }
  vista.desenharEsboco(perfis, { sel: E.sel, provisorio: prov });
  $('#esb-medida').textContent = medidaEsboco(c);
}

function perfilRegular(c, v) {
  const d = Math.hypot(v[0] - c[0], v[1] - c[1]);
  return { tipo: 'regular', u: c[0], v: c[1], lados: st.esb.lados, diametro: r4(2 * d),
    giro: r4((Math.atan2(v[1] - c[1], v[0] - c[0]) * 180) / Math.PI) };
}

function perfilOblongo(a, b) {
  return { tipo: 'oblongo', u: r4((a[0] + b[0]) / 2), v: r4((a[1] + b[1]) / 2), comprimento: r4(Math.hypot(b[0] - a[0], b[1] - a[1])),
    largura: st.esb.largura, giro: r4((Math.atan2(b[1] - a[1], b[0] - a[0]) * 180) / Math.PI) };
}

function medidaEsboco(p) {
  const E = st.esb;
  if (E.digitado) return `› ${E.digitado}  (${FORMATO_DIGITADO[E.ferr]}, Enter)`;
  if (!p) return DICA_ESBOCO[E.ferr];
  const f = (x) => fmt.format(Math.round(x * 100) / 100);
  if (E.pontos.length) {
    const a = E.pontos.at(-1), b = E.pontos[0];
    if (E.ferr === 'linha') {
      const du = p.u - a[0], dv = p.v - a[1];
      return `${f(Math.hypot(du, dv))} mm · ${f((Math.atan2(dv, du) * 180) / Math.PI)}°`;
    }
    if (E.ferr === 'retangulo') return `${f(Math.abs(p.u - b[0]))} × ${f(Math.abs(p.v - b[1]))} mm`;
    if (E.ferr === 'circulo' || E.ferr === 'regular') return `⌀ ${f(2 * Math.hypot(p.u - b[0], p.v - b[1]))} mm`;
    if (E.ferr === 'oblongo') return `${f(Math.hypot(p.u - b[0], p.v - b[1]))} mm entre centros`;
  }
  return `u ${f(p.u)} · v ${f(p.v)}`;
}

function aoMoverEsboco(p) {
  if (!st.esb) return;
  st.esb.cursor = p;
  desenharEsboco();
}

const mesmoPonto = (a, b) => Math.abs(a[0] - b[0]) < 1e-6 && Math.abs(a[1] - b[1]) < 1e-6;
const r4 = (x) => Math.round(x * 1e4) / 1e4;

function aoClicarEsboco(p) {
  const E = st.esb;
  if (!E) return;
  const uv = [p.u, p.v];
  if (E.ferr === 'linha') {
    if (E.pontos.length >= 3 && mesmoPonto(uv, E.pontos[0])) { fecharPoligono(); return; }
    if (E.pontos.length && mesmoPonto(uv, E.pontos.at(-1))) return;
    E.pontos.push(uv);
  } else if (E.ferr === 'regular' || E.ferr === 'oblongo') {
    if (!E.pontos.length) { E.pontos = [uv]; desenharEsboco(); return; }
    const a = E.pontos[0];
    E.pontos = [];
    if (Math.hypot(uv[0] - a[0], uv[1] - a[1]) > 1e-6) {
      adicionarPerfil(E.ferr === 'regular' ? perfilRegular(a, uv) : perfilOblongo(a, uv));
      return;
    }
  } else if (E.ferr === 'retangulo' || E.ferr === 'circulo') {
    if (!E.pontos.length) { E.pontos = [uv]; desenharEsboco(); return; }
    const a = E.pontos[0];
    E.pontos = [];
    if (E.ferr === 'retangulo') {
      const w = Math.abs(uv[0] - a[0]), h = Math.abs(uv[1] - a[1]);
      if (w > 1e-6 && h > 1e-6) {
        adicionarPerfil({ tipo: 'retangulo', u: r4((a[0] + uv[0]) / 2), v: r4((a[1] + uv[1]) / 2), largura: r4(w), altura: r4(h), raio: 0 });
        return;
      }
    } else {
      const r = Math.hypot(uv[0] - a[0], uv[1] - a[1]);
      if (r > 1e-6) { adicionarPerfil({ tipo: 'circulo', u: a[0], v: a[1], diametro: r4(2 * r) }); return; }
    }
  } else {
    E.sel = acharPerfil(uv);
    desenharEditor();
  }
  desenharEsboco();
}

// medida digitada: "25" (comprimento ou diâmetro), "25@30" (comprimento e ângulo), "40x20" (largura x altura)
function aplicarDigitado() {
  const E = st.esb;
  const txt = E.digitado.replace(/,/g, '.').replace(/[×*]/g, 'x');
  E.digitado = '';
  const partes = txt.split(/[x@]/).filter((q) => q !== '');
  const nums = partes.map(Number);
  if (!nums.length || nums.some((n) => !Number.isFinite(n))) { desenharEsboco(); return; }
  const c = E.cursor ? [E.cursor.u, E.cursor.v] : null;
  const dirDe = (a) => {
    const d = c ? [c[0] - a[0], c[1] - a[1]] : [1, 0];
    const L = Math.hypot(d[0], d[1]);
    return L > 1e-9 ? [d[0] / L, d[1] / L] : [1, 0];
  };
  const a = E.pontos[0] || null;
  const ultimo = E.pontos.at(-1) || null;
  const [n1, n2] = nums;
  if (E.ferr === 'linha') {
    if (!ultimo) { aoClicarEsboco({ u: r4(n1), v: r4(n2 ?? 0) }); return; }           // 1º ponto: "u x v"
    let dir = dirDe(ultimo);
    if (txt.includes('@') && n2 !== undefined) dir = [Math.cos((n2 * Math.PI) / 180), Math.sin((n2 * Math.PI) / 180)];
    if (n1 <= 0) { desenharEsboco(); return; }
    aoClicarEsboco({ u: r4(ultimo[0] + dir[0] * n1), v: r4(ultimo[1] + dir[1] * n1) });
    return;
  }
  if (n1 <= 0 || (n2 !== undefined && n2 <= 0 && E.ferr !== 'linha')) { desenharEsboco(); return; }
  if (E.ferr === 'retangulo') {
    const w = n1, h = n2 ?? n1;
    if (a) {
      const sx = c && c[0] < a[0] ? -1 : 1, sy = c && c[1] < a[1] ? -1 : 1;
      aoClicarEsboco({ u: r4(a[0] + sx * w), v: r4(a[1] + sy * h) });
    } else adicionarPerfil({ tipo: 'retangulo', u: 0, v: 0, largura: r4(w), altura: r4(h), raio: 0 });
    return;
  }
  const centro = a || [0, 0];
  E.pontos = [];
  if (E.ferr === 'circulo') adicionarPerfil({ tipo: 'circulo', u: centro[0], v: centro[1], diametro: r4(n1) });
  else if (E.ferr === 'regular') {
    const g = c && a ? (Math.atan2(c[1] - a[1], c[0] - a[0]) * 180) / Math.PI : 90;
    adicionarPerfil({ tipo: 'regular', u: centro[0], v: centro[1], lados: E.lados, diametro: r4(n1), giro: r4(g) });
  } else if (E.ferr === 'oblongo') {
    if (n2 !== undefined) E.largura = r4(n2);
    const dir = a ? dirDe(a) : [1, 0];
    const meio = a ? [a[0] + (dir[0] * n1) / 2, a[1] + (dir[1] * n1) / 2] : [0, 0];
    adicionarPerfil({ tipo: 'oblongo', u: r4(meio[0]), v: r4(meio[1]), comprimento: r4(n1), largura: E.largura,
      giro: r4((Math.atan2(dir[1], dir[0]) * 180) / Math.PI) });
  }
}

function fecharPoligono() {
  const E = st.esb;
  if (E.pontos.length < 3) return;
  const pontos = E.pontos.map(([u, v]) => [u, v]);
  E.pontos = [];
  adicionarPerfil({ tipo: 'poligono', pontos, raio: 0 });
}

function adicionarPerfil(pf) {
  const id = st.esb.id;
  alterar((d) => {
    const o = d.operacoes.find((x) => x.id === id);
    o.ref ||= {};
    (o.ref.perfis ||= []).push(pf);
  });
}

function apagarPerfil(i) {
  const id = st.esb?.id ?? st.sel;
  alterar((d) => { d.operacoes.find((x) => x.id === id).ref.perfis.splice(i, 1); });
  if (st.esb) st.esb.sel = -1;
}

function acharPerfil([u, v]) {
  let melhor = -1, menor = Infinity;
  perfisDe(st.esb.id).forEach((pf, i) => {
    const pts = Vista.contorno(pf);
    let dentro = false, area = 0;
    for (let a = 0, b = pts.length - 1; a < pts.length; b = a++) {
      const [ua, va] = pts[a], [ub, vb] = pts[b];
      if ((va > v) !== (vb > v) && u < ((ub - ua) * (v - va)) / (vb - va) + ua) dentro = !dentro;
      area += ub * va - ua * vb;
    }
    if (dentro && Math.abs(area) < menor) { menor = Math.abs(area); melhor = i; }
  });
  return melhor;
}

function secaoPerfis(o) {
  const perfis = o.ref?.perfis || [];
  const ativo = st.escolha?.tipo === 'esboco' && st.escolha.id === o.id;
  const n = perfis.length;
  const cab = el('div', { class: 'linha' },
    el('span', { class: 'rotulo' }, n ? `${n} ${n === 1 ? 'perfil' : 'perfis'}` : 'Nenhum perfil'),
    el('button', { type: 'button', class: 'escolher', 'aria-pressed': String(ativo),
      onclick: () => (ativo ? sairEscolha() : entrarEsboco(o.id)) }, ativo ? 'Concluir' : 'Desenhar na vista'));
  const corpo = n ? el('div', { class: 'perfis' }, perfis.map((pf, i) => cartaoPerfil(o.id, pf, i)))
    : el('p', { class: 'vazio-perfis' }, 'Desenhe com linha, retângulo ou círculo. As medidas aparecem aqui para o ajuste fino.');
  return el('section', { class: 'grupo' }, cab, corpo);
}

function cartaoPerfil(id, pf, i) {
  const fmtN = (x) => String(Math.round(Number(x || 0) * 1000) / 1000);
  const mudar = (f) => alterar((d) => f(d.operacoes.find((x) => x.id === id).ref.perfis[i]), `${id}:perfil${i}`);
  const campo = (rot, valor, definir, min) => {
    const inp = el('input', { type: 'number', step: 'any', value: fmtN(valor), 'aria-label': `${rot}, perfil ${i + 1}` });
    inp.addEventListener('change', () => {
      const x = Number(String(inp.value).replace(',', '.'));
      if (!Number.isFinite(x) || (min !== undefined && x < min)) { inp.value = fmtN(valor); return; }
      mudar((p) => definir(p, x));
    });
    return el('label', { class: 'campo' }, el('span', {}, rot), inp);
  };
  const campos = [];
  if (pf.tipo !== 'poligono') {
    campos.push(campo('U', pf.u, (p, x) => { p.u = x; }), campo('V', pf.v, (p, x) => { p.v = x; }));
  }
  if (pf.tipo === 'retangulo') {
    campos.push(campo('Larg.', pf.largura, (p, x) => { p.largura = x; }, 0.001), campo('Alt.', pf.altura, (p, x) => { p.altura = x; }, 0.001));
  }
  if (pf.tipo === 'circulo' || pf.tipo === 'regular') campos.push(campo('⌀', pf.diametro, (p, x) => { p.diametro = x; }, 0.001));
  if (pf.tipo === 'regular') {
    campos.push(campo('Lados', pf.lados, (p, x) => { p.lados = Math.max(3, Math.min(64, Math.round(x))); st.esb && (st.esb.lados = p.lados); }, 3),
      campo('Giro', pf.giro || 0, (p, x) => { p.giro = x; }));
  }
  if (pf.tipo === 'oblongo') {
    campos.push(campo('Compr.', pf.comprimento, (p, x) => { p.comprimento = x; }, 0),
      campo('Larg.', pf.largura, (p, x) => { p.largura = x; st.esb && (st.esb.largura = x); }, 0.001),
      campo('Giro', pf.giro || 0, (p, x) => { p.giro = x; }));
  }
  if (pf.tipo === 'retangulo' || pf.tipo === 'poligono') campos.push(campo('Raio', pf.raio || 0, (p, x) => { p.raio = x; }, 0));
  const selecionado = st.esb?.id === id && st.esb.sel === i;
  const filhos = [
    el('div', { class: 'perfil-cab' },
      el('span', { html: icone(ICONE_PERFIL[pf.tipo] || 'linha', 16), style: 'display:flex;flex:none' }),
      el('span', {}, `${NOMES_PERFIL[pf.tipo] || pf.tipo} ${i + 1}`),
      el('button', { type: 'button', class: 'op-acao', html: icone('lixo', 15), 'aria-label': `Apagar perfil ${i + 1}`,
        title: 'Apagar perfil', onclick: () => apagarPerfil(i) })),
    el('div', { class: 'campos' }, campos),
  ];
  if (pf.tipo === 'poligono') {
    const pts = pf.pontos || [];
    filhos.push(el('details', {}, el('summary', {}, `${pts.length} pontos`),
      el('div', { class: 'campos' }, pts.flatMap((q, k) => [
        campo(`u${k + 1}`, q[0], (p, x) => { p.pontos[k][0] = x; }),
        campo(`v${k + 1}`, q[1], (p, x) => { p.pontos[k][1] = x; })]))));
  }
  return el('div', { class: 'perfil', 'aria-current': String(selecionado),
    onclick: (ev) => { if (st.esb?.id === id && !ev.target.closest('input,button,summary')) { st.esb.sel = i; desenharEsboco(); desenharEditor(); } } }, filhos);
}

function montarBarraEsboco() {
  $('#esb-ferr').replaceChildren(...FERR_ESBOCO.map((f) => el('button', {
    type: 'button', 'data-f': f.id, title: `${f.nome} (${f.tecla})`, onclick: () => escolherFerrEsboco(f.id),
    html: `${icone(f.id, 15)}<span>${f.nome}</span>`,
  })));
  $('#esb-passo').addEventListener('change', (e) => {
    if (!st.esb) return;
    st.esb.passo = Number(e.target.value);
    vista.definirPassoEsboco(st.esb.passo);
  });
  $('#esb-concluir').addEventListener('click', () => sairEscolha());
}

// ---------------------------------------------------------------- histórico
function desenharHistorico() {
  const ol = $('#historico');
  const ops = st.doc.operacoes;
  if (!ops.length) {
    ol.replaceChildren(el('li', { class: 'vazio-hist' }, 'Nenhuma operação ainda.'));
    return;
  }
  const erros = st.res?.erros || {};
  ol.replaceChildren(...ops.map((o) => el('li', {
    class: `op${o.ativo === false ? ' inativa' : ''}`, 'aria-current': String(o.id === st.sel),
    draggable: 'true', 'data-id': o.id, title: 'Arraste para mudar a ordem',
    ondragstart: (ev) => { st.arrastando = o.id; ev.dataTransfer.effectAllowed = 'move'; ev.dataTransfer.setData('text/plain', o.id); ev.currentTarget.classList.add('arrastando'); },
    ondragend: () => { st.arrastando = null; ol.querySelectorAll('.op').forEach((li) => li.classList.remove('arrastando', 'antes', 'depois')); },
    ondragover: (ev) => {
      if (!st.arrastando || st.arrastando === o.id) return;
      ev.preventDefault();
      const r = ev.currentTarget.getBoundingClientRect(), depois = ev.clientY > r.top + r.height / 2;
      ev.currentTarget.classList.toggle('depois', depois);
      ev.currentTarget.classList.toggle('antes', !depois);
    },
    ondragleave: (ev) => ev.currentTarget.classList.remove('antes', 'depois'),
    ondrop: (ev) => {
      ev.preventDefault();
      const depois = ev.currentTarget.classList.contains('depois');
      if (st.arrastando && st.arrastando !== o.id) moverOp(st.arrastando, o.id, depois);
    },
  },
  el('button', { type: 'button', class: 'op-abrir', onclick: () => { sairEscolha(false); st.sel = o.id; depoisDeMudar(); } },
    el('span', { html: icone(tipoOp(o.tipo)?.icone || 'caixa', 16), style: 'display:flex;flex:none' }),
    el('span', {}, nomeOp(o)),
    erros[o.id] ? el('span', { class: 'erro-ponto', title: erros[o.id], 'aria-label': 'com erro' }) : null),
  el('button', {
    type: 'button', class: 'op-acao', html: icone(o.ativo === false ? 'olho_fechado' : 'olho', 16),
    'aria-label': o.ativo === false ? 'Ativar' : 'Desativar', title: o.ativo === false ? 'Ativar' : 'Desativar',
    onclick: () => alterar((d) => { const x = d.operacoes.find((y) => y.id === o.id); x.ativo = x.ativo === false; }),
  }),
  el('button', {
    type: 'button', class: 'op-acao', html: icone('lixo', 16), 'aria-label': 'Apagar operação', title: 'Apagar (Delete)',
    onclick: () => apagarOp(o.id),
  }))));
}

function moverOp(id, alvo, depois) {
  if (st.escolha) sairEscolha(false);
  alterar((d) => {
    const [op] = d.operacoes.splice(d.operacoes.findIndex((o) => o.id === id), 1);
    const j = d.operacoes.findIndex((o) => o.id === alvo) + (depois ? 1 : 0);
    d.operacoes.splice(j, 0, op);
  });
}

function duplicarOp(id) {
  const o = opPorId(id);
  if (!o) return;
  if (st.escolha) sairEscolha(false);
  const copia = { ...JSON.parse(JSON.stringify(o)), id: novoId(), nome: `${nomeOp(o)} (cópia)` };
  alterar((d) => { d.operacoes.splice(d.operacoes.findIndex((x) => x.id === id) + 1, 0, copia); });
  st.sel = copia.id;
  depoisDeMudar();
}

function apagarOp(id) {
  if (st.escolha && st.escolha.id === id) sairEscolha(false);
  alterar((d) => { d.operacoes = d.operacoes.filter((o) => o.id !== id); });
}

// ---------------------------------------------------------------- editor da operação
function desenharEditor(forcar = false) {
  const ed = $('#editor');
  const o = opSel();
  if (!o) { ed.replaceChildren(); st.editorAssinatura = ''; return; }
  const sch = st.res?.esquemas?.[o.id] || tipoOp(o.tipo)?.params || [];
  const erro = st.res?.erros?.[o.id] || '';
  const assinatura = JSON.stringify([o.id, sch.map((p) => [p.id, p.opcoes]), erro, o.ref, o.params.selecao, st.escolha?.id, st.esb?.sel]);
  if (!forcar && assinatura === st.editorAssinatura) return;
  st.editorAssinatura = assinatura;
  const t = tipoOp(o.tipo);

  const nome = el('input', { type: 'text', value: nomeOp(o), 'aria-label': 'Nome da operação', spellcheck: 'false' });
  nome.addEventListener('input', () => alterar((d) => { d.operacoes.find((x) => x.id === o.id).nome = nome.value; }, `${o.id}:nome`));
  const nos = [el('div', { class: 'editor-cabeca' }, nome, el('p', {}, t?.descricao || ''))];
  if (erro) nos.push(el('div', { class: 'editor-erro', role: 'alert' }, erro));

  if (t?.precisa === 'arestas' || t?.precisa === 'faces') {
    const lista = o.ref?.[t.precisa] || [];
    const usa = t.precisa === 'faces' || o.params.selecao === 'Escolhidas';
    if (usa) {
      const n = lista.length;
      const rot = t.precisa === 'arestas' ? `${n} ${n === 1 ? 'aresta escolhida' : 'arestas escolhidas'}`
        : `${n} ${n === 1 ? 'face aberta' : 'faces abertas'}`;
      const ativo = st.escolha?.id === o.id;
      nos.push(el('section', { class: 'grupo' }, el('div', { class: 'linha' }, el('span', { class: 'rotulo' }, rot),
        el('button', { type: 'button', class: 'escolher', 'aria-pressed': String(ativo),
          onclick: () => (ativo ? sairEscolha() : entrarEscolha(o.id, t.precisa)) }, ativo ? 'Concluir' : 'Escolher na vista'))));
    }
  }

  if (t?.precisa === 'plano') nos.push(secaoPerfis(o));

  const grupos = new Map();
  for (const p of sch) {
    if (!grupos.has(p.grupo)) grupos.set(p.grupo, []);
    grupos.get(p.grupo).push(p);
  }
  for (const [g, ps] of grupos) {
    const fechado = g === 'Posição';
    nos.push(el('details', { class: 'grupo', open: !fechado },
      el('summary', {}, el('h2', {}, g), el('span', { class: 'seta', html: icone('seta', 12) })),
      ps.map((p) => controle(p, o.params[p.id] ?? p.padrao, (v) => definirParam(o.id, p.id, v)))));
  }
  ed.replaceChildren(...nos);
}

function definirParam(id, chave, v) {
  alterar((d) => { d.operacoes.find((x) => x.id === id).params[chave] = v; }, `${id}:${chave}`);
}

function controle(p, valor, definir) {
  const id = `p-${p.id}-${Math.random().toString(36).slice(2, 7)}`;
  const ajuda = p.ajuda ? el('p', { class: 'ajuda' }, p.ajuda) : null;
  if (p.tipo === 'numero') {
    const num = el('input', { type: 'number', min: p.min, max: p.max, step: p.passo, value: valor, 'aria-label': `${p.rotulo} (${p.unidade})`, id });
    const largo = p.max - p.min > 600;          // posições: só o campo numérico
    const faixa = largo ? null : el('input', { type: 'range', min: p.min, max: p.max, step: p.passo, value: valor, 'aria-label': p.rotulo });
    faixa?.addEventListener('input', () => { num.value = faixa.value; definir(Number(faixa.value)); });
    num.addEventListener('change', () => {
      let v = Number(num.value);
      if (Number.isNaN(v)) v = p.padrao;
      if (p.min !== null) v = Math.max(p.min, v);
      if (p.max !== null) v = Math.min(p.max, v);
      num.value = v; if (faixa) faixa.value = v; definir(v);
    });
    return el('div', { class: 'param' },
      el('div', { class: 'cab' }, el('label', { for: id }, p.rotulo), el('span', { class: 'valor' }, num, p.unidade)), faixa, ajuda);
  }
  if (p.tipo === 'booleano') {
    const b = el('button', { type: 'button', class: 'interruptor', role: 'switch', id, 'aria-checked': String(!!valor) });
    b.addEventListener('click', () => { const v = b.getAttribute('aria-checked') !== 'true'; b.setAttribute('aria-checked', String(v)); definir(v); });
    return el('div', { class: 'param' }, el('div', { class: 'linha' }, el('label', { for: id }, p.rotulo), b), ajuda);
  }
  if (p.tipo === 'texto') {
    const i = el('input', { type: 'text', class: 'campo-texto', id, value: valor });
    i.addEventListener('input', () => definir(i.value));
    return el('div', { class: 'param' }, el('div', { class: 'linha' }, el('label', { for: id }, p.rotulo), i), ajuda);
  }
  const curtas = p.opcoes.length <= 4 && p.opcoes.every((o) => o.length <= 12);
  if (curtas) {
    const mono = p.opcoes.every((o) => o.length <= 6);
    const g = el('div', { class: `segmentado${mono ? ' mono' : ''}`, role: 'group', 'aria-labelledby': `${id}-r` });
    const marcar = (v) => g.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.v === v)));
    for (const o of p.opcoes) g.append(el('button', { type: 'button', 'data-v': o, onclick: () => { marcar(o); definir(o); } }, o));
    marcar(valor);
    const rot = el('span', { class: 'rotulo', id: `${id}-r` }, p.rotulo);
    if (p.opcoes.join('').length > 18) {          // não cabe ao lado do rótulo: linha própria
      g.classList.add('largo');
      return el('div', { class: 'param' }, rot, g, ajuda);
    }
    return el('div', { class: 'param' }, el('div', { class: 'linha' }, rot, g), ajuda);
  }
  const rotulos = p.id === 'alvo'
    ? Object.fromEntries(st.doc.operacoes.map((o) => [o.id, nomeOp(o)]))
    : p.id === 'peca' ? Object.fromEntries(st.est.pecas.map((x) => [x.id, x.nome])) : {};
  const sel = el('select', { id }, p.opcoes.map((o) => el('option', { value: o }, rotulos[o] || o)));
  sel.value = valor;
  sel.addEventListener('change', () => definir(sel.value));
  return el('div', { class: 'param' }, el('div', { class: 'linha' }, el('label', { for: id }, p.rotulo), sel), ajuda);
}

// ---------------------------------------------------------------- exportar
function montarExportar() {
  const botao = $('#abrir-exportar'), menu = $('#menu-exportar');
  let grupo = null;
  menu.replaceChildren(...st.est.formatos.flatMap((f) => {
    const item = el('button', { type: 'button', role: 'menuitem', onclick: () => baixar(f.id) },
      el('span', { class: 'ext' }, f.nome), el('span', { class: 'desc' }, f.descricao));
    const novo = grupo !== null && f.grupo !== grupo;
    grupo = f.grupo;
    return novo ? [el('div', { class: 'menu-grupo', role: 'presentation' }, f.grupo), item] : [item];
  }));
  const fechar = () => { menu.hidden = true; botao.setAttribute('aria-expanded', 'false'); };
  botao.addEventListener('click', (ev) => {
    ev.stopPropagation();
    menu.hidden = !menu.hidden;
    botao.setAttribute('aria-expanded', String(!menu.hidden));
    if (!menu.hidden) menu.querySelector('button')?.focus();
  });
  document.addEventListener('click', (ev) => { if (!menu.contains(ev.target)) fechar(); });
  menu.addEventListener('keydown', (ev) => { if (ev.key === 'Escape') { fechar(); botao.focus(); } });
  st.fecharExportar = fechar;
}

async function baixar(formato) {
  st.fecharExportar();
  $('#carregando').hidden = false;
  try {
    const r = await api('/api/modelo/exportar', { modelo: st.doc, formato });
    const nome = (r.headers.get('content-disposition') || '').match(/filename="?([^";]+)/)?.[1] || `modelo.${formato}`;
    const url = URL.createObjectURL(await r.blob());
    el('a', { href: url, download: nome }).click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  } catch (e) {
    cartaoIA('Não consegui exportar', e.message, true);
  } finally {
    $('#carregando').hidden = true;
  }
}

// ---------------------------------------------------------------- biblioteca (Ctrl K)
let paletaItens = [], paletaSel = 0;

function abrirPaleta() {
  $('#paleta').hidden = false;
  $('#paleta-busca').value = '';
  atualizarEstado().then(filtrarPaleta);
  filtrarPaleta();
  $('#paleta-busca').focus();
}
const fecharPaleta = () => { $('#paleta').hidden = true; $('#paleta-busca').blur(); };   // sem isso o foco preso no campo bloqueia os atalhos

function inserirPeca(p) {
  const op = { id: novoId(), tipo: 'peca', nome: p.nome, params: { peca: p.id }, ref: {}, ativo: true };
  alterar((d) => d.operacoes.push(op));
  st.sel = op.id;
  depoisDeMudar({ reenquadrar: st.doc.operacoes.length === 1 });
}

function filtrarPaleta() {
  const q = $('#paleta-busca').value.trim().toLowerCase();
  const casa = (...t) => !q || t.join(' ').toLowerCase().includes(q);
  paletaItens = [
    ...(casa('novo modelo vazio') ? [{ secao: 'Ações', n: 'Novo modelo vazio', acao: () => novoModelo() }] : []),
    ...(casa('importar arquivo step cad') ? [{ secao: 'Ações', n: 'Importar arquivo STEP…', d: 'Peça de outro CAD, para modificar aqui (ou arraste o arquivo para a vista)', acao: () => $('#arquivo-step').click() }] : []),
    ...(casa('anexar documento pdf imagem word ia replicar') ? [{ secao: 'Ações', n: 'Anexar documento para a IA…', d: 'PDF, imagem ou Word com a peça a replicar (ou arraste para a vista)', acao: () => $('#arquivo-anexo').click() }] : []),
    ...(casa('atalhos teclado ajuda') ? [{ secao: 'Ações', n: 'Atalhos do teclado', d: 'Tecla ?', acao: abrirAjuda }] : []),
    ...st.est.modelos.filter((m) => m.id !== st.mid && casa(m.nome)).map((m) => ({
      secao: 'Meus modelos', n: m.nome, d: `${m.operacoes} ${m.operacoes === 1 ? 'operação' : 'operações'} · ${quando(m.alterado)}`,
      mini: m.miniatura ? `/api/modelos/${encodeURIComponent(m.id)}/miniatura?v=${m.miniatura}` : null, acao: () => abrirModelo(m.id),
    })),
    ...st.est.pecas.filter((p) => casa(p.nome, p.descricao, p.projeto)).map((p) => ({
      secao: 'Inserir peça da biblioteca', n: p.nome, d: p.descricao, acao: () => inserirPeca(p),
    })),
    ...(casa('duplicar este modelo copia') ? [{ secao: 'Este modelo', n: 'Duplicar este modelo', d: 'Abre uma cópia para experimentar sem mexer no original', acao: duplicarModelo }] : []),
    ...(casa('apagar este modelo') ? [{ secao: 'Este modelo', n: 'Apagar este modelo', d: 'Vai para a lixeira (modelos/.lixeira)', acao: apagarModelo }] : []),
  ];
  paletaSel = 0;
  desenharPaleta();
}

function quando(t) {
  const s = Date.now() / 1000 - t;
  if (s < 60) return 'agora';
  if (s < 3600) return `há ${Math.round(s / 60)} min`;
  if (s < 86400) return `há ${Math.round(s / 3600)} h`;
  return new Date(t * 1000).toLocaleDateString('pt-BR');
}

async function duplicarModelo() {
  await salvarAgora();
  const r = await json(`/api/modelos/${st.mid}/duplicar`, {});
  await atualizarEstado();
  await abrirModelo(r.id);
}

async function apagarModelo() {
  if (!window.confirm(`Apagar "${st.doc.nome}"? O arquivo vai para modelos/.lixeira.`)) return;
  clearTimeout(st.tSalvar);
  st.salvarPendente = false;            // senão o salvamento pendente recriaria o arquivo
  await api(`/api/modelos/${st.mid}`, undefined, 'DELETE');
  await atualizarEstado();
  const outro = st.est.modelos[0];
  if (outro) await abrirModelo(outro.id); else await novoModelo();
}

function desenharPaleta() {
  const nos = [];
  let secao = null;
  paletaItens.forEach((it, i) => {
    if (it.secao !== secao) { secao = it.secao; nos.push(el('li', { class: 'secao', role: 'presentation' }, secao)); }
    nos.push(el('li', { role: 'presentation' }, el('button', {
      type: 'button', role: 'option', 'aria-selected': String(i === paletaSel), 'data-i': i, class: it.mini ? 'com-mini' : null,
      onclick: () => { fecharPaleta(); it.acao(); },
      onmousemove: () => { if (paletaSel !== i) { paletaSel = i; marcarPaleta(false); } },
    }, it.mini ? el('img', { class: 'mini', src: it.mini, alt: '', loading: 'lazy' }) : null,
    el('span', { class: 'n' }, it.n), it.d ? el('span', { class: 'd' }, it.d) : null)));
  });
  $('#paleta-lista').replaceChildren(...nos);
  marcarPaleta();
}

function marcarPaleta(rolar = true) {
  $('#paleta-lista').querySelectorAll('button[role="option"]').forEach((b) => b.setAttribute('aria-selected', String(Number(b.dataset.i) === paletaSel)));
  if (rolar) $('#paleta-lista').querySelector('[aria-selected="true"]')?.scrollIntoView({ block: 'nearest' });
}

function montarPaleta() {
  $('#abrir-biblioteca').addEventListener('click', abrirPaleta);
  $('#paleta').addEventListener('click', (ev) => { if (ev.target.id === 'paleta') fecharPaleta(); });
  $('#paleta-busca').addEventListener('input', filtrarPaleta);
  $('#paleta-busca').addEventListener('keydown', (ev) => {
    if (ev.key === 'ArrowDown') { paletaSel = Math.min(paletaItens.length - 1, paletaSel + 1); marcarPaleta(); ev.preventDefault(); }
    else if (ev.key === 'ArrowUp') { paletaSel = Math.max(0, paletaSel - 1); marcarPaleta(); ev.preventDefault(); }
    else if (ev.key === 'Enter') { const it = paletaItens[paletaSel]; if (it) { fecharPaleta(); it.acao(); } }
    else if (ev.key === 'Escape') fecharPaleta();
  });
}

// ---------------------------------------------------------------- IA
function montarProvedores() {
  const caixa = $('#ia-provedores');
  const disp = st.est.provedores.filter((p) => p.disponivel);
  if (!disp.find((p) => p.id === st.provedor) && disp.length) st.provedor = disp[0].id;
  caixa.replaceChildren(...st.est.provedores.map((p) => el('button', {
    type: 'button', 'aria-pressed': String(p.id === st.provedor), disabled: !p.disponivel,
    title: p.disponivel ? p.nome : `${p.nome}: comando não encontrado`,
    onclick: () => { st.provedor = p.id; montarProvedores(); },
  }, p.id === 'claude' ? 'Claude' : 'agy')));
  if (!disp.length) {
    $('#ia-texto').disabled = true; $('#ia-enviar').disabled = true;
    $('#ia-texto').placeholder = 'Nenhum CLI de IA encontrado (claude ou agy)';
  }
}

function cartaoIA(titulo, texto, mono = false, trabalhando = false) {
  const c = $('#ia-cartao');
  c.hidden = false;
  const corpo = el('div', { class: 'corpo' },
    el('span', { class: 'titulo' }, trabalhando ? el('span', { class: 'pulso', 'aria-hidden': 'true' }) : null, titulo),
    texto ? (mono ? el('pre', {}, texto) : el('span', {}, texto)) : null);
  const fechar = trabalhando ? null : el('button', { type: 'button', class: 'fechar', 'aria-label': 'Fechar', onclick: () => { c.hidden = true; } },
    el('span', { 'aria-hidden': 'true' }, '×'));
  c.replaceChildren(corpo, ...(fechar ? [fechar] : []));
}

async function enviarIA(ev) {
  ev.preventDefault();
  const texto = $('#ia-texto').value.trim();
  if (!texto || st.ocupadoIA) { $('#ia-texto').focus(); return; }
  if (st.anexos.some((a) => !a.nome)) { cartaoIA('Espere o envio do documento', 'O anexo ainda está sendo enviado.', true); return; }
  const anexos = st.anexos.map((a) => a.nome);
  const lendo = anexos.length || /(^|\s|["'])(~\/|\/|file:\/\/)\S*\.\w{2,4}\b/.test(texto);
  st.ocupadoIA = true;
  $('#ia-enviar').disabled = true;
  const nome = st.provedor === 'claude' ? 'Claude' : 'agy';
  const t0 = Date.now();
  const tick = () => cartaoIA(`${nome} está ${lendo ? 'lendo o documento e modelando' : 'trabalhando'}… ${Math.round((Date.now() - t0) / 1000)} s`,
    'O MyWorkBench recalcula o modelo que a IA devolver e manda os erros de volta para correção.', false, true);
  tick();
  const relogio = setInterval(tick, 1000);
  try {
    const r = await json('/api/ia/modelo', { pedido: texto, provedor: st.provedor, modelo: st.doc, anexos });
    clearInterval(relogio);
    if (r.ok) {
      const n = r.tentativas.length;
      alterar((d) => {
        if (!d.operacoes.length || d.nome === 'Modelo sem nome') d.nome = r.modelo.nome || d.nome;
        d.operacoes = r.modelo.operacoes;
      });
      st.sel = st.doc.operacoes.at(-1)?.id || null;
      st.editorAssinatura = '';
      const ref = r.anexos?.length ? ` Referência: ${r.anexos.join(', ')}.` : '';
      cartaoIA('Pronto', `${r.explicacao}${n > 1 ? ` (${n} tentativas)` : ''}${ref} Ctrl Z desfaz.`);
      $('#ia-texto').value = '';
      st.anexos = [];
      desenharAnexos();
      depoisDeMudar({ reenquadrar: true });
    } else {
      cartaoIA('Não deu certo', r.erro, true);
    }
  } catch (e) {
    clearInterval(relogio);
    cartaoIA('Não deu certo', e.message, true);
  } finally {
    st.ocupadoIA = false;
    $('#ia-enviar').disabled = false;
  }
}

// ---------------------------------------------------------------- inspeção: medir, corte, raio-X
function descreverAlvo(a) {
  const f = (x) => fmt.format(Math.round(x * 100) / 100);
  const i = a.info || {};
  if (a.tipo === 'vertice') return 'vértice';
  if (a.tipo === 'aresta') {
    if (i.t === 'círculo' && i.r) return `círculo ⌀ ${f(2 * i.r)} mm (centro)`;
    return `${i.t || 'aresta'} · ${f(i.c || 0)} mm`;
  }
  if (i.t === 'cilindro' && i.r) return `cilindro ⌀ ${f(2 * i.r)} mm · ${f(i.a)} mm²`;
  if (i.t === 'esfera' && i.r) return `esfera ⌀ ${f(2 * i.r)} mm`;
  return `face ${i.t === 'plano' ? 'plana' : i.t || ''} · ${f(i.a || 0)} mm²`;
}

function alternarMedir(forcar) {
  const ligar = forcar ?? !st.medir;
  if (ligar && st.escolha) sairEscolha(true);
  st.medir = ligar ? { alvos: [] } : null;
  vista.definirModo(ligar ? 'medir' : null);
  vista.desenharMedida(null);
  mostrarDica(ligar ? '<b>Medir</b>: clique em vértices, arestas ou faces · círculo mede pelo centro · <kbd>Esc</kbd> sai' : null);
  $('#bt-medir').setAttribute('aria-pressed', String(ligar));
}

function aoMedir(a) {
  const M = st.medir;
  if (!M) return;
  if (M.alvos.length >= 2) M.alvos = [];
  M.alvos.push(a);
  vista.desenharMedida(M.alvos.map((x) => x.ponto));
  const f = (x) => fmt.format(Math.round(x * 100) / 100);
  if (M.alvos.length === 1) {
    mostrarDica(`<span class="med">${descreverAlvo(a)}</span> <span class="sub">· clique o 2º ponto</span>`);
    return;
  }
  const [p, q] = M.alvos;
  const d = [q.ponto[0] - p.ponto[0], q.ponto[1] - p.ponto[1], q.ponto[2] - p.ponto[2]];
  let principal = `${f(Math.hypot(...d))} mm`;
  // duas faces planas paralelas: a distância que interessa é entre os planos
  if (p.tipo === 'face' && q.tipo === 'face' && p.info?.t === 'plano' && q.info?.t === 'plano' && p.normal && q.normal) {
    const dot = p.normal[0] * q.normal[0] + p.normal[1] * q.normal[1] + p.normal[2] * q.normal[2];
    if (Math.abs(dot) > 0.9999) principal = `${f(Math.abs(d[0] * p.normal[0] + d[1] * p.normal[1] + d[2] * p.normal[2]))} mm entre as faces`;
  }
  mostrarDica(`<span class="med">${principal}</span> <span class="sub">· ΔX ${f(Math.abs(d[0]))} · ΔY ${f(Math.abs(d[1]))} · ΔZ ${f(Math.abs(d[2]))}</span>`);
}

function alternarCorte(forcar) {
  const ligar = forcar ?? !st.corte;
  st.corte = ligar ? (st.corte || st.ultimoCorte || { eixo: 'Y', t: 0.5, inverter: false }) : null;
  if (!ligar) vista.definirCorte(null);
  $('#painel-corte').hidden = !ligar;
  $('#bt-corte').setAttribute('aria-pressed', String(ligar));
  if (ligar) aplicarCorte();
}

function aplicarCorte() {
  const c = st.corte;
  if (!c) return;
  st.ultimoCorte = c;
  const b = vista.caixa;
  const k = c.eixo.toLowerCase();
  const lo = b ? b.min[k] : -50, hi = b ? b.max[k] : 50;
  const pos = lo + (hi - lo) * c.t;
  vista.definirCorte({ eixo: c.eixo, pos, inverter: c.inverter });
  $('#corte-pos').value = c.t;
  $('#corte-valor').textContent = `${c.eixo} ${fmt.format(Math.round(pos * 10) / 10)}`;
  document.querySelectorAll('#corte-eixo button').forEach((x) => x.setAttribute('aria-pressed', String(x.dataset.eixo === c.eixo)));
  $('#corte-inverter').setAttribute('aria-pressed', String(c.inverter));
}

function alternarRaioX(forcar) {
  st.raiox = forcar ?? !st.raiox;
  vista.definirRaioX(st.raiox);
  $('#bt-raiox').setAttribute('aria-pressed', String(st.raiox));
}

function montarInspecao() {
  $('#bt-medir').insertAdjacentHTML('afterbegin', icone('regua'));
  $('#bt-corte').insertAdjacentHTML('afterbegin', icone('corte'));
  $('#bt-raiox').insertAdjacentHTML('afterbegin', icone('raiox'));
  $('#corte-inverter').innerHTML = icone('inverter', 16);
  $('#bt-medir').addEventListener('click', () => alternarMedir());
  $('#bt-corte').addEventListener('click', () => alternarCorte());
  $('#bt-raiox').addEventListener('click', () => alternarRaioX());
  document.querySelectorAll('#corte-eixo button').forEach((b) => b.addEventListener('click', () => { st.corte.eixo = b.dataset.eixo; aplicarCorte(); }));
  $('#corte-pos').addEventListener('input', (e) => { st.corte.t = Number(e.target.value); aplicarCorte(); });
  $('#corte-inverter').addEventListener('click', () => { st.corte.inverter = !st.corte.inverter; aplicarCorte(); });
  vista.aoMedir = aoMedir;
}

// miniatura do modelo para a paleta (depois de salvar, com a vista limpa)
function agendarMiniatura() {
  clearTimeout(st.tMini);
  st.tMini = setTimeout(async () => {
    if (!vista.malha || st.escolha || st.medir || st.corte || st.raiox || !st.mid) return;
    try { await api(`/api/modelos/${st.mid}/miniatura`, { imagem: vista.miniatura() }, 'PUT'); } catch { /* sem miniatura, sem problema */ }
  }, 1500);
}

// ---------------------------------------------------------------- importar STEP
async function importarArquivo(arquivo) {
  if (!arquivo) return;
  if (!/\.(step|stp)$/i.test(arquivo.name)) { cartaoIA('Não importei', 'Só arquivos STEP (.step ou .stp). STL é malha de triângulos e não dá para furar ou filetar como sólido.', true); return; }
  $('#carregando').hidden = false;
  try {
    const r = await fetch(`/api/arquivos?nome=${encodeURIComponent(arquivo.name)}`, { method: 'PUT', body: arquivo });
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.status);
    const { nome } = await r.json();
    if (st.escolha) sairEscolha(false);
    const op = { id: novoId(), tipo: 'importar', nome: arquivo.name.replace(/\.(step|stp)$/i, ''), params: { arquivo: nome }, ref: {}, ativo: true };
    alterar((d) => d.operacoes.push(op));
    st.sel = op.id;
    depoisDeMudar({ reenquadrar: true });
  } catch (e) {
    cartaoIA('Não consegui importar', e.message, true);
  } finally {
    $('#carregando').hidden = true;
  }
}

function montarImportar() {
  const zona = document.querySelector('.vista');
  let dentro = 0;
  const temArquivo = (ev) => [...(ev.dataTransfer?.types || [])].includes('Files');
  zona.addEventListener('dragenter', (ev) => { if (!temArquivo(ev)) return; dentro++; $('#soltar').hidden = false; });
  zona.addEventListener('dragover', (ev) => { if (temArquivo(ev)) ev.preventDefault(); });
  zona.addEventListener('dragleave', (ev) => { if (!temArquivo(ev)) return; if (--dentro <= 0) { dentro = 0; $('#soltar').hidden = true; } });
  zona.addEventListener('drop', (ev) => {
    if (!temArquivo(ev)) return;
    ev.preventDefault();
    dentro = 0;
    $('#soltar').hidden = true;
    const arquivos = [...ev.dataTransfer.files];
    const step = arquivos.find((a) => /\.(step|stp)$/i.test(a.name));
    const docs = arquivos.filter((a) => ANEXO_EXT.test(a.name));
    if (step) importarArquivo(step);
    if (docs.length) anexarArquivos(docs);
    if (!step && !docs.length) importarArquivo(arquivos[0]);      // mostra o motivo de não aceitar
  });
  $('#arquivo-step').addEventListener('change', (e) => { importarArquivo(e.target.files[0]); e.target.value = ''; });
  $('#ia-anexar').innerHTML = icone('anexo', 18);
  $('#ia-anexar').addEventListener('click', () => $('#arquivo-anexo').click());
  $('#arquivo-anexo').addEventListener('change', (e) => { anexarArquivos([...e.target.files]); e.target.value = ''; });
}

// ---------------------------------------------------------------- documentos para a IA (PDF, imagem, Word...)
const ANEXO_EXT = /\.(pdf|png|jpe?g|webp|gif|docx?|odt|pptx?|odp|rtf|txt|md|csv|dxf|svg)$/i;

async function anexarArquivos(lista) {
  for (const arquivo of lista) {
    if (!ANEXO_EXT.test(arquivo.name)) {
      cartaoIA('Não anexei', `${arquivo.name}: use PDF, imagem, Word/LibreOffice ou texto.`, true);
      continue;
    }
    const item = { original: arquivo.name, nome: null };
    st.anexos.push(item);
    desenharAnexos();
    try {
      const r = await fetch(`/api/anexos?nome=${encodeURIComponent(arquivo.name)}`, { method: 'PUT', body: arquivo });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(d.detail || r.statusText);
      item.nome = d.nome;
    } catch (e) {
      st.anexos = st.anexos.filter((a) => a !== item);
      cartaoIA('Não anexei', `${arquivo.name}: ${e.message}`, true);
    }
    desenharAnexos();
  }
  $('#ia-texto').focus();
}

function desenharAnexos() {
  const caixa = $('#ia-anexos');
  caixa.hidden = !st.anexos.length;
  caixa.replaceChildren(...st.anexos.map((a) => el('span', { class: `anexo${a.nome ? '' : ' enviando'}` },
    el('span', { html: icone('anexo', 14), style: 'display:flex' }),
    el('span', { class: 'anexo-nome', title: a.original }, a.nome ? a.original : `${a.original} (enviando…)`),
    el('button', { type: 'button', class: 'anexo-tirar', 'aria-label': `Tirar ${a.original}`,
      onclick: () => { st.anexos = st.anexos.filter((x) => x !== a); desenharAnexos(); } }, '×'))));
  $('#ia-texto').placeholder = st.anexos.length ? 'O que fazer com o documento? Ex.: replique a peça da página 2'
    : 'Descreva a peça ou o que mudar…';
}

// ---------------------------------------------------------------- ajuda
function abrirAjuda() { $('#ajuda').hidden = false; }
function fecharAjuda() { $('#ajuda').hidden = true; }

// ---------------------------------------------------------------- teclado
function emCampo(ev) {
  const t = ev.target;
  return t.tagName === 'INPUT' || t.tagName === 'SELECT' || t.tagName === 'TEXTAREA' || t.isContentEditable;
}

function teclado(ev) {
  const ctrl = ev.ctrlKey || ev.metaKey;
  const k = ev.key.toLowerCase();
  if (ctrl && k === 'k') { ev.preventDefault(); $('#paleta').hidden ? abrirPaleta() : fecharPaleta(); return; }
  if (!$('#paleta').hidden) return;
  if (!$('#ajuda').hidden) { if (ev.key === 'Escape' || ev.key === '?') { ev.preventDefault(); fecharAjuda(); } return; }
  if (st.escolha?.tipo === 'esboco' && st.esb && !ctrl && !emCampo(ev)) {
    const E = st.esb;
    if (E.ferr !== 'selecionar' && /^[0-9.,]$/.test(ev.key) || (E.digitado && /^[x×*@-]$/i.test(ev.key))) {
      ev.preventDefault();
      E.digitado += ev.key.toLowerCase();
      desenharEsboco();
      return;
    }
    if (ev.key === 'Escape') {
      ev.preventDefault();
      if (E.digitado) E.digitado = ''; else if (E.pontos.length) E.pontos = []; else { sairEscolha(); return; }
      desenharEsboco();
      return;
    }
    if (ev.key === 'Enter') {
      ev.preventDefault();
      if (E.digitado) aplicarDigitado();
      else if (E.ferr === 'linha' && E.pontos.length >= 3) fecharPoligono(); else if (!E.pontos.length) sairEscolha();
      return;
    }
    if (ev.key === 'Backspace' || ev.key === 'Delete') {
      ev.preventDefault();
      if (E.digitado) E.digitado = E.digitado.slice(0, -1);
      else if (E.pontos.length) E.pontos.pop(); else if (E.sel >= 0) { apagarPerfil(E.sel); return; }
      desenharEsboco();
      return;
    }
    const atalho = { l: 'linha', r: 'retangulo', c: 'circulo', p: 'regular', o: 'oblongo', s: 'selecionar' }[k];
    if (atalho) { ev.preventDefault(); escolherFerrEsboco(atalho); return; }
  }
  if (ctrl && k === 'z' && !emCampo(ev)) { ev.preventDefault(); ev.shiftKey ? voltar(st.refazer, st.desfazer) : voltar(st.desfazer, st.refazer); return; }
  if (ctrl && k === 'y' && !emCampo(ev)) { ev.preventDefault(); voltar(st.refazer, st.desfazer); return; }
  if (ctrl && k === 'd' && st.sel && !emCampo(ev)) { ev.preventDefault(); duplicarOp(st.sel); return; }
  if (ev.key === 'Escape') {
    if (st.escolha) { ev.preventDefault(); sairEscolha(); }
    else if (st.medir) { ev.preventDefault(); alternarMedir(false); }
    else if (st.corte) { ev.preventDefault(); alternarCorte(false); }
    return;
  }
  if (!ctrl && !ev.altKey && !emCampo(ev)) {
    if (ev.key === '?') { ev.preventDefault(); abrirAjuda(); return; }
    const f = { m: alternarMedir, c: alternarCorte, x: alternarRaioX }[k];
    if (f && !ev.shiftKey) { ev.preventDefault(); f(); return; }
  }
  if (ev.key === 'Enter' && st.escolha && st.escolha.tipo !== 'novo' && !emCampo(ev)) { ev.preventDefault(); sairEscolha(); return; }
  if ((ev.key === 'Delete' || ev.key === 'Backspace') && st.sel && !emCampo(ev)) { ev.preventDefault(); apagarOp(st.sel); }
}

// ---------------------------------------------------------------- início
async function iniciar() {
  await atualizarEstado();
  vista = new Vista($('#tela3d'), $('#gizmo'), st.est.impressora.mesa);
  vista.aoEscolher = aoEscolher;
  vista.aoMoverEsboco = aoMoverEsboco;
  vista.aoClicarEsboco = aoClicarEsboco;
  window.mwb = { st, vista };          // para depurar no console
  $('#desfazer').innerHTML = icone('desfazer');
  $('#refazer').innerHTML = icone('refazer');
  $('#desfazer').addEventListener('click', () => voltar(st.desfazer, st.refazer));
  $('#refazer').addEventListener('click', () => voltar(st.refazer, st.desfazer));
  document.querySelectorAll('.vistas button').forEach((b) => b.addEventListener('click', () => {
    document.querySelectorAll('.vistas button').forEach((o) => o.setAttribute('aria-pressed', String(o === b)));
    vista.enquadrar(b.dataset.vista);
  }));
  $('#tela3d').addEventListener('dblclick', () => { if (!st.escolha) vista.enquadrar(); });
  $('#material').replaceChildren(...st.est.materiais.map((m) => el('option', { value: m.id }, m.nome)));
  $('#orientacao').replaceChildren(...st.est.orientacoes.map((o) => el('option', { value: o }, o[0].toUpperCase() + o.slice(1))));
  $('#material').addEventListener('change', (e) => alterar((d) => { d.material = e.target.value; }));
  $('#orientacao').addEventListener('change', (e) => alterar((d) => { d.impressao = e.target.value; }));
  $('#nome-modelo').addEventListener('input', (e) => alterar((d) => { d.nome = e.target.value || 'Sem nome'; }, 'nome'));
  $('#nome-modelo').addEventListener('keydown', (e) => { if (e.key === 'Enter') e.target.blur(); });
  $('#ia-form').addEventListener('submit', enviarIA);
  document.addEventListener('keydown', teclado);
  window.addEventListener('pagehide', () => salvarAgora({ aoSair: true }));
  document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') salvarAgora(); });
  desenharFerramentas();
  montarProvedores();
  montarExportar();
  montarPaleta();
  montarBarraEsboco();
  montarInspecao();
  montarImportar();
  $('#ajuda').addEventListener('click', (ev) => { if (ev.target.id === 'ajuda') fecharAjuda(); });

  const pedido = new URLSearchParams(location.hash.slice(1)).get('modelo') || localStorage.getItem('myworkbench:modelo');
  const ids = st.est.modelos.map((m) => m.id);
  if (pedido && ids.includes(pedido)) await abrirModelo(pedido);
  else if (ids.length) await abrirModelo(ids[0]);
  else await novoModelo();
}

iniciar().catch((e) => cartaoIA('O MyWorkBench não iniciou', e.message, true));
