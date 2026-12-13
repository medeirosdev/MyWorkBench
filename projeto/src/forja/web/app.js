// forja: interface. O painel é gerado dos parâmetros que cada peça declara.
import { Vista } from './vista.js';

const $ = (s) => document.querySelector(s);
const fmt = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 });
const fmt1 = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const COR = { ok: 'var(--ok)', aviso: 'var(--warn)', erro: 'var(--err)' };
const TAG = { ok: 'Ok', aviso: 'Aviso', erro: 'Erro' };

const st = {
  estado: null, def: null, valores: {}, material: 'PETG', provedor: 'claude', modoNova: false,
  seq: 0, timer: null, ocupadoIA: false,
};
let vista;

function el(tag, attrs = {}, ...filhos) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === 'class') e.className = v;
    else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (v !== null && v !== undefined && v !== false) e.setAttribute(k, v === true ? '' : v);
  }
  for (const f of filhos.flat()) if (f !== null && f !== undefined) e.append(f);
  return e;
}

async function api(caminho, corpo) {
  const r = await fetch(caminho, corpo === undefined ? {} : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo),
  });
  if (!r.ok) {
    let msg = `${r.status}`;
    try { msg = (await r.json()).detail || msg; } catch { /* sem corpo */ }
    throw new Error(msg);
  }
  return r;
}

// ---------- peça ----------
async function carregarEstado() {
  st.estado = await (await api('/api/estado')).json();
  const sel = $('#material');
  sel.replaceChildren(...st.estado.materiais.map((m) => el('option', { value: m.id }, m.nome)));
  sel.value = st.material;
  montarProvedores();
}

async function abrirPeca(id) {
  const def = await (await api(`/api/pecas/${encodeURIComponent(id)}`)).json();
  st.def = def;
  const salvo = JSON.parse(localStorage.getItem(`forja:valores:${id}`) || '{}');
  const valido = (p, v) => (p.tipo === 'numero'
    ? typeof v === 'number' && (p.min === null || v >= p.min) && (p.max === null || v <= p.max)
    : p.tipo === 'escolha' ? p.opcoes.includes(v) : typeof v === 'boolean');
  st.valores = Object.fromEntries(def.parametros.map((p) => [p.id, valido(p, salvo[p.id]) ? salvo[p.id] : p.padrao]));
  history.replaceState(null, '', `#peca=${encodeURIComponent(id)}`);
  $('#trilha-projeto').textContent = def.projeto || (def.origem === 'usuario' ? 'Minhas peças' : 'Biblioteca');
  $('#trilha-peca').textContent = def.nome;
  $('#peca-nome').textContent = def.nome;
  $('#peca-descricao').textContent = def.descricao;
  $('#notas-impressao').textContent = def.notas_impressao;
  document.title = `${def.nome} · forja`;
  montarGrupos();
  await gerar(true);
}

function montarGrupos() {
  const grupos = new Map();
  for (const p of st.def.parametros) {
    if (!grupos.has(p.grupo)) grupos.set(p.grupo, []);
    grupos.get(p.grupo).push(p);
  }
  $('#grupos').replaceChildren(...[...grupos].map(([nome, ps]) =>
    el('section', { class: 'grupo' }, el('h2', {}, nome), ps.map(controle))));
}

function definir(id, v) {
  st.valores[id] = v;
  localStorage.setItem(`forja:valores:${st.def.id}`, JSON.stringify(st.valores));
  agendar();
}

function controle(p) {
  const id = `p-${p.id}`;
  const ajuda = p.ajuda ? el('p', { class: 'ajuda' }, p.ajuda) : null;
  if (p.tipo === 'numero') {
    const faixa = el('input', { id, type: 'range', min: p.min, max: p.max, step: p.passo, value: st.valores[p.id] });
    const num = el('input', { type: 'number', min: p.min, max: p.max, step: p.passo, value: st.valores[p.id], 'aria-label': `${p.rotulo} (${p.unidade})` });
    faixa.addEventListener('input', () => { num.value = faixa.value; definir(p.id, Number(faixa.value)); });
    num.addEventListener('change', () => {
      let v = Number(num.value);
      if (Number.isNaN(v)) v = p.padrao;
      if (p.min !== null) v = Math.max(p.min, v);
      if (p.max !== null) v = Math.min(p.max, v);
      num.value = v; faixa.value = v; definir(p.id, v);
    });
    return el('div', { class: 'param' },
      el('div', { class: 'cab' }, el('label', { for: id }, p.rotulo), el('span', { class: 'valor' }, num, p.unidade)),
      faixa, ajuda);
  }
  if (p.tipo === 'booleano') {
    const b = el('button', { type: 'button', class: 'interruptor', role: 'switch', id, 'aria-checked': String(!!st.valores[p.id]) });
    b.addEventListener('click', () => {
      const v = b.getAttribute('aria-checked') !== 'true';
      b.setAttribute('aria-checked', String(v)); definir(p.id, v);
    });
    return el('div', { class: 'param' }, el('div', { class: 'linha' }, el('label', { for: id }, p.rotulo), b), ajuda);
  }
  // escolha
  const curtas = p.opcoes.length <= 4 && p.opcoes.every((o) => o.length <= 12);
  if (curtas) {
    const mono = p.opcoes.every((o) => o.length <= 6);
    const grupo = el('div', { class: `segmentado${mono ? ' mono' : ''}`, role: 'group', 'aria-labelledby': `${id}-r` });
    const marcar = () => grupo.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.v === st.valores[p.id])));
    for (const o of p.opcoes) {
      grupo.append(el('button', { type: 'button', 'data-v': o, onclick: () => { definir(p.id, o); marcar(); } }, o));
    }
    marcar();
    return el('div', { class: 'param' }, el('div', { class: 'linha' }, el('span', { class: 'rotulo', id: `${id}-r` }, p.rotulo), grupo), ajuda);
  }
  const sel = el('select', { id }, p.opcoes.map((o) => el('option', { value: o }, o)));
  sel.value = st.valores[p.id];
  sel.addEventListener('change', () => definir(p.id, sel.value));
  return el('div', { class: 'param' }, el('div', { class: 'linha' }, el('label', { for: id }, p.rotulo), sel), ajuda);
}

function agendar() {
  clearTimeout(st.timer);
  st.timer = setTimeout(() => gerar(false), 70);
}

async function gerar(reenquadrar) {
  const seq = ++st.seq;
  const indicador = setTimeout(() => { $('#carregando').hidden = false; }, 160);
  try {
    const r = await (await api(`/api/pecas/${encodeURIComponent(st.def.id)}/gerar`, { valores: st.valores, material: st.material })).json();
    if (seq !== st.seq) return;
    vista.definirMalha(r.malha, { reenquadrar });
    const [x, y, z] = r.dimensoes;
    $('#dims').textContent = `${fmt.format(x)} × ${fmt.format(y)} × ${fmt.format(z)} mm`;
    $('#volume').textContent = `${fmt.format(r.volume_cm3)} cm³ · ${fmt1.format(r.massa_g)} g maciça`;
    mostrarChecagens(r.checagens);
  } catch (e) {
    if (seq !== st.seq) return;
    mostrarChecagens([{ nivel: 'erro', texto: e.message }]);
  } finally {
    clearTimeout(indicador);
    if (seq === st.seq) $('#carregando').hidden = true;
  }
}

function mostrarChecagens(lista) {
  $('#checagens').replaceChildren(...lista.map((c) => el('li', {},
    el('span', { class: 'ponto', style: `background:${COR[c.nivel]}`, 'aria-hidden': 'true' }),
    el('span', {}, el('span', { class: 'tag', style: `color:${COR[c.nivel]}` }, TAG[c.nivel]), ' ', c.texto))));
  const ne = lista.filter((c) => c.nivel === 'erro').length;
  const na = lista.filter((c) => c.nivel === 'aviso').length;
  const r = $('#resumo-checagens');
  r.textContent = ne ? `${ne} ${ne > 1 ? 'erros' : 'erro'}` : na ? `${na} ${na > 1 ? 'avisos' : 'aviso'}` : 'Pronta para imprimir';
  r.style.color = ne ? 'var(--err)' : na ? 'var(--warn)' : 'var(--ok)';
}

// ---------- exportar ----------
function montarExportar() {
  const botao = $('#abrir-exportar'), menu = $('#menu-exportar');
  menu.replaceChildren(...st.estado.formatos.map((f) => el('button', { type: 'button', role: 'menuitem', onclick: () => baixar(f.id) },
    el('span', { class: 'ext' }, f.nome), el('span', { class: 'desc' }, f.descricao))));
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
    const r = await api(`/api/pecas/${encodeURIComponent(st.def.id)}/exportar`, { valores: st.valores, material: st.material, formato });
    const url = URL.createObjectURL(await r.blob());
    el('a', { href: url, download: `${st.def.id}.${formato}` }).click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  } catch (e) {
    cartaoIA('Não consegui exportar', e.message, true);
  } finally {
    $('#carregando').hidden = true;
  }
}

// ---------- biblioteca (Ctrl K) ----------
let paletaItens = [], paletaSel = 0;

function abrirPaleta() {
  $('#paleta').hidden = false;
  $('#paleta-busca').value = '';
  filtrarPaleta();
  $('#paleta-busca').focus();
}
function fecharPaleta() { $('#paleta').hidden = true; }

function filtrarPaleta() {
  const q = $('#paleta-busca').value.trim().toLowerCase();
  const casa = (p) => !q || `${p.nome} ${p.descricao} ${p.projeto}`.toLowerCase().includes(q);
  const bib = st.estado.pecas.filter((p) => p.origem === 'biblioteca' && casa(p));
  const minhas = st.estado.pecas.filter((p) => p.origem === 'usuario' && casa(p));
  paletaItens = [
    ...bib.map((p) => ({ secao: 'Biblioteca', n: p.nome, d: p.descricao, acao: () => abrirPeca(p.id) })),
    ...minhas.map((p) => ({ secao: 'Minhas peças', n: p.nome, d: p.descricao, acao: () => abrirPeca(p.id) })),
    { secao: 'IA', n: 'Nova peça com IA…', d: 'Descreva a peça na barra da IA', acao: () => { definirModoNova(true); $('#ia-texto').focus(); } },
  ];
  paletaSel = 0;
  desenharPaleta();
}

function desenharPaleta() {
  const lista = $('#paleta-lista');
  const nos = [];
  let secao = null;
  paletaItens.forEach((it, i) => {
    if (it.secao !== secao) { secao = it.secao; nos.push(el('li', { class: 'secao', role: 'presentation' }, secao)); }
    nos.push(el('li', { role: 'presentation' }, el('button', {
      type: 'button', role: 'option', 'aria-selected': String(i === paletaSel),
      onclick: () => { fecharPaleta(); it.acao(); }, onmousemove: () => { if (paletaSel !== i) { paletaSel = i; desenharPaleta(); } },
    }, el('span', { class: 'n' }, it.n), it.d ? el('span', { class: 'd' }, it.d) : null)));
  });
  lista.replaceChildren(...nos);
  lista.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: 'nearest' });
}

function montarPaleta() {
  $('#abrir-biblioteca').addEventListener('click', abrirPaleta);
  $('#paleta').addEventListener('click', (ev) => { if (ev.target.id === 'paleta') fecharPaleta(); });
  $('#paleta-busca').addEventListener('input', filtrarPaleta);
  $('#paleta-busca').addEventListener('keydown', (ev) => {
    if (ev.key === 'ArrowDown') { paletaSel = Math.min(paletaItens.length - 1, paletaSel + 1); desenharPaleta(); ev.preventDefault(); }
    else if (ev.key === 'ArrowUp') { paletaSel = Math.max(0, paletaSel - 1); desenharPaleta(); ev.preventDefault(); }
    else if (ev.key === 'Enter') { const it = paletaItens[paletaSel]; if (it) { fecharPaleta(); it.acao(); } }
    else if (ev.key === 'Escape') fecharPaleta();
  });
  document.addEventListener('keydown', (ev) => {
    if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === 'k') { ev.preventDefault(); $('#paleta').hidden ? abrirPaleta() : fecharPaleta(); }
  });
}

// ---------- IA ----------
function montarProvedores() {
  const caixa = $('#ia-provedores');
  const disp = st.estado.provedores.filter((p) => p.disponivel);
  if (!disp.find((p) => p.id === st.provedor) && disp.length) st.provedor = disp[0].id;
  caixa.replaceChildren(...st.estado.provedores.map((p) => el('button', {
    type: 'button', 'aria-pressed': String(p.id === st.provedor), disabled: !p.disponivel,
    title: p.disponivel ? p.nome : `${p.nome}: comando não encontrado`,
    onclick: () => { st.provedor = p.id; montarProvedores(); },
  }, p.id === 'claude' ? 'Claude' : 'agy')));
  if (!disp.length) {
    $('#ia-texto').disabled = true;
    $('#ia-enviar').disabled = true;
    $('#ia-texto').placeholder = 'Nenhum CLI de IA encontrado (claude ou agy)';
  }
}

function definirModoNova(nova) {
  st.modoNova = nova;
  $('#ia-modo').setAttribute('aria-pressed', String(nova));
  $('#ia-modo-rotulo').textContent = nova ? 'Nova' : 'Editar';
  $('#ia-texto').placeholder = nova ? 'Descreva uma peça nova…' : 'Descreva o que mudar nesta peça…';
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
  return corpo;
}

async function enviarIA(ev) {
  ev.preventDefault();
  const texto = $('#ia-texto').value.trim();
  if (!texto || st.ocupadoIA) { $('#ia-texto').focus(); return; }
  st.ocupadoIA = true;
  $('#ia-enviar').disabled = true;
  const nome = st.provedor === 'claude' ? 'Claude' : 'agy';
  const acao = st.modoNova ? 'criando a peça' : `editando ${st.def.nome}`;
  const t0 = Date.now();
  const tick = () => cartaoIA(`${nome} está ${acao}… ${Math.round((Date.now() - t0) / 1000)} s`,
    'A forja executa e checa o código gerado; se der erro, devolve para corrigir.', false, true);
  tick();
  const relogio = setInterval(tick, 1000);
  try {
    const r = await (await api('/api/ia', {
      pedido: texto, provedor: st.provedor, peca_id: st.modoNova ? null : st.def.id, valores: st.valores,
    })).json();
    clearInterval(relogio);
    if (r.ok) {
      const n = r.tentativas.length;
      cartaoIA(`Pronta: ${r.nome}`, `${r.explicacao}${n > 1 ? ` (${n} tentativas)` : ''}`);
      $('#ia-texto').value = '';
      definirModoNova(false);
      await carregarEstado();
      await abrirPeca(r.peca_id);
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

// ---------- início ----------
async function iniciar() {
  await carregarEstado();
  const { mesa } = st.estado.impressora;
  vista = new Vista($('#tela3d'), $('#gizmo'), mesa);
  document.querySelectorAll('.vistas button').forEach((b) => b.addEventListener('click', () => {
    document.querySelectorAll('.vistas button').forEach((o) => o.setAttribute('aria-pressed', String(o === b)));
    vista.enquadrar(b.dataset.vista);
  }));
  $('#tela3d').addEventListener('dblclick', () => vista.enquadrar());
  $('#material').addEventListener('change', (ev) => { st.material = ev.target.value; agendar(); });
  $('#ia-form').addEventListener('submit', enviarIA);
  $('#ia-modo').addEventListener('click', () => definirModoNova(!st.modoNova));
  montarExportar();
  montarPaleta();
  const pedida = new URLSearchParams(location.hash.slice(1)).get('peca');
  const ids = st.estado.pecas.map((p) => p.id);
  await abrirPeca(ids.includes(pedida) ? pedida : ids[0]);
}

iniciar().catch((e) => cartaoIA('A forja não iniciou', e.message, true));
